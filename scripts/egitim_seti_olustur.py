import json
import os
import random
import sys
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from arac_ustasi_rag import OBD_DESEN, SISTEM_PROMPT_V2, YAKIT_TR

SORUNLAR_YOLU = os.path.join(ROOT_DIR, "data", "clean", "sorunlar_cozumler.json")
SORUNLAR_TR_YOLU = os.path.join(ROOT_DIR, "data", "clean", "sorunlar_cozumler_tr.json")
TR_SANAYI_YOLU = os.path.join(ROOT_DIR, "data", "clean", "tr_sanayi_uzman.json")
OBD_YOLU = os.path.join(ROOT_DIR, "data", "clean", "obd_temiz_havuz.json")
ENGINES_YOLU = os.path.join(ROOT_DIR, "data", "clean", "engines_temiz.json")

CIKTI_KLASORU = os.path.join(ROOT_DIR, "data", "training")
TRAIN_YOLU = os.path.join(CIKTI_KLASORU, "train.jsonl")
VAL_YOLU = os.path.join(CIKTI_KLASORU, "val.jsonl")
RAPOR_YOLU = os.path.join(CIKTI_KLASORU, "dataset_raporu.json")

VAL_ORANI = 0.10
SEED = 42

ONCELIKLI_MARKALAR = {
    "Fiat", "Renault", "Ford", "Volkswagen", "Toyota", "Honda", "Hyundai", "Opel",
    "Peugeot", "Skoda", "Citroen", "Dacia", "BMW", "Mercedes-Benz", "Audi", "Kia",
    "Nissan", "Volvo", "Seat", "Mazda", "Suzuki", "Mitsubishi", "Togg", "Tesla",
    "Chevrolet", "Jeep", "Land Rover", "Porsche", "Mini", "Subaru",
}

ONEMLI_OBD_KODLARI = [
    "P0299", "P0300", "P0301", "P0302", "P0303", "P0304", "P0171", "P0172",
    "P0420", "P0401", "P0402", "P0087", "P0088", "P0011", "P0016", "P0115",
    "P0128", "P0234", "P0335", "P0340", "P0380", "P0524", "P0671", "P2002",
    "P20E8", "P2200", "P2453", "P2463", "P2563", "P2681", "P17BF", "P189C",
    "P0101", "P0106", "P0118", "P0130", "P0135", "P0442", "P0455", "P0500",
]


def rag_kullanici_mesaji(baglam, soru):
    """scripts/arac_ustasi_rag.py ile birebir aynı RAG kullanıcı prompt biçimi."""
    return f"DOĞRULANMIŞ BİLGİ BANKASI BAĞLAMI:\n{baglam}\n\nKULLANICI SORUSU:\n{soru}"


def chatml_kayit(user_msg, assistant_msg, task_adi, grup_anahtari):
    return {
        "messages": [
            {"role": "system", "content": SISTEM_PROMPT_V2},
            {"role": "user", "content": user_msg},
            {"role": "assistant", "content": assistant_msg},
        ],
        "_meta": {
            "task": task_adi,
            "lang": "tr",
            "group": grup_anahtari,
        },
    }


def obd_blogu_olustur(obd_kayitlari):
    satirlar = ["[DOĞRULANMIŞ OBD-II KOD VERİSİ]"]
    for o in obd_kayitlari:
        tip = "Standart (Generic SAE/ISO)" if o.get("code_type") == "generic" else "Üreticiye Özel"
        tr_ek = f" | Türkçe: {o['description_tr']}" if o.get("description_tr") else ""
        satirlar.append(
            f"- Kod: {o['code']} | Tip: {tip} | Yakıt Uyumluluğu: "
            f"{YAKIT_TR.get(o['fuel_compatibility'], o['fuel_compatibility'])} | "
            f"Kesin SAE/OBD Tanımı: {o['description_en']}{tr_ek}"
        )
    return "\n".join(satirlar)


def motor_blogu_olustur(motor, ek_satirlar=None):
    yakit = motor["fuel_category"]
    sat = [
        "[DOĞRULANMIŞ ARAÇ / MOTOR VERİSİ]",
        f"- Araç: {motor['make']} {motor['model']} ({motor.get('year_start')}-{motor.get('year_end') or 'güncel'}) | Motor: {motor.get('engine_label')}",
        f"- Yakıt Tipi: {YAKIT_TR.get(yakit, yakit)} ({motor.get('fuel_type_detail')}) | Turbo: {'Evet' if motor.get('is_turbo') else 'Hayır'} | Güç: {motor.get('power_hp')} HP | Tork: {motor.get('torque_nm')} Nm | Şanzıman: {motor.get('transmission')}",
    ]
    if ek_satirlar:
        sat.extend(ek_satirlar)
    return "\n".join(sat)


