import argparse
import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.request

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
CLEAN_DIR = os.path.join(ROOT_DIR, "data", "clean")

OBD_DESEN = re.compile(r"\b([PBCU][0-3][0-9A-F]{3})\b", re.IGNORECASE)

TR_STOPWORDS = {
    "ve", "veya", "ile", "icin", "için", "bir", "bu", "su", "şu", "ne", "nedir",
    "neden", "nasil", "nasıl", "var", "yok", "mi", "mu", "mı", "mü", "midir",
    "mudur", "de", "da", "ki", "ama", "fakat", "gibi", "daha", "cok", "çok",
    "arac", "araç", "araba", "arabam", "aracim", "aracım", "aracimda", "aracımda",
    "olur", "oldu", "oluyor", "cikti", "çıktı", "veriyor", "yapiyor", "yapıyor",
    "geliyor", "kodu", "kod", "ariza", "arıza", "sorun", "cozum", "çözüm",
    "riski", "kesin", "normalde", "cikabilir", "çıkabilir", "soyleniyor", "söyleniyor",
}

YAKIT_TR = {
    "gasoline": "Benzinli",
    "diesel": "Dizel",
    "electric_hybrid": "Elektrikli / Hibrit",
    "lpg_cng": "LPG / Doğalgaz",
    "all": "Tüm yakıt tipleri",
    "unknown": "Belirtilmemiş",
}


def norm(metin):
    """Türkçe karakter ve aksan duyarsız arama normalizasyonu."""
    s = (metin or "").lower()
    s = (
        s.replace("ı", "i")
        .replace("ğ", "g")
        .replace("ü", "u")
        .replace("ş", "s")
        .replace("ö", "o")
        .replace("ç", "c")
    )
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def kelimeler(metin):
    tokens = re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", norm(metin))
    return {t for t in tokens if len(t) >= 2 and t not in TR_STOPWORDS}


