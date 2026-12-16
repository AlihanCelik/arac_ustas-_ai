import argparse
import array
import json
import math
import os
import sys
import urllib.error
import urllib.request

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
CLEAN_DIR = os.path.join(ROOT_DIR, "data", "clean")

INDEKS_BIN_YOLU = os.path.join(CLEAN_DIR, "vektor_indeks.bin")
INDEKS_META_YOLU = os.path.join(CLEAN_DIR, "vektor_meta.json")


def l2_normalize(vek):
    norm = math.sqrt(sum(x * x for x in vek))
    if norm <= 1e-12:
        return [0.0] * len(vek)
    inv = 1.0 / norm
    return [x * inv for x in vek]


def embed_metinler(
    metinler,
    provider=None,
    model=None,
    ollama_url=None,
    api_key=None,
    base_url=None,
    timeout=120,
):
    """
    Sağlayıcıdan bağımsız (Ollama / OpenAI / Gemini) embedding çağrısı.
    Dönüş: L2-normalize edilmiş float listeleri.
    """
    provider = (provider or os.environ.get("EMBED_PROVIDER", "ollama")).strip().lower()

    if provider == "ollama":
        url = (ollama_url or os.environ.get("OLLAMA_URL", "http://localhost:11434")).rstrip("/")
        mdl = model or os.environ.get("EMBED_MODEL", "bge-m3")
        payload = json.dumps({"model": mdl, "input": metinler}).encode("utf-8")
        req = urllib.request.Request(
            f"{url}/api/embed",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            veri = json.loads(resp.read().decode("utf-8"))
        vektorler = veri.get("embeddings")
        if not vektorler and "embedding" in veri:
            vektorler = [veri["embedding"]]
        if not vektorler or len(vektorler) != len(metinler):
            raise RuntimeError("Ollama /api/embed beklenmeyen yanıt döndürdü.")
        return [l2_normalize(v) for v in vektorler]

    if provider == "openai":
        key = api_key or os.environ.get("OPENAI_API_KEY", "").strip()
        if not key:
            raise RuntimeError("OPENAI_API_KEY ortam değişkeni gerekli.")
        burl = (base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        mdl = model or os.environ.get("EMBED_MODEL", "text-embedding-3-small")
        payload = json.dumps({"model": mdl, "input": metinler}).encode("utf-8")
        req = urllib.request.Request(
            f"{burl}/embeddings",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            veri = json.loads(resp.read().decode("utf-8"))
        sirali = sorted(veri["data"], key=lambda x: x["index"])
        return [l2_normalize(x["embedding"]) for x in sirali]

    if provider == "gemini":
        key = api_key or os.environ.get("GEMINI_API_KEY", "").strip()
        if not key:
            raise RuntimeError("GEMINI_API_KEY ortam değişkeni gerekli.")
        mdl = model or os.environ.get("EMBED_MODEL", "gemini-embedding-001")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:batchEmbedContents?key={key}"
        istekler = [
            {"model": f"models/{mdl}", "content": {"parts": [{"text": m}]}}
            for m in metinler
        ]
        payload = json.dumps({"requests": istekler}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            veri = json.loads(resp.read().decode("utf-8"))
        return [l2_normalize(e["values"]) for e in veri["embeddings"]]

    raise ValueError(f"Desteklenmeyen EMBED_PROVIDER: {provider} (ollama | openai | gemini)")


class VektorIndeks:
    """Saf Python stdlib float32 ikili vektör deposu (varsa NumPy ile hızlanır)."""

    def __init__(self, clean_dir=CLEAN_DIR):
        self.clean_dir = clean_dir
        self.meta_yol = os.path.join(clean_dir, "vektor_meta.json")
        self.bin_yol = os.path.join(clean_dir, "vektor_indeks.bin")
        self.hazir = False
        self.dim = 0
        self.provider = "ollama"
        self.model = "bge-m3"
        self.bolumler = {}
        self._duz_vektorler = None
        self._np_matris = None
        self._yukle()

    def _yukle(self):
        if not (os.path.exists(self.meta_yol) and os.path.exists(self.bin_yol)):
            return
        try:
            with open(self.meta_yol, "r", encoding="utf-8") as f:
                meta = json.load(f)
            self.dim = int(meta["dim"])
            self.provider = meta.get("provider", "ollama")
            self.model = meta.get("model", "bge-m3")
            self.bolumler = meta["bolumler"]
            toplam = int(meta["toplam_kayit"])

            arr = array.array("f")
            with open(self.bin_yol, "rb") as f:
                arr.frombytes(f.read())
            if len(arr) != toplam * self.dim:
                return

            try:
                import numpy as np  # Opsiyonel hızlandırma

                self._np_matris = np.frombuffer(arr, dtype=np.float32).reshape(toplam, self.dim)
            except Exception:
                self._duz_vektorler = arr

            self.hazir = True
        except Exception:
            self.hazir = False

    def sorgu_vektorle(self, metin, ollama_url="http://localhost:11434"):
        if not self.hazir:
            return None
        try:
            veks = embed_metinler(
                [metin],
                provider=self.provider,
                model=self.model,
                ollama_url=ollama_url,
                timeout=15,
            )
            q = veks[0]
            if len(q) != self.dim:
                return None
            return q
        except Exception:
            return None

    def benzerlikler(self, bolum_adi, sorgu_vek, alt_indeksler=None):
        """
        İlgili bölüm (vaka | motor_ailesi | recall) için {yerel_idx: kosinüs_skoru} döndürür.
        alt_indeksler verilirse yalnızca o kayıtlar hesaplanır (çok hızlı).
        """
        if not self.hazir or sorgu_vek is None or bolum_adi not in self.bolumler:
            return {}
        bilgi = self.bolumler[bolum_adi]
        bas = bilgi["baslangic"]
        adet = bilgi["adet"]
        hedefler = range(adet) if alt_indeksler is None else alt_indeksler

        if self._np_matris is not None:
            import numpy as np

            q_np = np.asarray(sorgu_vek, dtype=np.float32)
            if alt_indeksler is None:
                skorlar = self._np_matris[bas : bas + adet] @ q_np
                return {i: float(skorlar[i]) for i in range(adet)}
            idx_list = [i for i in alt_indeksler if 0 <= i < adet]
            if not idx_list:
                return {}
            glob_idx = [bas + i for i in idx_list]
            skorlar = self._np_matris[glob_idx] @ q_np
            return {idx_list[k]: float(skorlar[k]) for k in range(len(idx_list))}

        # Saf Python stdlib fallback
        d = self.dim
        buf = self._duz_vektorler
        sonuc = {}
        for i in hedefler:
            if 0 <= i < adet:
                off = (bas + i) * d
                sonuc[i] = sum(buf[off + j] * sorgu_vek[j] for j in range(d))
        return sonuc


def indeks_olustur(
    clean_dir=CLEAN_DIR,
    provider="ollama",
    model=None,
    ollama_url="http://localhost:11434",
    batch_size=32,
):
    with open(os.path.join(clean_dir, "tr_sanayi_uzman.json"), "r", encoding="utf-8") as f:
        tr_uzman = json.load(f)
    with open(os.path.join(clean_dir, "sorunlar_cozumler_tr.json"), "r", encoding="utf-8") as f:
        recalls = json.load(f)

    # 1. Türkiye sanayi vakaları (74)
    vaka_metinleri = []
    for v in tr_uzman.get("sanayi_vakalari", []):
        vaka_metinleri.append(
            f"{v['kategori']}. {v['teshis_ozeti']} "
            f"Sorular: {' '.join(v['sorular'])} "
            f"Nedenler: {' '.join(v['olasi_nedenler'])} "
            f"OBD: {' '.join(v.get('obd_kodlari', []))}"
        )

    # 2. Ortak motor aileleri (20)
    motor_metinleri = []
    for m in tr_uzman.get("motor_aileleri", []):
        motor_metinleri.append(
            f"{m['kod']} ({m['yakit']}). "
            f"Araçlar: {', '.join(m['kullanan_araclar'])}. "
            f"Kronikler: {' '.join(m['kronik_noktalar'])}"
        )

    # 3. Türkiye-filtreli Türkçe servis bültenleri (3.243)
    recall_metinleri = []
    for r in recalls:
        a = r["arac"]
        recall_metinleri.append(
            f"{a['yil']} {a['marka']} {a['model']} ({r['sistem']}): "
            f"{r['ariza'][:350]} Risk: {r.get('risk', '')[:180]}"
        )

    tum_metinler = vaka_metinleri + motor_metinleri + recall_metinleri
    bolumler = {
        "vaka": {"baslangic": 0, "adet": len(vaka_metinleri)},
        "motor_ailesi": {"baslangic": len(vaka_metinleri), "adet": len(motor_metinleri)},
        "recall": {"baslangic": len(vaka_metinleri) + len(motor_metinleri), "adet": len(recall_metinleri)},
    }

    secilen_model = model or (
        "bge-m3" if provider == "ollama"
        else ("text-embedding-3-small" if provider == "openai" else "gemini-embedding-001")
    )
    print(
        f"Hibrit Vektör İndeksi oluşturuluyor...\n"
        f"  Sağlayıcı: {provider} | Model: {secilen_model}\n"
        f"  Kayıtlar : {len(vaka_metinleri)} TR Vaka + {len(motor_metinleri)} Motor Ailesi + "
        f"{len(recall_metinleri)} TR Bülten = {len(tum_metinler)} vektör"
    )

    duz = array.array("f")
    dim = 0
    toplam_paket = (len(tum_metinler) + batch_size - 1) // batch_size

    for p_no in range(toplam_paket):
        dilim = tum_metinler[p_no * batch_size : (p_no + 1) * batch_size]
        vektorler = embed_metinler(
            dilim,
            provider=provider,
            model=secilen_model,
            ollama_url=ollama_url,
        )
        if dim == 0:
            dim = len(vektorler[0])
        for v in vektorler:
            duz.extend(v)
        if (p_no + 1) % 10 == 0 or (p_no + 1) == toplam_paket:
            print(f"  [Paket {p_no + 1}/{toplam_paket}] {(len(duz) // dim)}/{len(tum_metinler)} vektör hazır (dim={dim})")

    bin_yol = os.path.join(clean_dir, "vektor_indeks.bin")
    meta_yol = os.path.join(clean_dir, "vektor_meta.json")

    with open(bin_yol, "wb") as f:
        f.write(duz.tobytes())

    meta = {
        "provider": provider,
        "model": secilen_model,
        "dim": dim,
        "toplam_kayit": len(tum_metinler),
        "bolumler": bolumler,
    }
    with open(meta_yol, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    boyut_mb = os.path.getsize(bin_yol) / (1024 * 1024)
    print(f"\nTamamlandı! İndeks kaydedildi: {bin_yol} ({boyut_mb:.2f} MB, dim={dim})")
    print("Artık 'python3 scripts/arac_ustasi_rag.py' otomatik olarak Hibrit (Kelime + Vektör) RAG kullanacak!")


def main():
    parser = argparse.ArgumentParser(
        description="Araç Ustası AI — Hibrit Vektör RAG İndeks Oluşturucu (Ollama bge-m3 / OpenAI / Gemini)"
    )
    parser.add_argument("--provider", default=os.environ.get("EMBED_PROVIDER", "ollama"), choices=["ollama", "openai", "gemini"])
    parser.add_argument("--model", default=os.environ.get("EMBED_MODEL", ""), help="Boşsa varsayılan (ollama: bge-m3)")
    parser.add_argument("--ollama-url", default=os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()

    try:
        indeks_olustur(
            provider=args.provider,
            model=args.model or None,
            ollama_url=args.ollama_url,
            batch_size=args.batch_size,
        )
    except urllib.error.URLError as e:
        print(
            f"\n[HATA] Embedding servisine bağlanılamadı ({args.provider}): {e}\n"
            "Ollama kullanıyorsanız önce şunları çalıştırın:\n"
            "  brew services start ollama\n"
            "  ollama pull bge-m3\n"
            "  python3 scripts/vektor_indeks_olustur.py"
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
