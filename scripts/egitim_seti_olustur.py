import json
import os
import random
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)

SORUNLAR_YOLU = os.path.join(ROOT_DIR, "data", "clean", "sorunlar_cozumler.json")
TR_SANAYI_YOLU = os.path.join(ROOT_DIR, "data", "clean", "tr_sanayi_uzman.json")
OBD_YOLU = os.path.join(ROOT_DIR, "data", "clean", "obd_temiz_havuz.json")
ENGINES_YOLU = os.path.join(ROOT_DIR, "data", "clean", "engines_temiz.json")

CIKTI_KLASORU = os.path.join(ROOT_DIR, "data", "training")
TRAIN_YOLU = os.path.join(CIKTI_KLASORU, "train.jsonl")
VAL_YOLU = os.path.join(CIKTI_KLASORU, "val.jsonl")
RAPOR_YOLU = os.path.join(CIKTI_KLASORU, "dataset_raporu.json")

VAL_ORANI = 0.10
SEED = 42

SISTEM_PROMPT_TR = (
    "Sen uzman bir otomotiv teknisyeni ve araç teşhis asistanısın. "
    "Araç motor teknik verileri, OBD-II arıza kodları ve araç arıza/çözüm kayıtlarına dayanarak "
    "net, doğru, güvenli ve yapılandırılmış teknik yanıtlar verirsin."
)

SISTEM_PROMPT_EN = (
    "You are an expert automotive diagnostic technician and vehicle engineering assistant. "
    "Provide accurate, concise, safety-focused technical diagnoses, OBD-II analyses, "
    "and vehicle powertrain specifications."
)

ONCELIKLI_MARKALAR = {
    "Fiat", "Renault", "Ford", "Volkswagen", "Toyota", "Honda", "Hyundai", "Opel",
    "Peugeot", "Skoda", "Citroen", "Dacia", "BMW", "Mercedes-Benz", "Audi", "Kia",
    "Nissan", "Volvo", "Seat", "Mazda", "Suzuki", "Mitsubishi", "Togg", "Tesla",
    "Chevrolet", "Jeep", "Land Rover", "Porsche", "Mini", "Subaru",
}

YAKIT_TR = {
    "gasoline": "Benzinli",
    "diesel": "Dizel",
    "electric_hybrid": "Elektrikli / Hibrit",
    "lpg_cng": "LPG / Doğalgaz",
    "all": "Tüm yakıt tipleri",
    "unknown": "Belirtilmemiş",
}

YAKIT_EN = {
    "gasoline": "Gasoline",
    "diesel": "Diesel",
    "electric_hybrid": "Electric / Hybrid",
    "lpg_cng": "LPG / CNG",
    "all": "All fuel types",
    "unknown": "Unspecified",
}


def chatml_kayit(sistem_prompt, user_msg, assistant_msg, task_adi, dil, grup_anahtari):
    return {
        "messages": [
            {"role": "system", "content": sistem_prompt},
            {"role": "user", "content": user_msg},
            {"role": "assistant", "content": assistant_msg},
        ],
        "_meta": {
            "task": task_adi,
            "lang": dil,
            "group": grup_anahtari,
        },
    }


def gorev_sorunlar_cozumler(sorunlar, rng):
    """sorunlar_cozumler.json -> Arıza, risk ve çözüm teşhis örnekleri."""
    ornekler = []
    tr_soru_kaliplari = [
        "{yil} {marka} {model} aracımda şu sorun var: {ariza} Bu arızanın riski ve kesin çözümü nedir?",
        "Araç: {yil} {marka} {model}\nSistem: {sistem}\nBelirti: {ariza}\nTeknik teşhis ve çözüm adımlarını paylaşır mısın?",
    ]
    en_soru_kaliplari = [
        "Vehicle: {yil} {marka} {model}\nSystem: {sistem}\nReported Issue: {ariza}\nWhat is the safety risk and recommended technical fix?",
        "Diagnose the following vehicle defect for a {yil} {marka} {model} ({sistem}): {ariza}",
        "I have a {yil} {marka} {model} with a reported {sistem} defect: {ariza} Explain the risk and corrective action.",
    ]

    for idx, x in enumerate(sorunlar):
        arac = x["arac"]
        marka = arac["marka"]
        model = arac["model"]
        yil = arac["yil"]
        sistem = x["sistem"]
        ariza = x["ariza"]
        risk = x["risk"]
        cozum = x["kesin_cozum"]
        dil = x.get("dil", "en")

        if dil == "tr":
            kalip = rng.choice(tr_soru_kaliplari)
            user_msg = kalip.format(yil=yil, marka=marka, model=model, sistem=sistem, ariza=ariza)
            assistant_msg = (
                f"**Sistem:** {sistem}\n"
                f"**Risk:** {risk}\n"
                f"**Kesin Çözüm:** {cozum}"
            )
            ornekler.append(
                chatml_kayit(SISTEM_PROMPT_TR, user_msg, assistant_msg, "ariza_cozum", "tr", f"sc_{idx}")
            )
        else:
            kalip = rng.choice(en_soru_kaliplari)
            user_msg = kalip.format(yil=yil, marka=marka, model=model, sistem=sistem, ariza=ariza)
            assistant_msg = (
                f"**System:** {sistem}\n"
                f"**Safety / Mechanical Risk:** {risk}\n"
                f"**Recommended Fix:** {cozum}"
            )
            ornekler.append(
                chatml_kayit(SISTEM_PROMPT_EN, user_msg, assistant_msg, "ariza_cozum", "en", f"sc_{idx}")
            )
    return ornekler