def motor_ailesi_blogu_olustur(m):
    return "\n".join([
        "[TÜRKİYE ORTAK MOTOR AİLESİ BİLGİSİ]",
        f"- Aile: {m['kod']} ({m['yakit']})",
        f"- Ortak Araçlar: {', '.join(m['kullanan_araclar'])}",
        f"- Kronikler: {' ; '.join(m['kronik_noktalar'])}",
        f"- Kritik Bakım: {m['kritik_bakim']}",
    ])


def vaka_blogu_olustur(v):
    yola_str = (
        "Evet (sakin sürüşle servise kadar)"
        if v["yola_devam"]
        else "Hayır — aracı sürmeyin / çekici çağırın"
    )
    return "\n".join([
        "[DOĞRULANMIŞ TÜRKİYE SANAYİ VAKA ÇÖZÜMÜ]",
        f"- Sistem: {v['kategori']} | Acil Durum: {v['acil_durum']} | Yola Devam: {yola_str}",
        f"- Teşhis: {v['teshis_ozeti']}",
        f"- Olası Nedenler: {' ; '.join(v['olasi_nedenler'])}",
        f"- Kontrol ve Çözüm Adımları: {' | '.join(v['cozum_adimlari'])}",
        f"- Usta Notu: {v['usta_notu']}",
    ])


def vaka_cevabi_olustur(v, sorudaki_obd_kayitlari=None):
    """Acil durum ve yola devam kuralına %100 sadık, uydurma kodsuz usta yanıtı."""
    if v["yola_devam"]:
        acil_satir = f"**Acil Durum:** {v['acil_durum']} — **Yola Devam:** Evet, sakin sürüşle en yakın servise kadar gidilebilir."
    else:
        acil_satir = (
            f"**Acil Durum:** {v['acil_durum']} — **Yola Devam:** Hayır, aracı kesinlikle sürmeyin; "
            f"motoru stop edip çekiciyle servise götürün."
        )

    satirlar = [
        f"**Sistem:** {v['kategori']}",
        acil_satir,
    ]
    if sorudaki_obd_kayitlari:
        kod_ozet = ", ".join(f"{o['code']} ({o['description_en']})" for o in sorudaki_obd_kayitlari)
        satirlar.append(f"**Doğrulanmış OBD-II Kodu:** {kod_ozet}")

    nedenler = "\n".join(f"- {n}" for n in v["olasi_nedenler"])
    adimlar = "\n".join(f"{i}. {a}" for i, a in enumerate(v["cozum_adimlari"], 1))

    satirlar.extend([
        f"**Teşhis Özeti:** {v['teshis_ozeti']}",
        f"**Olası Nedenler:**\n{nedenler}",
        f"**Kontrol ve Çözüm Adımları:**\n{adimlar}",
        f"**Usta Notu:** {v['usta_notu']}",
    ])
    return "\n".join(satirlar)


