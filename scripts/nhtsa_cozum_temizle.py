import json
import os
import random
import re
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)

RCL_DOSYALARI = [
    os.path.join(ROOT_DIR, "data", "raw", "FLAT_RCL_POST_2010.txt"),
    os.path.join(ROOT_DIR, "data", "raw", "FLAT_RCL_PRE_2010.txt"),
]
CIKIS_DOSYASI = os.path.join(ROOT_DIR, "data", "clean", "sorunlar_cozumler.json")

# Binek otomobil ve hafif ticari üretici beyaz listesi
BINEK_MARKALAR = {
    "ACURA", "ALFA ROMEO", "ASTON MARTIN", "AUDI", "BENTLEY", "BMW", "BUICK", "BYD",
    "CADILLAC", "CHERY", "CHEVROLET", "CHRYSLER", "CITROEN", "CUPRA", "DACIA", "DAEWOO",
    "DODGE", "FERRARI", "FIAT", "FISKER", "FORD", "GENESIS", "GEO", "GMC", "HONDA",
    "HUMMER", "HYUNDAI", "INFINITI", "ISUZU", "JAGUAR", "JEEP", "KIA", "LAMBORGHINI",
    "LAND ROVER", "LEXUS", "LINCOLN", "LOTUS", "LUCID", "MASERATI", "MAYBACH", "MAZDA",
    "MCLAREN", "MERCEDES-BENZ", "MERCEDES BENZ", "MERCEDES", "MERCURY", "MG", "MINI",
    "MITSUBISHI", "NISSAN", "OLDSMOBILE", "OPEL", "PEUGEOT", "PLYMOUTH", "POLESTAR",
    "PONTIAC", "PORSCHE", "RAM", "RENAULT", "RIVIAN", "ROLLS-ROYCE", "SAAB", "SATURN",
    "SCION", "SEAT", "SKODA", "SMART", "SUBARU", "SUZUKI", "TESLA", "TOGG", "TOYOTA",
    "VAUXHALL", "VOLKSWAGEN", "VOLVO",
}

# Binek marka adı altında çıkabilen motosiklet, karavan, ağır ticari, okul otobüsü vb. filtreleri
BINEK_DISI_DESEN = re.compile(
    r"\b("
    r"motorcycles?|scooters?|mopeds?|atvs?|utvs?|side-by-side|snowmobiles?|dirt bikes?|quads?|"
    r"motorhomes?|motor homes?|travel trailers?|fifth wheels?|campers?|recreational vehicles?|rvs?|"
    r"school bus(?:es)?|transit bus(?:es)?|shuttle bus(?:es)?|commercial bus(?:es)?|coach bus(?:es)?|bus chassis|turtle top|"
    r"semi-trucks?|tractor-trailers?|heavy duty trucks?|fire trucks?|ambulances?|garbage trucks?|refuse trucks?|"
    r"chassis cabs?|cutaway chassis|stripped chassis|incomplete vehicles?|step vans?|"
    r"forklifts?|excavators?|bulldozers?|boat trailers?|utility trailers?|cargo trailers?|"
    r"child seats?|child restraints?|booster seats?|fireplaces?|awnings?|refrigerators?|water heaters?|stoves?|"
    r"f-650|f-750|f-53|f-59|e-450|c4500|c5500|c6500|c7500|c8500|kodiak|topkick|npr|nqr|nrr|fuso|"
    r"gold wing|cbr\d+|crf\d+|cb\d+|vfr\d+|gl1800|r1200|r1250|s1000|k1600|f800|f850|g310|gsx-?r|"
    r"hayabusa|v-strom|boulevard|burgman|dr-?z|rm-?z|sv650|katana"
    r")\b",
    re.IGNORECASE,
)

DISLANAN_HAM_SISTEMLER = (
    "CHILD SEAT",
    "TRAILER HITCHES",
    "EQUIPMENT ADAPTIVE/MOBILITY",
    "SERVICE BRAKES, AIR",
)