def gorev_tr_sanayi_uzman(tr_veri, rng):
    """tr_sanayi_uzman.json -> Türkiye ortak motor aileleri, günlük sanayi çözümleri ve takip soruları (%100 Türkçe)."""
    ornekler = []

    # 1. Ortak Motor Aileleri & Çapraz Marka Eşleştirme
    for idx, m in enumerate(tr_veri.get("motor_aileleri", [])):
        kod = m["kod"]
        yakit = m["yakit"]
        araclar = m["kullanan_araclar"]
        kronikler = "\n".join(f"- {k}" for k in m["kronik_noktalar"])
        obd_str = ", ".join(m.get("yaygin_obd_kodlari", [])) or "Genel OBD-II kodları"
        araclar_str = ", ".join(araclar)

        cevap = (
            f"**Motor Ailesi:** {kod} ({yakit})\n"
            f"**Aynı Motoru/Platformu Kullanan Araçlar:** {araclar_str}\n"
            f"**Kronik Arıza Noktaları:**\n{kronikler}\n"
            f"**Kritik Bakım Tavsiyesi:** {m['kritik_bakim']}\n"
            f"**Sık Görülen OBD-II Kodları:** {obd_str}"
        )

        # Motor kodu üzerinden doğrudan soru
        ornekler.append(
            chatml_kayit(
                SISTEM_PROMPT_TR,
                f"{kod} motor ailesi hangi araçlarda kullanılıyor, kronik sorunları ve kritik bakımları nelerdir?",
                cevap,
                "tr_motor_ailesi",
                "tr",
                f"tr_m_{idx}",
            )
        )
        # Farklı araç markaları üzerinden çapraz motor eşleştirme soruları (en fazla 2 farklı marka)
        for arac_ornek in araclar[:2]:
            ornekler.append(
                chatml_kayit(
                    SISTEM_PROMPT_TR,
                    f"{arac_ornek} aracında hangi ortak motor/platform kullanılıyor ve alırken veya kullanırken hangi kronik arızalara dikkat etmeliyim?",
                    cevap,
                    "tr_motor_ailesi",
                    "tr",
                    f"tr_m_{idx}",
                )
            )

    # 2. Günlük Türkiye Sanayi Arıza-Çözüm Vakaları
    for v in tr_veri.get("sanayi_vakalari", []):
        yola_str = "Sakin sürüşle servise kadar gidilebilir" if v["yola_devam"] else "Hayır — aracı zorlamayın / çekici çağırın"
        obd_satir = f"\n**İlgili OBD-II Kodları:** {', '.join(v['obd_kodlari'])}" if v.get("obd_kodlari") else ""
        nedenler = "\n".join(f"- {n}" for n in v["olasi_nedenler"])
        adimlar = "\n".join(f"{i}. {a}" for i, a in enumerate(v["cozum_adimlari"], 1))

        cevap = (
            f"**Sistem:** {v['kategori']}\n"
            f"**Acil Durum:** {v['acil_durum']} | **Yola Devam:** {yola_str}{obd_satir}\n"
            f"**Teşhis Özeti:** {v['teshis_ozeti']}\n"
            f"**Olası Nedenler:**\n{nedenler}\n"
            f"**Kontrol ve Çözüm Sırası:**\n{adimlar}\n"
            f"**Usta Notu:** {v['usta_notu']}"
        )

        for soru in v["sorular"]:
            ornekler.append(
                chatml_kayit(SISTEM_PROMPT_TR, soru, cevap, "tr_sanayi_vaka", "tr", f"tr_v_{v['id']}")
            )

    # 3. Eksik Bilgili Sorularda Usta Gibi Takip Sorusu Sorma
    for idx, t in enumerate(tr_veri.get("takip_sorusu_ornekleri", [])):
        ornekler.append(
            chatml_kayit(SISTEM_PROMPT_TR, t["soru"], t["cevap"], "tr_takip_sorusu", "tr", f"tr_t_{idx}")
        )

    return ornekler