def gorev_tr_rag_vaka(tr_veri, obd_map, rng):
    """38 Türkiye sanayi vakası -> Birebir RAG bağlamlı + direkt usta eğitim örnekleri."""
    ornekler = []
    motor_aileleri = tr_veri.get("motor_aileleri", [])

    # Bazı vakalar için ilgili ortak motor ailesi eşleştirmesi (runtime RAG'deki ikili blok senaryosu)
    vaka_motor_es = {
        "dsg_dq200_p17bf_mekatronik": "VW Grubu EA288 1.6 TDI",
        "puretech_islak_triger_yag_basinci": "PSA / Stellantis EB2 1.2 PureTech",
        "adblue_p20e8_geri_sayim": "PSA / Stellantis DV5 1.5 BlueHDi",
        "lpg_sabah_gec_calisma_bogulma": "Fiat 1.4 Fire",
        "enjektor_bakir_pulu_ziftlenme": "Renault K9K 1.5 dCi",
        "dpf_tikanma_p2002": "Renault K9K 1.5 dCi",
        "yag_seviyesi_yukselme_dizel": "Fiat 1.3 Multijet",
    }

    for v in tr_veri.get("sanayi_vakalari", []):
        grup = f"vaka_{v['id']}"
        vaka_blok = vaka_blogu_olustur(v)

        # İlgili motor ailesi varsa bul
        es_aile = None
        if v["id"] in vaka_motor_es:
            anahtar = vaka_motor_es[v["id"]]
            for m in motor_aileleri:
                if anahtar in m["kod"]:
                    es_aile = m
                    break

        # 1. Orijinal sorular + doğal Türkçe çeşitlendirmeler (RAG bağlamlı)
        soru_listesi = list(v["sorular"])
        ilk_soru = v["sorular"][0]
        if v["yola_devam"]:
            ek_sorular = [
                f"{ilk_soru} Bu şekilde servise kadar sürebilir miyim?",
                f"Usta selam, {ilk_soru[0].lower() + ilk_soru[1:]} Kesin çözümü ve kontrol sırası nedir?",
                f"{ilk_soru} Acil bir durum mu, yola devam etsem sorun olur mu?",
            ]
        else:
            ek_sorular = [
                f"{ilk_soru} Sanayiye kadar dikkatlice sürebilir miyim yoksa çekici mi çağırmalıyım?",
                f"{ilk_soru} Yola devam edersem ne olur, kesin çözümü nedir?",
                f"Usta acil yardım: {ilk_soru[0].lower() + ilk_soru[1:]} Sürmeye devam etsem sıkıntı çıkar mı?",
            ]

        # Eğer vakanın OBD kodu varsa ama soruların hepsinde geçmiyorsa, OBD kodlu bir soru ekle
        if v.get("obd_kodlari"):
            kod0 = v["obd_kodlari"][0]
            if not any(kod0 in s.upper() for s in soru_listesi):
                ek_sorular.append(
                    f"Aracımda {kod0} arıza kodu çıktı ve şu belirti var: {v['teshis_ozeti']} Yola devam edebilir miyim, kesin çözümü nedir?"
                )

        tum_rag_sorulari = soru_listesi + ek_sorular
        for idx, soru in enumerate(tum_rag_sorulari):
            soru_kodlar = sorted({m.upper() for m in OBD_DESEN.findall(soru)})
            obd_kayitlari = [obd_map[k] for k in soru_kodlar if k in obd_map]

            bolumler = []
            if obd_kayitlari:
                bolumler.append(obd_blogu_olustur(obd_kayitlari))
            if es_aile and idx % 2 == 1:
                bolumler.append(motor_ailesi_blogu_olustur(es_aile))
            bolumler.append(vaka_blok)

            baglam = "\n\n".join(bolumler)
            cevap = vaka_cevabi_olustur(v, obd_kayitlari)
            ornekler.append(
                chatml_kayit(
                    rag_kullanici_mesaji(baglam, soru),
                    cevap,
                    "tr_rag_vaka",
                    grup,
                )
            )

        # 2. Direkt (RAG'siz) soru-cevap — aynı grup anahtarı (sıfır sızıntı!)
        direkt_soru = rng.choice(v["sorular"])
        direkt_kodlar = sorted({m.upper() for m in OBD_DESEN.findall(direkt_soru)})
        direkt_obd = [obd_map[k] for k in direkt_kodlar if k in obd_map]
        ornekler.append(
            chatml_kayit(
                direkt_soru,
                vaka_cevabi_olustur(v, direkt_obd),
                "tr_direkt_usta",
                grup,
            )
        )

    return ornekler


def gorev_tr_rag_motor_ailesi(tr_veri, rng):
    """16 ortak motor ailesi -> RAG bağlamlı + direkt çapraz marka eşleştirme örnekleri."""
    ornekler = []
    arac_soru_kaliplari = [
        "{arac} almayı düşünüyorum, bu araçta hangi motor var ve kronik sorunları nelerdir?",
        "{arac} aracında hangi ortak motor ailesi kullanılıyor? Alırken hangi kroniklere ve bakımlara dikkat etmeliyim?",
        "{arac} kronik arızaları ve kritik bakım tavsiyeleri nelerdir?",
    ]

    for idx, m in enumerate(tr_veri.get("motor_aileleri", [])):
        grup = f"motor_aile_{idx}"
        blok = motor_ailesi_blogu_olustur(m)
        kronikler = "\n".join(f"- {k}" for k in m["kronik_noktalar"])
        araclar_str = ", ".join(m["kullanan_araclar"])

        cevap = (
            f"**Motor Ailesi:** {m['kod']} ({m['yakit']})\n"
            f"**Bu Motoru/Platformu Kullanan Ortak Araçlar:** {araclar_str}\n"
            f"**Bilinen Kronik Sorunlar:**\n{kronikler}\n"
            f"**Kritik Bakım Tavsiyesi:** {m['kritik_bakim']}"
        )

        # Motor kodu üzerinden RAG'li soru
        soru_kod = f"{m['kod']} motor ailesi hangi araçlarda kullanılıyor, kronik sorunları ve kritik bakımları nelerdir?"
        ornekler.append(
            chatml_kayit(rag_kullanici_mesaji(blok, soru_kod), cevap, "tr_rag_motor_ailesi", grup)
        )

        # Her ortak araç için RAG'li soru (Mercedes A180d -> K9K 1.5 dCi dahil!)
        for a_idx, arac in enumerate(m["kullanan_araclar"]):
            kalip1 = arac_soru_kaliplari[a_idx % len(arac_soru_kaliplari)]
            kalip2 = arac_soru_kaliplari[(a_idx + 1) % len(arac_soru_kaliplari)]
            ornekler.append(
                chatml_kayit(rag_kullanici_mesaji(blok, kalip1.format(arac=arac)), cevap, "tr_rag_motor_ailesi", grup)
            )
            if a_idx < 2:
                ornekler.append(
                    chatml_kayit(rag_kullanici_mesaji(blok, kalip2.format(arac=arac)), cevap, "tr_rag_motor_ailesi", grup)
                )

        # 1 adet direkt (RAG'siz) soru — aynı grup anahtarı
        direkt_arac = rng.choice(m["kullanan_araclar"])
        direkt_soru = f"{direkt_arac} aracında hangi ortak motor bulunuyor ve kronik sorunları nelerdir?"
        ornekler.append(
            chatml_kayit(direkt_soru, cevap, "tr_direkt_usta", grup)
        )

    return ornekler


