import json
import os
import re
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
GIRIS_DOSYASI = os.path.join(ROOT_DIR, "data", "raw", "obd-trouble-codes.json")
CIKIS_DOSYASI = os.path.join(ROOT_DIR, "data", "clean", "obd_temiz_havuz.json")

# Kelime-sınırlı regex desenleri (yanlış alt-string eşleşmelerini önlemek için)
# NOT: "charger" tek başına KULLANILMAZ (turbocharger / supercharger ile çakışır).
# NOT: "high voltage" tek başına KULLANILMAZ (O2 sensor high voltage ile çakışır).
ELEKTRIK_DESENLERI = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bhybrid\b",
        r"\bev\b",
        r"\bbattery pack\b",
        r"\bhybrid battery\b",
        r"\bhigh voltage battery\b",
        r"\bhv battery\b",
        r"\binverter\b",
        r"\btraction motor\b",
        r"\bdrive motor\b",
        r"\bon-?board charger\b",
        r"\bbattery charger\b",
        r"\bbms\b",
        r"\bcell voltage\b",
        r"\bdc/?dc converter\b",
    )
]

# Yalnızca dizel motorlara özgü bileşenler (turbo, EGR, fuel rail benzinli GDI/TSI'da da vardır!)
DIZEL_DESENLERI = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bdpf\b",
        r"\bparticulate\b",
        r"\bscr\b",
        r"\bnox\b",
        r"\bglow plug\b",
        r"\breductant\b",
        r"\burea\b",
        r"\badblue\b",
        r"\bsoot\b",
        r"\bdiesel\b",
        r"\binjection pump\b",
        r"\bwater in fuel\b",
        r"\bcetane\b",
    )
]

# Yalnızca benzinli/LPG motorlara özgü bileşenler (O2, katalizör, gaz kelebeği modern dizelde de vardır!)
BENZIN_DESENLERI = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bspark plug\b",
        r"\bignition coil\b",
        r"\bignition system\b",
        r"\bsecondary ignition\b",
        r"\bevap\b",
        r"\bevaporative\b",
        r"\bpurge\b",
        r"\boctane\b",
        r"\bknock sensor\b",
        r"\bsecondary air\b",
        r"\bcarburetor\b",
    )
]

# Eski ham JSON'da eksik olan yaygın modern OBD-II (özellikle P0xxx / P2xxx) standart kodları
EK_MODERN_KODLAR = {
    "P0011": "Intake Camshaft Position Timing - Over-Advanced (Bank 1)",
    "P0016": "Crankshaft Position - Camshaft Position Correlation (Bank 1 Sensor A)",
    "P0017": "Crankshaft Position - Camshaft Position Correlation (Bank 1 Sensor B)",
    "P0087": "Fuel Rail/System Pressure - Too Low",
    "P0088": "Fuel Rail/System Pressure - Too High",
    "P0089": "Fuel Pressure Regulator 1 Performance",
    "P0090": "Fuel Pressure Regulator 1 Control Circuit/Open",
    "P0299": "Turbocharger/Supercharger A Underboost Condition",
    "P0524": "Engine Oil Pressure Too Low",
    "P0670": "Glow Plug Control Module Control Circuit/Open",
    "P0671": "Cylinder 1 Glow Plug Circuit/Open",
    "P0672": "Cylinder 2 Glow Plug Circuit/Open",
    "P0673": "Cylinder 3 Glow Plug Circuit/Open",
    "P0674": "Cylinder 4 Glow Plug Circuit/Open",
    "P17BF": "Hydraulic Pump Play Protection (DSG DQ200 Mechatronic)",
    "P189C": "Function Restriction due to Insufficient Pressure Build-Up (DSG DQ200)",
    "P2002": "Diesel Particulate Filter Efficiency Below Threshold (Bank 1)",
    "P2004": "Intake Manifold Runner Control Stuck Open (Bank 1)",
    "P2015": "Intake Manifold Runner Position Sensor/Switch Circuit Range/Performance",
    "P2080": "Exhaust Gas Temperature Sensor Circuit Range/Performance (Bank 1 Sensor 1)",
    "P2096": "Post Catalyst Fuel Trim System Too Lean (Bank 1)",
    "P20E8": "Reductant Pressure Too Low",
    "P20EE": "SCR NOx Catalyst Efficiency Below Threshold (Bank 1)",
    "P2101": "Throttle Actuator A Control Motor Circuit Range/Performance",
    "P2135": "Throttle/Pedal Position Sensor/Switch A/B Voltage Correlation",
    "P2181": "Cooling System Performance",
    "P2187": "System Too Lean at Idle (Bank 1)",
    "P2188": "System Too Rich at Idle (Bank 1)",
    "P2196": "O2 Sensor Signal Biased/Stuck Rich (Bank 1 Sensor 1)",
    "P2200": "NOx Sensor Circuit (Bank 1)",
    "P2263": "Turbocharger/Supercharger Boost System Performance",
    "P2270": "O2 Sensor Signal Biased/Stuck Lean (Bank 1 Sensor 2)",
    "P2279": "Intake Air System Leak",
    "P242F": "Diesel Particulate Filter Restriction - Ash Accumulation",
    "P2452": "Diesel Particulate Filter Pressure Sensor A Circuit",
    "P2453": "Diesel Particulate Filter Pressure Sensor A Circuit Range/Performance",
    "P2459": "Diesel Particulate Filter Regeneration Frequency",
    "P2463": "Diesel Particulate Filter Restriction - Soot Accumulation",
    "P2563": "Turbocharger Boost Control Position Sensor A Circuit Range/Performance",
    "P2681": "Engine Coolant Bypass Valve Control Circuit/Open",
}


