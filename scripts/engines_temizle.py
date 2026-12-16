import csv
import json
import os
import re
import unicodedata
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
GIRIS_DOSYASI = os.path.join(ROOT_DIR, "data", "raw", "engines.csv")
CIKIS_DOSYASI = os.path.join(ROOT_DIR, "data", "clean", "engines_temiz.json")

YAKIT_ESLEME = {
    "gasoline": "gasoline",
    "petrol": "gasoline",
    "regular gasoline": "gasoline",
    "premium gasoline": "gasoline",
    "ethanol": "gasoline",
    "diesel": "diesel",
    "electric": "electric_hybrid",
    "mild hybrid": "electric_hybrid",
    "hybrid gasoline": "electric_hybrid",
    "hybrid": "electric_hybrid",
    "plug-in hybrid": "electric_hybrid",
    "mild hybrid diesel": "electric_hybrid",
    "hybrid diesel": "electric_hybrid",
    "hydrogen fuel cell": "electric_hybrid",
    "lpg": "lpg_cng",
    "liquefied petroleum gas (lpg)": "lpg_cng",
    "natural gas": "lpg_cng",
    "ng-biomethane": "lpg_cng",
    "gnl": "lpg_cng",
}

TURBO_DESEN = re.compile(
    r"\b(turbo|biturbo|twinturbo|twin-turbo|tdi|tsi|tfsi|tce|tdci|cdti|dci|hdi|bluehdi|"
    r"ecoboost|crdi|multijet|jtd|jtdm|d-4d|t-gdi|tgdi|supercharged|kompressor|kompresor|"
    r"twinpower|d4|d5|t4|t5|t6|t8)\b",
    re.IGNORECASE,
)

DIZEL_IPUCU = re.compile(r"\b(tdi|dci|cdti|tdci|hdi|bluehdi|crdi|multijet|jtd|diesel|d-4d|cdi)\b", re.IGNORECASE)
ELEKTRIK_IPUCU = re.compile(r"\b(electric|ev|phev|hybrid|kwh|e-tech|e-tron|eq[a-z])\b", re.IGNORECASE)
BENZIN_IPUCU = re.compile(r"\b(tsi|tfsi|tce|vtec|mpi|gdi|t-gdi|ecoboost|puretech|fsi|valvematic|fire|gasoline|petrol)\b", re.IGNORECASE)


def aksan_temizle(metin):
    """Škoda -> Skoda, Citroën -> Citroen gibi aksanlı karakterleri ASCII'ye normalize eder."""
    if not metin:
        return ""
    nfkd = unicodedata.normalize("NFKD", metin)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).strip()


def sayi_int(deger):
    if not deger:
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", str(deger).strip())
    if not m:
        return None
    try:
        return int(round(float(m.group(0))))
    except ValueError:
        return None


def sayi_float(deger):
    if not deger:
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", str(deger).strip())
    if not m:
        return None
    try:
        return round(float(m.group(0)), 2)
    except ValueError:
        return None


def yakit_normalize(ham_yakit, engine_label):
    temiz = (ham_yakit or "").strip().lower()
    if temiz in YAKIT_ESLEME:
        return YAKIT_ESLEME[temiz]
    etiket = engine_label or ""
    if ELEKTRIK_IPUCU.search(etiket):
        return "electric_hybrid"
    if DIZEL_IPUCU.search(etiket):
        return "diesel"
    if BENZIN_IPUCU.search(etiket):
        return "gasoline"
    return "unknown"


def model_temizle(marka, model):
    model = aksan_temizle(model)
    # "SKODA Octavia" veya "MERCEDES BENZ A-Class" (tire/boşluk farkı dahil) baş marka tekrarını temizle
    marka_parcalar = [re.escape(p) for p in re.split(r"[\s\-]+", marka.strip()) if p]
    if marka_parcalar:
        esnek_marka = r"[\s\-]+".join(marka_parcalar)
        desen = re.compile(rf"^{esnek_marka}[\s\-]+", re.IGNORECASE)
        temiz = desen.sub("", model).strip()
        return temiz if temiz else model
    return model