def gorev_tr_rag_obd_uyum(engines, obd_listesi, rng, hedef_adet=600):
    """RAG bağlamlı Araç-OBD yakıt uyumluluk doğrulaması (300 uyumlu + 300 uyumsuz)."""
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
    araclar_by_fuel = {
        k: [e for e in modern_araclar if e["fuel_category"] == k]
        for k in ("gasoline", "diesel", "electric_hybrid")
    }

    ornekler = []
    yarisi = hedef_adet // 2

    # 1. Uyumlu eşleşmeler
    uyumlu_sorular = [
        "{arac_ad} aracımda {kod} arıza kodu çıktı. Bu kod aracımla uyumlu mu ve ne anlama gelir?",
        "{arac_ad} için arıza tespit cihazında {kod} kodu okundu; yakıt tipi uyumu ve teknik tanımı nedir?",
    ]
    for idx in range(yarisi):
        arac = rng.choice(modern_araclar)
        arac_yakit = arac["fuel_category"]
        aday_kodlar = ozel_obd.get(arac_yakit) or []
        if not aday_kodlar:
            continue
        kod = rng.choice(aday_kodlar)
        arac_ad = f"{arac['year_start']} {arac['make']} {arac['model']} {arac['engine_label']}"
        soru = rng.choice(uyumlu_sorular).format(arac_ad=arac_ad, kod=kod["code"])

        baglam = "\n\n".join([
            obd_blogu_olustur([kod]),
            motor_blogu_olustur(
                arac,
                ek_satirlar=[
                    f"- Yakıt-OBD Kontrolü: {kod['code']} kodu bu aracın yakıt tipiyle ({YAKIT_TR[arac_yakit]}) uyumludur."
                ],
            ),
        ])
        tr_tanim = f"\n**Türkçe Karşılığı:** {kod['description_tr']}" if kod.get("description_tr") else ""
        cevap = (
            f"**Uyumluluk:** Evet, uyumludur.\n"
            f"**Araç ve Yakıt Tipi:** {arac['year_start']} {arac['make']} {arac['model']} — {YAKIT_TR[arac_yakit]} ({arac.get('fuel_type_detail') or YAKIT_TR[arac_yakit]})\n"
            f"**OBD-II Kodu:** {kod['code']} ({YAKIT_TR[kod['fuel_compatibility']]})\n"
            f"**Kesin SAE/OBD Tanımı:** {kod['description_en']}{tr_tanim}\n"
            f"**Değerlendirme:** {kod['code']} kodu {YAKIT_TR[arac_yakit].lower()} motor sistemleriyle doğrudan uyumludur. "
            f"Parça değiştirmeden önce OBD cihazından ilgili sensör/sistemin canlı verileri ve tesisat/bağlantıları kontrol edilmelidir."
        )
        ornekler.append(
            chatml_kayit(
                rag_kullanici_mesaji(baglam, soru),
                cevap,
                "tr_rag_obd_uyum",
                f"uyum_ok_{idx}",
            )
        )

    # 2. Uyumsuz eşleşmeler (DPF / dizel kodunun benzinli araçta çıkması gibi kritik vakalar)
    uyumsuz_ciftler = [
        ("gasoline", "diesel"),
        ("gasoline", "diesel"),  # En sık gerçek sanayi hatasına ekstra ağırlık
        ("diesel", "gasoline"),
        ("gasoline", "electric_hybrid"),
        ("diesel", "electric_hybrid"),
    ]
    uyumsuz_sorular_benzin_dizel = [
        "{arac_ad} aracımda {kod} arıza kodu çıktı, DPF veya dizel sistem temizliği mi yaptırmam lazım?",
        "{arac_ad} aracında {kod} arıza kodu göründüğü söyleniyor. Bu kod bu araçta normalde çıkabilir mi?",
        "{arac_ad} için usta {kod} kodu okudu ve dizel bileşen temizliği önerdi, doğru mu?",
    ]
    uyumsuz_sorular_genel = [
        "{arac_ad} aracında {kod} arıza kodu göründüğü söyleniyor. Bu kod bu araçta normalde çıkabilir mi?",
        "{arac_ad} aracımda {kod} kodu çıktı, ilgili parçayı değiştirmem gerekir mi?",
    ]

    for idx in range(yarisi):
        arac_yakit, kod_yakit = rng.choice(uyumsuz_ciftler)
        if not araclar_by_fuel[arac_yakit] or not ozel_obd[kod_yakit]:
            continue
        arac = rng.choice(araclar_by_fuel[arac_yakit])
        kod = rng.choice(ozel_obd[kod_yakit])
        arac_ad = f"{arac['year_start']} {arac['make']} {arac['model']} {arac['engine_label']}"
        if arac_yakit == "gasoline" and kod_yakit == "diesel":
            soru = rng.choice(uyumsuz_sorular_benzin_dizel).format(arac_ad=arac_ad, kod=kod["code"])
        else:
            soru = rng.choice(uyumsuz_sorular_genel).format(arac_ad=arac_ad, kod=kod["code"])

        uyari = (
            f"- KRİTİK UYUMSUZLUK UYARISI: {kod['code']} yalnızca {YAKIT_TR[kod_yakit]} araçlara özgüdür, "
            f"ancak bu araç {YAKIT_TR[arac_yakit]} tipindedir! Kod yanlış okunmuş veya uyumsuz OBD cihazı hatası olabilir. "
            f"Kesinlikle {YAKIT_TR[kod_yakit]} sistemi için tamir/temizlik önerme."
        )
        baglam = "\n\n".join([
            obd_blogu_olustur([kod]),
            motor_blogu_olustur(arac, ek_satirlar=[uyari]),
        ])
        cevap = (
            f"**Uyumluluk:** Hayır, bu kod bu araçla **uyumsuzdur**.\n"
            f"**Araç Yakıt Tipi:** {arac['year_start']} {arac['make']} {arac['model']} — **{YAKIT_TR[arac_yakit]}**\n"
            f"**OBD-II Kodu:** {kod['code']} — yalnızca **{YAKIT_TR[kod_yakit]}** sistemlere özgüdür (*{kod['description_en']}*).\n"
            f"**Değerlendirme:** {YAKIT_TR[arac_yakit]} bir araçta {YAKIT_TR[kod_yakit].lower()} sistemine ait bir parça/kod bulunmaz; "
            f"bu nedenle **{YAKIT_TR[kod_yakit].lower()} sistemi için kesinlikle temizlik veya parça değişimi yaptırmayın**.\n"
            f"**Yapılması Gerekenler:**\n"
            f"1. Arıza kodunun yanlış yazılmış/okunmuş olma ihtimalini kontrol edin.\n"
            f"2. Aracı markaya uyumlu profesyonel bir arıza tespit cihazına bağlayıp motor beynindeki gerçek aktif kodları yeniden okutun."
        )
        ornekler.append(
            chatml_kayit(
                rag_kullanici_mesaji(baglam, soru),
                cevap,
                "tr_rag_obd_uyum",
                f"uyum_no_{idx}",
            )
        )

    return ornekler


