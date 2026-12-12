<div align="center">

# Araç Ustası AI

**Otomotiv Arıza Teşhisi, OBD-II Analizi ve Araç–Motor Uzman Yapay Zekâ Sistemi**

*Fine-Tuned `Qwen2.5-7B-Instruct` + 4 Kaynaklı Doğrulanmış RAG Mimarisi*

[![Hugging Face Model](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-AlihanCelik%2Farac--ustasi--ai-FFD21E?style=for-the-badge)](https://huggingface.co/AlihanCelik/arac-ustasi-ai)
[![Base Model](https://img.shields.io/badge/Base_Model-Qwen2.5--7B--Instruct-6366F1?style=for-the-badge)](https://huggingface.co/unsloth/Qwen2.5-7B-Instruct-bnb-4bit)
[![Format](https://img.shields.io/badge/Format-GGUF_Q4__K__M_%7C_LoRA-10B981?style=for-the-badge)](https://huggingface.co/AlihanCelik/arac-ustasi-ai)
[![Open In Colab](https://img.shields.io/badge/Colab_Pro_L4-E%C4%9Fitim_Notebook-F9AB00?style=for-the-badge&logo=googlecolab&logoColor=white)](https://colab.research.google.com/github/AlihanCelik/arac_ustas-_ai/blob/main/notebooks/colab_egitim_l4.ipynb)

</div>

---

## Proje Hakkında

**Araç Ustası AI**, binek otomobiller ve hafif ticari araçlar için geliştirilmiş **hibrit (Fine-Tuned LLM + RAG)** bir otomotiv teşhis yapay zekâsıdır.

Yalnızca ezbere dayalı klasik sohbet botlarının aksine, **Araç Ustası AI**:
- **30.904** araç–motor teknik verisini,
- **3.103** doğrulanmış OBD-II arıza kodunu (`P / B / C / U`) ve yakıt uyumluluk kurallarını,
- **6.726** tekilleştirilmiş araç arıza, risk ve servis çözüm kaydını,
- **Türkiye ve Avrupa'da yaygın ortak motor ailelerini** (`K9K 1.5 dCi`, `1.3/1.6 Multijet`, `EA288 1.6 TDI + DQ200 DSG`, `1.2 PureTech`, `1.5 BlueHDi`, `LPG` vb.) ve günlük sanayi çözümlerini

tek bir çatı altında birleştirerek **halüsinasyonu en aza indiren**, yapılandırılmış ve güvenli teknik teşhis raporları üretir.

---

## Sistem Mimarisi (Fine-Tuned 7B LLM + RAG)

```mermaid
flowchart LR
    U["Kullanıcı Sorusu\n(Araç, Belirti, OBD-II Kodu)"] --> R["RAG & Sözlük Motoru\n(arac_ustasi_rag.py)"]
    subgraph KB["Doğrulanmış Bilgi Bankası (data/clean/)"]
        D1["OBD-II Havuzu\n3.103 Kod + Yakıt Uyumu"]
        D2["Motor Veritabanı\n30.904 Motor + Turbo"]
        D3["TR Sanayi Uzman\n16 Motor Ailesi · 26 Vaka"]
        D4["Servis & Geri Çağırma\n6.726 Çözümlü Kayıt"]
    end
    R <--> KB
    R -->|"Kesin Bağlam +\nYakıt-OBD Uyum Kontrolü"| M["Araç Ustası AI v1\nQwen2.5-7B-Instruct (QLoRA)\nGGUF Q4_K_M · 4.7 GB"]
    M --> O["Yapılandırılmış Usta Yanıtı\n(Acil Durum · Teşhis · Çözüm · Usta Notu)"]
```

### Temel Yetenekler
- **Sıfır Halüsinasyonlu OBD-II Analizi:** `P0299`, `P2002`, `P17BF`, `P0420` gibi arıza kodlarının kesin SAE/ISO tanımını, kapsamını (`generic` / üreticiye özel) ve adım adım kontrol sırasını verir.
- **Otomatik Araç–Yakıt–OBD Uyum Kontrolü:** Örneğin benzinli bir `VW Golf 1.4 TSI` aracında dizel partikül filtresi kodu (`P2002`) girildiğinde anında **yakıt–kod uyumsuzluğu uyarısı** verir.
- **Ortak Motor Ailesi & Çapraz Platform Teşhisi:** `Mercedes-Benz A180d (OM607) ↔ Renault K9K 1.5 dCi`, `Opel 1.3 CDTI ↔ Fiat 1.3 Multijet`, `Skoda/Seat/Audi ↔ VW EA288 + DQ200 DSG` gibi ortak motorları tanıyarak kronik noktalara göre değerlendirme yapar.
- **Türkiye Sanayi Pratiği & Takip Soruları:** DPF/yağa mazot karışması, AdBlue geri sayımı, DSG/EDC/PowerShift, ıslak triger kayışı (`1.2 PureTech`), LPG sabah geç çalışma testi ve eksik bilgi verildiğinde kullanıcıya doğru takip sorularını sorma yeteneği.

---

## Model ve Eğitim Sonuçları (`v1`)

Eğitilmiş model ağırlıkları (**LoRA adapter** ve **GGUF `Q4_K_M`**) Hugging Face üzerinde yayındadır:

> **Hugging Face Model Sayfası:** [https://huggingface.co/AlihanCelik/arac-ustasi-ai](https://huggingface.co/AlihanCelik/arac-ustasi-ai)

| Parametre / Metrik | Değer |
|---|---|
| **Taban Model** | `unsloth/Qwen2.5-7B-Instruct-bnb-4bit` |
| **Yöntem & Donanım** | QLoRA (`r=16`, `alpha=16`, `%0,53` eğitilebilir parametre) · NVIDIA L4 24GB (`bf16`) |
| **Eğitim Seti** | `9.668` eğitim / `1.077` doğrulama (`0` tekrar, grup-bazlı `0` sızıntı) |
| **Kayıp Hesabı** | `train_on_responses_only` (yalnızca asistan yanıtları) · `2 Epoch` (`1.210` adım) |
| **Final Training Loss** | `0.4052` |
| **En İyi Validation Loss** | **`0.4928`** (`checkpoint-1200` — sıfır aşırı öğrenme) |
| **Çıktı Formatları** | `Qwen2.5-7B-Instruct.Q4_K_M.gguf` (`4,7 GB`) + LoRA Adapter (`~160 MB`) |

<details>
<summary>Eğitim Loss İlerleme Tablosunu Gör (Step 200 → 1210)</summary>

| Step | Training Loss | Validation Loss |
|---:|---:|---:|
| 200 | 0.5671 | 0.5779 |
| 400 | 0.5561 | 0.5342 |
| 600 | 0.5283 | 0.5097 |
| 800 | 0.4375 | 0.5046 |
| 1000 | 0.4117 | 0.4962 |
| **1200** | **0.4052** | **0.4928** *(En İyi)* |
| 1210 | 0.4052 | 0.4929 |

</details>

---

## Hızlı Başlangıç (Lokal Kullanım — Ollama + RAG)

### 1. Repoyu Klonlayın
```bash
git clone https://github.com/AlihanCelik/arac_ustas-_ai.git
cd arac_ustas-_ai
```

### 2. Modeli Hugging Face'ten Ollama'ya Çekin
```bash
ollama pull hf.co/AlihanCelik/arac-ustasi-ai:Q4_K_M
```

### 3. RAG Destekli Araç Ustası AI'yı Başlatın
```bash
# İnteraktif sohbet modu
python3 scripts/arac_ustasi_rag.py

# 4 hazır senaryo ile otomatik doğrulama testi
python3 scripts/arac_ustasi_rag.py --test
```

---

## Veri Seti ve Bilgi Bankası

| Dosya | Kapsam | Boyut | Rol |
|---|---:|---:|---|
| [`data/clean/sorunlar_cozumler.json`](data/clean/sorunlar_cozumler.json) | `6.726` tekil kayıt | ~5,8 MB | 2000–2026 binek araç arıza, risk ve teknik çözüm kayıtları |
| [`data/clean/tr_sanayi_uzman.json`](data/clean/tr_sanayi_uzman.json) | `16` motor · `26` vaka · `8` diyalog | ~69 KB | %100 Türkçe ortak motor aileleri, sanayi çözümleri ve takip soruları |
| [`data/clean/obd_temiz_havuz.json`](data/clean/obd_temiz_havuz.json) | `3.103` OBD-II kodu | ~515 KB | `generic` (`911`) & üreticiye özel (`2.192`) kodlar + yakıt uyumu |
| [`data/clean/engines_temiz.json`](data/clean/engines_temiz.json) | `30.904` motor | ~16,9 MB | Normalize yakıt kategorisi, `is_turbo`, güç/tork ve şanzıman verileri |
| [`data/training/train.jsonl`](data/training/train.jsonl) & [`val.jsonl`](data/training/val.jsonl) | `9.668` / `1.077` örnek | ~10,8 MB | Saf ChatML `messages` formatında fine-tuning veri seti |

---

## Proje Yapısı

```text
arac_ustas-_ai/
├── README.md
├── .gitignore
├── data/
│   ├── clean/                          # Temizlenmiş 4 ana bilgi bankası (RAG + eğitim kaynağı)
│   │   ├── sorunlar_cozumler.json
│   │   ├── tr_sanayi_uzman.json
│   │   ├── obd_temiz_havuz.json
│   │   └── engines_temiz.json
│   ├── raw/
│   │   └── engines.csv
│   └── training/                       # ChatML JSONL eğitim & doğrulama setleri
│       ├── train.jsonl
│       ├── val.jsonl
│       └── dataset_raporu.json
├── scripts/                            # Veri işleme, doğrulama ve RAG motoru
│   ├── arac_ustasi_rag.py              # 4 kaynaklı RAG + Ollama sohbet/test motoru
│   ├── egitim_seti_olustur.py          # Grup-bazlı sıfır sızıntılı train/val üretici
│   ├── nhtsa_cozum_temizle.py          # Binek araç filtreli NHTSA temizleyici
│   ├── obd_temizle.py                  # OBD-II yakıt uyumu ve kod tipi temizleyici
│   ├── engines_temizle.py              # Motor tablosu normalizasyon scripti
│   └── veri_control.py                 # Veri seti hızlı doğrulama aracı
└── notebooks/                          # Google Colab (A100 / L4 / T4 otomatik uyumlu)
    ├── colab_egitim_l4.ipynb           # Unsloth QLoRA eğitim + Hugging Face push
    └── colab_ceviri_l4.ipynb           # İsteğe bağlı vLLM batch çeviri notebook'u
```

### Veri Setini Genişletme ve Yeniden Üretme
`data/clean/tr_sanayi_uzman.json` dosyasına yeni sanayi vakaları veya ortak motor aileleri ekledikten sonra tek komutla eğitim setini yenileyebilirsiniz:

```bash
python3 scripts/egitim_seti_olustur.py
python3 scripts/veri_control.py
```

---

## Yol Haritası (Roadmap)

- [x] **Faz 1 — Otomotiv Teşhis Beyni (`v1`):** Veri temizleme, `Qwen2.5-7B` QLoRA fine-tuning, 4 kaynaklı RAG motoru ve Hugging Face GGUF/LoRA yayını
- [ ] **Faz 2 — Mobil Uygulama Sunucu API'si:** `FastAPI` REST API + anlamsal vektör RAG + mobil (iOS/Android) entegrasyonu
- [ ] **Faz 3 — Görüntüden Kaporta Ön Ekspertiz:** Fotoğraftan göçük, çizik ve panel hasarı tespiti (`YOLO11` / Vision modülü)
- [ ] **Faz 4 — Sesten Motor Arızası Tespiti:** Rölanti, triger zinciri, enjektör ve rulman ses analizi (`Spektrogram / Audio` modülü)

---

## Yasal & Güvenlik Notu

> Bu yapay zeka sistemi bilgilendirme ve ön teşhis desteği amaçlıdır. Özellikle **fren, direksiyon, airbag, hararet, yağ basıncı ve yüksek voltaj (EV)** gibi hayati güvenlik içeren arızalarda mutlaka yetkili servis veya uzman bir oto teknisyeninin fiziksel kontrolü esas alınmalıdır.

<div align="center">
  <br>
  <a href="https://huggingface.co/AlihanCelik/arac-ustasi-ai"><strong>🤗 Hugging Face Model</strong></a> ·
  <a href="https://github.com/AlihanCelik/arac_ustas-_ai"><strong>GitHub Deposu</strong></a>
</div>
