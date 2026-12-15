import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from getpass import getpass

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
CLEAN_DIR = os.path.join(ROOT_DIR, "data", "clean")

OBD_YOLU = os.path.join(CLEAN_DIR, "obd_temiz_havuz.json")
SORUNLAR_YOLU = os.path.join(CLEAN_DIR, "sorunlar_cozumler.json")
SORUNLAR_TR_YOLU = os.path.join(CLEAN_DIR, "sorunlar_cozumler_tr.json")

# Türkiye pazarında yaygın satılan veya ikinci elde sık görülen markalar
TR_MARKALAR = {
    "Volkswagen", "BMW", "Mercedes-Benz", "Audi", "Ford", "Toyota", "Honda",
    "Hyundai", "Kia", "Nissan", "Volvo", "Fiat", "Mazda", "Suzuki", "Mitsubishi",
    "Mini", "Jeep", "Land Rover", "Porsche", "Subaru", "Tesla", "Chevrolet",
    "Alfa Romeo", "Jaguar", "Lexus", "Renault", "Peugeot", "Citroen", "Opel",
    "Skoda", "Seat", "Dacia",
}

# Türkiye'de satılmayan ABD'ye özgü pickup/SUV/sedan modelleri
ABD_OZEL_MODELLER = re.compile(
    r"\b(f-?150|f-?250|f-?350|f-?450|f-?550|e-?150|e-?250|e-?350|e-?450|"
    r"silverado|sierra|tahoe|suburban|yukon|escalade|avalanche|colorado|canyon|"
    r"camaro|corvette|impala|malibu|cobalt|equinox|traverse|blazer|"
    r"ridgeline|odyssey|pilot|passport|element|crosstour|accord crosstour|insight|clarity|"
    r"tundra|tacoma|sequoia|sienna|4runner|highlander|avalon|venza|fj cruiser|solara|matrix|"
    r"titan|armada|frontier|pathfinder|quest|maxima|altima|sentra|versa|rogue|murano|cube|"
    r"expedition|excursion|explorer|escape|edge|flex|fusion|taurus|crown victoria|"
    r"freestar|five hundred|bronco|maverick|"
    r"telluride|palisade|santa cruz|veracruz|entourage|azera|sonata|elantra gt|veloster|"
    r"sedona|amanti|borrego|cadenza|k900|forte|optima|"
    r"atlas|routan|phaeton|eos|rabbit|jetta sportwagen|new beetle|"
    r"ram|charger|challenger|durango|dakota|journey|caliber|avenger|dart|caravan|pacifica|town & country|"
    r"tribeca|ascent|baja|b9 tribeca|svx|crosstrek|"
    r"cx-9|cx-7|cx-50|cx-90|tribute|mpv|millenia|protege|mazda5|"
    r"endeavor|raider|montero|galant|diamante|mirage|eclipse|"
    r"equator|kizashi|xl-7|forenza|reno|verona|aerio)\b",
    re.IGNORECASE,
)

# Gerçek mekanik/elektrik arızası olmayan ABD etiket / kılavuz / reflektör bürokrasisi
ETIKET_BUROKRASI = re.compile(
    r"\b(tire and loading|tire pressure label|placard|certification label|owner.?s manual|"
    r"fmvss 110|fmvss no\. 110|load carrying capacity|weight rating label|incorrect label|"
    r"incomplete label|missing label|warning label|amber reflector|side marker)\b",
    re.IGNORECASE,
)

OTOMOTIV_SOZLUGU = """
KESİN TÜRKİYE OTOMOTİV SANAYİ TERİMLERİ SÖZLÜĞÜ (Birebir uy, asla kelime kelime bozuk çeviri yapma):
- airbag / air bag -> hava yastığı (ASLA 'hava bantı' deme)
- power steering -> elektrikli / hidrolik direksiyon (ASLA 'güç kolu' deme)
- steering column -> direksiyon kolonu
- wiring harness -> kablo tesisatı
- blower motor -> kalorifer fan motoru
- fuel pump / fuel sending unit -> yakıt pompası / yakıt şamandırası
- brake master cylinder -> fren ana merkezi
- brake booster -> fren westinghouse (vakum güçlendirici)
- timing belt / timing chain -> triger kayışı / triger zinciri
- water pump -> devirdaim (su pompası)
- thermostat housing -> termostat gövdesi
- catalytic converter -> katalitik konvertör
- particulate filter / DPF -> dizel partikül filtresi (DPF)
- reductant / urea / DEF -> AdBlue (üre)
- glow plug -> kızdırma bujisi
- spark plug / ignition coil -> buji / ateşleme bobini
- intake manifold -> emme manifoldu
- exhaust manifold -> egzoz manifoldu
- crankshaft / camshaft -> krank mili / eksantrik mili
- throttle body -> gaz kelebeği
- torque converter -> tork konvertörü
- clutch -> debriyaj / kavrama
- flywheel -> volan
- wheel hub bearing -> tekerlek porya rulmanı
- fastener / bolt / nut -> bağlantı cıvatası / somunu
- dealer / dealership -> yetkili servis (ASLA 'satıcılar' deme)
- recall -> geri çağırma
- short circuit -> kısa devre
- overheat -> aşırı ısınma / hararet
""".strip()


