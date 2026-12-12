# Araç Ustası AI — Otomotiv Teşhis, OBD-II ve Motor Veri Seti

**Araç Ustası AI**, binek otomobiller için arıza teşhisi, OBD-II arıza kodu analizi, araç–yakıt–OBD uyumluluk doğrulaması ve motor teknik veri sorgulaması yapabilen yapay zeka modellerini (LLM Fine-Tuning + RAG) eğitmek amacıyla hazırlanmış temizlenmiş ve yapılandırılmış bir otomotiv veri setidir.

---

## Klasör Yapısı

```text
arac-ustasi-ai-v2/
├── README.md
├── .gitignore
├── data/
│   ├── clean/                          # Temizlenmiş 5 ana kaynak veri seti (RAG & üretim kaynağı)
│   │   ├── sorunlar_cozumler.json      # 6.726 tekil ABD/global araç arıza, risk ve çözüm kaydı
│   │   ├── avrupa_sorunlar.json        # 2.815 tekil AB (EU Safety Gate) binek/hafif ticari arıza & risk
│   │   ├── obd_tamir_prosedurleri.json # 89 OBD-II kodu için 323 adım-adım profesyonel tamir prosedürü
│   │   ├── obd_temiz_havuz.json        # 3.103 standart + üreticiye özel OBD-II kodu ve yakıt uyumu
│   │   └── engines_temiz.json          # 30.904 tekil araç-motor teknik özelliği
│   ├── raw/
│   │   ├── engines.csv                 # Ham motor teknik tablosu (yeniden üretim için)
│   │   ├── eu_safety_gate_motor_vehicles.xml  # Ham AB Safety Gate XML verisi
│   │   └── mechanicdb/                 # Hugging Face MechanicDB ham dosyaları
│   └── training/                       # Fine-tuning'e hazır ChatML JSONL veri setleri
│       ├── train.jsonl                 # 12.183 eğitim örneği (%90)
│       ├── val.jsonl                   # 1.355 doğrulama örneği (%10)
│       └── dataset_raporu.json         # Görev ve dil dağılımı raporu
├── scripts/                            # Veri temizleme, birleştirme ve doğrulama araçları
│   ├── nhtsa_cozum_temizle.py          # NHTSA geri çağırma temizleyici (binek filtre + tekilleştirme)
│   ├── eu_safety_gate_temizle.py       # EU Safety Gate XML temizleyici (Avrupa binek/hafif ticari)
│   ├── mechanicdb_temizle.py           # MechanicDB OBD-II adım-adım tamir prosedürü temizleyici
│   ├── obd_temizle.py                  # OBD-II temizleyici (yakıt uyumluluğu + modern P2xxx kodları)
│   ├── engines_temizle.py              # engines.csv temizleyici (aksan/yakıt normalizasyonu + is_turbo)
│   ├── egitim_seti_olustur.py          # 3 temiz JSON -> train.jsonl / val.jsonl üretici
│   └── veri_control.py                 # Tüm veri setleri hızlı kontrol aracı
└── notebooks/                          # Google Colab Pro (L4 24GB) notebook'ları
    ├── colab_ceviri_l4.ipynb           # vLLM + Qwen2.5-14B-AWQ ücretsiz Türkçe çeviri + train_tr/val_tr
    └── colab_egitim_l4.ipynb           # Unsloth + Qwen2.5-7B-Instruct QLoRA (bf16) eğitim + GGUF
```

---

## Veri Seti Özeti

| Dosya | Kayıt Sayısı | Boyut | Açıklama |
|---|---:|---:|---|
| `data/clean/sorunlar_cozumler.json` | 6.726 | ~5,8 MB | 2000–2026 binek araçlara filtrelenmiş, tekilleştirilmiş NHTSA arıza/risk/çözüm kayıtları + saha çözümleri |
| `data/clean/avrupa_sorunlar.json` | 2.815 | ~1,8 MB | AB Safety Gate kaynaklı Avrupa binek & hafif ticari (Peugeot, Citroen, VW, Opel, Renault, Fiat, Dacia, Skoda, Seat vb.) arıza ve risk kayıtları |
| `data/clean/obd_tamir_prosedurleri.json` | 89 (323 işlem) | ~227 KB | Hugging Face MechanicDB kaynaklı olasılık sıralı OBD-II teşhis açıklamaları, zorluk derecesi, işçilik saati ve adım adım tamir prosedürleri |
| `data/clean/obd_temiz_havuz.json` | 3.103 | ~515 KB | `generic` (911) ve `manufacturer_specific` (2.192) OBD-II kodları; doğrulanmış `fuel_compatibility` etiketleriyle (`all`, `gasoline`, `diesel`, `electric_hybrid`) |
| `data/clean/engines_temiz.json` | 30.904 | ~16,9 MB | Normalize edilmiş marka/yakıt kategorileri, `is_turbo` bilgisi ve sayısal teknik veriler (HP, Nm, cc, şanzıman, tüketim) |
| `data/training/train.jsonl` | 12.183 | ~12,7 MB | Unsloth / TRL / Axolotl / LLaMA-Factory / OpenAI uyumlu saf ChatML `messages` eğitim seti |
| `data/training/val.jsonl` | 1.355 | ~1,4 MB | Sıfır veri sızıntılı (`0` overlap) katmanlı doğrulama seti |

### Eğitim Seti Görev Dağılımı (`13.538` Toplam Örnek)