def gorev_tr_rag_obd_tanim(obd_listesi, obd_map, rng, hedef_adet=300):
    """RAG bağlamlı OBD-II kod tanımı -> Modelin bağlamdaki kesin SAE tanımına birebir sadık kalması."""
    secilen = []
    secilen_kodlar = set()

    for k in ONEMLI_OBD_KODLARI:
        if k in obd_map and k not in secilen_kodlar:
            secilen.append(obd_map[k])
            secilen_kodlar.add(k)

    kalan_havuz = [x for x in obd_listesi if x["code"] not in secilen_kodlar]
    kalan_adet = max(0, hedef_adet - len(secilen))
    secilen.extend(rng.sample(kalan_havuz, min(kalan_adet, len(kalan_havuz))))

    soru_kaliplari = [
        "Arıza tespit cihazında {code} OBD-II kodu çıktı. Bu kodun tanımı, kapsamı ve yakıt uyumluluğu nedir?",
        "{code} arıza kodu ne anlama gelir ve hangi yakıt tipindeki araçlarda görülür?",
        "OBD cihazım {code} arıza kodunu verdi, tam teknik karşılığı nedir?",
    ]

    ornekler = []
    for o in secilen:
        code = o["code"]
        tip_tr = "Standart (Generic SAE/ISO)" if o.get("code_type") == "generic" else "Üreticiye Özel"
        yakit_tr = YAKIT_TR.get(o["fuel_compatibility"], o["fuel_compatibility"])
        soru = rng.choice(soru_kaliplari).format(code=code)
        baglam = obd_blogu_olustur([o])

        tr_tanim = f"\n**Türkçe Karşılığı:** {o['description_tr']}" if o.get("description_tr") else ""
        cevap = (
            f"**OBD-II Kodu:** {code}\n"
            f"**Kod Tipi:** {tip_tr}\n"
            f"**Yakıt Uyumluluğu:** {yakit_tr}\n"
            f"**Kesin SAE/OBD Tanımı:** {o['description_en']}{tr_tanim}\n"
            f"**Kontrol Tavsiyesi:** Yalnızca koda bakarak parça değiştirmeyin; aracın marka/motor bilgisiyle birlikte "
            f"OBD cihazından canlı sensör verilerini, soket/kablo tesisatını ve ilgili mekanik bileşeni kontrol ettirin."
        )
        ornekler.append(
            chatml_kayit(
                rag_kullanici_mesaji(baglam, soru),
                cevap,
                "tr_rag_obd_tanim",
                f"obd_{code}",
            )
        )
    return ornekler