def yakit_uyumlulugu_bul(kod, aciklama):
    if kod.startswith(("P0A", "P0B", "P0C")) or any(p.search(aciklama) for p in ELEKTRIK_DESENLERI):
        return "electric_hybrid"
    if any(p.search(aciklama) for p in DIZEL_DESENLERI):
        return "diesel"
    if any(p.search(aciklama) for p in BENZIN_DESENLERI):
        return "gasoline"
    return "all"


def kod_tipi_bul(kod):
    # SAE J2012 standardı: 2. karakter 0 veya 2 ise standart (generic), 1 veya 3 ise üreticiye özel
    return "generic" if kod[1] in ("0", "2") else "manufacturer_specific"


def main():
    with open(GIRIS_DOSYASI, "r", encoding="utf-8") as f:
        veri = json.load(f)

    ciftler = []
    if isinstance(veri, list) and veri:
        ilk = veri[0]
        if isinstance(ilk, dict):
            # Başlıksız CSV dönüşümünden kalan ilk satırı (ör. P0100) kurtar
            for k in ilk:
                if re.match(r"^[PBCU][0-3][0-9A-F]{3}$", str(k).strip(), re.I):
                    diger = [x for x in ilk.keys() if x != k]
                    if diger:
                        ciftler.append((k, diger[0]))
        for item in veri:
            if isinstance(item, dict):
                kod, aciklama = "", ""
                for val in item.values():
                    s = str(val).strip()
                    if re.match(r"^[PBCU][0-3][0-9A-F]{3}$", s, re.I):
                        kod = s
                    elif len(s) > len(aciklama):
                        aciklama = s
                if kod and aciklama:
                    ciftler.append((kod, aciklama))

    # Eksik modern OBD-II kodlarını havuza dahil et
    for kod, aciklama in EK_MODERN_KODLAR.items():
        ciftler.append((kod, aciklama))

    temiz_sozluk = {}
    for kod, aciklama in ciftler:
        kod = str(kod).strip().upper()
        aciklama = re.sub(r"\s+", " ", str(aciklama)).strip()
        if re.match(r"^[PBCU][0-3][0-9A-F]{3}$", kod) and len(aciklama) > 4:
            temiz_sozluk[kod] = {
                "code": kod,
                "code_type": kod_tipi_bul(kod),
                "fuel_compatibility": yakit_uyumlulugu_bul(kod, aciklama),
                "description_en": aciklama,
            }

    temiz = [temiz_sozluk[k] for k in sorted(temiz_sozluk)]

    with open(CIKIS_DOSYASI, "w", encoding="utf-8") as f:
        json.dump(temiz, f, ensure_ascii=False, indent=2)

    print(f"Toplam temiz OBD kodu: {len(temiz)}")
    print("Yakıt dağılımı:", dict(Counter(x["fuel_compatibility"] for x in temiz)))
    print("Kod tipi dağılımı:", dict(Counter(x["code_type"] for x in temiz)))
    print("P0236 (turbo) kontrol:", temiz_sozluk.get("P0236"))
    print("P0299 kontrol:", temiz_sozluk.get("P0299"))
    print("P2002 kontrol:", temiz_sozluk.get("P2002"))


if __name__ == "__main__":
    main()
