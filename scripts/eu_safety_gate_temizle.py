import json
import os
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)

GIRIS_XML = os.path.join(ROOT_DIR, "data", "raw", "eu_safety_gate_motor_vehicles.xml")
CIKIS_JSON = os.path.join(ROOT_DIR, "data", "clean", "avrupa_sorunlar.json")

MARKA_NORMALIZE = {
    "vw": "Volkswagen",
    "volkswagen": "Volkswagen",
    "bmw": "BMW",
    "mercedes-benz": "Mercedes-Benz",
    "mercedes benz": "Mercedes-Benz",
    "mercedes": "Mercedes-Benz",
    "mercedes-amg": "Mercedes-Benz",
    "citroen": "Citroen",
    "citroën": "Citroen",
    "skoda": "Skoda",
    "škoda": "Skoda",
    "peugeot": "Peugeot",
    "renault": "Renault",
    "opel": "Opel",
    "vauxhall": "Opel / Vauxhall",
    "fiat": "Fiat",
    "fiat professional": "Fiat",
    "ford": "Ford",
    "audi": "Audi",
    "seat": "Seat",
    "cupra": "Cupra",
    "dacia": "Dacia",
    "toyota": "Toyota",
    "hyundai": "Hyundai",
    "kia": "Kia",
    "honda": "Honda",
    "nissan": "Nissan",
    "volvo": "Volvo",
    "mazda": "Mazda",
    "suzuki": "Suzuki",
    "mitsubishi": "Mitsubishi",
    "subaru": "Subaru",
    "mini": "Mini",
    "land rover": "Land Rover",
    "jaguar": "Jaguar",
    "porsche": "Porsche",
    "jeep": "Jeep",
    "alfa romeo": "Alfa Romeo",
    "lancia": "Lancia",
    "chevrolet": "Chevrolet",
    "tesla": "Tesla",
    "mg": "MG",
    "byd": "BYD",
    "smart": "Smart",
    "ds": "DS Automobiles",
    "ds automobiles": "DS Automobiles",
    "lexus": "Lexus",
    "infiniti": "Infiniti",
    "maserati": "Maserati",
    "ferrari": "Ferrari",
    "lamborghini": "Lamborghini",
    "bentley": "Bentley",
    "rolls-royce": "Rolls-Royce",
    "aston martin": "Aston Martin",
    "mclaren": "McLaren",
    "chrysler": "Chrysler",
    "dodge": "Dodge",
    "ssangyong": "SsangYong",
    "isuzu": "Isuzu",
    "polestar": "Polestar",
    "saab": "Saab",
    "iveco": "Iveco",
}

DISLANAN_URUNLER = (
    "lorry", "truck", "bus", "coach", "motorcycle", "motorbike", "scooter", "moped",
    "trailer", "semi-trailer", "tractor", "quad", "all-terrain", "atv", "utv",
    "motorhome", "camper", "caravan", "bicycle", "e-bike", "snowmobile", "forklift",
    "agricultural", "crane", "ambulance", "fire engine",
)

KABUL_URUNLER = (
    "passenger car", "passenger van", "light commercial", "van", "car",
    "suv", "mpv", "minibus", "motor vehicle",
)


def aksan_temizle(metin):
    nfkd = unicodedata.normalize("NFKD", metin or "")
    return "".join(c for c in nfkd if not unicodedata.combining(c)).strip()


def bosluk_temizle(metin):
    return re.sub(r"\s+", " ", (metin or "")).strip()


def danger_temizle(metin):
    metin = bosluk_temizle(metin)
    # EU XML ihracatında sık görülen baştaki "null " / "null." fazlalığını temizle
    metin = re.sub(r"^(?:null\s*[:.\-]?\s*)+", "", metin, flags=re.IGNORECASE).strip()
    if metin and not metin.endswith((".", "!", "?")):
        metin += "."
    return metin


def yil_cikar(prod_dates, pub_date):
    yillar = [int(y) for y in re.findall(r"\b(20\d{2}|199\d)\b", prod_dates or "")]
    gecerli = [y for y in yillar if 2000 <= y <= 2026]
    if gecerli:
        return max(gecerli)
    pub_yillar = [int(y) for y in re.findall(r"\b(20\d{2})\b", pub_date or "")]
    gecerli_pub = [y for y in pub_yillar if 2000 <= y <= 2026]
    return gecerli_pub[0] if gecerli_pub else None


def marka_normalize(ham_marka):
    temiz = bosluk_temizle(ham_marka)
    if not temiz or temiz.lower() in ("unknown", "various", "not specified"):
        return None
    anahtar = aksan_temizle(temiz).lower()
    if anahtar in MARKA_NORMALIZE:
        return MARKA_NORMALIZE[anahtar]
    # "Opel / Vauxhall" gibi birleşik girişler
    for k, v in MARKA_NORMALIZE.items():
        if anahtar == k or anahtar.startswith(k + " /") or anahtar.startswith(k + ","):
            return v
    return None


def kelime_var_mi(metin, kelimeler):
    for k in kelimeler:
        if re.search(rf"\b{re.escape(k)}\b", metin, re.IGNORECASE):
            return True
    return False