def guc_hp_hizala(engine_label, ham_hp):
    """engine_label içindeki '(116 HP)' değeri ile ham power_hp çelişiyorsa etiketteki HP değerini esas alır."""
    m = re.search(r"\((\d{2,4})\s*HP\)", engine_label or "", re.IGNORECASE)
    if m:
        return int(m.group(1))
    return ham_hp


def main():
    temiz_kayitlar = []
    gorulen_anahtarlar = set()
    atlanan_tekrar = 0

    with open(GIRIS_DOSYASI, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.DictReader(f)
        for row in reader:
            marka = aksan_temizle(row.get("make", ""))
            if not marka:
                continue
            model = model_temizle(marka, row.get("model", ""))
            generation = aksan_temizle(row.get("generation", ""))
            engine_label = re.sub(r"\s+", " ", aksan_temizle(row.get("engine_label", ""))).strip()

            yil_bas = sayi_int(row.get("gen_year_start"))
            yil_bit = sayi_int(row.get("gen_year_end"))
            ham_yakit = (row.get("fuel_type") or "").strip()
            yakit_kat = yakit_normalize(ham_yakit, engine_label)
            guc_hp = guc_hp_hizala(engine_label, sayi_int(row.get("power_hp")))
            tork_nm = sayi_int(row.get("torque_nm"))
            hacim_cc = sayi_int(row.get("displacement_cc"))
            silindir = sayi_int(row.get("cylinders"))
            sanziman = (row.get("transmission") or "").strip() or None
            cekis = (row.get("drivetrain") or "").strip() or None

            tekil_anahtar = (
                marka.lower(),
                model.lower(),
                generation.lower(),
                engine_label.lower(),
                yil_bas,
                yil_bit,
                yakit_kat,
                guc_hp,
            )
            if tekil_anahtar in gorulen_anahtarlar:
                atlanan_tekrar += 1
                continue
            gorulen_anahtarlar.add(tekil_anahtar)

            # Turbo tespiti (OBD turbo kodları eşleştirmesi için)
            is_turbo = bool(TURBO_DESEN.search(engine_label)) or (
                yakit_kat == "diesel" and (yil_bas or 0) >= 2000
            )

            kayit = {
                "make": marka,
                "model": model,
                "generation": generation or None,
                "year_start": yil_bas,
                "year_end": yil_bit,
                "engine_label": engine_label or None,
                "fuel_category": yakit_kat,
                "fuel_type_detail": ham_yakit or None,
                "is_turbo": is_turbo,
                "cylinders": silindir,
                "displacement_cc": hacim_cc,
                "power_hp": guc_hp,
                "torque_nm": tork_nm,
                "transmission": sanziman,
                "drivetrain": cekis,
                "zero_to_100_s": sayi_float(row.get("zero_to_100_s")),
                "top_speed_kmh": sayi_int(row.get("top_speed_kmh")),
                "fuel_economy_l100": sayi_float(row.get("fuel_economy_combined_l100")),
                "curb_weight_kg": sayi_int(row.get("curb_weight_kg")),
            }
            temiz_kayitlar.append(kayit)

    with open(CIKIS_DOSYASI, "w", encoding="utf-8") as out:
        json.dump(temiz_kayitlar, out, ensure_ascii=False, indent=2)

    print(f"Temiz motor kaydı: {len(temiz_kayitlar)} (atlanan tekrar: {atlanan_tekrar})")
    print("Yakıt kategori dağılımı:", dict(Counter(x["fuel_category"] for x in temiz_kayitlar)))
    print("Skoda kayıt sayısı:", sum(1 for x in temiz_kayitlar if x["make"] == "Skoda"))
    print("Citroen kayıt sayısı:", sum(1 for x in temiz_kayitlar if x["make"] == "Citroen"))
    print("Örnek Skoda:", next((x for x in temiz_kayitlar if x["make"] == "Skoda" and (x["year_start"] or 0) >= 2015), None))


if __name__ == "__main__":
    main()