# NHTSA idari duyuru / telefon / mektup kalıplarını temizleyen regex'ler
IDARI_CUMLE_DESENLERI = [
    re.compile(r"\b(?:owner|dealer|customer)\s+notification\s+letters?\b[^.]*\.?", re.IGNORECASE),
    re.compile(r"\bthe\s+(?:safety\s+)?recall\s+(?:began|is\s+expected\s+to\s+begin|was\s+expected\s+to\s+begin)\b[^.]*\.?", re.IGNORECASE),
    re.compile(r"\bowners?\s+may\s+(?:also\s+)?contact\b[^.]*\.?", re.IGNORECASE),
    re.compile(r"\b(?:manufacturer(?:'s)?|ford(?:'s)?|gm(?:'s)?|toyota(?:'s)?|honda(?:'s)?|chrysler(?:'s)?|fca(?:'s)?|vw(?:'s)?|volkswagen(?:'s)?|nissan(?:'s)?|hyundai(?:'s)?|kia(?:'s)?|bmw(?:'s)?|mercedes(?:-benz)?(?:'s)?)\s+(?:number|code)\s+for\s+this\s+recall\b[^.]*\.?", re.IGNORECASE),
    re.compile(r"\bthis\s+recall\s+(?:expands|supersedes|replaces)\s+previous\s+recall\b[^.]*\.?", re.IGNORECASE),
    re.compile(r"\b1-8\d\d-\d{3}-\d{4}\b[^.]*\.?", re.IGNORECASE),
    re.compile(r"\bwww\.[a-z0-9.-]+\.[a-z]{2,}\b[^.]*\.?", re.IGNORECASE),
    re.compile(r"\bnhtsa\s+campaign\s+number\b[^.]*\.?", re.IGNORECASE),
]

MARKA_FORMAT = {
    "BMW": "BMW",
    "GMC": "GMC",
    "BYD": "BYD",
    "MG": "MG",
    "RAM": "RAM",
    "MERCEDES-BENZ": "Mercedes-Benz",
    "MERCEDES BENZ": "Mercedes-Benz",
    "MERCEDES": "Mercedes-Benz",
    "ROLLS-ROYCE": "Rolls-Royce",
    "ALFA ROMEO": "Alfa Romeo",
    "ASTON MARTIN": "Aston Martin",
    "LAND ROVER": "Land Rover",
    "VOLKSWAGEN": "Volkswagen",
}


def bosluk_duzenle(metin):
    if not metin:
        return ""
    return re.sub(r"\s+", " ", metin).strip()


def buyuk_harf_duzelt(metin):
    """Tamamı büyük harf olan NHTSA metinlerini okunabilir cümle düzenine çevirir."""
    metin = bosluk_duzenle(metin)
    if not metin:
        return ""
    harfler = [c for c in metin if c.isalpha()]
    if len(harfler) >= 20 and sum(1 for c in harfler if c.isupper()) / len(harfler) > 0.85:
        metin = metin.lower()
        # Cümle başlarını büyüt
        metin = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), metin)
        # Yaygın kısaltmaları geri büyüt
        for kisaltma in (
            "ABS", "ESP", "ESC", "ECU", "ECM", "PCM", "TCM", "BCM", "OBD", "DPF", "EGR",
            "SCR", "SUV", "AWD", "FWD", "RWD", "4WD", "LED", "DRL", "SRS", "TPMS", "HVAC",
            "CVT", "DSG", "DCT", "EV", "PHEV", "HEV", "VIN", "FMVSS", "NHTSA", "BMW", "GMC",
            "VW", "RAM", "SUV", "V6", "V8", "I4", "12V", "48V", "DC", "AC", "CAN", "USB",
        ):
            metin = re.sub(rf"\b{kisaltma.lower()}\b", kisaltma, metin)
    return metin


def cozum_idari_temizle(metin):
    """Bayi/çağrı merkezi mektup ve telefon cümlelerini temizleyip teknik çözümü bırakır."""
    temiz = bosluk_duzenle(metin)
    for desen in IDARI_CUMLE_DESENLERI:
        temiz = desen.sub("", temiz)
    temiz = re.sub(r"\s+([.,;:])", r"\1", temiz)
    temiz = re.sub(r"\.{2,}", ".", temiz)
    temiz = bosluk_duzenle(temiz).strip(" .;-")
    if temiz and not temiz.endswith("."):
        temiz += "."
    return buyuk_harf_duzelt(temiz)