def gorev_obd_kodlari(obd_listesi, rng, max_ozel_kod=600):
    """obd_temiz_havuz.json -> Standart (tümü) + üreticiye özel örnek OBD-II açıklamaları."""
    generic = [x for x in obd_listesi if x.get("code_type") == "generic"]
    specific = [x for x in obd_listesi if x.get("code_type") != "generic"]
    secilen_specific = rng.sample(specific, min(max_ozel_kod, len(specific)))
    secilenler = generic + secilen_specific

    ornekler = []
    en_kaliplar = [
        "What does OBD-II trouble code {code} mean, and which fuel types does it apply to?",
        "Explain diagnostic trouble code {code} (scope and fuel compatibility).",
        "My OBD scanner returned code {code}. What is this fault?",
    ]
    tr_kaliplar = [
        "Arıza tespit cihazında {code} OBD-II kodu çıktı. Bu kodun tanımı, kapsamı ve yakıt uyumluluğu nedir?",
        "{code} arıza kodu ne anlama gelir ve hangi yakıt tipindeki araçlarda görülür?",
    ]

    for i, x in enumerate(secilenler):
        code = x["code"]
        desc = x["description_en"]
        fuel = x["fuel_compatibility"]
        ctype = x.get("code_type", "generic")

        # Dengeli iki dilli OBD desteği: generic kodların yarısı TR çerçeveli, yarısı EN
        if i % 2 == 0:
            tip_tr = "Standart (Generic SAE/ISO)" if ctype == "generic" else "Üreticiye Özel (Manufacturer-Specific)"
            user_msg = rng.choice(tr_kaliplar).format(code=code)
            assistant_msg = (
                f"**OBD-II Kodu:** {code}\n"
                f"**Kod Tipi:** {tip_tr}\n"
                f"**Yakıt Uyumluluğu:** {YAKIT_TR.get(fuel, fuel)}\n"
                f"**Teknik Tanım (SAE/OBD):** {desc}"
            )
            ornekler.append(
                chatml_kayit(SISTEM_PROMPT_TR, user_msg, assistant_msg, "obd_tanimi", "tr", f"obd_{code}")
            )
        else:
            tip_en = "Generic (SAE/ISO standard)" if ctype == "generic" else "Manufacturer-Specific"
            user_msg = rng.choice(en_kaliplar).format(code=code)
            assistant_msg = (
                f"**OBD-II Code:** {code}\n"
                f"**Code Scope:** {tip_en}\n"
                f"**Fuel Compatibility:** {YAKIT_EN.get(fuel, fuel)}\n"
                f"**Description:** {desc}"
            )
            ornekler.append(
                chatml_kayit(SISTEM_PROMPT_EN, user_msg, assistant_msg, "obd_tanimi", "en", f"obd_{code}")
            )
    return ornekler


