import glob
import json
import os
import re
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)

HAM_KLASOR = os.path.join(ROOT_DIR, "data", "raw", "mechanicdb")
CIKIS_JSON = os.path.join(ROOT_DIR, "data", "clean", "obd_tamir_prosedurleri.json")


def bosluk_temizle(metin):
    return re.sub(r"\s+", " ", (metin or "")).strip()


def adimlari_ayir(metin):
    if not metin:
        return []
    parcalar = re.split(r"\s*[•;]\s*|\n+", str(metin))
    return [bosluk_temizle(p).rstrip(".") for p in parcalar if len(bosluk_temizle(p)) >= 4]


def main():
    ham_satirlar = []
    for yol in sorted(glob.glob(os.path.join(HAM_KLASOR, "joined_*.json"))):
        with open(yol, "r", encoding="utf-8") as f:
            data = json.load(f)
        for item in data.get("rows", []):
            ham_satirlar.append(item["row"])

    kodlar = {}
    for row in ham_satirlar:
        code = bosluk_temizle(row.get("dtc_code")).upper()
        if not code:
            continue

        if code not in kodlar:
            kodlar[code] = {
                "code": code,
                "short_description": bosluk_temizle(row.get("short_description")),
                "system_category": bosluk_temizle(row.get("system_category")),
                "fault_family": bosluk_temizle(row.get("fault_family")),
                "is_oem_specific": bool(row.get("is_oem_specific")),
                "oem_make": bosluk_temizle(row.get("oem_make")) or None,
                "technical_explanation": bosluk_temizle(row.get("detailed_technical_explanation")),
                "fixes": [],
                "kaynak": "mechanicdb_hf",
            }

        fix_title = bosluk_temizle(row.get("fix_title"))
        steps = adimlari_ayir(row.get("step_by_step_instructions"))
        if fix_title and steps:
            kodlar[code]["fixes"].append({
                "rank": int(row.get("probability_rank") or 99),
                "title": fix_title,
                "difficulty": bosluk_temizle(row.get("difficulty_level")) or "Moderate",
                "est_labor_hours": row.get("est_labor_hours"),
                "steps": steps,
            })

    sonuc = []
    for code in sorted(kodlar):
        kayit = kodlar[code]
        # Olasılık sırasına göre sırala ve aynı başlığı tekilleştir
        kayit["fixes"].sort(key=lambda x: x["rank"])
        tekil_fixler = []
        gorulen_baslik = set()
        for fx in kayit["fixes"]:
            key = fx["title"].lower()
            if key not in gorulen_baslik:
                gorulen_baslik.add(key)
                tekil_fixler.append(fx)
        kayit["fixes"] = tekil_fixler
        if kayit["fixes"]:
            sonuc.append(kayit)

    os.makedirs(os.path.dirname(CIKIS_JSON), exist_ok=True)
    with open(CIKIS_JSON, "w", encoding="utf-8") as f:
        json.dump(sonuc, f, ensure_ascii=False, indent=2)

    toplam_fix = sum(len(x["fixes"]) for x in sonuc)
    print(f"MechanicDB ham satır: {len(ham_satirlar)} -> Tekil OBD kodu: {len(sonuc)} (toplam {toplam_fix} adım-adım tamir prosedürü)")
    print("Sistem dağılımı:", dict(Counter(x["system_category"] for x in sonuc)))
    if sonuc:
        print("Örnek kayıt:", json.dumps(sonuc[0], ensure_ascii=False, indent=2)[:800])


if __name__ == "__main__":
    main()