def gorev_tr_rag_motor_teknik(engines, rng, hedef_adet=500):
    """RAG bağlamlı araç-motor teknik özellik özeti (1990-2026 arası %100 Türkçe)."""
    adaylar = [
        e for e in engines
        if (e.get("year_start") or 0) >= 1990
        and e.get("engine_label")
        and e.get("power_hp")
        and e.get("fuel_category") != "unknown"
        and e.get("make") in ONCELIKLI_MARKALAR
    ]
    secilenler = rng.sample(adaylar, min(hedef_adet, len(adaylar)))

    soru_kaliplari = [
        "{yil} {marka} {model} {motor} aracının motor ve teknik özelliklerini özetler misin?",
        "{yil} {marka} {model} ({motor}) hangi yakıtı kullanır, turbo var mı, kaç beygir ve torku nedir?",
        "{marka} {model} {motor} ({yil}) teknik verileri ve şanzıman bilgisi nedir?",
    ]

    ornekler = []
    for idx, e in enumerate(secilenler):
        yil_str = f"{e['year_start']}-{e['year_end']}" if e.get("year_end") else f"{e['year_start']}-güncel"
        yakit = e["fuel_category"]
        turbo_tr = "Evet (Turbo / Aşırı Beslemeli)" if e.get("is_turbo") else "Hayır (Atmosferik / Elektrik)"

        soru = rng.choice(soru_kaliplari).format(
            yil=e["year_start"],
            marka=e["make"],
            model=e["model"],
            motor=e["engine_label"],
        )
        baglam = motor_blogu_olustur(e)

        satirlar = [
            f"**Araç:** {e['make']} {e['model']} ({yil_str})",
            f"**Motor:** {e['engine_label']}",
            f"**Yakıt Tipi:** {YAKIT_TR.get(yakit, yakit)} ({e.get('fuel_type_detail') or YAKIT_TR.get(yakit, yakit)})",
            f"**Turbo / Aşırı Besleme:** {turbo_tr}",
            f"**Güç:** {e['power_hp']} HP",
        ]
        if e.get("torque_nm"):
            satirlar.append(f"**Tork:** {e['torque_nm']} Nm")
        if e.get("transmission"):
            satirlar.append(f"**Şanzıman:** {e['transmission']}")

        ornekler.append(
            chatml_kayit(
                rag_kullanici_mesaji(baglam, soru),
                "\n".join(satirlar),
                "tr_rag_motor_teknik",
                f"eng_{idx}",
            )
        )
    return ornekler