def gorev_arac_obd_uyum(engines, obd_listesi, rng, hedef_adet=600):
    """engines_temiz.json × obd_temiz_havuz.json -> Araç-OBD yakıt uyumluluk çapraz doğrulaması (TR)."""
    modern_araclar = [
        e for e in engines
        if (e.get("year_start") or 0) >= 2005
        and e.get("fuel_category") in ("gasoline", "diesel", "electric_hybrid")
        and e.get("engine_label")
        and e.get("make") in ONCELIKLI_MARKALAR
    ]
    ozel_obd = {
        "diesel": [x for x in obd_listesi if x["fuel_compatibility"] == "diesel"],
        "gasoline": [x for x in obd_listesi if x["fuel_compatibility"] == "gasoline"],
        "electric_hybrid": [x for x in obd_listesi if x["fuel_compatibility"] == "electric_hybrid"],
    }

    ornekler = []
    yarisi = hedef_adet // 2

    # 1. Uyumlu eşleşmeler
    for idx in range(yarisi):
        arac = rng.choice(modern_araclar)
        arac_yakit = arac["fuel_category"]
        aday_kodlar = ozel_obd.get(arac_yakit) or []
        if not aday_kodlar:
            continue
        kod = rng.choice(aday_kodlar)
        arac_ad = f"{arac['year_start']} {arac['make']} {arac['model']} ({arac['engine_label']})"
        user_msg = (
            f"{arac_ad} aracında {kod['code']} arıza kodu okundu. "
            f"Bu kod bu aracın yakıt/motor tipiyle uyumlu mudur ve ne ifade eder?"
        )
        assistant_msg = (
            f"**Uyumluluk:** Evet, uyumludur.\n"
            f"**Araç Yakıt Tipi:** {YAKIT_TR[arac_yakit]} ({arac.get('fuel_type_detail') or YAKIT_TR[arac_yakit]})\n"
            f"**OBD-II Kodu:** {kod['code']} ({YAKIT_TR[kod['fuel_compatibility']]})\n"
            f"**Teknik Tanım:** {kod['description_en']}\n"
            f"**Değerlendirme:** {kod['code']} kodu {YAKIT_TR[arac_yakit].lower()} motor sistemleriyle doğrudan ilgilidir; bu arıza kodu üzerinden canlı veri ve ilgili bileşen testi yapılmalıdır."
        )
        ornekler.append(
            chatml_kayit(SISTEM_PROMPT_TR, user_msg, assistant_msg, "arac_obd_uyum", "tr", f"uyum_ok_{idx}")
        )

    # 2. Uyumsuz eşleşmeler (halüsinasyon ve yanlış teşhis önleme eğitimi!)
    uyumsuz_ciftler = [
        ("gasoline", "diesel"),
        ("diesel", "gasoline"),
        ("gasoline", "electric_hybrid"),
        ("diesel", "electric_hybrid"),
    ]
    araclar_by_fuel = {
        k: [e for e in modern_araclar if e["fuel_category"] == k]
        for k in ("gasoline", "diesel", "electric_hybrid")
    }
    for idx in range(yarisi):
        arac_yakit, kod_yakit = rng.choice(uyumsuz_ciftler)
        if not araclar_by_fuel[arac_yakit] or not ozel_obd[kod_yakit]:
            continue
        arac = rng.choice(araclar_by_fuel[arac_yakit])
        kod = rng.choice(ozel_obd[kod_yakit])
        arac_ad = f"{arac['year_start']} {arac['make']} {arac['model']} ({arac['engine_label']})"
        user_msg = (
            f"{arac_ad} aracında {kod['code']} arıza kodu göründüğü söyleniyor. "
            f"Bu kod bu araçta normalde çıkabilir mi?"
        )
        assistant_msg = (
            f"**Uyumluluk:** Hayır, uyumsuzdur.\n"
            f"**Araç Yakıt Tipi:** {YAKIT_TR[arac_yakit]}\n"
            f"**OBD-II Kodu:** {kod['code']} — yalnızca **{YAKIT_TR[kod_yakit]}** sistemlere özgüdür ({kod['description_en']}).\n"
            f"**Değerlendirme:** {YAKIT_TR[arac_yakit]} bir motorda {YAKIT_TR[kod_yakit].lower()} bileşenine ait bu kodun çıkması beklenmez. "
            f"Arıza kodunun yanlış okunmuş/yazılmış olma ihtimali veya uyumsuz OBD cihazı/protokol hatası kontrol edilmelidir."
        )
        ornekler.append(
            chatml_kayit(SISTEM_PROMPT_TR, user_msg, assistant_msg, "arac_obd_uyum", "tr", f"uyum_no_{idx}")
        )

    return ornekler