def kelime_var_mi(metin, kelimeler):
    for k in kelimeler:
        if re.search(rf"\b{re.escape(k)}\b", metin, re.IGNORECASE):
            return True
    return False


def sistem_tespit_et(ham_sistem, ariza, risk, cozum):
    """Önce resmi NHTSA bileşen sütununu (ham_sistem), ardından kelime-sınırlı regex kullanır."""
    ust_sistem = (ham_sistem or "").upper().strip()
    metin = f"{ariza} {risk} {cozum}".lower()

    # 1. Öncelik: Resmi NHTSA bileşen sınıflandırması
    if ust_sistem:
        if any(k in ust_sistem for k in ("EXHAUST", "EMISSION", "CATALYTIC", "PARTICULATE", "EGR")):
            return "Egzoz ve Emisyon Sistemleri"
        if ust_sistem.startswith("FUEL SYSTEM"):
            return "Yakıt Sistemi ve Enjeksiyon"
        if ust_sistem.startswith("POWER TRAIN"):
            return "Şanzıman ve Aktarma Organları"
        if ust_sistem.startswith(("SERVICE BRAKES", "PARKING BRAKE", "ELECTRONIC STABILITY CONTROL")):
            return "Fren Sistemi"
        if ust_sistem.startswith(("STEERING", "SUSPENSION", "TIRES", "WHEELS")):
            return "Direksiyon, Süspansiyon ve Rot-Balans"
        if ust_sistem.startswith(("AIR BAGS", "SEAT BELTS", "SEATS", "FORWARD COLLISION", "LANE DEPARTURE")):
            return "Güvenlik ve Airbag Sistemleri"
        if ust_sistem.startswith((
            "ELECTRICAL SYSTEM", "EXTERIOR LIGHTING", "INTERIOR LIGHTING",
            "COMMUNICATION", "BACK OVER PREVENTION", "HYBRID PROPULSION"
        )):
            return "Elektrik, Akü ve Beyin Sistemleri"
        if ust_sistem.startswith(("ENGINE", "VEHICLE SPEED CONTROL")):
            if kelime_var_mi(metin, ["exhaust", "catalytic converter", "dpf", "egr", "emission", "nox"]):
                return "Egzoz ve Emisyon Sistemleri"
            return "Motor ve Soğutma Sistemi"
        if ust_sistem.startswith(("STRUCTURE", "LATCHES/LOCKS/LINKAGES", "VISIBILITY")):
            return "Kaporta, Boya ve Ekspertiz"

    # 2. Yedek: Kelime sınırı (\b) ile metin analizi ("rot" -> "protect" veya "motor" -> "Ford Motor" hatası olmadan)
    if kelime_var_mi(metin, ["fuel pump", "fuel tank", "fuel leak", "fuel line", "fuel rail", "fuel injector", "yakıt", "enjektör", "lpg"]):
        return "Yakıt Sistemi ve Enjeksiyon"
    if kelime_var_mi(metin, ["transmission", "transaxle", "clutch", "gearbox", "powertrain", "driveshaft", "half shaft", "axle shaft", "differential", "dsg", "edc", "powershift", "şanzıman", "kavrama", "mekatronik"]):
        return "Şanzıman ve Aktarma Organları"
    if kelime_var_mi(metin, ["brake", "brakes", "braking", "abs", "caliper", "brake rotor", "master cylinder", "brake fluid", "brake hose", "fren"]):
        return "Fren Sistemi"
    if kelime_var_mi(metin, ["steering", "suspension", "strut", "control arm", "ball joint", "tie rod", "wheel hub", "shock absorber", "direksiyon", "süspansiyon", "rot başı", "rot-balans"]):
        return "Direksiyon, Süspansiyon ve Rot-Balans"
    if kelime_var_mi(metin, ["air bag", "airbag", "seat belt", "seatbelt", "inflator", "restraint", "pretensioner"]):
        return "Güvenlik ve Airbag Sistemleri"
    if kelime_var_mi(metin, ["exhaust", "catalytic converter", "dpf", "particulate filter", "egr", "emissions", "partikül", "egzoz"]):
        return "Egzoz ve Emisyon Sistemleri"
    if kelime_var_mi(metin, ["battery", "alternator", "wiring harness", "fuse", "starter", "short circuit", "headlight", "taillight", "backup camera", "rearview camera", "immobilizer", "ecu", "bcm", "software", "akü", "sigorta", "beyin"]):
        return "Elektrik, Akü ve Beyin Sistemleri"
    if kelime_var_mi(metin, ["engine", "coolant", "radiator", "overheat", "overheating", "oil leak", "piston", "timing chain", "timing belt", "crankshaft", "camshaft", "cylinder head", "throttle body", "turbocharger", "hararet", "subap"]):
        return "Motor ve Soğutma Sistemi"
    if kelime_var_mi(metin, ["door latch", "hood latch", "trunk latch", "windshield", "wiper", "sunroof", "tailgate", "kaporta", "marşpiyel", "göçük", "boya"]):
        return "Kaporta, Boya ve Ekspertiz"

    return "Genel Mekanik ve Donanım"


