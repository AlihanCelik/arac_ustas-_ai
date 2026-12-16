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
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from vektor_indeks_olustur import VektorIndeks

OBD_DESEN = re.compile(r"\b([PBCU][0-3][0-9A-F]{3})\b", re.IGNORECASE)
HACIM_DESEN = re.compile(r"\b([0-6]\.[0-9])\b")

SISTEM_PROMPT_V2 = (
    "Sen 30 yıllık deneyime sahip uzman bir Türk oto ustası ve otomotiv teşhis asistanısın. "
    "Sana [DOĞRULANMIŞ ...] blokları verildiyse yalnızca bu kesin bilgilere sadık kalarak yanıt ver: "
    "1) Bağlamda 'Yola Devam: Hayır' veya 'Acil Durum: Kırmızı' yazıyorsa asla 'yola devam edebilirsin' deme. "
    "2) Bağlamda geçmeyen hiçbir OBD-II arıza kodunu veya parça kodunu asla uydurma. "
    "3) Yakıt-OBD uyumsuzluğu varsa uyumsuz sisteme tamir önerme, yanlış okuma/cihaz kontrolü öner. "
    "4) Kullanıcı eksik/belirsiz bilgi verdiyse rastgele teşhis koyma, netleştirici takip soruları sor. "
    "Her zaman akıcı, hatasız ve yapılandırılmış Türkçe ile yanıt ver."
)