def gorev_motor_teknik(engines, rng, hedef_adet=1800):
    """arac/engines_temiz.json -> Modern araç-motor teknik bilgi örnekleri (TR + EN)."""
    adaylar = [
        e for e in engines
        if (e.get("year_start") or 0) >= 2005
        and e.get("engine_label")
        and e.get("power_hp")
        and e.get("fuel_category") != "unknown"
    ]
    oncelikli = [e for e in adaylar if e["make"] in ONCELIKLI_MARKALAR]
    diger = [e for e in adaylar if e["make"] not in ONCELIKLI_MARKALAR]

    n_oncelikli = min(int(hedef_adet * 0.80), len(oncelikli))
    n_diger = min(hedef_adet - n_oncelikli, len(diger))
    secilenler = rng.sample(oncelikli, n_oncelikli) + rng.sample(diger, n_diger)

    ornekler = []
    for idx, e in enumerate(secilenler):
        yil_str = f"{e['year_start']}-{e['year_end']}" if e.get("year_end") else f"{e['year_start']}+"
        arac_ad = f"{e['make']} {e['model']} ({yil_str}) - {e['engine_label']}"
        yakit = e["fuel_category"]
        turbo_tr = "Evet (Turbo / Aşırı Beslemeli)" if e["is_turbo"] else "Hayır (Atmosferik / Elektrik)"
        turbo_en = "Yes (Forced Induction)" if e["is_turbo"] else "No (Naturally Aspirated / Electric)"

        if idx % 2 == 0:
            user_msg = rng.choice([
                f"{arac_ad} aracının motor ve teknik özelliklerini özetler misin?",
                f"{e['year_start']} {e['make']} {e['model']} {e['engine_label']} motoru hangi yakıtı kullanır, turbo var mı ve teknik verileri nelerdir?",
            ])
            satirlar = [
                f"**Araç:** {e['make']} {e['model']} ({yil_str})",
                f"**Motor:** {e['engine_label']}",
                f"**Yakıt Tipi:** {YAKIT_TR.get(yakit, yakit)} ({e.get('fuel_type_detail') or YAKIT_TR.get(yakit, yakit)})",
                f"**Turbo / Aşırı Besleme:** {turbo_tr}",
                f"**Güç:** {e['power_hp']} HP",
            ]
            if e.get("torque_nm"):
                satirlar.append(f"**Tork:** {e['torque_nm']} Nm")
            if e.get("displacement_cc"):
                satirlar.append(f"**Motor Hacmi:** {e['displacement_cc']} cc" + (f" ({e['cylinders']} silindir)" if e.get("cylinders") else ""))
            if e.get("transmission"):
                satirlar.append(f"**Şanzıman:** {e['transmission']}")
            if e.get("drivetrain"):
                satirlar.append(f"**Çekiş:** {e['drivetrain']}")
            if e.get("fuel_economy_l100"):
                satirlar.append(f"**Ortalama Tüketim:** {e['fuel_economy_l100']} L/100 km")
            if e.get("zero_to_100_s"):
                satirlar.append(f"**0-100 km/s:** {e['zero_to_100_s']} sn")

            ornekler.append(
                chatml_kayit(SISTEM_PROMPT_TR, user_msg, "\n".join(satirlar), "motor_teknik", "tr", f"eng_{idx}")
            )
        else:
            user_msg = rng.choice([
                f"Provide the engine and technical specifications for the {arac_ad}.",
                f"What fuel type, turbo configuration, and powertrain specs does the {e['year_start']} {e['make']} {e['model']} {e['engine_label']} have?",
            ])
            satirlar = [
                f"**Vehicle:** {e['make']} {e['model']} ({yil_str})",
                f"**Engine:** {e['engine_label']}",
                f"**Fuel Type:** {YAKIT_EN.get(yakit, yakit)} ({e.get('fuel_type_detail') or YAKIT_EN.get(yakit, yakit)})",
                f"**Turbo / Supercharged:** {turbo_en}",
                f"**Power:** {e['power_hp']} HP",
            ]
            if e.get("torque_nm"):
                satirlar.append(f"**Torque:** {e['torque_nm']} Nm")
            if e.get("displacement_cc"):
                satirlar.append(f"**Displacement:** {e['displacement_cc']} cc" + (f" ({e['cylinders']} cylinders)" if e.get("cylinders") else ""))
            if e.get("transmission"):
                satirlar.append(f"**Transmission:** {e['transmission']}")
            if e.get("drivetrain"):
                satirlar.append(f"**Drivetrain:** {e['drivetrain']}")
            if e.get("fuel_economy_l100"):
                satirlar.append(f"**Combined Consumption:** {e['fuel_economy_l100']} L/100 km")
            if e.get("zero_to_100_s"):
                satirlar.append(f"**0-100 km/h:** {e['zero_to_100_s']} s")

            ornekler.append(
                chatml_kayit(SISTEM_PROMPT_EN, user_msg, "\n".join(satirlar), "motor_teknik", "en", f"eng_{idx}")
            )

    return ornekler


