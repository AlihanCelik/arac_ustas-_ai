<div align="center">

# Araç Ustası AI

**Otomotiv Arıza Teşhisi, OBD-II Analizi ve Araç–Motor Uzman Yapay Zekâ Sistemi**

*Fine-Tuned `Qwen2.5-7B-Instruct` + 4 Kaynaklı Doğrulanmış RAG Mimarisi*

<br>

[![Hugging Face Model](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-AlihanCelik%2Farac--ustasi--ai-FFD21E?style=for-the-badge)](https://huggingface.co/AlihanCelik/arac-ustasi-ai)
[![Base Model](https://img.shields.io/badge/Base_Model-Qwen2.5--7B--Instruct-6366F1?style=for-the-badge)](https://huggingface.co/unsloth/Qwen2.5-7B-Instruct-bnb-4bit)
[![Format](https://img.shields.io/badge/Format-GGUF_Q4__K__M_%7C_LoRA-10B981?style=for-the-badge)](https://huggingface.co/AlihanCelik/arac-ustasi-ai)
[![Open In Colab](https://img.shields.io/badge/Colab_Pro_L4-E%C4%9Fitim_Notebook-F9AB00?style=for-the-badge&logo=googlecolab&logoColor=white)](https://colab.research.google.com/github/AlihanCelik/arac_ustasi_ai/blob/main/notebooks/colab_egitim_l4.ipynb)

<br>

![](https://img.shields.io/badge/v2_Val_Loss-0.1607-10B981?style=flat-square)
![](https://img.shields.io/badge/8%2F8_Canlı_Test-Geçti-22C55E?style=flat-square)
![](https://img.shields.io/badge/Motor_Verisi-30.904-0EA5E9?style=flat-square)
![](https://img.shields.io/badge/OBD--II_Kodu-3.105_(%25100_TR)-F59E0B?style=flat-square)
![](https://img.shields.io/badge/TR_Servis_Bülteni-3.243_(%25100_TR)-8B5CF6?style=flat-square)
![](https://img.shields.io/badge/v3_Eğitim_Seti-2.517_(%25100_TR_RAG)-EC4899?style=flat-square)
![](https://img.shields.io/badge/Veri_Sızıntısı-0%25-22C55E?style=flat-square)

</div>

---

## Proje Hakkında

**Araç Ustası AI**, binek otomobiller ve hafif ticari araçlar için geliştirilmiş **hibrit (Fine-Tuned LLM + RAG)** bir otomotiv teşhis yapay zekâsıdır.

Yalnızca ezbere dayalı klasik sohbet botlarının aksine; doğrulanmış OBD-II kod havuzunu, 30 binin üzerindeki araç–motor teknik verisini, Türkiye/Avrupa ortak motor ailelerini (`K9K 1.5 dCi`, `1.3/1.6 Multijet`, `EA288 + DQ200 DSG`, `1.2 PureTech`, `1.5 BlueHDi`, `LPG`) ve çözümlü servis kayıtlarını tek bir çatı altında birleştirerek **halüsinasyonu en aza indiren**, yapılandırılmış ve güvenli teknik teşhis raporları üretir.

---

## Sistem Mimarisi (Fine-Tuned 7B LLM + RAG)

```mermaid
flowchart LR
    U["Kullanıcı Sorusu\nAraç · Belirti · OBD-II"] --> R["RAG & Sözlük Motoru\narac_ustasi_rag.py"]

    subgraph KB["Doğrulanmış Bilgi Bankası (data/clean/)"]
        direction TB
        D1["OBD-II Havuzu\n3.105 Kod (%100 TR + SAE)"]
        D2["Motor Veritabanı\n30.904 Motor (1909-2026)"]
        D3["TR Sanayi Uzman\n20 Motor Ailesi · 74 Vaka"]
        D4["TR Servis & Geri Çağırma\n3.243 TR (%100 Çevrildi)"]
    end

    R <--> KB
    R -->|"Kesin Bağlam +\nYakıt-OBD Uyum Kontrolü"| M["Araç Ustası AI v2\nQwen2.5-7B-Instruct QLoRA\nGGUF Q4_K_M · 4.68 GB"]
    M --> O["Yapılandırılmış Usta Yanıtı\nAcil Durum · Teşhis · Çözüm · Usta Notu"]

    classDef userNode fill:#1E3A8A,stroke:#60A5FA,stroke-width:2px,color:#FFFFFF
    classDef ragNode fill:#065F46,stroke:#34D399,stroke-width:2px,color:#FFFFFF
    classDef llmNode fill:#4C1D95,stroke:#A78BFA,stroke-width:2.5px,color:#FFFFFF
    classDef outNode fill:#0F766E,stroke:#2DD4BF,stroke-width:2px,color:#FFFFFF
    classDef db1 fill:#92400E,stroke:#FBBF24,stroke-width:1.5px,color:#FFFFFF
    classDef db2 fill:#075985,stroke:#38BDF8,stroke-width:1.5px,color:#FFFFFF
    classDef db3 fill:#9D174D,stroke:#F472B6,stroke-width:1.5px,color:#FFFFFF
    classDef db4 fill:#5B21B6,stroke:#C084FC,stroke-width:1.5px,color:#FFFFFF

    class U userNode
    class R ragNode
    class M llmNode
    class O outNode
    class D1 db1
    class D2 db2
    class D3 db3
    class D4 db4
```

### Öne Çıkan Yetenekler

| Yetenek | Katman | Ne Yapar? |
|---|---|---|
| **OBD-II Kesin Teşhis** | ![](https://img.shields.io/badge/RAG_Lookup-F59E0B?style=flat-square) | `P0299`, `P2002`, `P17BF`, `P0420` gibi 3.105 kodun kesin SAE/ISO tanımını sıfır halüsinasyonla getirir |
| **Yakıt–OBD Çapraz Kontrol** | ![](https://img.shields.io/badge/Otomatik_Doğrulama-EF4444?style=flat-square) | Benzinli araçta dizel kodu (`1.4 TSI + P2002`) girildiğinde anında **kritik uyumsuzluk uyarısı** verir |
| **Ortak Motor Ailesi Eşleme** | ![](https://img.shields.io/badge/TR_%2F_EU_Platform-EC4899?style=flat-square) | `Mercedes A180d ↔ Renault K9K`, `Opel CDTI ↔ Fiat Multijet`, `Skoda/Seat ↔ VW DSG` eşleşmelerini tanır |
| **Usta Üslubu & Takip Sorusu** | ![](https://img.shields.io/badge/Fine--Tuned_7B-6366F1?style=flat-square) | Eksik bilgili sorularda (*"arabam titriyor"*) rastgele parça önermek yerine doğru soruları sorup daraltır |

---

## Model ve Eğitim Sonuçları (`v2 — %100 Türkçe RAG-Grounded`)

> [!TIP]
> Eğitilmiş **v2 LoRA adapter** ve **GGUF `Q4_K_M` (`4,68 GB`)** ağırlıkları doğrudan Hugging Face üzerinde yayındadır: **[huggingface.co/AlihanCelik/arac-ustasi-ai](https://huggingface.co/AlihanCelik/arac-ustasi-ai)**

| Kategori | Parametre | Değer |
|---|---|---|
| **Model** | Taban Model | `unsloth/Qwen2.5-7B-Instruct-bnb-4bit` |
| **Fine-Tuning** | Yöntem & Donanım | ![](https://img.shields.io/badge/QLoRA_r%3D16-6366F1?style=flat-square) ![](https://img.shields.io/badge/NVIDIA_L4_24GB-76B900?style=flat-square) ![](https://img.shields.io/badge/bf16-0EA5E9?style=flat-square) ![](https://img.shields.io/badge/2048_Context-8B5CF6?style=flat-square) |
| **Strateji** | Hiperparametreler | `train_on_responses_only` · `3 Epoch` (`246` step) · Nazik `lr=5e-5` (`cosine`) |
| **Veri Bölünmesi** | Train / Val | `1.303` eğitim / `150` doğrulama (%100 Türkçe RAG-bağlamlı) ![](https://img.shields.io/badge/0_Tekrar-22C55E?style=flat-square) ![](https://img.shields.io/badge/0_Sızıntı-22C55E?style=flat-square) |
| **Performans** | v1 → v2 Sıçrama | Val Loss: `0.4928` (`v1`) → ![](https://img.shields.io/badge/0.1607_(v2)-10B981?style=flat-square) · Canlı Test: ![](https://img.shields.io/badge/8%2F8_Başarılı-22C55E?style=flat-square) |
| **Dağıtım** | Çıktı Dosyaları | `Qwen2.5-7B-Instruct.Q4_K_M.gguf` (`4,68 GB`) + LoRA Adapter (`~160 MB`) |

<details>
<summary><strong>v2 Eğitim Loss İlerlemesi ve 8/8 Canlı Doğrulama Özeti</strong></summary>

<br>

| Step | Training Loss | Validation Loss | İlerleme | Durum |
|---:|---:|---:|---|---|
| 40 | `0.5872` | `0.3619` | `████░░░░░░` | ![](https://img.shields.io/badge/Hızlı_Uyum-0EA5E9?style=flat-square) |
| 80 | `0.1558` | `0.1801` | `███████░░░` | ![](https://img.shields.io/badge/Epoch_1.0-6366F1?style=flat-square) |
| 120 | `0.1835` | `0.1652` | `█████████░` | ![](https://img.shields.io/badge/İyileşiyor-10B981?style=flat-square) |
| **160** | **`0.0679`** | **`0.1607`** | `██████████` | ![](https://img.shields.io/badge/EN_İYİ_SKOR-22C55E?style=flat-square) |

**Ollama + RAG 8 Senaryoluk Canlı Doğrulama (`8/8`):**
- `Golf 1.4 TSI + P2002` → Benzinli motorda dizel kodu reddedildi, yanlış DPF temizliği önlendi ✅
- `Mercedes-Benz A180d 1.5 dizel` → `Renault K9K 1.5 dCi` kronikleri ve `RN0720/RN17` yağı eşleştirildi ✅
- `Fiat Egea 1.4 Fire LPG` → 1 gecelik LPG vana testi, köpük testi ve LTFT/AFR sırası verildi ✅
- `Peugeot 2008 1.2 PureTech (yağ basıncı + sert fren)` → **Kırmızı / Yola Devam: Hayır**, çekici + karter süzgeci uyarısı ✅
- `Citroen C5 Aircross 1.5 BlueHDi (P20E8)` → 4–6 bar basınç testi, kristal temizliği ve SCR resetleme ✅
- `Skoda Octavia 1.6 TDI DSG (P17BF)` → **Kırmızı / Yola Devam: Hayır**, 42–60 bar + güçlendirilmiş çelik tüp kiti ✅
- `"Arabam titriyor neyi var?"` → Sıfır uydurma OBD kodu, 3 net usta takip sorusu ✅
- `Hyundai Tucson manuel debriyaj` → **Kırmızı / Yola Devam: Hayır**, üst/alt hidrolik merkez kontrolü ve DOT4 hava alma ✅

</details>

---

## Hızlı Başlangıç (Lokal Çalıştırma — Ollama + RAG)

```bash
# 1. Repoyu klonlayın
git clone https://github.com/AlihanCelik/arac_ustasi_ai.git
cd arac_ustasi_ai

# 2. Eğitilmiş 7B GGUF modelini Hugging Face'ten Ollama'ya çekin
ollama pull hf.co/AlihanCelik/arac-ustasi-ai:Q4_K_M

# 3. RAG destekli Araç Ustası AI sohbetini başlatın
python3 scripts/arac_ustasi_rag.py

# (Opsiyonel) 8 hazır senaryo ile otomatik doğrulama testi
python3 scripts/arac_ustasi_rag.py --test
```

---

## Veri Seti ve Bilgi Bankası

| Kaynak Dosya | Tür | Kapsam | Boyut | Açıklama |
|---|---|---:|---:|---|
| [`data/clean/sorunlar_cozumler_tr.json`](data/clean/sorunlar_cozumler_tr.json) | ![](https://img.shields.io/badge/TR_Servis_Bülteni_%25100-8B5CF6?style=flat-square) | `3.243` TR kayıt | ~2,7 MB | Türkiye araçlarına (1990+) filtrelenmiş, %100 Türkçeleştirilmiş ve temizlenmiş arıza/çözüm bültenleri |
| [`data/clean/tr_sanayi_uzman.json`](data/clean/tr_sanayi_uzman.json) | ![](https://img.shields.io/badge/TR_Uzman-EC4899?style=flat-square) | `20` motor · `74` vaka · `10` takip | ~172 KB | %100 anadili Türkçe ortak motor aileleri, 2000 öncesi klasikler, günlük sanayi vakaları ve takip soruları |
| [`data/clean/obd_temiz_havuz.json`](data/clean/obd_temiz_havuz.json) | ![](https://img.shields.io/badge/OBD--II_%25100_TR-F59E0B?style=flat-square) | `3.105` kod | ~730 KB | SAE J2012 hizalı resmi tanımlar + **%100 Türkçe (`description_tr`)** + doğrulanmış yakıt uyumu |
| [`data/clean/engines_temiz.json`](data/clean/engines_temiz.json) | ![](https://img.shields.io/badge/Motor_Teknik-0EA5E9?style=flat-square) | `30.904` motor | ~16,9 MB | 1909–2026 normalize yakıt kategorisi, `is_turbo`, HP/Nm, cc, şanzıman ve tüketim verileri |
| [`data/training/train.jsonl`](data/training/train.jsonl) / [`val.jsonl`](data/training/val.jsonl) | ![](https://img.shields.io/badge/ChatML_v3-10B981?style=flat-square) | `2.266` / `251` | ~5,1 MB | %100 Türkçe, RAG-bağlamlı, sıfır sızıntılı Unsloth / TRL v3 ChatML eğitim seti |

---

## Proje Yapısı

```text
arac_ustasi_ai/
├── README.md
├── .gitignore
├── data/
│   ├── clean/                          # Temizlenmiş 4 ana bilgi bankası (RAG + eğitim kaynağı)
│   │   ├── sorunlar_cozumler.json
│   │   ├── sorunlar_cozumler_tr.json   # Türkiye araçlarına filtrelenmiş Türkçe servis bültenleri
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
│   ├── tr_cevir_api.py                 # Gemini 2.5 Flash API TR-filtreli otomotiv çevirici
│   ├── nhtsa_cozum_temizle.py          # Binek araç filtreli NHTSA temizleyici
│   ├── obd_temizle.py                  # OBD-II yakıt uyumu ve kod tipi temizleyici
│   ├── engines_temizle.py              # Motor tablosu normalizasyon scripti
│   └── veri_control.py                 # Veri seti hızlı doğrulama aracı
└── notebooks/                          # Google Colab (A100 / L4 / T4 otomatik uyumlu)
    ├── colab_egitim_l4.ipynb           # Unsloth QLoRA eğitim + Hugging Face push
    └── colab_ceviri_l4.ipynb           # İsteğe bağlı vLLM batch çeviri notebook'u
```

> [!NOTE]
> `data/clean/tr_sanayi_uzman.json` dosyasına yeni sanayi vakaları veya motor aileleri ekledikten sonra `python3 scripts/egitim_seti_olustur.py` komutuyla yeni eğitim setini tek adımda yeniden üretebilirsiniz — RAG motoru ise yeni kayıtları **yeniden eğitim gerektirmeden** anında kullanır.

---

## Yol Haritası (Roadmap)

| Faz | Modül | Durum | Hedef Mimari |
|---|---|---|---|
| **Faz 1** | Otomotiv Teşhis Beyni (`v2`) | ![](https://img.shields.io/badge/Tamamlandı-22C55E?style=flat-square) | `Qwen2.5-7B` %100 TR RAG-Grounded QLoRA + 4 Kaynaklı RAG (`8/8` test) |
| **Faz 2** | Mobil Uygulama Backend API | ![](https://img.shields.io/badge/Sırada-0EA5E9?style=flat-square) | `FastAPI` REST API + Anlamsal Vektör RAG + iOS / Android istemcisi |
| **Faz 3** | Fotoğraftan Kaporta Ön Ekspertiz | ![](https://img.shields.io/badge/Planlandı-8B5CF6?style=flat-square) | `YOLO11` / Vision modülü ile göçük, çizik ve panel hasarı tespiti |
| **Faz 4** | Sesten Motor Arızası Tespiti | ![](https://img.shields.io/badge/Planlandı-EC4899?style=flat-square) | `Spektrogram / Audio` sınıflandırıcı ile rölanti, zincir, enjektör ve rulman analizi |

---

> [!CAUTION]
> Bu yapay zekâ sistemi bilgilendirme ve ön teşhis desteği amaçlıdır. **Fren, direksiyon, airbag, hararet, yağ basıncı ve yüksek voltaj (EV)** gibi hayati güvenlik içeren arızalarda mutlaka yetkili servis veya uzman bir oto teknisyeninin fiziksel kontrolü esas alınmalıdır.

<div align="center">
  <br>
  <a href="https://huggingface.co/AlihanCelik/arac-ustasi-ai"><strong>🤗 Hugging Face Model</strong></a> &nbsp;·&nbsp;
  <a href="https://github.com/AlihanCelik/arac_ustasi_ai"><strong>GitHub Deposu</strong></a>
</div>