class AracUstasiRAG:
    def __init__(self, clean_dir=CLEAN_DIR):
        with open(os.path.join(clean_dir, "obd_temiz_havuz.json"), encoding="utf-8") as f:
            self.obd_map = {x["code"].upper(): x for x in json.load(f)}

        with open(os.path.join(clean_dir, "tr_sanayi_uzman.json"), encoding="utf-8") as f:
            self.tr_uzman = json.load(f)

        with open(os.path.join(clean_dir, "engines_temiz.json"), encoding="utf-8") as f:
            self.engines = json.load(f)

        with open(os.path.join(clean_dir, "sorunlar_cozumler.json"), encoding="utf-8") as f:
            self.recalls = json.load(f)

        # Hızlı marka indeksi
        self.engines_by_make = {}
        for e in self.engines:
            mk = norm(e.get("make", ""))
            self.engines_by_make.setdefault(mk, []).append(e)

        self.recalls_by_make = {}
        for r in self.recalls:
            mk = norm(r.get("arac", {}).get("marka", ""))
            self.recalls_by_make.setdefault(mk, []).append(r)

        # Yaygın marka takma adları
        self.marka_es = {
            "vw": "volkswagen",
            "merc": "mercedes-benz",
            "mercedes": "mercedes-benz",
            "bmw": "bmw",
            "opel": "opel",
            "fiat": "fiat",
            "renault": "renault",
            "ford": "ford",
            "peugeot": "peugeot",
            "citroen": "citroen",
            "skoda": "skoda",
            "seat": "seat",
            "dacia": "dacia",
            "audi": "audi",
            "toyota": "toyota",
            "honda": "honda",
            "hyundai": "hyundai",
            "kia": "kia",
            "nissan": "nissan",
            "volvo": "volvo",
            "mazda": "mazda",
            "suzuki": "suzuki",
            "togg": "togg",
            "tesla": "tesla",
            "jeep": "jeep",
            "chevrolet": "chevrolet",
            "mini": "mini",
            "porsche": "porsche",
            "subaru": "subaru",
        }

    def obd_bul(self, soru):
        kodlar = sorted({m.upper() for m in OBD_DESEN.findall(soru)})
        return [self.obd_map[k] for k in kodlar if k in self.obd_map], kodlar

    def marka_bul(self, soru_norm):
        for takma, gercek in self.marka_es.items():
            if re.search(rf"\b{re.escape(takma)}\b", soru_norm):
                return gercek
        for mk in self.engines_by_make:
            if len(mk) >= 3 and re.search(rf"\b{re.escape(mk)}\b", soru_norm):
                return mk
        return None

    def motor_eslestir(self, soru):
        s_norm = norm(soru)
        marka = self.marka_bul(s_norm)
        if not marka or marka not in self.engines_by_make:
            return None

        adaylar = self.engines_by_make[marka]
        yillar = [int(y) for y in re.findall(r"\b(20\d{2}|199\d)\b", s_norm)]
        soru_tok = kelimeler(soru)

        en_iyi = None
        en_iyi_skor = 0
        for e in adaylar:
            skor = 0
            mdl_norm = norm(e.get("model", ""))
            lbl_norm = norm(e.get("engine_label", ""))
            if mdl_norm and re.search(rf"\b{re.escape(mdl_norm)}\b", s_norm):
                skor += 10
            else:
                # Model kelimeleri kısmi eşleşme
                mdl_tok = kelimeler(mdl_norm)
                ortak_m = len(mdl_tok & soru_tok)
                if ortak_m:
                    skor += ortak_m * 4
                else:
                    continue

            # Motor etiketi (1.4, tsi, tdi, dci, 150 vb.)
            lbl_tok = kelimeler(lbl_norm)
            skor += len(lbl_tok & soru_tok) * 3

            # Yıl uyumu
            ys = e.get("year_start") or 0
            ye = e.get("year_end") or 2026
            if yillar and ys:
                if any(ys <= y <= ye for y in yillar):
                    skor += 5
                else:
                    skor -= 2

            if skor > en_iyi_skor:
                en_iyi_skor = skor
                en_iyi = e

        return en_iyi if en_iyi_skor >= 10 else None

    def tr_motor_ailesi_bul(self, soru, kodlar):
        s_norm = norm(soru)
        soru_tok = kelimeler(soru)
        sonuclar = []
        for m in self.tr_uzman.get("motor_aileleri", []):
            skor = 0
            kod_norm = norm(m["kod"])
            # Motor kodu veya araç modeli eşleşmesi
            if any(k in s_norm for k in re.findall(r"[0-9]\.[0-9]\s*(?:dci|tdi|tsi|tce|tdci|cdti|hdi|bluehdi|puretech|multijet|fire|mpi|crdi|vtec|ecoboost|valvematic|hybrid)", kod_norm)):
                skor += 8
            for arac in m["kullanan_araclar"]:
                arac_tok = kelimeler(arac)
                ortak = len(arac_tok & soru_tok)
                if ortak >= 2:
                    skor += ortak * 4
            # Motor kodunun özel tokenları (k9k, dq200, ea288, eb2, dv5, n47, a14net, t10x)
            ozel = kelimeler(kod_norm) & soru_tok
            skor += len(ozel) * 3
            if set(kodlar) & set(m.get("yaygin_obd_kodlari", [])):
                skor += 3
            if skor >= 7:
                sonuclar.append((skor, m))
        sonuclar.sort(key=lambda x: x[0], reverse=True)
        if not sonuclar:
            return []
        en_yuksek = sonuclar[0][0]
        return [m for sc, m in sonuclar[:2] if sc >= en_yuksek * 0.75]

    def tr_vaka_bul(self, soru, kodlar):
        soru_tok = kelimeler(soru)
        kod_set = set(kodlar)
        sonuclar = []
        for v in self.tr_uzman.get("sanayi_vakalari", []):
            skor = 0
            ortak_kod = kod_set & set(v.get("obd_kodlari", []))
            if ortak_kod:
                skor += 20 * len(ortak_kod)
            vaka_metin = " ".join([
                v["kategori"],
                v["teshis_ozeti"],
                " ".join(v["sorular"]),
                " ".join(v["olasi_nedenler"]),
            ])
            vaka_tok = kelimeler(vaka_metin)
            skor += len(soru_tok & vaka_tok) * 2
            if skor >= 8:
                sonuclar.append((skor, v))
        sonuclar.sort(key=lambda x: x[0], reverse=True)
        return [v for _, v in sonuclar[:2]]

    def recall_bul(self, soru):
        s_norm = norm(soru)
        marka = self.marka_bul(s_norm)
        if not marka or marka not in self.recalls_by_make:
            return []
        soru_tok = kelimeler(soru)
        sonuclar = []
        for r in self.recalls_by_make[marka]:
            mdl_norm = norm(r["arac"].get("model", ""))
            if not (mdl_norm and any(t in s_norm for t in kelimeler(mdl_norm))):
                continue
            metin_tok = kelimeler(r["sistem"] + " " + r["ariza"] + " " + r["kesin_cozum"])
            ortak = len(soru_tok & metin_tok)
            if ortak >= 3:
                sonuclar.append((ortak, r))
        sonuclar.sort(key=lambda x: x[0], reverse=True)
        return [r for _, r in sonuclar[:1]]

    def baglam_olustur(self, soru):
        bolumler = []

        # 1. Kesin OBD-II Kod Sözlüğü
        obd_kayitlari, tum_kodlar = self.obd_bul(soru)
        if obd_kayitlari:
            satirlar = ["[DOĞRULANMIŞ OBD-II KOD VERİSİ]"]
            for o in obd_kayitlari:
                tip = "Standart (Generic SAE/ISO)" if o.get("code_type") == "generic" else "Üreticiye Özel"
                satirlar.append(
                    f"- Kod: {o['code']} | Tip: {tip} | Yakıt Uyumluluğu: {YAKIT_TR.get(o['fuel_compatibility'], o['fuel_compatibility'])} | Kesin SAE/OBD Tanımı: {o['description_en']}"
                )
            bolumler.append("\n".join(satirlar))

        # 2. Kesin Araç / Motor Verisi + Çapraz Yakıt Uyum Kontrolü
        motor = self.motor_eslestir(soru)
        yakit_uyumsuzlugu = False
        if motor:
            yakit = motor["fuel_category"]
            sat = [
                "[DOĞRULANMIŞ ARAÇ / MOTOR VERİSİ]",
                f"- Araç: {motor['make']} {motor['model']} ({motor.get('year_start')}-{motor.get('year_end') or 'güncel'}) | Motor: {motor.get('engine_label')}",
                f"- Yakıt Tipi: {YAKIT_TR.get(yakit, yakit)} ({motor.get('fuel_type_detail')}) | Turbo: {'Evet' if motor.get('is_turbo') else 'Hayır'} | Güç: {motor.get('power_hp')} HP | Tork: {motor.get('torque_nm')} Nm | Şanzıman: {motor.get('transmission')}",
            ]
            # Otomatik yakıt-OBD uyumsuzluk kontrolü
            for o in obd_kayitlari:
                ok_yakit = o["fuel_compatibility"]
                if ok_yakit != "all" and yakit != "unknown":
                    uyumlu = (ok_yakit == yakit) or (ok_yakit == "gasoline" and yakit == "lpg_cng")
                    if not uyumlu:
                        yakit_uyumsuzlugu = True
                        sat.append(
                            f"- KRİTİK UYUMSUZLUK UYARISI: {o['code']} yalnızca {YAKIT_TR[ok_yakit]} araçlara özgüdür, ancak bu araç {YAKIT_TR[yakit]} tipindedir! Kod yanlış okunmuş veya uyumsuz OBD cihazı hatası olabilir. Kesinlikle uyumsuz yakıt sistemine (ör. benzinli araçta DPF) tamir önerme."
                        )
                    else:
                        sat.append(f"- Yakıt-OBD Kontrolü: {o['code']} kodu bu aracın yakıt tipiyle ({YAKIT_TR[yakit]}) uyumludur.")
            bolumler.append("\n".join(sat))

        # Yakıt-OBD uyumsuzluğu varsa alakasız tamir vakalarını/bültenleri bağlama koyma
        if yakit_uyumsuzlugu:
            return "\n\n".join(bolumler)

        # 3. Türkiye Ortak Motor Ailesi Bilgisi
        motor_aileleri = self.tr_motor_ailesi_bul(soru, tum_kodlar)
        if motor_aileleri:
            sat = ["[TÜRKİYE ORTAK MOTOR AİLESİ BİLGİSİ]"]
            for m in motor_aileleri:
                sat.append(f"- Aile: {m['kod']} ({m['yakit']})")
                sat.append(f"  Ortak Araçlar: {', '.join(m['kullanan_araclar'])}")
                sat.append(f"  Kronikler: {' ; '.join(m['kronik_noktalar'])}")
                sat.append(f"  Kritik Bakım: {m['kritik_bakim']}")
            bolumler.append("\n".join(sat))

        # 4. Türkiye Günlük Sanayi Vaka Çözümü
        vakalar = self.tr_vaka_bul(soru, tum_kodlar)
        if vakalar:
            sat = ["[DOĞRULANMIŞ TÜRKİYE SANAYİ VAKA ÇÖZÜMÜ]"]
            for v in vakalar:
                sat.append(f"- Sistem: {v['kategori']} | Acil Durum: {v['acil_durum']} | Yola Devam: {'Evet (sakin sürüş)' if v['yola_devam'] else 'Hayır'}")
                sat.append(f"  Teşhis: {v['teshis_ozeti']}")
                sat.append(f"  Olası Nedenler: {' ; '.join(v['olasi_nedenler'])}")
                sat.append(f"  Kontrol/Çözüm: {' | '.join(v['cozum_adimlari'])}")
                sat.append(f"  Usta Notu: {v['usta_notu']}")
            bolumler.append("\n".join(sat))

        # 5. Eşleşen Fabrika Geri Çağırma / Çözüm Kayıtları
        recalls = self.recall_bul(soru)
        if recalls:
            sat = ["[İLGİLİ GERİ ÇAĞIRMA / SERVİS BÜLTENİ]"]
            for r in recalls:
                a = r["arac"]
                sat.append(f"- {a['yil']} {a['marka']} {a['model']} ({r['sistem']}): {r['ariza'][:220]} -> Çözüm: {r['kesin_cozum'][:220]}")
            bolumler.append("\n".join(sat))

        return "\n\n".join(bolumler)