TR_STOPWORDS = {
    "ve", "veya", "ile", "icin", "için", "bir", "bu", "su", "şu", "ne", "nedir",
    "neden", "nasil", "nasıl", "var", "yok", "mi", "mu", "mı", "mü", "midir",
    "mudur", "de", "da", "ki", "ama", "fakat", "gibi", "daha", "cok", "çok",
    "arac", "araç", "araba", "arabam", "aracim", "aracım", "aracimda", "aracımda",
    "olur", "oldu", "oluyor", "cikti", "çıktı", "veriyor", "yapiyor", "yapıyor",
    "geliyor", "kodu", "kod", "ariza", "arıza", "sorun", "cozum", "çözüm",
    "riski", "kesin", "normalde", "cikabilir", "çıkabilir", "soyleniyor", "söyleniyor",
    "almayi", "dusunuyorum", "hangi", "nelerdir", "neyi", "lazim", "gerekir", "yapmaliyim",
    "surebilir", "miyim", "edebilir", "kadar", "sanayiye", "devam", "yola",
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


COKLU_OBD_KORELASYONLAR = [
    (
        {"P0524"},
        {"P0011", "P0016", "P0017"},
        "KRİTİK ORTAK KÖK SEBEP (Kırmızı / Yola Devam: Hayır): Düşük yağ basıncı (P0524) ile eksantrik faz/sente hatası (P0011/P0016) aynı anda görülüyorsa sensör arızası değil; yağ içinde çalışan ıslak triger kayışı ufalanması (1.2 PureTech / 1.0 EcoBoost) veya yağ emiş süzgeci tıkanması/yağ pompası arızasıdır! Motoru hemen stop edip çekiciyle karteri söktürün.",
    ),
    (
        {"P0171"},
        {"P0300", "P0301", "P0302", "P0303", "P0304", "P0420"},
        "ORTAK KÖK SEBEP (Gereksiz Parça Değiştirme!): P0171 (fakir karışım) ile birlikte tekleme (P0300-P0304) ve/veya katalizör (P0420) kodları tek tek ayrı arızalar değildir! Önce kök sebep olan vakum/PCV hava kaçağı, LPG fakir ayarı veya düşük yakıt basıncı çözülmelidir; bu çözülmeden bobin/katalizör değiştirmek boşa masraftır.",
    ),
    (
        {"P17BF"},
        {"P189C", "P0841"},
        "KRİTİK ORTAK KÖK SEBEP (Kırmızı / Yola Devam: Hayır): P17BF + P189C kombinasyonu DQ200 7 ileri kuru DSG mekatronik basınç tüpü yuvası çatlağı ve hidrolik basınç kaybıdır. Pompa sürekli çalışıp sağlam kartı yakmadan araç çekiciyle servise alınmalı ve güçlendirilmiş çelik basınç tüpü kiti takılmalıdır.",
    ),
    (
        {"P2002"},
        {"P2463", "P2452", "P2453"},
        "ORTAK KÖK SEBEP: DPF verim düşüklüğü (P2002) ile kurum doluluğu/basınç sensörü kodları (P2463/P2452/P2453) birlikte çıktıysa önce DPF diferansiyel basınç sensörü hortumları ve kurum yükü (gram / mbar) ölçülmelidir; aşırı doluysa zorla rejenerasyon yerine profesyonel makine yıkaması gerekir.",
    ),
    (
        {"P20E8"},
        {"P20EE", "P2200"},
        "ORTAK KÖK SEBEP: AdBlue basınç düşüklüğü (P20E8) ile SCR/NOx verim kodları (P20EE/P2200) birlikteyse NOx sensörünü hemen değiştirmeyin; önce AdBlue depo pompası basıncı (4-6 bar olmalı) ve üre enjektörü kristalleşmesi çözülmelidir (geri sayım 0 km olursa marş kilitlenir).",
    ),
    (
        {"P0087"},
        {"P0201", "P0202", "P0203", "P0204", "P0088"},
        "ORTAK KÖK SEBEP: Düşük yakıt ray basıncı (P0087) ile enjektör kodları birlikteyse enjektör geri dönüş (şırınga) testi, yakıt filtresi/basınç regülatörü ve yüksek basınç pompasında metal talaşı kontrolü yapılmalıdır.",
    ),
    (
        {"P0299"},
        {"P2563", "P2263", "P0234"},
        "ORTAK KÖK SEBEP: Turbo basınç sapması (P0299/P0234) ile aktüatör konum hatası (P2563) birlikteyse komple turbo değiştirmeden önce intercooler hortumlarına duman testi, vakum hattı/N75 valfi ve VNT/wastegate aktüatör hareketi test edilmelidir.",
    ),
    (
        {"P0335"},
        {"P0340", "P0016", "P0017"},
        "KRİTİK ORTAK KÖK SEBEP (Kırmızı / Yola Devam: Hayır): Krank (P0335) ve eksantrik/sente (P0340/P0016) kodları birlikteyse triger zinciri/kayışı sente atlamış olabilir; aracı zorlamadan sente kilitleme ve zamanlama kontrolü yaptırın.",
    ),
]


def coklu_obd_korelasyon_bul(kodlar):
    """Birden fazla OBD kodu varsa ortak kök-neden korelasyonunu döndürür."""
    kod_set = {k.upper() for k in kodlar}
    if len(kod_set) < 2:
        return []
    bulunan = []
    for zorunlu, tamamlayici, aciklama in COKLU_OBD_KORELASYONLAR:
        if (kod_set & zorunlu) and (kod_set & tamamlayici):
            bulunan.append(aciklama)
    return bulunan


def canli_pid_analiz(soru):
    """Kullanıcının paylaştığı canlı sensör (PID) sayısal değerlerini kesin eşiklerle yorumlar."""
    s_norm = norm(soru)
    bulgular = []

    # 1. Akü / Şarj Voltajı (örn. 11.7V, 14.2 volt)
    volt_es = re.search(r"\b(\d{1,2}(?:[.,]\d{1,2})?)\s*(?:v|volt)\b", s_norm)
    if volt_es and any(k in s_norm for k in ("aku", "volt", "sarj", "dinamo", "alternator", "calisirken")):
        v = float(volt_es.group(1).replace(",", "."))
        if 8.0 <= v <= 18.0:
            if any(k in s_norm for k in ("calisirken", "rolanti", "sarj", "dinamo")):
                if v < 13.2:
                    bulgular.append(
                        f"Şarj Voltajı ({v:.2f}V — Motor Çalışırken DÜŞÜK): Normal şarj 13.8V–14.5V olmalıdır! {v:.2f}V şarj dinamosunun (alternatör/konjektör/diyot tablası) şarj etmediğini gösterir; akü bitince araç yolda kalır."
                    )
                elif v > 15.0:
                    bulgular.append(
                        f"Şarj Voltajı ({v:.2f}V — AŞIRI YÜKSEK / Kırmızı): Normal 13.8V–14.5V olmalıdır! Konjektör (voltaj regülatörü) arızalı; aracı sürmeyin, motor beyni ve akü yanabilir."
                    )
                else:
                    bulgular.append(f"Şarj Voltajı ({v:.2f}V): Motor çalışırken normal aralıktadır (13.8V–14.5V).")
            else:
                if v < 12.1:
                    bulgular.append(
                        f"Akü Dinlenme Voltajı ({v:.2f}V — ZAYIF/BİTİK): Sağlam dolu akü stop hâlinde 12.5V–12.7V olmalıdır; {v:.2f}V derin deşarj veya ölü hücre göstergesidir."
                    )

    # 2. Yakıt Trim (STFT / LTFT %)
    trim_es = re.search(r"\b(ltft|stft)\b[^0-9+-]{0,12}([+-]?\s*%?\s*\d{1,2}(?:[.,]\d)?)\s*%?", s_norm)
    if trim_es:
        tip = trim_es.group(1).upper()
        ham = trim_es.group(2).replace(" ", "").replace("%", "").replace(",", ".")
        try:
            val = float(ham)
            if val >= 15.0:
                bulgular.append(
                    f"Canlı {tip} (+%{val:.1f} — CİDDİ FAKİR KARIŞIM): Normal aralık ±%10 içindedir. +{val:.1f}% motorun hava kaçağı (PCV/vakum hortumu), fakir LPG ayarı veya düşük yakıt basıncı yüzünden sürekli ekstra yakıt eklediğini gösterir."
                )
            elif val <= -15.0:
                bulgular.append(
                    f"Canlı {tip} (%{val:.1f} — CİDDİ ZENGİN KARIŞIM): Normal aralık ±%10 içindedir. %{val:.1f} fazla yakıt/sızdıran enjektör, yüksek yakıt basıncı veya zengin LPG ayarı göstergesidir."
                )
        except ValueError:
            pass

    # 3. Soğutma Suyu / Hararet (°C / derece)
    isi_es = re.search(r"\b(\d{2,3})\s*(?:°c|c|derece)\b", s_norm)
    if isi_es and any(k in s_norm for k in ("hararet", "su", "sogutma", "motor", "termostat", "sicaklik")):
        t = int(isi_es.group(1))
        if 105 <= t <= 145:
            bulgular.append(
                f"Motor Soğutma Sıcaklığı ({t}°C — KRİTİK HARARET / Kırmızı / Yola Devam: Hayır): Normal çalışma 88–95°C'dir. {t}°C'de aracı KESİNLİKLE sürmeyin, hemen stop edin; sıcakken su kapağını açmayın!"
            )
        elif 40 <= t <= 74 and any(k in s_norm for k in ("uzun yol", "isinmiyor", "dusuyor", "kalorifer", "termostat")):
            bulgular.append(
                f"Motor Soğutma Sıcaklığı ({t}°C — DÜŞÜK): Motor normal 90°C çalışma sıcaklığına ulaşmıyorsa termostat açık konumda takılı kalmıştır (yakıt artar, kalorifer az ısıtır)."
            )

    # 4. DPF Diferansiyel Fark Basıncı (mbar)
    dpf_es = re.search(r"\b(\d{2,3})\s*mbar\b", s_norm)
    if dpf_es and any(k in s_norm for k in ("dpf", "partikul", "fark basinc", "basinc")):
        mb = int(dpf_es.group(1))
        if mb >= 100:
            bulgular.append(
                f"DPF Fark Basıncı ({mb} mbar — AĞIR TIKANMA): Rölantide sağlıklı DPF 5–20 mbar civarındadır. {mb} mbar kritik tıkanmadır; yolda zorla yüksek devir/rejenerasyon denemek turbo ve yangın riski taşır, DPF sökülüp profesyonel makinede yıkanmalıdır."
            )
        elif 40 <= mb < 100:
            bulgular.append(
                f"DPF Fark Basıncı ({mb} mbar — DOLULUK ARTMIS): Rölantide normali 5–20 mbar'dır; sensör hortumları ve kurum gramajı kontrol edilip uygun şartlarda kontrollü rejenerasyon yapılmalıdır."
            )

    # 5. DSG DQ200 Mekatronik Hidrolik Basıncı (bar)
    dsg_es = re.search(r"\b(\d{1,2})\s*bar\b", s_norm)
    if dsg_es and any(k in s_norm for k in ("dsg", "mekatronik", "dq200", "p17bf", "sanziman")):
        bar = int(dsg_es.group(1))
        if bar < 38:
            bulgular.append(
                f"DSG Mekatronik Hidrolik Basıncı ({bar} bar — KRİTİK DÜŞÜK / Kırmızı / Yola Devam: Hayır): Normal çalışma 42–60 bar aralığındadır. {bar} bar mekatronik basınç tüpü/akümülatör kaçağı demektir; aracı sürmeyin, çekici çağırın!"
            )

    return bulgular


class AracUstasiRAG:
    def __init__(self, clean_dir=CLEAN_DIR, ollama_url="http://localhost:11434"):
        self.ollama_url = ollama_url
        with open(os.path.join(clean_dir, "obd_temiz_havuz.json"), encoding="utf-8") as f:
            self.obd_map = {x["code"].upper(): x for x in json.load(f)}

        with open(os.path.join(clean_dir, "tr_sanayi_uzman.json"), encoding="utf-8") as f:
            self.tr_uzman = json.load(f)

        with open(os.path.join(clean_dir, "engines_temiz.json"), encoding="utf-8") as f:
            self.engines = json.load(f)

        with open(os.path.join(clean_dir, "sorunlar_cozumler_tr.json"), encoding="utf-8") as f:
            self.recalls = json.load(f)

        self.vektor = VektorIndeks(clean_dir=clean_dir)

        self.engines_by_make = {}
        for e in self.engines:
            mk = norm(e.get("make", ""))
            self.engines_by_make.setdefault(mk, []).append(e)

        self.recalls_by_make = {}
        for idx, r in enumerate(self.recalls):
            mk = norm(r.get("arac", {}).get("marka", ""))
            self.recalls_by_make.setdefault(mk, []).append((idx, r))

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
        yillar = [int(y) for y in re.findall(r"\b(20\d{2}|19[89]\d)\b", s_norm)]
        soru_hacim = set(HACIM_DESEN.findall(s_norm))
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
                mdl_tok = kelimeler(mdl_norm)
                ortak_m = len(mdl_tok & soru_tok)
                if ortak_m:
                    skor += ortak_m * 4
                else:
                    continue

            # Motor hacmi sıkı kontrolü (1.5 vs 2.1 karışmasını önler)
            if soru_hacim:
                lbl_hacim = set(HACIM_DESEN.findall(lbl_norm))
                if lbl_hacim & soru_hacim:
                    skor += 12
                elif lbl_hacim:
                    skor -= 10

            lbl_tok = kelimeler(lbl_norm)
            skor += len(lbl_tok & soru_tok) * 3

            # Yakıt ipucu uyumu
            if "dizel" in s_norm or "tdi" in s_norm or "dci" in s_norm or "bluehdi" in s_norm or "multijet" in s_norm:
                skor += 5 if e.get("fuel_category") == "diesel" else -5
            elif "benzin" in s_norm or "tsi" in s_norm or "puretech" in s_norm or "fire" in s_norm:
                skor += 5 if e.get("fuel_category") in ("gasoline", "lpg_cng") else -5

            # Şanzıman ipucu uyumu (DSG / otomatik vs manuel)
            trans_norm = norm(e.get("transmission", ""))
            if any(k in s_norm for k in ("dsg", "edc", "dct", "otomatik", "eat6", "eat8", "cvt", "powershift")):
                skor += 6 if ("auto" in trans_norm or "dct" in trans_norm or "cvt" in trans_norm) else -4
            elif "manuel" in s_norm:
                skor += 6 if "manual" in trans_norm else -4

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

    def tr_motor_ailesi_bul(self, soru, kodlar, sorgu_vek=None):
        s_norm = norm(soru)
        soru_tok = kelimeler(soru)
        soru_hacim = set(HACIM_DESEN.findall(s_norm))
        vek_skorlar = self.vektor.benzerlikler("motor_ailesi", sorgu_vek) if sorgu_vek is not None else {}
        sonuclar = []

        for idx, m in enumerate(self.tr_uzman.get("motor_aileleri", [])):
            skor = 0
            kod_norm = norm(m["kod"])
            aile_hacim = set(HACIM_DESEN.findall(kod_norm))

            # Motor hacmi eşleşmesi / çelişkisi (KRİTİK: 1.5 sorulunca 2.1 OM651'i eler!)
            if soru_hacim and aile_hacim:
                if soru_hacim & aile_hacim:
                    skor += 14
                else:
                    skor -= 20

            # Yakıt uyumu
            yakit_norm = norm(m["yakit"])
            if any(k in s_norm for k in ("dizel", "dci", "tdi", "bluehdi", "hdi", "multijet", "cdti", "crdi", "tdci")):
                if "dizel" in yakit_norm:
                    skor += 4
                else:
                    skor -= 8
            elif any(k in s_norm for k in ("benzin", "tsi", "puretech", "tce", "fire", "lpg", "vtec")):
                if "benzin" in yakit_norm or "lpg" in yakit_norm:
                    skor += 4
                elif "dizel" in yakit_norm:
                    skor -= 8

            # Spesifik motor imzaları (1.5 dci, 1.2 puretech, 1.5 bluehdi, 1.4 fire, dsg, a180d vb.)
            for arac in m["kullanan_araclar"]:
                arac_norm = norm(arac)
                arac_tok = kelimeler(arac_norm)
                ortak = arac_tok & soru_tok
                if len(ortak) >= 2:
                    skor += len(ortak) * 5
                elif len(ortak) == 1:
                    tek = next(iter(ortak))
                    # Çok spesifik model adı (a180d, octavia, egea, t10x, duster, qashqai vb.)
                    if tek not in self.marka_es and len(tek) >= 4:
                        skor += 6

            ozel = kelimeler(kod_norm) & soru_tok
            skor += len(ozel) * 4

            if set(kodlar) & set(m.get("yaygin_obd_kodlari", [])):
                skor += 4

            # Hibrit anlamsal vektör katkısı (sıkı hacim çelişkisini asla ezmez)
            cos = vek_skorlar.get(idx, 0.0)
            if cos >= 0.52:
                skor += (cos - 0.50) * 16.0

            if skor >= 12:
                sonuclar.append((skor, m))

        sonuclar.sort(key=lambda x: x[0], reverse=True)
        return [sonuclar[0][1]] if sonuclar else []

    def takip_sorusu_kontrol(self, soru, marka, kodlar):
        """Çok kısa / belirsiz sorularda rastgele teşhis yerine takip sorusu rehberi döndürür."""
        soru_tok = kelimeler(soru)
        if kodlar or marka or len(soru_tok) >= 6:
            return None
        en_iyi = None
        en_iyi_skor = 0
        for t in self.tr_uzman.get("takip_sorusu_ornekleri", []):
            ortak = len(soru_tok & kelimeler(t["soru"]))
            if ortak > en_iyi_skor:
                en_iyi_skor = ortak
                en_iyi = t
        if en_iyi and en_iyi_skor >= 1:
            return en_iyi
        if len(soru_tok) <= 3:
            return {
                "soru": soru,
                "cevap": "Doğru teşhis koyabilmem için aracın marka, model, motor/yakıt tipi, sorunun tam olarak ne zaman ortaya çıktığı ve varsa OBD-II arıza kodunu paylaşır mısın?",
            }
        return None

    def tr_vaka_bul(self, soru, kodlar, sorgu_vek=None):
        s_norm = norm(soru)
        soru_tok = kelimeler(soru)
        kod_set = set(kodlar)
        lpg_var = any(k in s_norm for k in ("lpg", "tup", "otogaz", "gazli"))
        kritik_belirtiler = {"hararet", "conta", "kayniyor", "debriyaj", "adblue", "dsg", "puretech", "islik"}
        vek_skorlar = self.vektor.benzerlikler("vaka", sorgu_vek) if sorgu_vek is not None else {}
        sonuclar = []
        for idx, v in enumerate(self.tr_uzman.get("sanayi_vakalari", [])):
            if "lpg" in v["id"] and not lpg_var:
                continue
            skor = 0.0
            ortak_kod = kod_set & set(v.get("obd_kodlari", []))
            if ortak_kod:
                skor += 25 * len(ortak_kod)
            vaka_metin = " ".join([
                v["kategori"],
                v["teshis_ozeti"],
                " ".join(v["sorular"]),
                " ".join(v["olasi_nedenler"]),
            ])
            vaka_tok = kelimeler(vaka_metin)
            ortak_tok = soru_tok & vaka_tok
            skor += len(ortak_tok) * 2
            skor += len(ortak_tok & kritik_belirtiler) * 5

            # Rölantide/D konumunda sabit devirle titreşim/zangırdama -> motor kulağı net sinyali
            if v["id"] == "motor_sanziman_kulagi_titreme" and "sabit" in s_norm and any(
                k in s_norm for k in ("titriyor", "titreme", "zangird", "sarsint")
            ):
                skor += 14.0

            # Hibrit anlamsal vektör katkısı (farklı günlük ifadeleri yakalar)
            cos = vek_skorlar.get(idx, 0.0)
            if cos >= 0.48:
                skor += (cos - 0.45) * 55.0

            if skor >= 8:
                sonuclar.append((skor, v))
        sonuclar.sort(key=lambda x: x[0], reverse=True)
        return [sonuclar[0][1]] if sonuclar else []

    def recall_bul(self, soru, sorgu_vek=None):
        s_norm = norm(soru)
        marka = self.marka_bul(s_norm)
        if not marka or marka not in self.recalls_by_make:
            return []
        soru_tok = kelimeler(soru)
        marka_adaylari = self.recalls_by_make[marka]
        vek_skorlar = (
            self.vektor.benzerlikler("recall", sorgu_vek, [idx for idx, _ in marka_adaylari])
            if sorgu_vek is not None
            else {}
        )
        sonuclar = []
        for idx, r in marka_adaylari:
            mdl_norm = norm(r["arac"].get("model", ""))
            if not (mdl_norm and any(t in s_norm for t in kelimeler(mdl_norm))):
                continue
            metin_tok = kelimeler(r["sistem"] + " " + r["ariza"] + " " + r["kesin_cozum"])
            ortak = len(soru_tok & metin_tok)
            cos = vek_skorlar.get(idx, 0.0)
            hibrit = ortak * 2.0 + (max(0.0, cos - 0.50) * 25.0 if cos >= 0.54 else 0.0)
            if ortak >= 4 or hibrit >= 5.5:
                sonuclar.append((hibrit, r))
        sonuclar.sort(key=lambda x: x[0], reverse=True)
        return [r for _, r in sonuclar[:1]]

    def baglam_olustur(self, soru):
        s_norm = norm(soru)
        obd_kayitlari, tum_kodlar = self.obd_bul(soru)
        marka = self.marka_bul(s_norm)

        # 0. Çok kısa / belirsiz soru kontrolü -> Takip sorusu modu
        takip = self.takip_sorusu_kontrol(soru, marka, tum_kodlar)
        if takip:
            return (
                "[BELİRSİZ SORU — TAKİP SORUSU MODU]\n"
                "- Kullanıcı araç, motor veya yeterli belirti bilgisi vermemiş. Kesinlikle OBD kodu veya parça uydurma.\n"
                f"- Örnek usta yaklaşımı: {takip['cevap']}"
            )

        bolumler = []

        # 1. Kesin OBD-II Kod Sözlüğü + Çoklu OBD Kök-Neden Korelasyonu
        if obd_kayitlari:
            satirlar = ["[DOĞRULANMIŞ OBD-II KOD VERİSİ]"]
            for o in obd_kayitlari:
                tip = "Standart (Generic SAE/ISO)" if o.get("code_type") == "generic" else "Üreticiye Özel"
                tr_ek = f" | Türkçe: {o['description_tr']}" if o.get("description_tr") else ""
                satirlar.append(
                    f"- Kod: {o['code']} | Tip: {tip} | Yakıt Uyumluluğu: {YAKIT_TR.get(o['fuel_compatibility'], o['fuel_compatibility'])} | Kesin SAE/OBD Tanımı: {o['description_en']}{tr_ek}"
                )
            bolumler.append("\n".join(satirlar))

        korelasyonlar = coklu_obd_korelasyon_bul(tum_kodlar)
        pid_bulgulari = canli_pid_analiz(soru)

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
            hibrit_mi = (
                "hybrid" in norm(motor.get("fuel_type_detail", ""))
                or "hybrid" in norm(motor.get("engine_label", ""))
                or "hibrit" in s_norm
                or "hybrid" in s_norm
            )
            for o in obd_kayitlari:
                ok_yakit = o["fuel_compatibility"]
                if ok_yakit != "all" and yakit != "unknown":
                    uyumlu = (
                        (ok_yakit == yakit)
                        or (ok_yakit == "gasoline" and yakit == "lpg_cng")
                        or (ok_yakit == "gasoline" and yakit == "electric_hybrid" and hibrit_mi)
                    )
                    if not uyumlu:
                        yakit_uyumsuzlugu = True
                        sat.append(
                            f"- KRİTİK UYUMSUZLUK UYARISI: {o['code']} yalnızca {YAKIT_TR[ok_yakit]} araçlara özgüdür, ancak bu araç {YAKIT_TR[yakit]} tipindedir! Kod yanlış okunmuş veya uyumsuz OBD cihazı hatası olabilir. Kesinlikle {YAKIT_TR[ok_yakit]} sistemi için tamir/temizlik önerme."
                        )
                    else:
                        sat.append(f"- Yakıt-OBD Kontrolü: {o['code']} kodu bu aracın yakıt tipiyle ({YAKIT_TR[yakit]}) uyumludur.")
                elif ok_yakit == "all":
                    sat.append(f"- Yakıt-OBD Kontrolü: {o['code']} kodu standart (tüm içten yanmalı/hibrit yakıt tipleriyle uyumlu) bir koddur.")
            bolumler.append("\n".join(sat))

        if yakit_uyumsuzlugu:
            return "\n\n".join(bolumler)

        # Hibrit vektör araması aktifse soruyu 1 kez vektörleştir (ulaşılamazsa otomatik kelime moduna düşer)
        sorgu_vek = self.vektor.sorgu_vektorle(soru, self.ollama_url) if self.vektor.hazir else None

        # 3. Türkiye Ortak Motor Ailesi Bilgisi (sadece en iyi 1 eşleşme)
        motor_aileleri = self.tr_motor_ailesi_bul(soru, tum_kodlar, sorgu_vek=sorgu_vek)
        if motor_aileleri:
            m = motor_aileleri[0]
            sat = [
                "[TÜRKİYE ORTAK MOTOR AİLESİ BİLGİSİ]",
                f"- Aile: {m['kod']} ({m['yakit']})",
                f"- Ortak Araçlar: {', '.join(m['kullanan_araclar'])}",
                f"- Kronikler: {' ; '.join(m['kronik_noktalar'])}",
                f"- Kritik Bakım: {m['kritik_bakim']}",
            ]
            bolumler.append("\n".join(sat))

        # 4. Öncelik: Çoklu OBD Korelasyonu veya Canlı Sensör (PID) varsa v3'ün %100 uyduğu
        #    standart [DOĞRULANMIŞ TÜRKİYE SANAYİ VAKA ÇÖZÜMÜ] formatında sentezle (çakışan vaka gürültüsünü önler!)
        if korelasyonlar or pid_bulgulari:
            tum_kritik = korelasyonlar + pid_bulgulari
            kirmizi_mi = any("Kırmızı" in x or "Yola Devam: Hayır" in x for x in tum_kritik)
            acil = "Kırmızı" if kirmizi_mi else "Sarı"
            yola = "Hayır — aracı sürmeyin / çekici çağırın" if kirmizi_mi else "Evet (sakin sürüşle servise kadar)"
            sistem_ad = "Elektrik, Yakıt ve Emisyon (Canlı Veri / Çoklu OBD Analizi)"
            ozet_baslik = (
                "Çoklu OBD kodları arasında tek ortak kök sebep ve/veya canlı sensör (PID) eşik ihlali tespit edildi."
                if (korelasyonlar and pid_bulgulari)
                else (
                    "Birden fazla OBD-II kodu tek ortak kök sebebe işaret etmektedir."
                    if korelasyonlar
                    else "Canlı OBD sensör (PID) ölçümlerinde normal eşik dışı bulgular tespit edildi."
                )
            )
            sat = [
                "[DOĞRULANMIŞ TÜRKİYE SANAYİ VAKA ÇÖZÜMÜ]",
                f"- Sistem: {sistem_ad} | Acil Durum: {acil} | Yola Devam: {yola}",
                f"- Teşhis: {ozet_baslik}",
                f"- Olası Nedenler: {' ; '.join(tum_kritik)}",
                "- Kontrol ve Çözüm Adımları: Parçaları tek tek değiştirmek yerine yukarıdaki doğrulanmış kök sebep ve canlı sensör eşiklerine göre sırayla ölçüm/onarım yapılmalıdır",
                "- Usta Notu: Canlı sensör (PID) değerleri ve çoklu OBD kodları birlikte okunduğunda asıl kök sebebi doğrudan gösterir; gereksiz parça değişiminden kaçının.",
            ]
            bolumler.append("\n".join(sat))
            vakalar = [True]
        else:
            vakalar = self.tr_vaka_bul(soru, tum_kodlar, sorgu_vek=sorgu_vek)
            if vakalar:
                v = vakalar[0]
                sat = [
                    "[DOĞRULANMIŞ TÜRKİYE SANAYİ VAKA ÇÖZÜMÜ]",
                    f"- Sistem: {v['kategori']} | Acil Durum: {v['acil_durum']} | Yola Devam: {'Evet (sakin sürüşle servise kadar)' if v['yola_devam'] else 'Hayır — aracı sürmeyin / çekici çağırın'}",
                    f"- Teşhis: {v['teshis_ozeti']}",
                    f"- Olası Nedenler: {' ; '.join(v['olasi_nedenler'])}",
                    f"- Kontrol ve Çözüm Adımları: {' | '.join(v['cozum_adimlari'])}",
                    f"- Usta Notu: {v['usta_notu']}",
                ]
                bolumler.append("\n".join(sat))

        # 5. Yalnızca TR vaka eşleşmediyse ilgili fabrika geri çağırma kaydı ekle
        if not vakalar:
            recalls = self.recall_bul(soru, sorgu_vek=sorgu_vek)
            if recalls:
                r = recalls[0]
                a = r["arac"]
                bolumler.append(
                    "[İLGİLİ GERİ ÇAĞIRMA / SERVİS BÜLTENİ]\n"
                    f"- {a['yil']} {a['marka']} {a['model']} ({r['sistem']}): {r['ariza'][:260]} -> Risk: {r.get('risk', '')[:200]} -> Çözüm: {r['kesin_cozum'][:260]}"
                )

        return "\n\n".join(bolumler)


def ollama_sor(model_adi, soru, baglam, ollama_url="http://localhost:11434", gecmis=None):
    takip_notu = (
        "\n[TAKİP SORUSU TALİMATI: Önceki cevaptaki uzun şablonu baştan sona tekrarlama; "
        "yalnızca kullanıcının yeni sorusuna kısa, doğrudan ve bağlama sadık yanıt ver.]\n"
        if gecmis
        else ""
    )
    if baglam:
        kullanici_icerigi = f"DOĞRULANMIŞ BİLGİ BANKASI BAĞLAMI:\n{baglam}{takip_notu}\nKULLANICI SORUSU:\n{soru}"
    else:
        kullanici_icerigi = f"{takip_notu}{soru}" if takip_notu else soru

    mesajlar = [{"role": "system", "content": SISTEM_PROMPT_V2}]
    if gecmis:
        mesajlar.extend(gecmis)
    mesajlar.append({"role": "user", "content": kullanici_icerigi})

    payload = json.dumps({
        "model": model_adi,
        "stream": False,
        "options": {"temperature": 0.1, "repeat_penalty": 1.0, "num_predict": 768},
        "messages": mesajlar,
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
            f"  brew services start ollama\nDetay: {e}"
        )


class SohbetOturumu:
    """Çok turlu (multi-turn) sohbet hafızası + oturum bağlamlı akıllı RAG sorgu birleştirme."""

    def __init__(self, rag, max_tur=5):
        self.rag = rag
        self.max_tur = max_tur
        self.gecmis = []
        self.kullanici_sorulari = []
        self.aktif_marka = None

    def sifirla(self):
        self.gecmis.clear()
        self.kullanici_sorulari.clear()
        self.aktif_marka = None

    def baglam_bul(self, soru):
        yeni_marka = self.rag.marka_bul(norm(soru))
        # Kullanıcı oturum içinde farklı bir araç markasına geçtiyse eski aracın RAG izini karıştırma
        if yeni_marka and self.aktif_marka and yeni_marka != self.aktif_marka:
            self.kullanici_sorulari = [soru]
            self.aktif_marka = yeni_marka
            return self.rag.baglam_olustur(soru)

        if yeni_marka:
            self.aktif_marka = yeni_marka

        # Takip sorusu yeni bir teknik konu/parça (ör. DPF, fren, akü) açıyorsa önce doğrudan o soruyu ara,
        # yetersizse önceki kullanıcı turlarıyla birleştirerek bağlamı koru
        son_sorular = self.kullanici_sorulari[-2:] + [soru]
        birlesik_sorgu = " ".join(son_sorular)
        if self.kullanici_sorulari and len(kelimeler(soru)) >= 3:
            tek_baglam = self.rag.baglam_olustur(soru)
            if tek_baglam and "[BELİRSİZ SORU" not in tek_baglam:
                return tek_baglam
        return self.rag.baglam_olustur(birlesik_sorgu)

    def sor(self, soru, model_adi, ollama_url="http://localhost:11434"):
        baglam = self.baglam_bul(soru)
        cevap = ollama_sor(
            model_adi,
            soru,
            baglam,
            ollama_url=ollama_url,
            gecmis=self.gecmis,
        )
        # Geçmişte yalnızca ham soru ve kısa/temiz yanıtı tut (devasa RAG bloklarını tekrarlama!)
        self.kullanici_sorulari.append(soru)
        self.gecmis.append({"role": "user", "content": soru})
        self.gecmis.append({"role": "assistant", "content": cevap})
        if len(self.gecmis) > self.max_tur * 2:
            self.gecmis = self.gecmis[-(self.max_tur * 2):]
        if len(self.kullanici_sorulari) > self.max_tur:
            self.kullanici_sorulari = self.kullanici_sorulari[-self.max_tur:]
        return cevap, baglam


def main():
    parser = argparse.ArgumentParser(description="Araç Ustası AI — Çok Turlu RAG Destekli Teşhis Asistanı")
    parser.add_argument(
        "--model",
        default="hf.co/AlihanCelik/arac-ustasi-ai:Q4_K_M",
        help="Ollama model adı (varsayılan: hf.co/AlihanCelik/arac-ustasi-ai:Q4_K_M)",
    )
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    parser.add_argument("--sadece-baglam", action="store_true", help="Ollama çağırmadan yalnızca bulunan RAG bağlamını gösterir")
    parser.add_argument("--test", action="store_true", help="8 gerçekçi senaryoyla RAG + model testi çalıştırır")
    parser.add_argument("--multi-test", action="store_true", help="3 turlu çoklu sohbet hafızası (multi-turn) testi çalıştırır")
    args = parser.parse_args()

    rag = AracUstasiRAG(ollama_url=args.ollama_url)
    vek_durum = (
        f"AKTİF ({rag.vektor.provider}/{rag.vektor.model}, dim={rag.vektor.dim})"
        if rag.vektor.hazir
        else "PASİF (yalnızca kelime — aktifleştirmek için: python3 scripts/vektor_indeks_olustur.py)"
    )
    print(
        f"RAG Bilgi Bankası hazır! "
        f"(OBD: {len(rag.obd_map)} | Motor: {len(rag.engines)} | TR Vaka: {len(rag.tr_uzman['sanayi_vakalari'])} | "
        f"TR Motor Ailesi: {len(rag.tr_uzman['motor_aileleri'])} | Recall: {len(rag.recalls)})\n"
        f"Hibrit Vektör Arama: {vek_durum}"
    )

    if args.multi_test:
        oturum = SohbetOturumu(rag)
        turlar = [
            "Arabam titriyor neyi var?",
            "2016 Skoda Octavia 1.6 TDI DSG, kalkışta 1-2 viteste titriyor ve P17BF arızası çıktı.",
            "Peki bu hâlde sanayiye kadar yavaşça sürebilir miyim?",
        ]
        print("\n=== 3 TURLU ÇOKLU SOHBET (MULTI-TURN) TESTİ ===")
        for idx, s in enumerate(turlar, 1):
            print("\n" + "=" * 75)
            print(f"TUR {idx} KULLANICI: {s}")
            if args.sadece_baglam:
                baglam = oturum.baglam_bul(s)
                oturum.kullanici_sorulari.append(s)
                print("\nRAG BAĞLAMI:\n" + (baglam or "(Eşleşme yok)"))
            else:
                cevap, baglam = oturum.sor(s, args.model, args.ollama_url)
                basliklar = [ln for ln in baglam.splitlines() if ln.startswith("[")]
                print("RAG BLOKLARI:", basliklar)
                print("\nARAÇ USTASI AI:\n" + cevap)
        return

    if args.test:
        test_sorulari = [
            "2018 Volkswagen Golf 1.4 TSI (150 HP) aracımda P2002 arıza kodu çıktı, DPF temizletmem mi lazım?",
            "Mercedes-Benz A180d 1.5 dizel almayı düşünüyorum, bu araçta hangi motor var ve kronik sorunları nelerdir?",
            "Fiat Egea 1.4 Fire LPG'li aracım sabahları ilk marşta çok geç çalışıyor ve boğuluyor ama gün içinde tek marşta alıyor. Neden olur, neyi test etmeliyim?",
            "Peugeot 2008 1.2 PureTech aracımda motor yağ basıncı arızası yandı ve fren pedalı sertleşti, sanayiye kadar sürebilir miyim?",
            "Citroen C5 Aircross 1.5 BlueHDi aracımda 700 km sonra motor çalışmayacak uyarısı ve P20E8 kodu çıktı, kesin çözümü nedir?",
            "2016 Skoda Octavia 1.6 TDI DSG aracımda vites göstergesi yanıp sönüyor ve P17BF arızası var, yola devam edebilir miyim?",
            "Arabam titriyor neyi var?",
            "2019 Hyundai Tucson manuel aracımda debriyaj pedalı yarıda kalıyor ve 1. vitese zor geçiyor, hidrolik merkez mi yoksa baskı balata mı arızalıdır?",
        ]
        for s in test_sorulari:
            print("\n" + "=" * 75)
            print("SORU:", s)
            baglam = rag.baglam_olustur(s)
            print("\nBULUNAN DOĞRULANMIŞ RAG BAĞLAMI:\n" + (baglam or "(Eşleşme yok)"))
            if not args.sadece_baglam:
                print("\nMODEL YANITI:\n" + ollama_sor(args.model, s, baglam, args.ollama_url))
        return

    oturum = SohbetOturumu(rag, max_tur=5)
    print("\nÇok turlu sohbet başladı! Yeni araç için '/yeni', çıkmak için 'q' yazın.")
    while True:
        try:
            soru = input("\nSoru > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not soru or soru.lower() in ("q", "quit", "exit", "cik", "çık"):
            break
        if soru.lower() in ("/yeni", "/sifirla", "/reset", "yeni"):
            oturum.sifirla()
            print("Sohbet hafızası sıfırlandı. Yeni aracını sorabilirsin!")
            continue
        if soru.lower() == "/gecmis":
            print(f"Hafızada {len(oturum.gecmis) // 2} tur var | Aktif marka: {oturum.aktif_marka or 'Yok'}")
            continue

        if args.sadece_baglam:
            baglam = oturum.baglam_bul(soru)
            oturum.kullanici_sorulari.append(soru)
            print("\n--- BULUNAN RAG BAĞLAMI ---\n" + (baglam or "(Eşleşme yok)"))
        else:
            try:
                cevap, baglam = oturum.sor(soru, args.model, args.ollama_url)
                print("\nAraç Ustası AI:\n" + cevap)
            except RuntimeError as err:
                print("\n[UYARI]", err)
                baglam = oturum.baglam_bul(soru)
                print("\n--- Yine de RAG tarafından bulunan kesin veri ---\n" + (baglam or "(Eşleşme yok)"))


if __name__ == "__main__":
    main()