def gorev_tr_takip_sorulari(tr_veri):
    """Belirsiz/kısa sorularda OBD uydurmadan usta gibi takip sorusu sorma (RAG'li + direkt)."""
    ek_varyasyonlar = {
        0: ["Araba titriyor neden olabilir?", "Direksiyon ve motor titriyor neyi var?"],
        1: ["Motordan ses geliyor sebebi nedir?", "Kaputun altından garip ses geliyor"],
        2: ["Arıza ışığı yandı sürebilir miyim?", "Ekranda sarı motor ışığı yandı ne yapmalıyım?"],
        3: ["Yakıt tüketimi çok arttı neden olur?", "Arabam fazla yakıyor sebebi ne olabilir?"],
        4: ["Araba gaz yemiyor çekiş düştü", "Araç hızlanmıyor çekişten düştü neyi var?"],
        5: ["Sabah araba zor çalışıyor neden?", "İlk marşta araba geç alıyor sebebi nedir?"],
        6: ["Egzozdan duman atıyor ne arızasıdır?", "Arabadan duman çıkıyor ciddi mi?"],
        7: ["Vites zor geçiyor neden olur?", "Şanzıman vuruntu yapıyor neyi var?"],
        8: ["Fren zayıfladı ne yapmalıyım?", "Fren pedalı garip hissettiriyor"],
        9: ["2. el araba alırken nelere bakmalı?", "İkinci el araç ekspertizinde en kritik kontroller neler?"],
    }

    ornekler = []
    for idx, t in enumerate(tr_veri.get("takip_sorusu_ornekleri", [])):
        grup = f"takip_{idx}"
        baglam = (
            "[BELİRSİZ SORU — TAKİP SORUSU MODU]\n"
            "- Kullanıcı araç, motor veya yeterli belirti bilgisi vermemiş. Kesinlikle OBD kodu veya parça uydurma.\n"
            f"- Örnek usta yaklaşımı: {t['cevap']}"
        )
        sorular = [t["soru"]] + ek_varyasyonlar.get(idx, [])
        for s in sorular:
            # RAG takip modu
            ornekler.append(
                chatml_kayit(
                    rag_kullanici_mesaji(baglam, s),
                    t["cevap"],
                    "tr_rag_takip",
                    grup,
                )
            )
        # Direkt (RAG'siz) belirsiz soru eğitimi
        ornekler.append(
            chatml_kayit(
                t["soru"],
                t["cevap"],
                "tr_direkt_takip",
                grup,
            )
        )
    return ornekler


def gorev_tr_saha_kayitlari(sorunlar, sorunlar_tr, rng, max_tr_recall=800):
    """%100 Türkçe saha kayıtları + (varsa) Gemini ile çevrilmiş TR geri çağırma kayıtları."""
    ornekler = []
    for idx, x in enumerate(sorunlar):
        if x.get("dil") != "tr":
            continue
        arac = x["arac"]
        soru = f"{arac['yil']} {arac['marka']} {arac['model']} aracımda şu sorun var: {x['ariza']} Riski ve kesin çözümü nedir?"
        cevap = (
            f"**Sistem:** {x['sistem']}\n"
            f"**Risk:** {x['risk']}\n"
            f"**Kesin Çözüm:** {x['kesin_cozum']}"
        )
        ornekler.append(
            chatml_kayit(soru, cevap, "tr_direkt_usta", f"tr_saha_{idx}")
        )

    # Eğer scripts/tr_cevir_api.py ile sorunlar_cozumler_tr.json üretildiyse RAG-bağlamlı TR recall örnekleri ekle
    tr_recalllar = [x for x in sorunlar_tr if x.get("dil") == "tr" and x.get("kaynak") == "nhtsa_tr_gemini"]
    if tr_recalllar:
        secilen = rng.sample(tr_recalllar, min(max_tr_recall, len(tr_recalllar)))
        soru_kaliplari = [
            "{yil} {marka} {model} aracımda {sistem} kaynaklı şu sorun bildirildi: {ariza} Riski ve yetkili servis çözümü nedir?",
            "{yil} {marka} {model} için {sistem} geri çağırma/arıza kaydında risk ve kesin çözüm nedir?",
        ]
        for idx, r in enumerate(secilen):
            a = r["arac"]
            baglam = (
                "[İLGİLİ GERİ ÇAĞIRMA / SERVİS BÜLTENİ]\n"
                f"- {a['yil']} {a['marka']} {a['model']} ({r['sistem']}): {r['ariza']} -> Risk: {r['risk']} -> Çözüm: {r['kesin_cozum']}"
            )
            soru = rng.choice(soru_kaliplari).format(
                yil=a["yil"],
                marka=a["marka"],
                model=a["model"],
                sistem=r["sistem"],
                ariza=r["ariza"][:180],
            )
            cevap = (
                f"**Araç:** {a['yil']} {a['marka']} {a['model']}\n"
                f"**Sistem:** {r['sistem']}\n"
                f"**Arıza Özeti:** {r['ariza']}\n"
                f"**Güvenlik / Mekanik Risk:** {r['risk']}\n"
                f"**Kesin Çözüm:** {r['kesin_cozum']}"
            )
            ornekler.append(
                chatml_kayit(
                    rag_kullanici_mesaji(baglam, soru),
                    cevap,
                    "tr_rag_recall",
                    f"tr_rec_{r.get('_id', idx)}",
                )
            )
    return ornekler


