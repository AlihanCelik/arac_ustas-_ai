<div align="center">

# Araç Ustası AI (`v3`)

**Hibrit Otomotiv Arıza Teşhis Sistemi — Fine-Tuned `Qwen2.5-7B-Instruct` + 4 Kaynaklı Doğrulanmış RAG**

<br>

[![Hugging Face Model](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-AlihanCelik%2Farac--ustasi--ai-FFD21E?style=for-the-badge)](https://huggingface.co/AlihanCelik/arac-ustasi-ai)
[![Base Model](https://img.shields.io/badge/Base_Model-Qwen2.5--7B--Instruct-6366F1?style=for-the-badge)](https://huggingface.co/unsloth/Qwen2.5-7B-Instruct-bnb-4bit)
[![Format](https://img.shields.io/badge/Format-GGUF_Q4__K__M_%7C_LoRA-10B981?style=for-the-badge)](https://huggingface.co/AlihanCelik/arac-ustasi-ai)

<br>

![](https://img.shields.io/badge/v3_Val_Loss-0.1457-10B981?style=flat-square)
![](https://img.shields.io/badge/Otomatik_Test-50%2F50_Geçti-22C55E?style=flat-square)
![](https://img.shields.io/badge/Motor_Verisi-30.904-0EA5E9?style=flat-square)
![](https://img.shields.io/badge/OBD--II-3.105_(%25100_TR)-F59E0B?style=flat-square)
![](https://img.shields.io/badge/TR_Servis_Bülteni-3.243-8B5CF6?style=flat-square)
![](https://img.shields.io/badge/TR_Sanayi_Vakası-90-EC4899?style=flat-square)
![](https://img.shields.io/badge/Veri_Sızıntısı-0%25-22C55E?style=flat-square)

</div>

---

## Proje Hakkında — Ne İşe Yarar?

**Araç Ustası AI (Cepte Usta)**, sürücülerin araç arıza belirtilerini, **OBD-II / ELM327 arıza kodlarını** ve canlı sensör verilerini analiz ederek güvenli, doğrulanmış ve adım adım Türkçe ön teşhis sunan **uçtan uca bir yapay zeka otomotiv teşhis platformudur**.

Genel amaçlı dil modelleri otomotiv alanında sıkça OBD-II kodu uydurur, benzinli veya elektrikli araca dizel (DPF) temizliği önerir, Türkiye pazarındaki LPG/ortak motor gerçeklerini karıştırır ve kritik güvenlik anlarında yanlış yönlendirme yapabilir. Bu proje, **ince ayar yapılmış açık kaynaklı bir 7B dil modelini (`Qwen2.5-7B-Instruct QLoRA`)**, **37.300+ kayıtlı Hibrit RAG bilgi bankası**, **deterministik güvenlik kuralları** ve **üretim seviyesi FastAPI arka ucu** ile birleştirerek bu halüsinasyon ve güvenlik risklerini ortadan kaldırır.

### Neler Yapabilir?
- **Acil Güvenlik Önceliği:** Fren kaybı, kırmızı yağ basıncı, kritik hararet veya kaput dumanı/yangın gibi durumlarda anında **`Acil Durum: Kırmızı · Yola Devam: Hayır`** uyarısı üretir; mobil istemcilere SSE akışında ilk token gelmeden acil durum kartını gönderir.
- **OBD-II & ELM327 Canlı Sensör (PID) Teşhisi:** `3.105` SAE J2012 kodunun kesin İngilizce + Türkçe tanımını çıkarır, birden fazla kodda ortak kök-nedeni tespit eder (`P0171+P0300+P0420`, `P17BF+P189C` vb.) ve canlı `STFT/LTFT`, şarj voltajı, hararet, DPF mbar ve DSG hidrolik basınç değerlerini eşiklerle yorumlar.
- **Yakıt & Araç Uyumluluk Koruması:** Benzinli araca dizel kodu (`1.4 TSI + P2002`) veya saf elektrikli (BEV) araca içten yanmalı motor kodu (`Tesla / Togg + P0171`) girildiğinde yanlış tamir önerisini bloke eder; marka, motor hacmi ve yakıt izolasyonuyla çapraz motor zehirlenmesini engeller.
- **Türkiye Otomobil Pazarı & 2. El Kronik Rehberi:** `30.904` araç-motor kaydı, `30` ortak motor ailesi (`Mercedes A180d → Renault K9K 1.5 dCi`, `C200d → OM626/R9M`, `VW EA288`, `1.2 PureTech`, `Chery 1.6 TGDI`, `Tofaş/Klasikler` dahil) ve `90` sanayi vakasıyla doğru OEM yağ onayı, bakım aralığı ve kronik kontrol listesi sunar.
- **Çok Turlu Sohbet & Mobil/Web API:** Belirsiz sorularda rastgele teşhis koymak yerine netleştirici takip soruları sorar; FastAPI, SSE canlı akış, dijital garaj CRUD ve SQLite (WAL) oturum hafızasıyla iOS/Android ve web uygulamalarına doğrudan bağlanır.

---

## Sistem Mimarisi

```mermaid
flowchart LR
    U["Kullanıcı Sorusu\nAraç · Belirti · OBD-II"] --> R["Deterministik RAG Motoru\narac_ustasi_rag.py"]

    subgraph KB["Doğrulanmış Bilgi Bankası (data/clean/)"]
        direction TB
        D1["OBD-II Sözlüğü\n3.105 Kod · SAE J2012 + TR"]
        D2["Motor Veritabanı\n30.904 Motor · 1909–2026"]
        D3["TR Sanayi Bilgi Bankası\n30 Motor Ailesi · 90 Vaka · 10 Takip"]
        D4["TR Servis Bültenleri\n3.243 Kayıt · 1990–2026"]
    end

    R <--> KB
    R -->|"Yakıt-OBD Uyum Kontrolü\n+ Hacim/Şanzıman Filtresi"| M["Araç Ustası AI v3\nQwen2.5-7B-Instruct QLoRA\nGGUF Q4_K_M · 4.68 GB"]
    M --> O["Yapılandırılmış Teşhis Çıktısı\nAcil Durum · Yola Devam · Adımlar · Usta Notu"]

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

### Çekirdek Mühendislik Mekanizmaları

| Modül | Katman | Teknik İşlev |
|---|---|---|
| **OBD-II Doğrulama** | ![](https://img.shields.io/badge/RAG_Lookup-F59E0B?style=flat-square) | `3.105` SAE J2012 hizalı kodun resmi İngilizce + Türkçe tanımını sıfır halüsinasyonla enjekte eder |
| **Yakıt–OBD Çapraz Kontrolü** | ![](https://img.shields.io/badge/Kural_Motoru-EF4444?style=flat-square) | Benzinli araçta dizel kodu (`1.4 TSI + P2002`) girildiğinde tamir önerisini bloke eder; hibrit araçları saf EV'den ayırır |
| **Motor Hacmi & Şanzıman Eşleme** | ![](https://img.shields.io/badge/Sıkı_Skorlama-0EA5E9?style=flat-square) | Motor hacmi çelişkisini (`1.5` vs `2.1`) ve şanzıman tipini (`DSG/DCT/Manuel`) puanlayarak yanlış motor ailesini eler |
| **Güvenlik & Belirsiz Soru Modu** | ![](https://img.shields.io/badge/RAG--Grounded_7B-6366F1?style=flat-square) | `Yola Devam: Hayır` kurallarına %100 uyar; eksik belirtili sorularda OBD uydurmadan netleştirici takip soruları sorar |

---

## Model Evrimi ve Eğitim Metrikleri (`v1 → v3`)

| Sürüm | Veri Stratejisi | Train / Val | Hiperparametreler | Best Val Loss | Durum |
|---|---|---:|---|---:|---|
| `v1` | Ham EN + TR karışık ezberleme | `9.668` / `1.077` | `lr=2e-4`, `1024 ctx`, `2 ep` | `0.4928` | ![](https://img.shields.io/badge/Emekli-94A3B8?style=flat-square) |
| `v2` | %100 Türkçe RAG-bağlamlı | `1.303` / `150` | `lr=5e-5`, `2048 ctx`, `3 ep` | `0.1607` | ![](https://img.shields.io/badge/Arşiv-0EA5E9?style=flat-square) |
| **`v3`** | **%100 TR RAG + TR OBD + TR Bülten + Klasikler** | **`2.266` / `251`** | **`lr=5e-5`, `2048 ctx`, `2 ep` (`284` step)** | **`0.1457`** | ![](https://img.shields.io/badge/Yayında-22C55E?style=flat-square) |

- **Donanım & Eğitim:** `NVIDIA L4 24 GB` · `QLoRA r=16, alpha=16` · `bf16` · `train_on_responses_only` · `adamw_8bit` · `52 dk`
- **Dağıtım ([AlihanCelik/arac-ustasi-ai](https://huggingface.co/AlihanCelik/arac-ustasi-ai)):** `Qwen2.5-7B-Instruct.Q4_K_M.gguf` (`4,68 GB`) + LoRA Adapter (`162 MB`)

> [!NOTE]
> Bilgi bankasındaki **37.300+ kayıt** (`30.904` motor + `3.105` OBD-II + `3.243` TR servis bülteni + `90` sanayi vakası + `30` motor ailesi) çalışma zamanında **Hibrit RAG (`Kelime + bge-m3 Vektör`)** ile canlı sorgulanır; fine-tuning veri seti (`2.266 / 251`) ise aşırı öğrenmeyi önlemek ve RAG bağlamına sadakati maksimize etmek için **görev-dengeli** olarak örneklenmiştir.

<details>
<summary><strong>v3 Eğitim Loss İlerlemesi (Step 50 → 284 · Sıfır Aşırı Öğrenme)</strong></summary>

<br>

| Step | Training Loss | Validation Loss | Durum |
|---:|---:|---:|---|
| 50 | `0.2653` | `0.2453` | ![](https://img.shields.io/badge/Hızlı_Uyum-0EA5E9?style=flat-square) |
| 100 | `0.0318` | `0.1601` | ![](https://img.shields.io/badge/v2_Geçildi-6366F1?style=flat-square) |
| 150 | `0.1645` | `0.1504` | ![](https://img.shields.io/badge/Epoch_1.0-0EA5E9?style=flat-square) |
| 200 | `0.0747` | `0.1471` | ![](https://img.shields.io/badge/0.15_Altı-10B981?style=flat-square) |
| 250 | `0.1347` | `0.1458` | ![](https://img.shields.io/badge/Yakınsıyor-10B981?style=flat-square) |
| **284** | **`0.1968`** | **`0.1457`** | ![](https://img.shields.io/badge/EN_İYİ_MODEL-22C55E?style=flat-square) |

</details>

---

## Canlı Test Örnekleri (`v3` — Ollama `Q4_K_M` + RAG)

Aşağıdaki çıktılar doğrudan yerel `ollama` + `scripts/arac_ustasi_rag.py` üzerinden alınan gerçek `v3` yanıtlarıdır.

<details open>
<summary><strong>1. Benzinli Turbo + Türkçe OBD-II (2015 Opel Astra 1.4T · P0171)</strong></summary>

> **Soru:** `2015 Opel Astra 1.4 Turbo benzinli aracımda P0171 arıza kodu çıktı ve rölantide dalgalanma ile ıslık sesi var, neden olur?`

```markdown
**Sistem:** Motor ve Soğutma Sistemi
**Acil Durum:** Sarı — **Yola Devam:** Evet, sakin sürüşle en yakın servise kadar gidilebilir.
**Olası Teşhis:** Benzinli motorda ölçülmemiş hava emişi (PCV karter havalandırma membranı yırtığı,
emme manifoldu vakum kaçağı, EVAP valfi veya MAF sensörü hatası).
**Kontrol ve Çözüm Adımları:**
1. Motor çalışırken yağ dolum kapağı açılmaya çalışılmalı; aşırı vakumla içeri yapışıyorsa ve tiz
   ıslık sesi geliyorsa PCV membranı (külbütör kapağı) yırtıktır
2. Emme hattına duman testi (smoke test) yapılarak tüm vakum hortumları ve manifold contası kontrol edilmelidir
3. OBD cihazından STFT + LTFT değerlerinin rölantide mi (+%15 üzeri) yoksa yüksek devirde mi yükseldiği izlenmelidir
**Usta Notu:** Opel 1.4 Turbo'da P0171 görünce hemen oksijen sensörü değiştirme! Vakaların çoğunda
külbütör kapağındaki PCV membranı veya emme manifoldundaki küçük turuncu çekvalf bozulmuştur.
```

</details>

<details>
<summary><strong>2. Kritik Güvenlik Kuralı — Kırmızı / Yola Devam: Hayır (Yanlış Yakıt Dolumu)</strong></summary>

> **Soru:** `Dizel aracıma yanlışlıkla benzin koydular, kontağı çevireyim mi? Ne yapmalıyım?`

```markdown
**Sistem:** Yakıt Sistemi ve Enjeksiyon
**Acil Durum:** Kırmızı — **Yola Devam:** Hayır, aracı kesinlikle sürmeyin; motoru stop edip çekiciyle servise götürün.
**Teşhis Özeti:** Yanlış yakıt dolumu — özellikle common-rail dizel araçta benzin yağlama yapmadığı
için yüksek basınç pompası ve enjektörlerde saniyeler içinde ağır talaş/hasar riski.
**Kontrol ve Çözüm Adımları:**
1. Fark ettiğiniz an KESİNLİKLE KONTAĞI BİLE AÇMAYIN (kontağı açınca depo pompası yanlış yakıtı
   motora basar) ve aracı çekiciyle servise alın
2. Kontak açılmadıysa yalnızca depo boşaltılıp temizlenir ve doğru yakıtla sorunsuz kurtulur
3. Araç çalıştırılıp yürütüldüyse depo + tüm yakıt boruları + yakıt filtresi temizlenmeli; dizel
   araçta pompa ve enjektörlerde metal talaşı kontrolü yapılmalıdır
**Usta Notu:** İstasyonda yanlış yakıtı fark ettiğin an bırak marşı, sadece kontağı bile açma!
Fişini mutlaka sakla, istasyon sorumluluğu/sigortası için delil gerekir.
```

</details>

<details>
<summary><strong>3. Hibrit Uyumluluk + SAE J2012 Doğrulaması (2021 Toyota Corolla 1.8 Hybrid · P0420)</strong></summary>

> **Soru:** `2021 Toyota Corolla 1.8 Hybrid aracımda P0420 arıza kodu çıktı, bu araçla uyumlu mu ve ne anlama gelir?`

```markdown
**Sistem:** Egzoz ve Emisyon Sistemleri
**Acil Durum:** Yeşil — **Yola Devam:** Evet, sakin sürüşle en yakın servise kadar gidilebilir.
**OBD-II Kodu:** P0420 (Catalyst System Efficiency Below Threshold (Bank 1))
**Kontrol ve Çözüm Adımları:**
1. Önce egzoz manifoldu ve esnek (spiral) boruda kaçak kontrolü yapılmalıdır
2. OBD cihazıyla sıcak motorda Bank 1 Sensor 1 ve Sensor 2 canlı voltaj grafikleri izlenmelidir
   (Sensor 1 hızla inip çıkarken sağlam katalizörde Sensor 2 0.6V-0.7V civarında sabit düz çizgi çizmelidir)
3. Sensor 2 de Sensor 1'i birebir taklit ediyorsa ve kaçak/karışım sorunu yoksa katalizör ömrünü doldurmuştur
**Usta Notu:** Yola devam edebilirsin ama muayenede egzoz emisyonundan kalabilirsin. Önce egzoz
kaçağını ve O2 sensör grafiğini ölçtürmeden pahalı katalizör değişimine girme.
```

</details>

<details>
<summary><strong>4. 2000 Öncesi Klasik Türkiye Aracı (1997 Tofaş Doğan SLX · Karbüratörlü LPG)</strong></summary>

> **Soru:** `1997 Tofaş Doğan SLX karbüratörlü LPG'li aracım gaza basınca hava filtresinden patlatma yapıyor, sebebi nedir?`

```markdown
**Sistem:** Yakıt Sistemi ve Enjeksiyon
**Acil Durum:** Sarı — **Yola Devam:** Evet, sakin sürüşle en yakın servise kadar gidilebilir.
**Teşhis Özeti:** Karbüratörlü/tek nokta LPG sisteminde ateşleme zayıflığı (buji, kablo, distribütör)
veya fakir gaz/avans ayarı nedeniyle emme manifolduna geri ateşleme (patlatma).
**Kontrol ve Çözüm Adımları:**
1. Patlatma LPG'den değil %80 ateşlemeden çıkar: Önce bujiler (LPG uyumlu / 0.7 mm tırnak aralığı),
   buji kabloları, distribütör kapağı ve tevzi makarası yenilenmelidir
2. Karbüratör alt flanş takozu ve tüm vakum hortumları hava kaçağına karşı kontrol edilmelidir
3. Stroboskop tabancası ile distribütör avans ayarı yapılıp ardından LPG regülatöründen egzoz gazı/rolanti-yük ayarı yapılmalıdır
```

</details>

<details>
<summary><strong>5. Belirsiz Soruda Sıfır Halüsinasyon — Takip Sorusu Modu</strong></summary>

> **Soru:** `Araba çekişten düştü turbo mu bozuldu?`

```markdown
Hemen turbo bozuldu diye düşünme — çekiş düşüklüğünün çoğu çok daha ekonomik parçalardan çıkar. Netleştirmek için:
1. **Aracın marka, model ve motoru nedir?** (Turbo var mı, dizel mi benzinli mi?)
2. **Çekiş kaybıyla birlikte ıslık sesi, siyah duman, 3000 devri geçmeme (koruma modu) veya motor arıza lambası var mı?**
3. **Kontağı kapatıp açınca geçici olarak düzeliyor mu?**

Örneğin ıslık varsa çoğunlukla **intercooler hortumu yırtığı**, 3000 devir kilidi varsa **DPF/EGR/MAP/N75 valfi** kaynaklıdır.
```

</details>

---

## Veri Mimarisi (`data/`)

| Dosya | Kapsam | Boyut | Doğrulama |
|---|---:|---:|---|
| [`data/clean/engines_temiz.json`](data/clean/engines_temiz.json) | `30.904` motor (`1909–2026`) | 17,0 MB | Normalize yakıt, `is_turbo`, HP/Nm, cc, şanzıman |
| [`data/clean/sorunlar_cozumler_tr.json`](data/clean/sorunlar_cozumler_tr.json) | `3.243` TR bülten (`1990+`) | 2,2 MB | TR-filtreli, %100 Türkçe · `0` boş · `0` yabancı karakter |
| [`data/clean/obd_temiz_havuz.json`](data/clean/obd_temiz_havuz.json) | `3.105` OBD-II kodu | 752 KB | SAE J2012 hizalı + %100 Türkçe (`description_tr`) |
| [`data/clean/tr_sanayi_uzman.json`](data/clean/tr_sanayi_uzman.json) | `30` motor · `90` vaka · `10` takip | 203 KB | Anadili TR sanayi vakaları (1985–2026) |
| [`data/training/train.jsonl`](data/training/train.jsonl) / [`val.jsonl`](data/training/val.jsonl) | `2.266` / `251` örnek | 5,7 MB | Grup-bazlı ayrım · `0` sızıntı · `0` güvenlik çelişkisi |

---

## Kurulum ve Çalıştırma (Ollama + RAG)

```bash
git clone https://github.com/AlihanCelik/arac_ustasi_ai.git
cd arac_ustasi_ai

# v3 GGUF (4.68 GB) modelini Hugging Face'ten çek
ollama pull hf.co/AlihanCelik/arac-ustasi-ai:Q4_K_M

# (Opsiyonel) Hibrit Vektör RAG (bge-m3) indeksini oluştur
ollama pull bge-m3
python3 scripts/vektor_indeks_olustur.py

# Çok turlu (multi-turn) etkileşimli RAG + LLM teşhis sohbeti
python3 scripts/arac_ustasi_rag.py

# Otomatik RAG güvenlik, izolasyon ve regresyon test paketi (41 test, çevrimdışı)
python3 -m unittest discover -s tests -v

# Canlı senaryo ve 3 turlu hafıza testleri (Ollama ile)
python3 scripts/arac_ustasi_rag.py --test
python3 scripts/arac_ustasi_rag.py --multi-test
```

---

## Faz 2: FastAPI REST & SSE Streaming Backend

Mobil (iOS/Android) ve web istemciler için katmanlı mimariyle geliştirilmiş üretim-hazır API sunucusu (`backend/app/`):

- **Sohbet & Canlı Akış:** `POST /api/v1/chat` · `POST /api/v1/chat/stream` (SSE: anında `meta` acil durum/OBD kartı → `token` akışı → `done`) · `GET/DELETE /api/v1/sessions`
- **Garaj & Araç Kataloğu:** `GET/POST/PATCH/DELETE /api/v1/garage/vehicles` · `GET /api/v1/garage/catalog/makes` & `/models` (`30.904` motor veritabanından)
- **ELM327 / OBD-II Analizi:** `GET /api/v1/obd/{code}` · `POST /api/v1/obd/analyze` (çoklu OBD kök-neden + canlı PID + yakıt uyumu + kayıt) · `GET /api/v1/obd/scans`
- **Altyapı:** SQLite (WAL) kalıcı oturum/garaj/tarama deposu · Sağlayıcı-bağımsız async LLM (`Ollama keep_alive` / `vLLM OpenAI-compatible`) · `X-Request-ID`, `X-Process-Time-Ms`, rate-limit, opsiyonel `X-API-Key` ve Docker desteği.

```bash
# Sanal ortam ve bağımlılıklar (Python 3.12+)
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Sunucuyu başlat (Swagger UI: http://localhost:8000/docs)
uvicorn backend.app.main:app --reload --port 8000

# Tüm RAG + API entegrasyon testlerini çalıştır
pytest -v

# veya Docker ile tek komutta başlat
docker compose up --build
```

---

## Dizin Yapısı

```text
arac_ustasi_ai/
├── README.md
├── data/
│   ├── clean/
│   │   ├── engines_temiz.json          # 30.904 araç-motor teknik kaydı
│   │   ├── obd_temiz_havuz.json        # 3.105 SAE J2012 + %100 Türkçe OBD-II sözlüğü
│   │   ├── sorunlar_cozumler_tr.json   # 3.243 Türkiye-filtreli Türkçe servis bülteni
│   │   └── tr_sanayi_uzman.json        # 30 ortak motor ailesi · 90 TR vaka · 10 takip sorusu
│   └── training/
│       ├── train.jsonl                 # 2.266 %100 Türkçe RAG-bağlamlı ChatML eğitim örneği
│       ├── val.jsonl                   # 251 sıfır sızıntılı doğrulama örneği
│       └── dataset_raporu.json         # Görev/dil dağılımı ve token istatistikleri
├── scripts/
│   ├── arac_ustasi_rag.py              # Çok turlu Hibrit (Kelime + Vektör) RAG + Ollama motoru
│   ├── vektor_indeks_olustur.py        # Sağlayıcı bağımsız (Ollama bge-m3 / OpenAI / Gemini) vektör indeksleyici
│   ├── egitim_seti_olustur.py          # Grup-bazlı sıfır sızıntılı ChatML üretici
│   ├── tr_cevir_api.py                 # Gemini API otomotiv sözlüklü batch çeviri aracı
│   ├── engines_temizle.py              # Motor tablosu normalizasyon scripti
│   ├── nhtsa_cozum_temizle.py          # NHTSA binek araç temizleme scripti
│   ├── obd_temizle.py                  # OBD-II yakıt uyumu ve kod tipi temizleyici
│   └── veri_kontrol.py                 # Veri seti bütünlük ve şema kontrol aracı
├── backend/
│   └── app/
│       ├── main.py                     # FastAPI uygulama fabrikası, lifespan, CORS, hata yönetimi
│       ├── core/                       # config.py · logging.py · security.py · database.py (SQLite WAL)
│       ├── middleware/                 # Request-ID, süre ölçümü ve kayan pencereli rate-limiter
│       ├── schemas/                    # Pydantic v2 şemaları (chat, garage, obd, system)
│       ├── services/                   # rag_service · llm_service (Ollama/vLLM) · chat_service (SSE)
│       └── api/v1/                     # /health · /chat & /stream · /sessions · /garage · /obd
├── tests/
│   ├── test_rag.py                     # 41 otomatik RAG güvenlik, çapraz marka/BEV, PID ve veri hijyeni testi
│   └── test_api.py                     # 9 FastAPI CRUD, katalog, ELM327, SSE, orphan-guard, tail ve 503 testi
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── notebooks/
    └── colab_egitim_l4.ipynb           # Colab Pro L4 (Unsloth QLoRA) + Hugging Face push
```

---

## Yol Haritası

| Faz | Modül | Durum | Mimari |
|---|---|---|---|
| **Faz 1** | Otomotiv Teşhis Beyni (`v3`) | ![](https://img.shields.io/badge/Tamamlandı-22C55E?style=flat-square) | `Qwen2.5-7B` QLoRA (`Val Loss: 0.1457`) + Hibrit Vektör RAG (`bge-m3`) + Çoklu OBD / Canlı PID + Çok Turlu Hafıza |
| **Faz 2** | API Sunucusu & Mobil Uygulama | ![](https://img.shields.io/badge/Backend_Hazır-0EA5E9?style=flat-square) | `FastAPI` REST + SSE API (`Ollama`/vLLM, SQLite WAL, Garaj, ELM327) ✅ · Cross-platform mobil istemci (sırada) |
| **Faz 3** | Görüntüden Kaporta Ekspertizi | ![](https://img.shields.io/badge/Planlandı-8B5CF6?style=flat-square) | `YOLO11` / Vision tabanlı panel hasarı, göçük ve çizik tespiti |
| **Faz 4** | Sesten Motor Arızası Tespiti | ![](https://img.shields.io/badge/Planlandı-EC4899?style=flat-square) | Spektrogram/Audio sınıflandırıcı ile zincir, enjektör ve rulman analizi |

---

> [!CAUTION]
> Bu sistem ön teşhis ve teknik karar desteği amaçlıdır. Fren, direksiyon, hava yastığı, hararet, yağ basıncı ve yüksek voltaj (EV) gibi kritik güvenlik arızalarında yetkili servis veya uzman teknisyenin fiziksel muayenesi esas alınmalıdır.
