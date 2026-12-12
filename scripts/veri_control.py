import csv
import json
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)

dosyalar = [
    "data/clean/sorunlar_cozumler.json",
    "data/clean/tr_sanayi_uzman.json",
    "data/clean/obd_temiz_havuz.json",
    "data/clean/engines_temiz.json",
    "data/raw/engines.csv",
    "data/training/train.jsonl",
    "data/training/val.jsonl",
]

print("--- MEVCUT DOSYA KONTROLÜ ---")
for goreli_yol in dosyalar:
    tam_yol = os.path.join(ROOT_DIR, goreli_yol)
    if os.path.exists(tam_yol):
        boyut_kb = os.path.getsize(tam_yol) / 1024
        if goreli_yol.endswith(".json"):
            with open(tam_yol, "r", encoding="utf-8") as f:
                veri = json.load(f)
            if isinstance(veri, list):
                print(f"[VAR] {goreli_yol} -> {len(veri)} kayıt ({boyut_kb:.1f} KB)")
                if veri:
                    print(f"      Örnek anahtarlar: {list(veri[0].keys()) if isinstance(veri[0], dict) else type(veri[0])}")
            elif isinstance(veri, dict):
                ozet = {k: len(v) for k, v in veri.items() if isinstance(v, list)}
                print(f"[VAR] {goreli_yol} -> {ozet} ({boyut_kb:.1f} KB)")
        elif goreli_yol.endswith(".jsonl"):
            with open(tam_yol, "r", encoding="utf-8") as f:
                satirlar = [json.loads(s) for s in f if s.strip()]
            print(f"[VAR] {goreli_yol} -> {len(satirlar)} satır ({boyut_kb:.1f} KB)")
            if satirlar:
                print(f"      Örnek anahtarlar: {list(satirlar[0].keys())}")
        elif goreli_yol.endswith(".csv"):
            with open(tam_yol, "r", encoding="utf-8", errors="ignore") as f:
                satirlar = list(csv.DictReader(f))
            print(f"[VAR] {goreli_yol} -> {len(satirlar)} satır ({boyut_kb:.1f} KB)")
            if satirlar:
                print(f"      Sütunlar ({len(satirlar[0])}): {list(satirlar[0].keys())[:8]} ...")
    else:
        print(f"[YOK] {goreli_yol} -> Bulunamadı!")