def marka_guzellestir(marka_raw):
    return MARKA_FORMAT.get(marka_raw, marka_raw.title())


def cumle_sonundan_kisalt(metin, max_uzunluk):
    """Kelime/cümle ortasında kesmeden akıllı kısaltma yapar."""
    metin = metin.strip()
    if len(metin) <= max_uzunluk:
        return metin if metin.endswith((".", "!", "?")) else metin.rstrip(" ,;:-") + "."
    kesit = metin[:max_uzunluk]
    son_nokta = max(kesit.rfind(". "), kesit.rfind("! "), kesit.rfind("? "))
    if son_nokta >= int(max_uzunluk * 0.55):
        return kesit[:son_nokta + 1].strip()
    son_bosluk = kesit.rfind(" ")
    if son_bosluk > 0:
        return kesit[:son_bosluk].rstrip(" ,;:-") + "."
    return kesit.rstrip(" ,;:-") + "."


def main():
    # Kampanya + normalize arıza metnine göre tekilleştirme (aynı metni 20 kez tekrarlamamak için)
    kampanya_kayitlari = {}
    gorulen_ariza_metinleri = set()

    for dosya in RCL_DOSYALARI:
        if not os.path.exists(dosya):
            print(f"Uyarı: {dosya} bulunamadı, atlanıyor.")
            continue

        dosya_eklenen = 0
        with open(dosya, "r", encoding="latin1", errors="ignore") as f:
            for satir in f:
                sutunlar = satir.rstrip("\r\n").split("\t")
                if len(sutunlar) < 22:
                    continue

                kampanya_no = sutunlar[1].strip()
                marka_raw = sutunlar[2].strip().upper()
                model_raw = sutunlar[3].strip().upper()
                yil_str = sutunlar[4].strip()
                ham_sistem = sutunlar[6].strip()
                kayit_tipi = sutunlar[10].strip().upper()

                if kayit_tipi != "V" or marka_raw not in BINEK_MARKALAR:
                    continue
                if not yil_str.isdigit():
                    continue
                yil = int(yil_str)
                if not (2000 <= yil <= 2026):
                    continue

                ust_ham = ham_sistem.upper()
                if any(ust_ham.startswith(d) for d in DISLANAN_HAM_SISTEMLER):
                    continue

                ariza_raw = bosluk_duzenle(sutunlar[19])
                risk_raw = bosluk_duzenle(sutunlar[20])
                cozum_raw = bosluk_duzenle(sutunlar[21])

                if not ariza_raw and cozum_raw:
                    parantez = re.search(r"\(([^()]{15,})\)\s*\.?$", cozum_raw)
                    if parantez:
                        ariza_raw = cozum_raw[:parantez.start()].strip()
                        cozum_raw = parantez.group(1).strip()

                if len(ariza_raw) < 25 or len(cozum_raw) < 15:
                    continue

                # Motosiklet, karavan, ağır ticari ve alakasız ekipman filtrelemesi
                kontrol_metni = f"{model_raw} {ham_sistem} {ariza_raw} {cozum_raw}"
                if BINEK_DISI_DESEN.search(kontrol_metni):
                    continue

                cozum_temiz = cozum_idari_temizle(cozum_raw)
                if len(cozum_temiz) < 15:
                    continue

                ariza_temiz = buyuk_harf_duzelt(ariza_raw)
                risk_temiz = buyuk_harf_duzelt(risk_raw) if risk_raw else "Güvenlik veya mekanik arıza riski."

                # Aynı kampanya birden fazla model/yıl için geçiyorsa tek kayıtta birleştir
                kampanya_key = (kampanya_no, marka_raw)
                if kampanya_key in kampanya_kayitlari:
                    mevcut = kampanya_kayitlari[kampanya_key]
                    if model_raw and model_raw.title() not in mevcut["_modeller"] and len(mevcut["_modeller"]) < 4:
                        mevcut["_modeller"].append(model_raw.title())
                    if yil > mevcut["arac"]["yil"]:
                        mevcut["arac"]["yil"] = yil
                    continue

                # Farklı kampanya numarasıyla birebir aynı arıza metni gelirse tekrarlama
                ariza_imza = re.sub(r"\W+", "", ariza_temiz.lower())[:200]
                if ariza_imza in gorulen_ariza_metinleri:
                    continue
                gorulen_ariza_metinleri.add(ariza_imza)

                sistem = sistem_tespit_et(ham_sistem, ariza_temiz, risk_temiz, cozum_temiz)

                kampanya_kayitlari[kampanya_key] = {
                    "arac": {
                        "marka": marka_guzellestir(marka_raw),
                        "model": model_raw.title() if model_raw else "Genel",
                        "yil": yil,
                    },
                    "_modeller": [model_raw.title()] if model_raw else ["Genel"],
                    "sistem": sistem,
                    "ariza": ariza_temiz,
                    "risk": risk_temiz,
                    "kesin_cozum": cozum_temiz,
                    "dil": "en",
                    "kaynak": "nhtsa_recall",
                }
                dosya_eklenen += 1

        print(f"{os.path.basename(dosya)} -> {dosya_eklenen} tekil binek kampanya alındı.")

    cozum_havuzu = []
    for kayit in kampanya_kayitlari.values():
        modeller = kayit.pop("_modeller")
        kayit["arac"]["model"] = " / ".join(modeller)
        cozum_havuzu.append(kayit)

    # Saha çözümleri (şema birebir uyumlu: yil, risk, dil, kaynak eksiksiz)
    YENI_SAHA_COZUMLERI = [
        {
            "arac": {"marka": "Volkswagen", "model": "Golf / Passat / Jetta", "yil": 2016},
            "sistem": "Şanzıman ve Aktarma Organları",
            "ariza": "Kalkışlarda 1-2. viteste titreme, vites geçişlerinde vuruntu ve P17BF / P189C hidrolik basınç uyarısı.",
            "risk": "Mekatronik basınç kaybı nedeniyle aracın seyir halinde vitesi boşa düşürmesi ve çekişten kalması.",
            "kesin_cozum": "Mekatronik basınç tüpü ve kartı kontrol edilir; tüp gevşemesi veya çatlağı varsa güçlendirilmiş basınç tüpü ve 1 litre mekatronik yağı ile onarılır, kavrama balata kalınlığı sınır altındaysa çift kavrama seti değiştirilir.",
            "dil": "tr",
            "kaynak": "saha_tecrubesi",
        },
        {
            "arac": {"marka": "Ford", "model": "Focus / Fiesta", "yil": 2015},
            "sistem": "Şanzıman ve Aktarma Organları",
            "ariza": "Araç geri vitese geçmiyor, vites geçişlerinde sarsıntı yapıyor ve ekranda 'Şanzıman Arızası Servis Gerekli' uyarısı çıkıyor.",
            "risk": "TCM modülü veya ayırma çatalı kilitlenmesi sonucu kavrama ayırmama ve yolda kalma.",
            "kesin_cozum": "Önce akü voltajı ve şase kabloları ölçülür. Ardından TCM arıza kodları okunur; kavrama aktüatör motorları ve ayırma çatalları test edilip arızalıysa TCM veya çatal/kavrama seti değiştirilerek kalibrasyon yapılır.",
            "dil": "tr",
            "kaynak": "saha_tecrubesi",
        },
        {
            "arac": {"marka": "Renault", "model": "Megane / Clio / Kadjar", "yil": 2017},
            "sistem": "Şanzıman ve Aktarma Organları",
            "ariza": "Dur-kalk trafikte 'Vites Kutusunu Kontrol Ettiriniz' uyarısı ve çift viteslerin (2-4-6) devre dışı kalması.",
            "risk": "Şanzıman beyni aşırı ısınması veya kavrama aktüatör arızası nedeniyle vites geçişlerinin kilitlenmesi.",
            "kesin_cozum": "DC4 şanzıman beyni sıcaklığı ve debriyaj aktüatör motoru akımları arıza tespit cihazıyla kontrol edilir; çift kavrama seti ve volan aşınması ölçülerek değişim sonrası kavrama noktası adaptasyonu uygulanır.",
            "dil": "tr",
            "kaynak": "saha_tecrubesi",
        },
        {
            "arac": {"marka": "Genel Binek Araç", "model": "12V Elektrik ve ECU Sistemi", "yil": 2020},
            "sistem": "Elektrik, Akü ve Beyin Sistemleri",
            "ariza": "Takviye sırasında akü kutup başlarının ters bağlanması sonrası aracın hiç elektrik almaması veya kontak açılıp marş basmaması.",
            "risk": "Ana mega sigorta atması, alternatör diyot tablası kısa devresi veya ECU/BCM besleme hattı hasarı.",
            "kesin_cozum": "Kontak kapatılır ve akü kutup başı sökülür. Sırasıyla akü artı kutup başı üzerindeki ana mega sigortalar (100A-250A), motor içi sigorta kutusundaki ECU/BCM sigortaları ve alternatör diyot tablası kısa devreye karşı ölçülür; sağlam sigortalar takıldıktan sonra 20 dakika akü sökük bekletilerek ECU hard-reset yapılır.",
            "dil": "tr",
            "kaynak": "saha_tecrubesi",
        },
        {
            "arac": {"marka": "Genel Binek Araç", "model": "Dış Gövde ve Marşpiyel", "yil": 2020},
            "sistem": "Kaporta, Boya ve Ekspertiz",
            "ariza": "Kaldırıma sürtme sonucu alt marşpiyel sacında ezik ve pütürlü boyada sıyrık oluşması.",
            "risk": "Sacın açıkta kalmasına bağlı korozyon ve yanlış müdahale sonucu gereksiz parça değişimi.",
            "kesin_cozum": "Marşpiyel cıvatalı değil kaynaklı dış gövde sacıdır ve ekspertizde şasi/podye hasarı sayılmaz. Kordon hattı keskin kırılmamışsa PDR veya punto çektirme ile form verilir; boya kalkması varsa ince macun, orijinal dokuya uygun pütür kaplama ve sadece marşpiyel bölgesine lokal boya uygulanır.",
            "dil": "tr",
            "kaynak": "saha_tecrubesi",
        },
    ]

    cozum_havuzu.extend(YENI_SAHA_COZUMLERI)

    os.makedirs(os.path.dirname(CIKIS_DOSYASI), exist_ok=True)
    with open(CIKIS_DOSYASI, "w", encoding="utf-8") as f:
        json.dump(cozum_havuzu, f, ensure_ascii=False, indent=2)

    print(f"\nToplam temiz NHTSA + Saha Havuzu: {len(cozum_havuzu)} kayıt -> {CIKIS_DOSYASI}")
    print("Sistem dağılımı:", dict(Counter(x["sistem"] for x in cozum_havuzu)))


if __name__ == "__main__":
    main()
