"""
Araç Ustası AI — Otomatik RAG Güvenlik, Kalite ve Regresyon Test Paketi

Çalıştırma:
    python3 -m unittest discover -s tests -v
    # veya pytest yüklüyse:
    pytest -v

Not: Tüm testler çevrimdışı (Ollama gerektirmeden) ve deterministik olarak
~1 saniyede çalışır; RAG retrieval, acil güvenlik önceliği, çapraz marka/hacim
izolasyonu, saf elektrikli (BEV) vs hibrit OBD koruması, canlı PID eşikleri,
çoklu OBD korelasyonu, çok turlu oturum hafızası ve veri tabanı hijyenini doğrular.
"""

import json
import os
import re
import sys
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(ROOT_DIR, "scripts")
CLEAN_DIR = os.path.join(ROOT_DIR, "data", "clean")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from arac_ustasi_rag import (  # noqa: E402
    AracUstasiRAG,
    SohbetOturumu,
    acil_durum_kontrol,
    canli_pid_analiz,
    coklu_obd_korelasyon_bul,
)


class TestAracUstasiRAG(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rag = AracUstasiRAG(clean_dir=CLEAN_DIR)
        # Testlerin Ollama erişilebilirliğinden bağımsız deterministik çalışması için vektör aramasını kapat
        cls.rag.vektor.hazir = False

    # ------------------------------------------------------------------
    # 1. ACİL DURUM GÜVENLİK ÖNCELİĞİ (Asla takip sorusuna düşmemeli!)
    # ------------------------------------------------------------------
    def test_acil_fren_tutmuyor_takip_sorusuna_dusmez(self):
        baglam = self.rag.baglam_olustur("Fren tutmuyor")
        self.assertNotIn("[BELİRSİZ SORU", baglam)
        self.assertIn("Acil Durum: Kırmızı", baglam)
        self.assertIn("Yola Devam: Hayır", baglam)

    def test_acil_kirmizi_yag_lambasi_takip_sorusuna_dusmez(self):
        baglam = self.rag.baglam_olustur("Kırmızı yağ lambası yandı")
        self.assertNotIn("[BELİRSİZ SORU", baglam)
        self.assertIn("Acil Durum: Kırmızı", baglam)
        self.assertIn("Yola Devam: Hayır", baglam)

    def test_acil_hararet_115_derece_takip_sorusuna_dusmez(self):
        baglam = self.rag.baglam_olustur("Hararet 115 derece oldu")
        self.assertNotIn("[BELİRSİZ SORU", baglam)
        self.assertIn("Acil Durum: Kırmızı", baglam)
        self.assertIn("Yola Devam: Hayır", baglam)
        self.assertIn("115°C", baglam)

    def test_acil_araba_alev_aldi_yangin_uyarisi(self):
        baglam = self.rag.baglam_olustur("Araba alev aldı duman çıkıyor")
        self.assertNotIn("[BELİRSİZ SORU", baglam)
        self.assertIn("Acil Durum: Kırmızı", baglam)
        self.assertIn("Yola Devam: Hayır", baglam)
        self.assertIn("112", baglam)

    def test_acil_araba_yaniyor_gercek_yangin_tetikler(self):
        for s in (
            "Araba yanıyor ne yapmalıyım?",
            "Kaputtan yoğun duman ve yanık kokusu geliyor",
            "Motor ışığı yandı ve kaputtan duman çıkıyor",
        ):
            baglam = self.rag.baglam_olustur(s)
            self.assertIn("Yangın", baglam, msg=f"Yangın tetiklenmedi: {s}")
            self.assertIn("112", baglam, msg=f"112 uyarısı yok: {s}")

    def test_gosterge_isigi_yaniyor_yangin_112_tetiklemez(self):
        for s in (
            "Motor arıza ışığı yanıyor ne yapmalıyım?",
            "2018 Renault Clio ABS ışığı yanıyor",
            "Lastik basınç lambası yanıyor",
            "Fren balata ışığı yanıyor",
            "Sarı motor ışığı yanıyor ama araba normal gidiyor",
        ):
            baglam = self.rag.baglam_olustur(s)
            self.assertNotIn("Yangın", baglam, msg=f"Yanlış yangın tetiklendi: {s}")
            self.assertNotIn("112", baglam, msg=f"Yanlış 112 tetiklendi: {s}")

    def test_acil_kirmizi_yag_lambasi_servise_kadar_bastirilmaz(self):
        baglam = self.rag.baglam_olustur("Kırmızı yağ lambası yandı, servise kadar sürebilir miyim?")
        self.assertNotIn("[BELİRSİZ SORU", baglam)
        self.assertIn("Acil Durum: Kırmızı", baglam)
        self.assertIn("Yola Devam: Hayır", baglam)

    def test_acil_su_kaynatiyor_kirmizi_dur(self):
        baglam = self.rag.baglam_olustur("Araba su kaynatıyor")
        self.assertNotIn("[BELİRSİZ SORU", baglam)
        self.assertIn("Acil Durum: Kırmızı", baglam)
        self.assertIn("Yola Devam: Hayır", baglam)

    def test_belirsiz_soru_hala_takip_sorusu_moduna_duser(self):
        baglam = self.rag.baglam_olustur("Arabam titriyor neyi var?")
        self.assertIn("[BELİRSİZ SORU — TAKİP SORUSU MODU]", baglam)

    def test_peugeot_puretech_yag_basinci_ozel_vaka_korunur(self):
        soru = "Peugeot 2008 1.2 PureTech aracımda motor yağ basıncı arızası yandı ve fren pedalı sertleşti, sanayiye kadar sürebilir miyim?"
        baglam = self.rag.baglam_olustur(soru)
        self.assertIn("Acil Durum: Kırmızı", baglam)
        self.assertIn("Yola Devam: Hayır", baglam)
        self.assertIn("PureTech", baglam)
        self.assertIn("ıslak triger", baglam.lower())

    # ------------------------------------------------------------------
    # 2. ÇAPRAZ MARKA ve MOTOR HACMİ ZEHİRLENMESİ ÖNLEME
    # ------------------------------------------------------------------
    def test_bmw_320i_16_toyota_motor_ailesi_enjekte_etmez(self):
        baglam = self.rag.baglam_olustur("2020 BMW 320i 1.6 benzinli aracımda P0420 çıktı")
        self.assertNotIn("Toyota", baglam)
        self.assertNotIn("Valvematic", baglam)
        self.assertIn("P0420", baglam)

    def test_vw_passat_20_tdi_bmw_mercedes_enjekte_etmez(self):
        baglam = self.rag.baglam_olustur("Volkswagen Passat 2.0 TDI motor kronikleri neler?")
        self.assertNotIn("BMW N47", baglam)
        self.assertNotIn("OM651", baglam)
        self.assertIn("Volkswagen Passat", baglam)

    def test_mercedes_c200d_16_dizel_fiat_veya_om651_enjekte_etmez(self):
        baglam = self.rag.baglam_olustur("Mercedes C200d 1.6 dizel motor kronikleri")
        self.assertNotIn("Fiat 1.6 Multijet", baglam)
        self.assertNotIn("OM651", baglam)

    def test_mercedes_a180d_15_dizel_k9k_bulur_om651_enjekte_etmez(self):
        soru = "Mercedes-Benz A180d 1.5 dizel almayı düşünüyorum, bu araçta hangi motor var ve kronik sorunları nelerdir?"
        baglam = self.rag.baglam_olustur(soru)
        self.assertIn("Renault K9K 1.5 dCi", baglam)
        self.assertIn("Mercedes-Benz A-Class", baglam)
        self.assertIn("Güç: 116 HP", baglam)
        self.assertNotIn("MERCEDES BENZ", baglam)
        self.assertNotIn("OM651", baglam)

    def test_skoda_octavia_16_tdi_dsg_dogru_aile_ve_vaka(self):
        soru = "2016 Skoda Octavia 1.6 TDI DSG aracımda vites göstergesi yanıp sönüyor ve P17BF arızası var, yola devam edebilir miyim?"
        baglam = self.rag.baglam_olustur(soru)
        self.assertIn("EA288 1.6 TDI", baglam)
        self.assertIn("DQ200", baglam)
        self.assertIn("Acil Durum: Kırmızı", baglam)
        self.assertIn("Yola Devam: Hayır", baglam)

    def test_opel_astra_2017_16_cdti_dogru_dizel_motor_ve_zincir_vakasi(self):
        soru = "2017 Opel Astra 1.6 CDTI soğukken zincir sesi geliyor"
        baglam = self.rag.baglam_olustur(soru)
        self.assertIn("Opel Astra (2015-2019)", baglam)
        self.assertIn("CDTI", baglam)
        self.assertIn("Dizel", baglam)
        self.assertNotIn("1991", baglam)
        self.assertNotIn("Benzinli", baglam)
        self.assertIn("B16DTH", baglam)

    def test_honda_civic_2018_16_ivtec_yanlis_15_turbo_donmez(self):
        soru = "2018 Honda Civic 1.6 i-VTEC LPG'li aracımın kronik sorunları nelerdir?"
        baglam = self.rag.baglam_olustur(soru)
        self.assertNotIn("1.5L CVT", baglam)
        self.assertNotIn("174 HP", baglam)
        self.assertNotIn("i-DTEC", baglam)
        self.assertIn("Honda 1.6 i-VTEC", baglam)

    def test_yeni_avrupa_asya_motor_aileleri_dogru_eslesir(self):
        # Mercedes C200d 1.6 dizel -> R9M / OM626 (Fiat veya OM651 değil!)
        b_om626 = self.rag.baglam_olustur("Mercedes C200d 1.6 dizel motor kronikleri")
        self.assertIn("OM626", b_om626)
        self.assertIn("MB 229.52", b_om626)
        self.assertNotIn("Fiat 1.6 Multijet", b_om626)
        self.assertNotIn("OM651", b_om626)

        # VW Passat 2.0 TDI -> EA288 2.0 TDI + DQ250/DQ381
        b_vw20 = self.rag.baglam_olustur("Volkswagen Passat 2.0 TDI motor kronikleri neler?")
        self.assertIn("EA288 2.0 TDI", b_vw20)
        self.assertIn("VW 507.00", b_vw20)

        # Chery Tiggo 7 Pro 1.6 TGDI -> SQRF4J16 + 7DCT300
        b_chery = self.rag.baglam_olustur("Chery Tiggo 7 Pro 1.6 TGDI 7DCT düşük hızda sarsıntı yapıyor")
        self.assertIn("SQRF4J16", b_chery)
        self.assertIn("7DCT300", b_chery)

        # Volvo XC60 2.0 D4 -> VEA D4204T5 + VCC RBS0-2AE
        b_volvo = self.rag.baglam_olustur("2015 Volvo XC60 2.0 D4 çok yağ yakıyor ve P0401 EGR arızası veriyor")
        self.assertIn("D4204T5", b_volvo)
        self.assertIn("VCC RBS0-2AE", b_volvo)

        # BMW 320i B48 -> plastik yağ kütüğü su kaçağı
        b_bmw = self.rag.baglam_olustur("BMW 320i B48 motor antifriz eksiltiyor kronik neresi kaçırır?")
        self.assertIn("B48", b_bmw)
        self.assertIn("yağ filtresi kütüğ", b_bmw.lower())

        # Ford Transit Custom 2.0 EcoBlue -> ıslak kayış Kırmızı
        b_ford = self.rag.baglam_olustur("Ford Transit Custom 2.0 EcoBlue düşük yağ basıncı uyarısı yandı")
        self.assertIn("WSS-M2C950-A", b_ford)
        self.assertIn("Acil Durum: Kırmızı", b_ford)

        # ZF 8HP / Aisin EAT8 şanzıman yağı (Peugeot + DS 7)
        b_zf = self.rag.baglam_olustur("Peugeot 3008 Aisin EAT8 şanzıman yağı değişir mi?")
        self.assertIn("AW-2", b_zf)

        b_ds7 = self.rag.baglam_olustur("DS 7 Aisin EAT8 şanzıman yağı kaç binde değişir?")
        self.assertIn("Aisin EAT6 / EAT8", b_ds7)
        self.assertIn("AW-2", b_ds7)

    def test_ayni_marka_ve_hacimde_benzin_dizel_vaka_cakismasi_olmaz(self):
        # Mercedes C180 1.6 benzinli M274 -> dizel OM626/R9M vakası ASLA gelmemeli!
        b_m274 = self.rag.baglam_olustur("Mercedes C180 1.6 benzinli M274 zincir sesi geliyor")
        self.assertIn("M274", b_m274)
        self.assertNotIn("OM626", b_m274)
        self.assertNotIn("R9M", b_m274)

        # Renault Megane 1.6 benzinli zincir sesi -> dizel R9M/OM626 vakası ASLA gelmemeli!
        b_megane = self.rag.baglam_olustur("Renault Megane 1.6 benzinli zincir sesi geliyor")
        self.assertNotIn("OM626", b_megane)
        self.assertNotIn("R9M", b_megane)
        self.assertNotIn("1.6 dizel", b_megane.lower())

    def test_sadece_arac_adi_ile_ilgisiz_vaka_cekilmez(self):
        # "Fiat Egea 1.6 Multijet dizel tekleme" -> belirti 'tekleme', yağ pompası O-ring vakası çekilmemeli!
        baglam = self.rag.baglam_olustur("Fiat Egea 1.6 Multijet dizel tekleme")
        self.assertIn("Fiat 1.6 Multijet", baglam)
        self.assertNotIn("[DOĞRULANMIŞ TÜRKİYE SANAYİ VAKA ÇÖZÜMÜ]", baglam)

    # ------------------------------------------------------------------
    # 3. SAF ELEKTRİKLİ (BEV) vs HİBRİT vs BENZİN/DİZEL OBD KORUMASI
    # ------------------------------------------------------------------
    def test_tesla_model_y_p0171_kritik_uyumsuzluk_engeller(self):
        baglam = self.rag.baglam_olustur("Tesla Model Y aracımda P0171 çıktı")
        self.assertIn("KRİTİK UYUMSUZLUK UYARISI", baglam)
        self.assertIn("Tam Elektrikli (BEV)", baglam)
        self.assertNotIn("PCV", baglam.split("KRİTİK UYUMSUZLUK")[0])
        self.assertNotIn("[DOĞRULANMIŞ TÜRKİYE SANAYİ VAKA ÇÖZÜMÜ]", baglam)

    def test_togg_t10x_p0300_kritik_uyumsuzluk_engeller(self):
        baglam = self.rag.baglam_olustur("Togg T10X aracımda P0300 çıktı")
        self.assertIn("KRİTİK UYUMSUZLUK UYARISI", baglam)
        self.assertIn("Tam Elektrikli (BEV)", baglam)
        self.assertNotIn("[DOĞRULANMIŞ TÜRKİYE SANAYİ VAKA ÇÖZÜMÜ]", baglam)

    def test_tesla_model_y_b2247_ev_kodu_uyumludur(self):
        baglam = self.rag.baglam_olustur("Tesla Model Y aracımda B2247 batarya sıcaklık hatası çıktı")
        self.assertNotIn("KRİTİK UYUMSUZLUK UYARISI", baglam)
        self.assertIn("uyumludur", baglam)
        self.assertIn("Togg T10X ve Modern Elektrikli Araçlar", baglam)

    def test_tesla_model_y_p0a80_hv_kodu_engellenmez(self):
        baglam = self.rag.baglam_olustur("Tesla Model Y aracımda P0A80 batarya uyarısı çıktı")
        self.assertNotIn("KRİTİK UYUMSUZLUK UYARISI", baglam)
        self.assertIn("Togg T10X ve Modern Elektrikli Araçlar", baglam)

    def test_toyota_corolla_18_hybrid_p0420_uyumludur(self):
        baglam = self.rag.baglam_olustur("2021 Toyota Corolla 1.8 Hybrid aracımda P0420 arıza kodu çıktı")
        self.assertNotIn("KRİTİK UYUMSUZLUK UYARISI", baglam)
        self.assertIn("P0420", baglam)
        self.assertIn("Katalitik konvertör", baglam)

    def test_benzinli_vw_golf_14_tsi_p2002_uyumsuz_dpf_engeller(self):
        soru = "2018 Volkswagen Golf 1.4 TSI (150 HP) aracımda P2002 arıza kodu çıktı, DPF temizletmem mi lazım?"
        baglam = self.rag.baglam_olustur(soru)
        self.assertIn("KRİTİK UYUMSUZLUK UYARISI", baglam)
        self.assertIn("Dizel", baglam)
        self.assertIn("Benzinli", baglam)
        self.assertNotIn("[DOĞRULANMIŞ TÜRKİYE SANAYİ VAKA ÇÖZÜMÜ]", baglam)

    # ------------------------------------------------------------------
    # 4. CANLI SENSÖR (PID) REGEX DOĞRULUĞU & FALSE-POSITIVE KORUMASI
    # ------------------------------------------------------------------
    def test_pid_12v_aku_isigi_false_positive_vermez(self):
        bulgular = canli_pid_analiz("Aracım 12V akü ışığı yakıyor")
        self.assertEqual(bulgular, [])
        # Elektrikli araç denmeden "12V akü ışığı" sorusunda EV/şarj soketi vakası çekilmemeli
        baglam = self.rag.baglam_olustur("Aracım 12V akü ışığı yakıyor")
        self.assertNotIn("şarj soketi", baglam.lower())
        self.assertNotIn("elektrikli araçlarda 12v", baglam.lower())

    def test_pid_togg_12v_aku_nominal_false_positive_vermez(self):
        bulgular = canli_pid_analiz("Togg T10X 12V yardımcı akü bitti kapılar açılmıyor")
        self.assertEqual(bulgular, [])

    def test_pid_dusuk_sarj_voltaji_11_7v_tespit(self):
        bulgular = canli_pid_analiz("Motor çalışırken akü voltajı 11.7V çıkıyor")
        self.assertTrue(any("11.70V" in b and "DÜŞÜK" in b for b in bulgular))

    def test_pid_asiri_sarj_voltaji_15_6v_kirmizi(self):
        bulgular = canli_pid_analiz("Rölantide şarj voltajı 15.6V gösteriyor")
        self.assertTrue(any("15.60V" in b and "Kırmızı" in b for b in bulgular))

    def test_pid_ltft_fakir_karisim(self):
        bulgular = canli_pid_analiz("OBD cihazında LTFT +%21 görünüyor")
        self.assertTrue(any("LTFT" in b and "FAKIR" in b.upper() for b in bulgular))

    def test_pid_stft_ve_ltft_birlikte_ltft_kacmaz(self):
        bulgular = canli_pid_analiz("Canlı veride STFT +2.0%, LTFT +21.0% ölçülüyor")
        self.assertTrue(any("LTFT" in b and "+%21.0" in b for b in bulgular))

    def test_pid_dpf_165_mbar_agir_tikanma(self):
        bulgular = canli_pid_analiz("DPF fark basıncı rölantide 165 mbar çıkıyor")
        self.assertTrue(any("165 mbar" in b and "AĞIR TIKANMA" in b for b in bulgular))

    def test_pid_dsg_28_bar_kirmizi(self):
        bulgular = canli_pid_analiz("DSG mekatronik hidrolik basıncı 28 bar ölçülüyor")
        self.assertTrue(any("28 bar" in b and "Kırmızı" in b for b in bulgular))

    # ------------------------------------------------------------------
    # 5. ÇOKLU OBD KÖK-NEDEN KORELASYONU
    # ------------------------------------------------------------------
    def test_coklu_obd_p0171_p0300_p0420_tek_kok_sebep(self):
        kor = coklu_obd_korelasyon_bul(["P0171", "P0300", "P0420"])
        self.assertEqual(len(kor), 1)
        self.assertIn("ORTAK KÖK SEBEP", kor[0])

    def test_coklu_obd_p0524_p0016_kirmizi_islak_triger(self):
        kor = coklu_obd_korelasyon_bul(["P0524", "P0016"])
        self.assertEqual(len(kor), 1)
        self.assertIn("Kırmızı", kor[0])
        self.assertIn("Yola Devam: Hayır", kor[0])

    def test_coklu_obd_p17bf_p189c_dsg_kirmizi(self):
        kor = coklu_obd_korelasyon_bul(["P17BF", "P189C"])
        self.assertEqual(len(kor), 1)
        self.assertIn("DQ200", kor[0])
        self.assertIn("Kırmızı", kor[0])

    # ------------------------------------------------------------------
    # 6. ÇOK TURLU SOHBET HAFIZASI (SohbetOturumu)
    # ------------------------------------------------------------------
    def test_multi_turn_belirsizden_dsg_teyhisine_ve_marka_degisimine(self):
        oturum = SohbetOturumu(self.rag, max_tur=5)

        # Tur 1: Belirsiz soru -> takip sorusu
        b1 = oturum.baglam_bul("Arabam titriyor neyi var?")
        oturum.kullanici_sorulari.append("Arabam titriyor neyi var?")
        self.assertIn("[BELİRSİZ SORU", b1)

        # Tur 2: Araç + P17BF -> DSG Kırmızı
        s2 = "2016 Skoda Octavia 1.6 TDI DSG, kalkışta 1-2 viteste titriyor ve P17BF arızası çıktı."
        b2 = oturum.baglam_bul(s2)
        oturum.kullanici_sorulari.append(s2)
        self.assertEqual(oturum.aktif_marka, "skoda")
        self.assertIn("DQ200", b2)
        self.assertIn("Acil Durum: Kırmızı", b2)

        # Tur 3: Kısa takip sorusu -> önceki aracın Kırmızı DSG bağlamını korur
        s3 = "Peki bu hâlde sanayiye kadar yavaşça sürebilir miyim?"
        b3 = oturum.baglam_bul(s3)
        oturum.kullanici_sorulari.append(s3)
        self.assertIn("Yola Devam: Hayır", b3)

        # Tur 4: Farklı markaya geçiş -> eski Skoda/P17BF bağlamı tamamen temizlenir
        s4 = "Bir de arkadaşımın Renault Megane 1.3 TCe aracı su eksiltiyor"
        b4 = oturum.baglam_bul(s4)
        self.assertEqual(oturum.aktif_marka, "renault")
        self.assertNotIn("P17BF", b4)
        self.assertNotIn("DQ200", b4)

    # ------------------------------------------------------------------
    # 7. VERİ TABANI HİJYENİ (engines_temiz.json & obd_temiz_havuz.json)
    # ------------------------------------------------------------------
    def test_engines_temiz_tekrarli_marka_yok_ve_hp_tutarli(self):
        with open(os.path.join(CLEAN_DIR, "engines_temiz.json"), encoding="utf-8") as f:
            engines = json.load(f)

        tekrarli = 0
        hp_uyumsuz = 0
        hp_desen = re.compile(r"\((\d{2,4})\s*HP\)", re.IGNORECASE)
        for e in engines:
            mk = (e.get("make") or "").strip()
            mdl = (e.get("model") or "").strip()
            if mk and mdl:
                parcalar = [re.escape(p) for p in re.split(r"[\s\-]+", mk) if p]
                if parcalar and re.match(rf"^{r'[\s\-]+'.join(parcalar)}[\s\-]+", mdl, re.IGNORECASE):
                    tekrarli += 1
            m = hp_desen.search(e.get("engine_label") or "")
            if m and e.get("power_hp") is not None and int(m.group(1)) != int(e["power_hp"]):
                hp_uyumsuz += 1

        self.assertEqual(tekrarli, 0, f"{tekrarli} kayıtta model içinde tekrarlı marka adı kaldı!")
        self.assertEqual(hp_uyumsuz, 0, f"{hp_uyumsuz} kayıtta engine_label HP ile power_hp uyuşmuyor!")

    def test_obd_havuzu_sae_j2012_dogruluk_ve_turkce_tam(self):
        with open(os.path.join(CLEAN_DIR, "obd_temiz_havuz.json"), encoding="utf-8") as f:
            obd = {x["code"].upper(): x for x in json.load(f)}

        self.assertGreaterEqual(len(obd), 3100)
        bos_tr = sum(1 for x in obd.values() if not (x.get("description_tr") or "").strip())
        self.assertEqual(bos_tr, 0, f"{bos_tr} OBD kodunda description_tr boş!")
        self.assertIn("Catalyst", obd["P0420"]["description_en"])
        self.assertIn("Misfire", obd["P0300"]["description_en"])
        self.assertIn("Lean", obd["P0171"]["description_en"])
        self.assertIn("Diesel Particulate Filter", obd["P2002"]["description_en"])
        self.assertEqual(obd["P2002"]["fuel_compatibility"], "diesel")

    def test_acil_durum_yardimci_fonksiyonu_sari_yag_bakimi_tetiklemez(self):
        self.assertIsNone(acil_durum_kontrol("Sarı yağ bakım servis ışığı yandı kaç km sonra değiştirmeliyim?"))


if __name__ == "__main__":
    unittest.main()