def katmanli_grup_ayir(ornekler, val_orani, rng):
    """
    Tüm görevler arasında GLOBAL grup anahtarına göre sıfır sızıntılı train/val ayrımı.
    Aynı vaka / motor ailesi / takip sorusu hem train hem val içinde asla bulunmaz.
    """
    gruplar = {}
    for item in ornekler:
        g = item["_meta"]["group"]
        gruplar.setdefault(g, []).append(item)

    # Her grubu birincil görevine göre katmanla
    katmanlar = {}
    for g, items in gruplar.items():
        birincil_gorev = items[0]["_meta"]["task"]
        katmanlar.setdefault(birincil_gorev, []).append((g, items))

    train, val = [], []
    for gorev, grup_listesi in katmanlar.items():
        rng.shuffle(grup_listesi)
        if len(grup_listesi) <= 4:
            for _, items in grup_listesi:
                train.extend(items)
        else:
            val_adet = max(1, int(round(len(grup_listesi) * val_orani)))
            for _, items in grup_listesi[:val_adet]:
                val.extend(items)
            for _, items in grup_listesi[val_adet:]:
                train.extend(items)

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
    sorunlar_tr = []
    if os.path.exists(SORUNLAR_TR_YOLU):
        with open(SORUNLAR_TR_YOLU, "r", encoding="utf-8") as f:
            sorunlar_tr = json.load(f)
    with open(TR_SANAYI_YOLU, "r", encoding="utf-8") as f:
        tr_sanayi = json.load(f)
    with open(OBD_YOLU, "r", encoding="utf-8") as f:
        obd_listesi = json.load(f)
    with open(ENGINES_YOLU, "r", encoding="utf-8") as f:
        engines = json.load(f)

    obd_map = {x["code"].upper(): x for x in obd_listesi}

    ham_ornekler = (
        gorev_tr_rag_vaka(tr_sanayi, obd_map, rng)
        + gorev_tr_rag_motor_ailesi(tr_sanayi, rng)
        + gorev_tr_rag_obd_uyum(engines, obd_listesi, rng, hedef_adet=450)
        + gorev_tr_rag_obd_tanim(obd_listesi, obd_map, rng, hedef_adet=250)
        + gorev_tr_rag_motor_teknik(engines, rng, hedef_adet=350)
        + gorev_tr_takip_sorulari(tr_sanayi)
        + gorev_tr_saha_kayitlari(sorunlar, sorunlar_tr, rng)
    )

    # Global kullanıcı mesajı tekilleştirme
    tum_ornekler = []
    gorulen_sorular = set()
    for item in ham_ornekler:
        soru = item["messages"][1]["content"]
        if soru not in gorulen_sorular:
            gorulen_sorular.add(soru)
            tum_ornekler.append(item)

    train, val = katmanli_grup_ayir(tum_ornekler, VAL_ORANI, rng)

    jsonl_yaz(TRAIN_YOLU, train)
    jsonl_yaz(VAL_YOLU, val)

    max_karakter = max(
        sum(len(m["content"]) for m in x["messages"]) for x in tum_ornekler
    )
    ort_karakter = sum(
        sum(len(m["content"]) for m in x["messages"]) for x in tum_ornekler
    ) / len(tum_ornekler)

    rapor = {
        "versiyon": "v3 (%100 Türkçe + RAG-Grounded + TR OBD-II + TR Servis Bültenleri + 2000 Öncesi Klasikler)",
        "format": "ChatML messages (Qwen2.5 / Unsloth / TRL uyumlu)",
        "toplam_ornek": len(tum_ornekler),
        "train_sayisi": len(train),
        "val_sayisi": len(val),
        "maksimum_karakter": max_karakter,
        "ortalama_karakter": round(ort_karakter, 1),
        "tahmini_max_token": int(max_karakter / 3.0) + 64,
        "train_gorev_dagilimi": dict(Counter(x["_meta"]["task"] for x in train)),
        "val_gorev_dagilimi": dict(Counter(x["_meta"]["task"] for x in val)),
        "train_dil_dagilimi": dict(Counter(x["_meta"]["lang"] for x in train)),
        "val_dil_dagilimi": dict(Counter(x["_meta"]["lang"] for x in val)),
        "not": "3.105 Türkçe OBD-II kodu, 20 motor ailesi, 74 TR sanayi vakası (2000 öncesi dahil), 1990-2026 motorlar ve Gemini ile Türkçeleştirilmiş TR geri çağırmalarından üretilmiştir.",
        "kaynaklar": {
            "tr_sanayi_uzman": "data/clean/tr_sanayi_uzman.json",
            "obd_temiz_havuz": "data/clean/obd_temiz_havuz.json",
            "sorunlar_cozumler_tr": "data/clean/sorunlar_cozumler_tr.json",
            "engines_temiz": "data/clean/engines_temiz.json",
        },
    }
    with open(RAPOR_YOLU, "w", encoding="utf-8") as f:
        json.dump(rapor, f, ensure_ascii=False, indent=2)

    print("v2 Eğitim veri seti başarıyla oluşturuldu!")
    print(json.dumps(rapor, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