def sistem_tespit_et(metin):
    m = metin.lower()
    if kelime_var_mi(m, ["airbag", "air bag", "seat belt", "seatbelt", "inflator", "restraint", "pretensioner", "isofix", "child lock", "e-call", "ecall"]):
        return "Güvenlik ve Airbag Sistemleri"
    if kelime_var_mi(m, ["fuel", "diesel", "gasoline", "petrol", "injector", "fuel rail", "fuel pump", "fuel tank", "fuel line", "fuel leak", "lpg", "cng"]):
        return "Yakıt Sistemi ve Enjeksiyon"
    if kelime_var_mi(m, ["brake", "brakes", "braking", "abs", "esp", "esc", "caliper", "brake disc", "brake rotor", "brake hose", "brake fluid", "master cylinder", "handbrake", "parking brake"]):
        return "Fren Sistemi"
    if kelime_var_mi(m, ["steering", "suspension", "control arm", "wishbone", "ball joint", "tie rod", "strut", "shock absorber", "coil spring", "wheel hub", "wheel bearing", "wheel bolt", "tyre", "tire", "rim", "axle beam"]):
        return "Direksiyon, Süspansiyon ve Rot-Balans"
    if kelime_var_mi(m, ["transmission", "gearbox", "clutch", "driveshaft", "drive shaft", "half shaft", "axle shaft", "differential", "powertrain", "torque converter", "dsg", "automatic gearbox", "transfer case"]):
        return "Şanzıman ve Aktarma Organları"
    if kelime_var_mi(m, ["exhaust", "catalytic converter", "dpf", "particulate filter", "egr", "scr", "adblue", "nox", "emission", "emissions"]):
        return "Egzoz ve Emisyon Sistemleri"
    if kelime_var_mi(m, ["battery", "high-voltage", "high voltage", "alternator", "wiring harness", "wiring", "short circuit", "fuse", "starter", "headlight", "headlamp", "taillight", "rearview camera", "software", "control unit", "ecu", "bcm", "sensor", "charging"]):
        return "Elektrik, Akü ve Beyin Sistemleri"
    if kelime_var_mi(m, ["engine", "coolant", "cooling", "radiator", "overheat", "overheating", "oil leak", "piston", "timing belt", "timing chain", "camshaft", "crankshaft", "turbocharger", "cylinder head", "throttle"]):
        return "Motor ve Soğutma Sistemi"
    if kelime_var_mi(m, ["door", "bonnet", "hood", "tailgate", "boot", "windscreen", "windshield", "wiper", "panoramic roof", "sunroof", "roof", "spoiler", "latch", "hinge", "seat frame", "backrest", "tow bar", "towing"]):
        return "Kaporta, Boya ve Ekspertiz"
    return "Genel Mekanik ve Donanım"


def xml_yukle(yol):
    raw = open(yol, "r", encoding="utf-8", errors="ignore").read()
    # Geçersiz XML kontrol karakterlerini temizle
    clean = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw)
    # CDATA dışındaki kaçışsız '&' karakterlerini düzelt (ör. "2014 & 2015")
    parts = re.split(r"(<!\[CDATA\[[\s\S]*?\]\]>)", clean)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)", "&amp;", parts[i])
    return ET.fromstring("".join(parts))


def main():
    root = xml_yukle(GIRIS_XML)
    notifs = root.findall("notifications")

    temiz_liste = []
    gorulen_imzalar = set()

    for n in notifs:
        prod = bosluk_temizle(n.findtext("product"))
        pl = prod.lower()
        if not any(k in pl for k in KABUL_URUNLER) or any(d in pl for d in DISLANAN_URUNLER):
            continue

        marka = marka_normalize(n.findtext("brand"))
        if not marka:
            continue

        model = bosluk_temizle(n.findtext("name")) or "Genel"
        model = re.sub(rf"^{re.escape(marka)}\s+", "", model, flags=re.IGNORECASE).strip() or model
        if len(model) > 120:
            model = model[:120].rsplit(",", 1)[0].strip()

        ariza = danger_temizle(n.findtext("danger"))
        if len(ariza) < 25:
            continue

        yil = yil_cikar(n.findtext("productionDates"), n.findtext("publicationDate"))
        if not yil:
            continue

        # Birebir aynı marka + arıza metnini tekilleştir
        imza = (marka.lower(), re.sub(r"\W+", "", ariza.lower())[:180])
        if imza in gorulen_imzalar:
            continue
        gorulen_imzalar.add(imza)

        risk_tipi = bosluk_temizle(n.findtext("riskType")) or "Injuries"
        risk_seviyesi = bosluk_temizle(n.findtext("level")) or "Serious risk"
        ulke = bosluk_temizle(n.findtext("notifyingCountry"))
        vaka_no = bosluk_temizle(n.findtext("caseNumber"))

        temiz_liste.append({
            "arac": {
                "marka": marka,
                "model": model,
                "yil": yil,
            },
            "sistem": sistem_tespit_et(ariza),
            "ariza": ariza,
            "risk_tipi": risk_tipi,
            "risk_seviyesi": risk_seviyesi,
            "vaka_no": vaka_no,
            "bildiren_ulke": ulke,
            "dil": "en",
            "kaynak": "eu_safety_gate",
        })

    os.makedirs(os.path.dirname(CIKIS_JSON), exist_ok=True)
    with open(CIKIS_JSON, "w", encoding="utf-8") as f:
        json.dump(temiz_liste, f, ensure_ascii=False, indent=2)

    print(f"EU Safety Gate toplam ham: {len(notifs)} -> Temiz tekil binek/hafif ticari: {len(temiz_liste)}")
    print("İlk 15 marka:", Counter(x["arac"]["marka"] for x in temiz_liste).most_common(15))
    print("Sistem dağılımı:", dict(Counter(x["sistem"] for x in temiz_liste)))
    if temiz_liste:
        print("Örnek kayıt:", json.dumps(temiz_liste[0], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