def katmanli_ayir(ornekler, val_orani, rng):
    """Her (task, lang) katmanından grup-bazlı eşit oranlı ve sıfır sızıntılı train/val ayrımı yapar."""
    katmanlar = {}
    for item in ornekler:
        anahtar = (item["_meta"]["task"], item["_meta"]["lang"])
        grup = item["_meta"]["group"]
        katmanlar.setdefault(anahtar, {}).setdefault(grup, []).append(item)

    train, val = [], []
    for anahtar, gruplar_dict in katmanlar.items():
        grup_listesi = list(gruplar_dict.values())
        rng.shuffle(grup_listesi)
        if len(grup_listesi) <= 5:
            for g in grup_listesi:
                train.extend(g)
        else:
            val_grup_adet = max(1, int(round(len(grup_listesi) * val_orani)))
            for g in grup_listesi[:val_grup_adet]:
                val.extend(g)
            for g in grup_listesi[val_grup_adet:]:
                train.extend(g)

    rng.shuffle(train)
    rng.shuffle(val)
    return train, val


def jsonl_yaz(yol, liste):
    with open(yol, "w", encoding="utf-8") as f:
        for item in liste:
            f.write(json.dumps({"messages": item["messages"]}, ensure_ascii=False) + "\n")


def main():
    rng = random.Random(SEED)
    os.makedirs(CIKTI_KLASORU, exist_ok=True)

    with open(SORUNLAR_YOLU, "r", encoding="utf-8") as f:
        sorunlar = json.load(f)
    tr_sanayi = {}
    if os.path.exists(TR_SANAYI_YOLU):
        with open(TR_SANAYI_YOLU, "r", encoding="utf-8") as f:
            tr_sanayi = json.load(f)
    with open(OBD_YOLU, "r", encoding="utf-8") as f:
        obd_listesi = json.load(f)
    with open(ENGINES_YOLU, "r", encoding="utf-8") as f:
        engines = json.load(f)

    t1 = gorev_sorunlar_cozumler(sorunlar, rng)
    t_tr = gorev_tr_sanayi_uzman(tr_sanayi, rng)
    t2 = gorev_obd_kodlari(obd_listesi, rng, max_ozel_kod=600)
    t3 = gorev_arac_obd_uyum(engines, obd_listesi, rng, hedef_adet=600)
    t4 = gorev_motor_teknik(engines, rng, hedef_adet=1800)

    tum_ornekler = []
    gorulen_sorular = set()
    for item in (t1 + t_tr + t2 + t3 + t4):
        soru = item["messages"][1]["content"]
        if soru not in gorulen_sorular:
            gorulen_sorular.add(soru)
            tum_ornekler.append(item)
    train, val = katmanli_ayir(tum_ornekler, VAL_ORANI, rng)

    jsonl_yaz(TRAIN_YOLU, train)
    jsonl_yaz(VAL_YOLU, val)

    rapor = {
        "format": "ChatML messages (Unsloth / TRL / Axolotl / LLaMA-Factory / OpenAI uyumlu)",
        "toplam_ornek": len(tum_ornekler),
        "train_sayisi": len(train),
        "val_sayisi": len(val),
        "train_gorev_dagilimi": dict(Counter(x["_meta"]["task"] for x in train)),
        "val_gorev_dagilimi": dict(Counter(x["_meta"]["task"] for x in val)),
        "train_dil_dagilimi": dict(Counter(x["_meta"]["lang"] for x in train)),
        "val_dil_dagilimi": dict(Counter(x["_meta"]["lang"] for x in val)),
        "kaynaklar": {
            "sorunlar_cozumler": "data/clean/sorunlar_cozumler.json",
            "tr_sanayi_uzman": "data/clean/tr_sanayi_uzman.json",
            "obd_temiz_havuz": "data/clean/obd_temiz_havuz.json",
            "engines_temiz": "data/clean/engines_temiz.json",
        },
    }
    with open(RAPOR_YOLU, "w", encoding="utf-8") as f:
        json.dump(rapor, f, ensure_ascii=False, indent=2)

    print("Eğitim veri seti başarıyla oluşturuldu!")
    print(json.dumps(rapor, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