- **`ariza_cozum`** (`6.054` train / `672` val): ABD/Global araç arıza, güvenlik/mekanik risk ve teknik çözüm analizi
- **`avrupa_ariza_risk`** (`2.533` train / `282` val): Avrupa (EU Safety Gate) araç arıza, etkilenen sistem ve güvenlik riski değerlendirmesi
- **`obd_tamir_proseduru`** (`80` train / `9` val): Olasılık sıralı, adım adım profesyonel OBD-II tamir prosedürleri (MechanicDB)
- **`motor_teknik`** (`1.620` train / `180` val): 2005+ araç-motor teknik özellikleri, yakıt tipi ve turbo bilgisi
- **`obd_tanimi`** (`1.359` train / `152` val): OBD-II kod tanımı, kapsamı (`generic` / üreticiye özel) ve yakıt uyumluluğu
- **`arac_obd_uyum`** (`540` train / `60` val): `engines_temiz.json` × `obd_temiz_havuz.json` çapraz yakıt uyumluluk doğrulaması (hem uyumlu hem uyumsuz örneklerle halüsinasyon önleme)

### Örnek ChatML Formatı (`train.jsonl` / `val.jsonl`)

```json
{
  "messages": [
    {
      "role": "system",
      "content": "Sen uzman bir otomotiv teknisyeni ve araç teşhis asistanısın..."
    },
    {
      "role": "user",
      "content": "2018 Volkswagen Golf (1.4L TSI) aracında P2002 arıza kodu göründüğü söyleniyor. Bu kod bu araçta normalde çıkabilir mi?"
    },
    {
      "role": "assistant",
      "content": "**Uyumluluk:** Hayır, uyumsuzdur.\n**Araç Yakıt Tipi:** Benzinli\n**OBD-II Kodu:** P2002 — yalnızca **Dizel** sistemlere özgüdür..."
    }
  ]
}
```

---

## Uygulanan Veri Temizliği ve Kalite Kontrolleri

- **Binek araç beyaz listesi + araç dışı temizlik:** Karavan, tır, okul otobüsü, motosiklet ve alakasız ekipman kayıtları çıkarıldı.
- **Doğru sistem sınıflandırması:** Resmi NHTSA bileşen sütunu ve kelime-sınırlı (`\b`) regex kullanılarak yanlış kategori eşleşmeleri sıfırlandı.
- **OBD yakıt uyumu doğrulaması:** Turbo/supercharger (`P0236`–`P0241`) ve O2 sensör kodlarındaki yanlış `electric_hybrid` etiketleri düzeltildi; eksik modern `P0xxx` / `P2xxx` kodları (`P0299`, `P2002`, `P0087`, `P2181`, `P2452`, `P20EE` vb.) eklendi.
- **Motor tablosu normalizasyonu:** 21 farklı yakıt yazımı 5 standart kategoriye indirildi, aksanlı marka adları (`Škoda → Skoda`, `Citroën → Citroen`) düzeltildi, `%97,8` boş olan `body_type` sütunu ve `616` tekrarlı kayıt silindi.
- **Sıfır tekrar ve sıfır sızıntı:** `train.jsonl` ve `val.jsonl` arasında `0` ortak soru, `0` şema hatası ve `0` boş içerik doğrulanmıştır.

---

## Kurulum ve Script Kullanımı

Tüm veri setlerini hızlıca doğrulamak için:

```bash
python3 scripts/veri_control.py
```

Temiz kaynak JSON'lardan `data/training/train.jsonl` ve `data/training/val.jsonl` dosyalarını yeniden üretmek için:

```bash
python3 scripts/egitim_seti_olustur.py
```

`data/raw/engines.csv` dosyasından `data/clean/engines_temiz.json` dosyasını yeniden üretmek için:

```bash
python3 scripts/engines_temizle.py
```

---

## Google Colab Pro (L4 24 GB) ile Türkçe Çeviri ve Fine-Tuning

1. **%100 Türkçe Veri Seti Üretimi (İsteğe Bağlı ama Önerilen):**
   - `notebooks/colab_ceviri_l4.ipynb` dosyasını Colab Pro **L4 GPU** ile açın.
   - Google Drive'da `arac-ustasi-ai/` klasörüne `data/clean/` içindeki 3 JSON dosyasını yükleyin (veya bu repoyu Colab içine `git clone` edin).
   - Notebook, **vLLM + Qwen2.5-14B-Instruct-AWQ** ile otomotiv terim sözlüğüne sadık kalarak tüm kayıtları Türkçeye çevirir ve Drive'a doğrudan `train_tr.jsonl` + `val_tr.jsonl` üretir.

2. **Model Eğitimi (`Qwen2.5-7B-Instruct` QLoRA):**
   - `notebooks/colab_egitim_l4.ipynb` dosyasını Colab Pro **L4 GPU** ile açıp çalıştırın.
   - Önce `train_tr.jsonl` / `val_tr.jsonl`, yoksa `data/training/train.jsonl` / `val.jsonl` dosyalarını otomatik algılar.
   - Native `bf16`, `max_seq_length=1024`, `train_on_responses_only` ve Google Drive otomatik checkpoint desteği ile ~25–35 dakikada eğitimi tamamlar; sonunda hem **LoRA adapter** hem de Ollama/LM Studio için **`q4_k_m` GGUF** çıktısı verir.

---

## Notlar

- Ham NHTSA düz metin dosyaları (`FLAT_CMPL.txt`, `FLAT_RCL_*.txt`) GitHub'ın 100 MB dosya limitini aştığı için `.gitignore` ile hariç tutulmuştur; bu dosyalardan elde edilen temizlenmiş ve tekilleştirilmiş çıktı doğrudan `data/clean/sorunlar_cozumler.json` içinde yer alır.