def kayit_kimligi(kayit):
    arac = kayit["arac"]
    ham = f"{arac.get('marka')}|{arac.get('model')}|{arac.get('yil')}|{kayit.get('ariza','')[:140]}"
    return hashlib.sha1(ham.encode("utf-8")).hexdigest()[:16]


def tr_uygun_recall_filtrele(kayitlar, min_yil=2005):
    """6.726 kayıttan Türkiye pazarına uygun, 2005+ gerçek mekanik/elektrik/güvenlik arızalarını süzer."""
    secilen = []
    for x in kayitlar:
        if x.get("dil") == "tr":
            secilen.append(x)
            continue
        arac = x.get("arac", {})
        marka = arac.get("marka", "")
        model = arac.get("model", "")
        yil = arac.get("yil") or 0
        if marka not in TR_MARKALAR or yil < min_yil:
            continue
        if ABD_OZEL_MODELLER.search(model):
            continue
        birlesik = f"{x.get('ariza', '')} {x.get('risk', '')} {x.get('kesin_cozum', '')}"
        if ETIKET_BUROKRASI.search(birlesik):
            continue
        secilen.append(x)
    return secilen


def gemini_json_cagir(api_key, model, sistem_talimati, kullanici_icerigi, max_deneme=5):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = json.dumps({
        "systemInstruction": {"parts": [{"text": sistem_talimati}]},
        "contents": [{"role": "user", "parts": [{"text": kullanici_icerigi}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }).encode("utf-8")

    for deneme in range(1, max_deneme + 1):
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                veri = json.loads(resp.read().decode("utf-8"))
                metin = veri["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(metin)
        except urllib.error.HTTPError as e:
            govde = e.read().decode("utf-8", errors="ignore")[:300]
            if e.code in (429, 500, 503) and deneme < max_deneme:
                bekle = min(60, 5 * (2 ** (deneme - 1)))
                print(f"  [HTTP {e.code}] Rate limit / geçici hata, {bekle} sn bekleniyor (deneme {deneme}/{max_deneme})...")
                time.sleep(bekle)
                continue
            raise RuntimeError(f"Gemini API HTTP {e.code}: {govde}")
        except (urllib.error.URLError, json.JSONDecodeError, KeyError, IndexError) as e:
            if deneme < max_deneme:
                bekle = 4 * deneme
                print(f"  [Uyarı] Yanıt/ağ hatası ({e}), {bekle} sn sonra tekrar deneniyor...")
                time.sleep(bekle)
                continue
            raise RuntimeError(f"Gemini API başarısız: {e}")


def obd_cevir(api_key, model, batch_size=40, rpm=12, limit=0, dry_run=False):
    with open(OBD_YOLU, "r", encoding="utf-8") as f:
        obd_listesi = json.load(f)

    kalan_indeksler = [
        i for i, x in enumerate(obd_listesi)
        if not (x.get("description_tr") and len(x["description_tr"].strip()) >= 4)
    ]
    if limit > 0:
        kalan_indeksler = kalan_indeksler[:limit]

    print(f"\n[OBD-II] Toplam: {len(obd_listesi)} | Çevrilecek: {len(kalan_indeksler)} | Paket: {batch_size}")
    if dry_run or not kalan_indeksler:
        print("  [Dry-run veya tüm OBD kodları zaten Türkçe!]")
        return

    sistem = (
        "Sen uzman bir Türk otomotiv mühendisi ve OBD-II arıza kodu çevirmenisin.\n"
        f"{OTOMOTIV_SOZLUGU}\n\n"
        "Sana JSON nesnesi olarak {'KOD': 'İngilizce SAE tanımı'} verilecek.\n"
        "Her kod için kısa, net, hatasız Türkiye sanayi/mühendislik Türkçesi karşılığını "
        "AYNI anahtarlarla düz bir JSON nesnesi ({'KOD': 'Türkçe tanım'}) olarak döndür. "
        "Kod isimlerini değiştirme, ekstra açıklama ekleme."
    )

    bekleme = max(0.2, 60.0 / max(1, rpm))
    toplam_paket = (len(kalan_indeksler) + batch_size - 1) // batch_size

    for p_no in range(toplam_paket):
        dilim = kalan_indeksler[p_no * batch_size : (p_no + 1) * batch_size]
        girdi = {obd_listesi[i]["code"]: obd_listesi[i]["description_en"] for i in dilim}

        t0 = time.time()
        sonuc = gemini_json_cagir(api_key, model, sistem, json.dumps(girdi, ensure_ascii=False))
        yazilan = 0
        if isinstance(sonuc, dict):
            for i in dilim:
                kod = obd_listesi[i]["code"]
                tr_metin = str(sonuc.get(kod, "")).strip()
                if len(tr_metin) >= 4:
                    obd_listesi[i]["description_tr"] = tr_metin
                    yazilan += 1

        # Her paket sonrası diske kaydet (kesilse bile kaldığı yerden devam eder!)
        with open(OBD_YOLU, "w", encoding="utf-8") as f:
            json.dump(obd_listesi, f, ensure_ascii=False, indent=2)

        print(f"  [OBD Paket {p_no + 1}/{toplam_paket}] {yazilan}/{len(dilim)} kod çevrildi ve kaydedildi.")
        if p_no + 1 < toplam_paket:
            gecen = time.time() - t0
            if gecen < bekleme:
                time.sleep(bekleme - gecen)


def recall_cevir(api_key, model, batch_size=12, rpm=12, limit=0, min_yil=2005, dry_run=False):
    with open(SORUNLAR_YOLU, "r", encoding="utf-8") as f:
        ham = json.load(f)

    uygunlar = tr_uygun_recall_filtrele(ham, min_yil=min_yil)

    # Önceki çevirileri yükle (kaldığı yerden devam!)
    mevcut_tr = {}
    if os.path.exists(SORUNLAR_TR_YOLU):
        with open(SORUNLAR_TR_YOLU, "r", encoding="utf-8") as f:
            for item in json.load(f):
                cid = item.get("_id") or kayit_kimligi(item)
                mevcut_tr[cid] = item

    # Zaten Türkçe olan kayıtları direkt ekle
    bekleyenler = []
    for x in uygunlar:
        cid = kayit_kimligi(x)
        if cid in mevcut_tr:
            continue
        if x.get("dil") == "tr":
            kopya = dict(x)
            kopya["_id"] = cid
            mevcut_tr[cid] = kopya
        else:
            bekleyenler.append((cid, x))

    if limit > 0:
        bekleyenler = bekleyenler[:limit]

    kar = sum(len(x["ariza"]) + len(x["risk"]) + len(x["kesin_cozum"]) for _, x in bekleyenler)
    print(
        f"\n[TR-RECALL] Ham: {len(ham)} -> Türkiye'ye uygun ({min_yil}+): {len(uygunlar)} "
        f"| Tamamlanan: {len(mevcut_tr)} | Çevrilecek: {len(bekleyenler)} (~{kar // 4:,} token) | Paket: {batch_size}"
    )
    if dry_run or not bekleyenler:
        print("  [Dry-run veya tüm uygun kayıtlar zaten Türkçe!]")
        return

    sistem = (
        "Sen 30 yıllık deneyime sahip uzman bir Türk oto ustası ve teknik editörsün.\n"
        f"{OTOMOTIV_SOZLUGU}\n\n"
        "Sana araç arıza/geri çağırma kayıtlarından oluşan bir JSON listesi verilecek. Her kayıt şu alanlara sahip:\n"
        "  id, marka, model, yil, ariza, risk, kesin_cozum\n"
        "Görevin: Amerikan NHTSA/FMVSS/hukuki tarih-duyuru bürokrasisini sadeleştirip her kaydı "
        "doğal, akıcı, hatasız Türkiye otomotiv sanayi Türkçesine çevirmek.\n"
        "- 'SATICILAR' veya 'FMVSS 208 gerekliliklerine uymuyor' gibi bozuk/bürokratik ifadeleri kullanma; "
        "bunun yerine 'Yetkili servisler...' ve doğrudan teknik arıza/risk/çözüm yaz.\n"
        "- Çıktıyı MUTLAKA şu JSON listesi formatında döndür:\n"
        "[{\"id\": \"...\", \"ariza\": \"...\", \"risk\": \"...\", \"kesin_cozum\": \"...\"}]"
    )

    bekleme = max(0.2, 60.0 / max(1, rpm))
    toplam_paket = (len(bekleyenler) + batch_size - 1) // batch_size

    for p_no in range(toplam_paket):
        dilim = bekleyenler[p_no * batch_size : (p_no + 1) * batch_size]
        girdi = [
            {
                "id": cid,
                "marka": x["arac"]["marka"],
                "model": x["arac"]["model"],
                "yil": x["arac"]["yil"],
                "ariza": x["ariza"],
                "risk": x["risk"],
                "kesin_cozum": x["kesin_cozum"],
            }
            for cid, x in dilim
        ]

        t0 = time.time()
        sonuc = gemini_json_cagir(api_key, model, sistem, json.dumps(girdi, ensure_ascii=False))
        sonuc_map = {str(item.get("id")): item for item in (sonuc if isinstance(sonuc, list) else []) if isinstance(item, dict)}

        yazilan = 0
        for cid, x in dilim:
            cev = sonuc_map.get(cid)
            if cev and cev.get("ariza") and cev.get("kesin_cozum"):
                mevcut_tr[cid] = {
                    "_id": cid,
                    "arac": x["arac"],
                    "sistem": x["sistem"],
                    "ariza": str(cev["ariza"]).strip(),
                    "risk": str(cev.get("risk") or x["risk"]).strip(),
                    "kesin_cozum": str(cev["kesin_cozum"]).strip(),
                    "dil": "tr",
                    "kaynak": "nhtsa_tr_gemini",
                }
                yazilan += 1

        # Her paket sonrası diske kaydet (kesilse bile kaldığı yerden devam eder!)
        with open(SORUNLAR_TR_YOLU, "w", encoding="utf-8") as f:
            json.dump(list(mevcut_tr.values()), f, ensure_ascii=False, indent=2)

        print(f"  [Recall Paket {p_no + 1}/{toplam_paket}] {yazilan}/{len(dilim)} kayıt çevrildi (Toplam TR: {len(mevcut_tr)}).")
        if p_no + 1 < toplam_paket:
            gecen = time.time() - t0
            if gecen < bekleme:
                time.sleep(bekleme - gecen)


def main():
    parser = argparse.ArgumentParser(
        description="Araç Ustası AI — Gemini API ile Türkiye Otomotiv Türkçesine Çeviri (Kaldığı Yerden Devam)"
    )
    parser.add_argument("--hedef", choices=["obd", "recall", "hepsi"], default="hepsi")
    parser.add_argument("--model", default="gemini-2.5-flash", help="Gemini model adı (varsayılan: gemini-2.5-flash)")
    parser.add_argument("--api-key", default="", help="Gemini API anahtarı (boşsa GEMINI_API_KEY ortam değişkeni veya güvenli giriş)")
    parser.add_argument("--rpm", type=int, default=12, help="Dakikada en fazla istek (Ücretsiz katman: 10-12, Ücretli: 60)")
    parser.add_argument("--obd-batch", type=int, default=40)
    parser.add_argument("--recall-batch", type=int, default=12)
    parser.add_argument("--min-yil", type=int, default=2005)
    parser.add_argument("--limit", type=int, default=0, help="Test için yalnızca ilk N kaydı çevir (0 = hepsi)")
    parser.add_argument("--dry-run", action="store_true", help="API çağırmadan yalnızca filtrelenmiş sayıları ve paketleri gösterir")
    args = parser.parse_args()

    api_key = args.api_key or os.environ.get("GEMINI_API_KEY", "").strip()
    if not args.dry_run and not api_key:
        api_key = getpass("Gemini API Anahtarı (AIza...): ").strip()
        if not api_key:
            print("Hata: GEMINI_API_KEY gerekli!")
            sys.exit(1)

    if args.hedef in ("obd", "hepsi"):
        obd_cevir(api_key, args.model, batch_size=args.obd_batch, rpm=args.rpm, limit=args.limit, dry_run=args.dry_run)
    if args.hedef in ("recall", "hepsi"):
        recall_cevir(
            api_key,
            args.model,
            batch_size=args.recall_batch,
            rpm=args.rpm,
            limit=args.limit,
            min_yil=args.min_yil,
            dry_run=args.dry_run,
        )

    if not args.dry_run:
        print("\nTamamlandı! Yeni Türkçe verileri eğitim setine işlemek için:")
        print("  python3 scripts/egitim_seti_olustur.py")


if __name__ == "__main__":
    main()