def ollama_sor(model_adi, soru, baglam, ollama_url="http://localhost:11434"):
    sistem = (
        "Sen 30 yıllık deneyime sahip uzman bir Türk oto ustası ve otomotiv teşhis asistanısın. "
        "Aşağıdaki [DOĞRULANMIŞ ...] blokları veritabanından çekilmiş KESİN gerçeklerdir. "
        "OBD kod tanımı, yakıt uyumluluğu ve teknik çözüm adımlarında MUTLAKA bu doğrulanmış verilere sadık kal; "
        "kesinlikle kod tanımı veya modül adı uydurma. Yanıtını her zaman akıcı, net ve yapılandırılmış Türkçe ile ver."
    )
    if baglam:
        kullanici_icerigi = f"DOĞRULANMIŞ BİLGİ BANKASI BAĞLAMI:\n{baglam}\n\nKULLANICI SORUSU:\n{soru}"
    else:
        kullanici_icerigi = soru

    payload = json.dumps({
        "model": model_adi,
        "stream": False,
        "options": {"temperature": 0.2},
        "messages": [
            {"role": "system", "content": sistem},
            {"role": "user", "content": kullanici_icerigi},
        ],
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{ollama_url.rstrip('/')}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["message"]["content"]
    except urllib.error.URLError as e:
        raise RuntimeError(
            f"Ollama'ya bağlanılamadı ({ollama_url}). Önce Ollama'yı açıp modelini çalıştır:\n"
            f"  ollama run {model_adi}\nDetay: {e}"
        )


def main():
    parser = argparse.ArgumentParser(description="Araç Ustası AI — RAG Destekli Teşhis Asistanı")
    parser.add_argument(
        "--model",
        default="hf.co/AlihanCelik/arac-ustasi-ai:Q4_K_M",
        help="Ollama model adı (varsayılan: hf.co/AlihanCelik/arac-ustasi-ai:Q4_K_M)",
    )
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    parser.add_argument("--sadece-baglam", action="store_true", help="Ollama çağırmadan yalnızca bulunan RAG bağlamını gösterir")
    parser.add_argument("--test", action="store_true", help="4 örnek soruyla RAG aramasını test eder")
    args = parser.parse_args()

    rag = AracUstasiRAG()
    print(
        f"RAG Bilgi Bankası hazır! "
        f"(OBD: {len(rag.obd_map)} | Motor: {len(rag.engines)} | TR Vaka: {len(rag.tr_uzman['sanayi_vakalari'])} | "
        f"TR Motor Ailesi: {len(rag.tr_uzman['motor_aileleri'])} | Recall: {len(rag.recalls)})"
    )

    if args.test:
        test_sorulari = [
            "2018 Volkswagen Golf 1.4 TSI (150 HP) aracında P2002 arıza kodu göründüğü söyleniyor. Bu kod bu araçta normalde çıkabilir mi?",
            "Arıza tespit cihazında P0299 OBD-II kodu çıktı. Bu kodun tanımı, kapsamı ve yakıt uyumluluğu nedir?",
            "2016 Volkswagen Passat 1.6 TDI DSG aracımda kalkışlarda 1-2. viteste titreme ve P17BF uyarısı var. Riski ve kesin çözümü nedir?",
            "Mercedes-Benz A180d 1.5 dizel motoru hangi ortak motor ailesidir ve kronik sorunları nelerdir?",
        ]
        for s in test_sorulari:
            print("\n" + "=" * 75)
            print("SORU:", s)
            baglam = rag.baglam_olustur(s)
            print("\nBULUNAN DOĞRULANMIŞ RAG BAĞLAMI:\n" + (baglam or "(Eşleşme yok)"))
            if not args.sadece_baglam:
                print("\nMODEL YANITI:\n" + ollama_sor(args.model, s, baglam, args.ollama_url))
        return

    print("\nSohbet başladı! Çıkmak için 'q' yazın.")
    while True:
        try:
            soru = input("\nSoru > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not soru or soru.lower() in ("q", "quit", "exit", "cik", "çık"):
            break
        baglam = rag.baglam_olustur(soru)
        if args.sadece_baglam:
            print("\n--- BULUNAN RAG BAĞLAMI ---\n" + (baglam or "(Eşleşme yok)"))
        else:
            try:
                cevap = ollama_sor(args.model, soru, baglam, args.ollama_url)
                print("\nAraç Ustası AI:\n" + cevap)
            except RuntimeError as err:
                print("\n[UYARI]", err)
                print("\n--- Yine de RAG tarafından bulunan kesin veri ---\n" + (baglam or "(Eşleşme yok)"))


if __name__ == "__main__":
    main()
