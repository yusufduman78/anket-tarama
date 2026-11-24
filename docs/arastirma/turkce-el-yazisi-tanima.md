# Türkçe El Yazısı Tanıma Seçenekleri Araştırması

## İlgili issue ve tarih

- **İlgili issue:** #3 (bağlantılı issue'lar: #1, #2, #4)
- **Tarih:** 2026-11-24

## Araştırma sorusu

Kurumda kullanılan anket formlarındaki Türkçe kısa el yazısı alanları (ad, soyad, cinsiyet) ve açık uçlu el yazısı yanıtlar için hangi tanıma seçenekleri değerlendirilmeli; aylık en fazla 300–500 form (sınav sonrası ~200 formluk toplu okuma) ve giriş seviyesi 4 GB VRAM GPU kısıtı altında bu adaylar hangi ölçütlerle karşılaştırılmalıdır?

## İncelenen kaynaklar ve yöntem

Bu araştırma yalnızca resmi model/proje belgeleri ve kamuya açık akademik kıyaslamalar üzerinden yürütülmüştür; henüz bu projenin anket örnekleriyle deneysel ölçüm yapılmamıştır.

- **Qwen2.5-VL-3B-Instruct** — [Hugging Face: Qwen/Qwen2.5-VL-3B-Instruct](https://huggingface.co/Qwen/Qwen2.5-VL-3B-Instruct): Çok dilli OCR, belge ayrıştırma ve 3B sınıfı görsel-dil modeli (VLM) mimari özellikleri için incelendi.
- **Qwen3-VL (2B / 4B Instruct ve GGUF)** — [Hugging Face: Qwen/Qwen3-VL-2B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct), [Qwen/Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct): Kenar/düşük VRAM cihazlar için kompakt 2B/4B VLM seçenekleri ve GGUF kuantizasyon desteği için incelendi.
- **DeepSeek-OCR** — [Hugging Face: deepseek-ai/DeepSeek-OCR](https://huggingface.co/deepseek-ai/DeepSeek-OCR): Optik sıkıştırma tabanlı kompakt (~3.4B) belge OCR modeli ve yerel çalışma (Transformers/vLLM/Ollama) seçenekleri için incelendi.
- **LightOnOCR** — [Hugging Face: lightonai/LightOnOCR-3-4B](https://huggingface.co/lightonai/LightOnOCR-3-4B) (ve 1B LightOnOCR-2 ailesi): Düşük parametreli uçtan uca belge OCR modelleri ve el yazısı kapsam sınırları için incelendi.
- **Chandra** — [GitHub: datalab-to/chandra](https://github.com/datalab-to/chandra): Karmaşık form, onay kutusu ve yoğun el yazısı desteği (~5.3B) ile donanım/lisans sınırları için incelendi.
- **Microsoft TrOCR** — [Hugging Face: microsoft/trocr-base-handwritten](https://huggingface.co/microsoft/trocr-base-handwritten): Satır tabanlı, Transformer kodlayıcı-çözücü (BEiT + RoBERTa) adanmış el yazısı tanıma (HTR) mimarisi için incelendi.
- **PaddleOCR** — [GitHub: PaddlePaddle/PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR): Çok dilli metin tespiti/tanıma (PP-OCR) ve düşük kaynak tüketimli boru hattı özellikleri için incelendi.
- **Surya OCR** — [GitHub: VikParuchuri/surya](https://github.com/VikParuchuri/surya): Çok dilli sayfa düzeni analizi, satır tespiti ve kompakt (<1B) belge OCR özellikleri için incelendi.
- **OCRTurk Benchmark** — [arXiv:2602.03693](https://arxiv.org/abs/2602.03693), [GitHub: metunlp/ocrturk](https://github.com/metunlp/ocrturk): 180 Türkçe belge (akademik makale, tez, sunum, makale) üzerinde basılı/yapısal OCR kıyaslama yöntemi ve metrikleri (NED vb.) için incelendi. *Örneklem sınırı:* Bu çalışma basılı ve yapısal belgeleri ölçer; serbest Türkçe el yazısı başarısını doğrudan temsil etmez.

## Bulgular

### 1. Çalışma Varsayımları ve İşletim Kısıtları *(Varsayım)*

- **Hacim:** Aylık toplam 300–500 form aşılmayacak; tipik yoğunluk sınav sonrası yaklaşık **200 anketlik toplu okuma** şeklinde gerçekleşecek. Gerçek zamanlı (milisaniyelik) okuma zorunlu değildir; form başına 10–15 saniyelik bir yerel işlem süresi 200 form için yaklaşık 33–50 dakika anlamına gelir ve toplu (batch) çalışma için kabul edilebilir görünmektedir.
- **Hedef donanım (temel varsayım):** Kurum içinde **4 GB VRAM**'e sahip giriş seviyesi bir ekran kartı.
- **Veri gizliliği (doğrulanmış kural):** Formlar kişisel veri (ad, soyad, cinsiyet ve açık uçlu görüşler) içerdiğinden [AGENTS.md](../../AGENTS.md) ve [CONTRIBUTING.md](../../CONTRIBUTING.md) kuralları ile KVKK gereği gerçek doldurulmuş formlar kurumun yetkilendirdiği ortam dışında işlenmemelidir. Bu nedenle **tamamen yerel (çevrimdışı / on-premise)** çalışan modeller birincil adaydır.
- **Form yapısı:** Sabit şablon varsayımı (#1 ile doğrulanacak) sayesinde el yazısı alanlarının önce hizalanıp **bölge bazlı kırpılması (ROI cropping)** ve ölçek tablosunun (#2) el yazısı modeline hiç gönderilmeden ayrı okunması öngörülmektedir.

### 2. Kısa Alanlar ile Açık Uçlu Yanıtların Ayrımı *(Doğrulanmış mimari gereksinim)*

| Boyut | Kısa Alanlar (Ad, Soyad, Cinsiyet) | Açık Uçlu Yanıtlar (Çok satırlı metin) |
| --- | --- | --- |
| **Dil bağlamı** | Zayıf veya yok (özel isimler sözlükte bulunmayabilir). | Güçlü (cümle içi Türkçe bağlam ve ek yapısı ipucu verir). |
| **Ana hata riski** | Dil/VLM modellerinin özel ismi bildiği yakın bir kelimeye dönüştürerek **halüsinasyon** üretmesi; `ı/i`, `İ/I`, `ş/s`, `ç/c`, `ğ/g`, `ö/o`, `ü/u` karışması. | Satır kayması, bitişik/eğik yazıda harf düşmesi veya satır atlama; alan sınırlarının dışına taşma. |
| **Doğrulama yaklaşımı** | Kapalı küme alanlarda (cinsiyet) kısıtlı sınıf eşleştirme; ad/soyad için düşük güvenli çıktılarda insan doğrulaması (HITL). | Anlam korunumu ve karakter/kelime hata oranı (CER/WER) odaklı değerlendirme; okunaksız kutuların işaretlenmesi. |

### 3. Aday Yaklaşımlar ve 4 GB VRAM Uyumu *(Kaynak bilgisi + mimari çıkarım)*

| Aday / Kategori | Mimari ve Tip | Tahmini VRAM (Yerel) | Türkçe El Yazısı Değerlendirmesi | 4 GB GPU Uyumu ve Notlar |
| --- | --- | --- | --- | --- |
| **Qwen2.5-VL-3B-Instruct** / **Qwen3-VL-2B-Instruct** *(GGUF `Q4_K_M`)* | Kompakt VLM (2B–3B), `llama.cpp` / Ollama | ~2.0–2.5 GB ağırlık; kırpılmış görsellerle **~3.5–4 GB** | Çok dilli OCR ve bağlam desteği sayesinde Türkçe karakterlerde ve düzensiz el yazısında ince ayar (fine-tune) gerektirmeden güçlü başlangıç adayı. | **Uyumlu (ROI kırpma şartıyla).** Tam A4 yüksek çözünürlüklü sayfa yerine kırpılmış kutular (örn. uzun kenar ≤1000–1200 px) verilmelidir; `mmproj` görsel kodlayıcı FP16/Q8_0 tutulmalıdır. |
| **Qwen3-VL-4B-Instruct** *(GGUF `Q4_K_M`)* | Kompakt VLM (4B) | ~3.0–3.5 GB ağırlık; görsel bağlamla **~5–6 GB** | 2B–3B modellere kıyasla daha yüksek görsel-dil kapasitesi. | 4 GB VRAM'de sınırda (CPU offload ile yavaşlayabilir); **6–8 GB VRAM B planı** için birincil aday. |
| **DeepSeek-OCR (~3.4B)** | Optik sıkıştırma tabanlı VLM/OCR | BF16 ~6.8 GB; 4-bit kuantize **~3.5–4.5 GB** | Yapısal belge ve tablo ayrıştırmada güçlü; serbest Türkçe el yazısındaki başarısı doğrulanmamış. | 4 GB VRAM'de yalnızca 4-bit kuantize ve küçük kırpımlarla sınanmalı. |
| **Microsoft TrOCR** (`trocr-base-handwritten` vb.) | Vision Encoder-Decoder (satır bazlı HTR) | **~2–4 GB** (CPU'da da çalışabilir) | Mimari olarak el yazısı satırları için tasarlanmıştır; ancak resmi taban ağırlıkları İngilizce odaklıdır. | **Doğrudan yeterli değil:** Önce satır tespiti gerekir ve Türkçe el yazısı için etiketli veri setiyle **fine-tune maliyeti** doğurur. |
| **PaddleOCR (PP-OCR)** / **Surya OCR** | Klasik tespit+tanıma / kompakt (<1B) belge OCR | **<2 GB** (CPU dostu) | Basılı Türkçe metinde (OCRTurk'te PaddleOCR lider) ve kutu/satır tespitinde güçlü; serbest/eğik el yazısında zayıf. | Tek başına el yazısı okuyucu yerine **ön işleme / satır tespit katmanı** olarak uygundur. |
| **LightOnOCR-2-1B** | Kompakt belge VLM (1B) | **~2–3 GB** | Basılı belge ve PDF'ler için hızlı; geliştiricileri serbest/bitişik el yazısının birincil hedef olmadığını belirtmektedir. | 4 GB VRAM'e rahat sığar ama el yazısı odaklı anketlerde ikincil adaydır. |
| **Chandra (~5.3B)** | Ağır belge/form/el yazısı VLM | BF16 ~10.6 GB | Form, onay kutusu ve el yazısında yüksek başarı iddia edilir. | **4 GB VRAM'e uymaz.** Yalnızca 8–12+ GB VRAM üst donanım B planında ve ticari lisans kontrolüyle değerlendirilebilir. |
| **Bulut API'ler** *(Google Vision, Azure Doc. Intelligence, Gemini/GPT)* | Yönetilen bulut servisi | Yerel VRAM gerekmez | Türkçe el yazısında genellikle yüksek doğruluk. | **Veri gizliliği engeli:** KVKK / kurum içi yetkili ortam ve yazılı DPA onayı olmadan gerçek anketlerde kullanılamaz; yalnızca sentetik kıyaslamada üst referans (baseline) olabilir. |

### 4. Donanım Senaryoları ve B Planları *(Öneri — karar değildir)*

- **Temel Senaryo (4 GB VRAM GPU — varsayılan):**
  - OpenCV ile form hizalama ve alan kırpma (CPU) + yalnızca el yazısı kırpımları için yerel **Qwen2.5-VL-3B** veya **Qwen3-VL-2B** (`Q4_K_M` GGUF, `llama.cpp`/Ollama).
  - Kısa alanlarda (ad, soyad) halüsinasyon riskine karşı düşük güven veya format dışı çıktıları insan onayına düşüren doğrulama akışı.
- **B Planı — Daha Düşük Donanım (CPU-only veya ≤2 GB VRAM):**
  - **Seçenek 1:** `llama.cpp` üzerinden tamamen CPU+RAM ile (en az 8–16 GB sistem RAM'i) **Qwen3-VL-2B (Q4_K_M)** çalıştırmak. Hız belirgin düşer (ör. alan başına birkaç saniye–onlarca saniye), ancak sınav sonrası 200 formluk gece/arka plan toplu işleminde (batch) çalışabilir.
  - **Seçenek 2:** Çok satırlı açık uçlu alanlar için **PaddleOCR/Surya** ile satır kırpma + Türkçe ince ayarlı **TrOCR** (CPU'da çalışabilir, fakat Türkçe eğitim/fine-tune verisi gerekir).
- **B Planı — Daha Yüksek Donanım (8–12+ GB VRAM GPU):**
  - **Qwen3-VL-4B** (`Q5_K_M`/`Q8_0`), **Qwen2.5-VL-7B** (`Q4_K_M`), **DeepSeek-OCR** (BF16/Q8_0) veya lisans koşulları uygunsa **Chandra** (kuantize/BF16) ile daha yüksek doğruluk ve daha az kuantizasyon kaybı hedeflenebilir.

### 5. Sonraki Aşama İçin Karşılaştırma Ölçütleri *(Öneri — #4 ile hizalanacak)*

Aday modeller sentetik Türkçe el yazısı örnekleri (#4) üzerinde aynı donanım ve kırpım koşullarında şu ölçütlerle karşılaştırılmalıdır:

1. **Kısa alanlar (Ad, Soyad, Cinsiyet):**
   - **Tam Eşleşme Oranı (Exact Match %):** Büyük/küçük harf normalizasyonu sonrası birebir doğruluk.
   - **Türkçe Özel Karakter Doğruluğu (%):** `ç, ğ, ı, İ, ö, ş, ü` karakterlerinde hata oranı.
   - **Halüsinasyon / Yanlış Düzeltme Oranı:** Görselde olmayan karakter ekleme veya özel ismi başka kelimeye çevirme sıklığı.
   - **Kapalı Küme (Cinsiyet) Doğruluğu:** Doğru sınıf + "belirsiz/boş" ayrımı.
2. **Açık uçlu yanıtlar:**
   - **CER (Character Error Rate)** ve **WER (Word Error Rate)**.
   - **Boş / Okunaksız Alan Tespit Doğruluğu:** Boş kutularda modelin metin uydurmaması (false positive = 0 hedefi).
3. **İşletim ve Donanım Ölçütleri:**
   - **Tepe VRAM Kullanımı (GB)** ve OOM (bellek taşması) durumu (4 GB sınırında).
   - **200 Formluk Toplu İşlem Süresi (dakika):** Kırpma + tüm el yazısı alanlarının uçtan uca okunma süresi.
   - **İnsan Kontrolüne Düşme Oranı (HITL %):** Operatör müdahalesi gerektiren alan yüzdesi.

## Belirsizlikler ve açık sorular

Aşağıdaki noktalar **henüz doğrulanmamış iddialar** ve çözülmesi gereken açık sorulardır:

1. **Gerçek Türkçe el yazısı doğruluğu doğrulanmadı:** Qwen2.5-VL-3B, Qwen3-VL-2B/4B ve DeepSeek-OCR modellerinin kurum anketlerindeki tipik Türkçe el yazısı (matbaa tarzı ayrık harf mi, bitişik eğik el yazısı mı, kurşun/tükenmez kalem kontrastı nasıl?) üzerindeki gerçek CER/WER değerleri ölçülmemiştir.
2. **4 GB VRAM üzerinde gerçek hız ve OOM sınırı doğrulanmadı:** Görsel token sayısı kırpılan kutunun çözünürlüğüne bağlı olarak değişir; hedef 4 GB kartın tam modeli (CUDA/Vulkan desteği, bant genişliği) ve gerçek 200 formluk işlem süresi henüz sınanmamıştır.
3. **Özel isim halüsinasyonu ve boş kutu davranışı doğrulanmadı:** Küçük kuantize VLM'lerin (2B–3B) boş bırakılmış açık uçlu kutularda veya nadir Türkçe ad/soyadlarda ne sıklıkla metin uydurduğu deneysel olarak ölçülmelidir.
4. **Form alan boyutları ve sayfa düzeni henüz kesinleşmedi (#1):** Açık uçlu yanıtların tek satır mı yoksa çok satırlı/sayfalar arası devam eden kutular mı olduğu, boş form şablonu incelenince netleşecektir.
5. **Lisans ve kurumsal uyumluluk:** Aday modellerin (özellikle Chandra ve üçüncü parti ince ayar ağırlıklarının) ticari/kurumsal kullanım lisansları karar öncesi tek tek doğrulanmalıdır.

## Karara etkisi

- Bu araştırma notu, el yazısı tanıma motoru seçimi için açılacak **karar kaydına (ADR)** girdi sağlar; şu aşamada herhangi bir model ekip kararı olarak kabul edilmemiştir.
- **Bağlantılı sonraki adımlar:**
  - `#1` tamamlandığında kırpılacak alanların kesin boyutları ve sayısı netleşerek VRAM/hız kestirimi güncellenmelidir.
  - `#4` kapsamında sentetik Türkçe el yazısı test örnekleri (ayrık/bitişik yazı, Türkçe özel karakterli ad-soyadlar, boş ve karalanmış kutular) oluşturulmalı; bu nottaki ölçütlerle öncelikli olarak **Qwen2.5-VL-3B (Q4_K_M)**, **Qwen3-VL-2B (Q4_K_M)**, **DeepSeek-OCR (4-bit)** ve referans olarak **PaddleOCR** karşılaştırılmalıdır.
