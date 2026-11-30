# Türkçe El Yazısı Tanıma Seçenekleri Araştırması

## İlgili issue ve tarih

- **İlgili issue:** [#3](https://github.com/yusufduman78/anket-tarama/issues/3) (bağlantılı issue'lar: [#1](https://github.com/yusufduman78/anket-tarama/issues/1), [#2](https://github.com/yusufduman78/anket-tarama/issues/2), [#4](https://github.com/yusufduman78/anket-tarama/issues/4))
- **Tarih:** 2026-11-24

İşaretler: **[Kaynak]** resmi belge, makale veya proje içi doğrulanmış belgeden aktarılan bilgi, **[Çıkarım]** kaynaklara dayanan teknik değerlendirme, **[Varsayım]** henüz doğrulanmamış ekip veya kapsam kabulü, **[Öneri]** pilot/karar için önerilen yöntem. Bu not hazırlanırken el yazısı modelleri üzerinde deneysel ölçüm yapılmamıştır; form yapısına ilişkin doğrulanmış bilgiler yalnızca [Form envanteri](../form/README.md) kapsamında incelenen iki boş form fotoğrafıyla sınırlıdır.

## Araştırma sorusu

Kurumda kullanılan anket formlarındaki Türkçe kısa el yazısı alanları (**Bölümü**, **Programı**, **Uyruk**, **Cinsiyet** — incelenen boş form örneğine göre) ve açık uçlu el yazısı yanıtlar için hangi tanıma seçenekleri değerlendirilmeli; ekip varsayımı olan sınav sonrası yaklaşık **200 form** (aylık ~300 form hacmine tekabül eden tek toplu okuma akışı) ve giriş seviyesi **4 GB VRAM** GPU kısıtı altında bu adaylar hangi ölçütlerle karşılaştırılmalıdır?

## 30 Kasım 2026 güncellemesi

Üretimde toplu tarayıcı kullanılması [çalışma varsayımı](kurum-bilgileri.md#ekip-varsayımları). Taranmış PDF’de sayfa ve kutu yerleşimini bulma, katılımcının el yazısını çözme ve belirsiz yanıtı insana yönlendirme ayrı ölçülmeli. Güncel uygulama örnekleri ve tarayıcı pilotu için [Taranmış anketlerde el yazısı](taranmis-anketlerde-el-yazisi.md) notuna bakın.

## İncelenen kaynaklar ve yöntem

Bu araştırma yalnızca resmi model/proje belgeleri, kamuya açık akademik kıyaslamalar ve proje içi belgeler üzerinden yürütülmüştür; henüz bu projenin anket örnekleriyle deneysel OCR/HTR ölçümü yapılmamıştır.

- **Form envanteri** — [Form envanteri](../form/README.md) (#1, [PR #10](https://github.com/yusufduman78/anket-tarama/pull/10)): 24 Kasım 2026'da paylaşılan iki boş *Öğrenci Memnuniyet ve Katılım Anketi* fotoğrafındaki alan düzeni (1. sayfada sırasıyla `Bölümü`, `Programı`, `Uyruk`, `Cinsiyet`, ad/soyad yok; 2. sayfada kendi tablosunda 5 açık uçlu soru) için dayanak alındı. *Örneklem sınırı:* İncelenen fotoğraflar tek bir düzeni gösterir.
- **Proje içi değerlendirme planı** — [Anket okuma için örnekler ve başarı ölçütleri](ornekler-ve-basari-olcutleri.md) (#4): Metin puanlama normalizasyonu (Unicode NFC, büyük/küçük harf ve Türkçe karakter korunumu) ve iş akışı ölçütleri için dayanak alındı.
- **Qwen2.5-VL-3B-Instruct** — [Hugging Face: Qwen/Qwen2.5-VL-3B-Instruct](https://huggingface.co/Qwen/Qwen2.5-VL-3B-Instruct): Çok dilli OCR, belge ayrıştırma ve 3B sınıfı görsel-dil modeli (VLM) mimari özellikleri için incelendi.
- **Qwen3-VL (2B / 4B Instruct ve GGUF)** — [Hugging Face: Qwen/Qwen3-VL-2B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct), [Qwen/Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct): Düşük kaynaklı cihazlar için kompakt 2B/4B VLM seçenekleri ve GGUF kuantizasyon desteği için incelendi.
- **DeepSeek-OCR** — [Hugging Face: deepseek-ai/DeepSeek-OCR](https://huggingface.co/deepseek-ai/DeepSeek-OCR): Optik sıkıştırma tabanlı kompakt (~3.4B) belge OCR modeli ve yerel çalışma (Transformers/vLLM/Ollama) seçenekleri için incelendi.
- **LightOnOCR** — [Hugging Face: lightonai/LightOnOCR-3-4B](https://huggingface.co/lightonai/LightOnOCR-3-4B) (ve 1B LightOnOCR-2 ailesi): Düşük parametreli uçtan uca belge OCR modelleri ve el yazısı kapsam sınırları için incelendi.
- **Chandra** — [GitHub: datalab-to/chandra](https://github.com/datalab-to/chandra): Karmaşık form, onay kutusu ve yoğun el yazısı desteği (~5.3B) ile donanım/lisans sınırları için incelendi.
- **Microsoft TrOCR** — [Hugging Face: microsoft/trocr-base-handwritten](https://huggingface.co/microsoft/trocr-base-handwritten): Satır tabanlı, Transformer kodlayıcı-çözücü (BEiT + RoBERTa) adanmış el yazısı tanıma (HTR) mimarisi için incelendi.
- **PaddleOCR (PP-OCR ve PaddleOCR-VL)** — [GitHub: PaddlePaddle/PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR): Klasik çok dilli metin tespiti/tanıma boru hattı (PP-OCR) ile görsel-dil tabanlı belge ayrıştırma aracı (PaddleOCR-VL) arasındaki farklar için incelendi.
- **Surya OCR** — [GitHub: VikParuchuri/surya](https://github.com/VikParuchuri/surya): Çok dilli sayfa düzeni analizi, satır tespiti ve kompakt (<1B) belge OCR özellikleri için incelendi.
- **OCRTurk Benchmark** — [arXiv:2602.03693](https://arxiv.org/abs/2602.03693), [OCRTurk yöntem bölümü (S4)](https://arxiv.org/html/2602.03693v1#S4), [GitHub: metunlp/ocrturk](https://github.com/metunlp/ocrturk): 180 Türkçe belge (akademik makale, tez, sunum, makale) üzerinde basılı/yapısal OCR kıyaslaması için incelendi. **[Kaynak]** Yöntem bölümüne göre OCRTurk, PaddleOCR kütüphanesinden **PaddleOCR-VL** aracını çalıştırmaktadır (`PP-OCR` değil). *Örneklem sınırı:* Bu çalışma basılı ve yapısal belgeleri ölçer; serbest Türkçe el yazısı başarısını doğrudan temsil etmez.

## Bulgular

### 1. Doğrulanmış Form Kapsamı, Çalışma Varsayımları ve İşletim Kısıtları

- **[Kaynak: Form envanteri — incelenen iki boş form örneğiyle sınırlı]** **El yazısı alanları:** [Form envanteri](../form/README.md) kapsamında incelenen iki boş *Öğrenci Memnuniyet ve Katılım Anketi* fotoğrafında:
  - 1. sayfadaki üst bilgi alanlarının basılı etiketleri sırasıyla **`Bölümü`**, **`Programı`**, **`Uyruk`** ve **`Cinsiyet`** biçimindedir; her alan ayrı satırda ve yazma alanı etiketin sağındadır. Bu örnekte ad veya soyad alanı bulunmamaktadır.
  - 2. sayfadaki açık uçlu bölümde, kendi tablosu içinde solda **5 soru** ve sağda her soruya karşılık gelen geniş bir yazma alanı yer alır.
  - Bu gözlem incelenen tek düzenle sınırlıdır; başka baskı veya sürüm varyantları bulunup bulunmadığı `#1` kapsamında açık kalmaktadır.
- **[Varsayım — ekip bildirimi]** **Tek toplu okuma akışı ve hacim:** Sınav sonrasında yaklaşık **200 form** toplanıp toplu olarak okunacaktır (aylık ~300 forma tekabül eder; ayrı ikinci bir okuma süreci öngörülmemektedir). Dayanak: [Issue #3 ekip varsayımı yorumu](https://github.com/yusufduman78/anket-tarama/issues/3#issuecomment-7128456085). **[Çıkarım]** Gerçek zamanlı okuma zorunlu olmadığından, toplu (batch) işleme akışında form başına saniyeler düzeyindeki yerel çalışma süreleri kabul edilebilir olabilir; kesin süre eşiği pilot ölçümüyle doğrulanmalıdır.
- **[Varsayım — ekip bildirimi]** **Hedef donanım:** Kurum içinde **4 GB VRAM**'e sahip giriş seviyesi bir ekran kartı varsayılmaktadır ([Issue #3 yorumu](https://github.com/yusufduman78/anket-tarama/issues/3#issuecomment-7128456085)). Kesin GPU modeli, sürücü/CUDA desteği ve sistem RAM miktarı henüz doğrulanmamıştır.
- **[Kaynak: AGENTS.md, CONTRIBUTING.md]** **Veri gizliliği:** Gerçek doldurulmuş formlar ve kişisel veriler kurumun yetkilendirdiği ortamda tutulmalıdır; haricî YZ araçlarına ve servislerine gönderilemez. Bu nedenle **tamamen yerel (çevrimdışı / on-premise)** çalışan modeller birincil adaydır.
- **[Çıkarım / Öneri]** **Bölge bazlı kırpma:** İncelenen form düzeninde el yazısı alanları ayrı bölümlerde ve kendi tablo sınırları içinde yer aldığından, el yazısı alanlarının önce hizalanıp **bölge bazlı kırpılması (ROI cropping)** ve ölçek tablosunun (#2) el yazısı modeline hiç gönderilmeden ayrı okunması öngörülmektedir.

### 2. Kısa Alanlar ile Açık Uçlu Yanıtların Ayrımı *(Çıkarım / Öneri)*

[Form envanterinde](../form/README.md) incelenen örnekteki 4 üst kısa alan (`Bölümü`, `Programı`, `Uyruk`, `Cinsiyet`) ile 2. sayfadaki 5 açık uçlu yanıt alanı farklı riskler ve doğrulama stratejileri gerektirir:

| Boyut | Kısa Alanlar (`Bölümü`, `Programı`, `Uyruk`, `Cinsiyet`) | Açık Uçlu Yanıtlar (5 soruluk tablo alanı) |
| --- | --- | --- |
| **Beklenen değer kümesi** | **[Çıkarım]** `Cinsiyet` kapalı küme; `Bölümü`, `Programı` ve `Uyruk` ise kurumun bilinen bölüm/program listeleri ve standart uyruk adlarıyla sınırlı **yarı-kapalı sözlük** yapısındadır (kısaltma veya yazım varyantları olabilir). | **[Çıkarım]** Serbest Türkçe metin; cümle içi dil bağlamı ve ek yapısı güçlüdür. |
| **Ana hata riski** | **[Çıkarım]** Kısaltmalar (ör. "Bilg. Müh."), el yazısı bozulmaları ve `ç, ğ, ı, İ, ö, ş, ü` karışmaları; küçük VLM'lerin yakın ama yanlış bir kelime üretmesi. | **[Çıkarım]** Satır kayması, bitişik/eğik yazıda harf düşmesi veya satır atlama; yazının tablo hücresi sınırlarının dışına taşması. |
| **Doğrulama yaklaşımı** | **[Öneri]** Ham okuma çıktısını `#4` kurallarıyla puanladıktan sonra, iş akışı katmanında kurum sözlüğüyle benzerlik eşleştirme; eşik altında kalan veya kısaltması çözülemeyen alanları insan incelemesine (HITL) yönlendirme. | **[Öneri]** Karakter/kelime hata oranı (CER/WER) odaklı değerlendirme; boş/kısmen okunabilir/okunaksız kutuların insan incelemesine işaretlenmesi. |

### 3. Aday Yaklaşımlar ve Donanım Kısıtı Değerlendirmesi *(Kaynak + ölçülmemiş tahmin)*

> **Önemli bellek notu (`[Çıkarım]`):** Aşağıdaki **model ağırlık boyutu** değerleri parametre sayısı ve kuantizasyon bit genişliğinden yapılan yaklaşık dosya/ağırlık tahminleridir. Çalışma anındaki **tepe VRAM** ve **OOM (bellek taşması)** davranışı; görsel kodlayıcı (`mmproj`), girdi görsel çözünürlüğü (görsel token sayısı), KV önbelleği ve çalıştırma motoruna (`llama.cpp`, Ollama, PyTorch/vLLM) göre değişir ve **henüz 4 GB GPU üzerinde ölçülmemiştir**.

| Aday / Kategori | Mimari ve Tip | Model Ağırlık Boyutu *(tahmin)* | 4 GB VRAM Çalışma Belleği Notu *(ölçülmemiş tahmin)* | Türkçe El Yazısı ve Kapsam Notu |
| --- | --- | --- | --- | --- |
| **Qwen2.5-VL-3B-Instruct** / **Qwen3-VL-2B-Instruct** *(GGUF `Q4_K_M`)* | **[Kaynak]** Kompakt çok dilli VLM (2B–3B), `llama.cpp` / Ollama | ~2.0–2.5 GB (4-bit LLM; `mmproj` ayrı) | **[Tahmin — ölçülmemiş]** Tam yüksek çözünürlüklü A4 sayfada 4 GB sınırı aşılabilir; küçük kırpılmış alan görselleriyle (ROI) 4 GB kartta sınanmaya değer birincil aday. | **[Çıkarım]** Çok dilli OCR ve bağlam desteği sayesinde ince ayar (fine-tune) gerektirmeden Türkçe el yazısı için güçlü başlangıç adayı; gerçek CER/WER ölçülmedi. |
| **Qwen3-VL-4B-Instruct** *(GGUF `Q4_K_M`)* | **[Kaynak]** Kompakt çok dilli VLM (4B) | ~3.0–3.5 GB (4-bit LLM; `mmproj` ve bağlam eklenir) | **[Tahmin — ölçülmemiş]** 4 GB VRAM'de çalışma belleğiyle taşma / CPU offload riski yüksek; **6–8 GB VRAM B planı** için daha uygun aday. | **[Çıkarım]** 2B–3B sınıfına göre daha yüksek dil-görsel kapasitesi beklenir; Türkçe el yazısı kazancı ölçülmedi. |
| **DeepSeek-OCR (~3.4B)** | **[Kaynak]** Optik sıkıştırma tabanlı VLM/OCR | BF16 ~6.8 GB; 4-bit kuantize ~2.5–3.5 GB | **[Tahmin — ölçülmemiş]** BF16 4 GB'a sığmaz; 4-bit kuantize ve küçük kırpımlarla 4 GB sınırında sınanmalıdır. | **[Kaynak + Çıkarım]** Yapısal belge ve tablolarda hedeflenmiştir; serbest Türkçe el yazısındaki başarısı doğrulanmamıştır. |
| **PaddleOCR-VL** | **[Kaynak]** PaddleOCR ekosistemindeki VLM tabanlı belge ayrıştırma aracı | Kompakt VLM sınıfı (~1B–2B ölçeği; kesin çalışma belleği ölçülmedi) | **[Tahmin — ölçülmemiş]** Düşük kaynaklı çalışma hedeflenir; ancak 4 GB kartta tepe VRAM ve hız sınanmamıştır. | **[Kaynak: OCRTurk S4]** Basılı/yapısal 180 Türkçe belgede (OCRTurk) en yüksek genel başarıyı elde eden araçtır; ancak bu sonuç **serbest el yazısı için doğrudan geçerli değildir**. |
| **PaddleOCR (PP-OCR)** | **[Kaynak]** Klasik metin tespit (DBNet) + tanıma (CRNN/SVTR) boru hattı | Düşük (<1 GB ağırlık; CPU dostu) | **[Tahmin — ölçülmemiş]** 4 GB GPU veya yalnızca CPU üzerinde düşük bellek tüketimi beklenir. | **[Çıkarım]** Basılı metin ve kutu/satır tespitinde güçlüdür; serbest/bitişik el yazısında sınırlı kalır. Tek başına el yazısı okuyucu yerine **ön işleme / satır tespit katmanı** ve referans (baseline) olarak değerlendirilmelidir. |
| **Surya OCR** | **[Kaynak]** Kompakt (<1B) çok dilli sayfa düzeni ve belge OCR aracı | Düşük (<2 GB ağırlık) | **[Tahmin — ölçülmemiş]** 4 GB GPU üzerinde çalışma olasılığı yüksektir; tepe VRAM ölçülmemiştir. | **[Çıkarım]** Çok dilli satır/düzen tespitinde yardımcı katman olarak uygundur; serbest el yazısı performansı doğrulanmamıştır. |
| **Microsoft TrOCR** (`trocr-base-handwritten`) | **[Kaynak]** Vision Encoder-Decoder (BEiT + RoBERTa, satır bazlı HTR) | ~1.3–1.5 GB (FP32); FP16 daha düşük | **[Tahmin — ölçülmemiş]** 4 GB GPU ve CPU üzerinde düşük bellek gerektirir; ancak öncesinde satır tespiti gerekir. | **[Kaynak + Çıkarım]** El yazısı satırları için tasarlanmıştır; ancak resmi ağırlıklar İngilizce odaklıdır ve **Türkçe el yazısı için etiketli veriyle ince ayar (fine-tune) maliyeti** doğurur. |
| **LightOnOCR-2-1B** | **[Kaynak]** Kompakt uçtan uca belge VLM (1B) | ~2 GB (BF16) / ~1 GB (kuantize) | **[Tahmin — ölçülmemiş]** Düşük ağırlık boyutuna sahiptir; çalışma belleği ölçülmemiştir. | **[Kaynak]** Basılı belge/PDF odaklıdır; geliştiricileri serbest/bitişik el yazısının birincil hedef olmadığını belirtmektedir. |
| **Chandra (~5.3B)** | **[Kaynak]** Ağır belge/form/el yazısı VLM | BF16 ~10.6 GB | **[Tahmin — ölçülmemiş]** 4 GB VRAM için uygun değildir; yalnızca **8–12+ GB VRAM B planında** (ve ticari lisans kontrolüyle) değerlendirilebilir. | **[Kaynak]** Form, onay kutusu ve yoğun el yazısı desteği hedeflenmiştir; Türkçe el yazısı doğruluğu bu projede ölçülmemiştir. |
| **Bulut API'ler** *(Google Vision, Azure Doc. Intelligence, Gemini/GPT)* | **[Kaynak]** Yönetilen haricî bulut servisi | Yerel VRAM gerekmez | Yerel donanım sınırı yoktur. | **[Kaynak: AGENTS.md, CONTRIBUTING.md]** Gerçek doldurulmuş formlar ve kişisel veriler kurumun yetkilendirdiği ortamda tutulmalıdır; haricî YZ araçlarına gönderilemez. Türkçe el yazısı doğruluğu bu formda **ölçülmemiştir**; yalnızca sentetik örneklerle karşılaştırma referansı (baseline) olarak değerlendirilebilir. |

### 4. Donanım Senaryoları ve B Planları *(Öneri — karar değildir)*

- **Temel Senaryo (4 GB VRAM GPU — ekip varsayımı):**
  - OpenCV ile form hizalama ve alan kırpma (CPU) + yalnızca el yazısı kırpımları için yerel **Qwen2.5-VL-3B** veya **Qwen3-VL-2B** (`Q4_K_M` GGUF, `llama.cpp`/Ollama); alternatif olarak **PaddleOCR-VL** ve **DeepSeek-OCR (4-bit)** pilot testte sınanır.
  - Kısa alanlarda (`Bölümü`, `Programı`, `Uyruk`, `Cinsiyet`) ham çıktı sonrası kurum sözlüğüyle doğrulama; eşleşmeyen/düşük güvenli çıktılar ile belirsiz açık uçlu yanıtların insan onayına (HITL) yönlendirilmesi.
- **B Planı — Daha Düşük Donanım (CPU-only veya ≤2 GB VRAM):**
  - **Seçenek 1:** `llama.cpp` üzerinden tamamen CPU+RAM ile (en az 8–16 GB sistem RAM'i) **Qwen3-VL-2B (Q4_K_M)** çalıştırmak. İşlem süresi belirgin uzar, ancak sınav sonrası ~200 formluk toplu işlem arka planda (batch) tamamlanabilir.
  - **Seçenek 2:** **PaddleOCR (PP-OCR)** veya **Surya** ile satır kırpma + Türkçe ince ayarlı **TrOCR** (CPU'da çalışabilir, fakat Türkçe eğitim/fine-tune verisi ve eğitim maliyeti gerektirir).
- **B Planı — Daha Yüksek Donanım (8–12+ GB VRAM GPU):**
  - **Qwen3-VL-4B** (`Q5_K_M`/`Q8_0`), **Qwen2.5-VL-7B** (`Q4_K_M`), **DeepSeek-OCR** (BF16/Q8_0) veya lisans koşulları uygunsa **Chandra** (kuantize/BF16) ile daha yüksek görsel-dil kapasitesi ve daha az kuantizasyon kaybı sınanabilir.

### 5. Sonraki Aşama İçin Karşılaştırma Ölçütleri *(Öneri — #4 ile hizalı)*

Puanlama ve örneklem düzeni [ornekler-ve-basari-olcutleri.md](ornekler-ve-basari-olcutleri.md#3-başarı-ölçütleri) (`#4`) planıyla birebir uyumlu olmalıdır:
- **Ortak puanlama kuralı (`#4`):** İki metne de **Unicode NFC** uygulanır; baştaki ve sondaki boşluklar kaldırılır, satır sonları ve ardışık boşluklar tek boşluğa indirilir. **Türkçe harfler, büyük/küçük harf ve noktalama korunur.** (Büyük/küçük harf yok sayma kuralı uygulanmaz; böylece `#4` ile çelişki ve Türkçeye özgü `I/ı`, `İ/i` dönüşüm hataları önlenir.)

El yazısı adayları için `#4` metin ölçütlerine ek olarak donanım ve iş akışı ölçütleri ayrı ayrı raporlanmalıdır:

1. **Kısa alanlar (`Bölümü`, `Programı`, `Uyruk`, `Cinsiyet`):**
   - **Birincil ölçüt (`#4`):** Doğru alan kimliğinde tam metin eşleşmesi / okunabilir, boş olmayan referans alan sayısı.
   - **Tanı amaçlı ek ölçütler:** Karakter hata oranı (CER), Türkçe özel karakter (`ç, ğ, ı, İ, ö, ş, ü`) hata oranı, boş alana metin yazma (halüsinasyon) oranı ve iş akışı katmanında **sözlük eşleştirme sonrası doğru sınıf oranı** (ham puandan ayrı raporlanır).
2. **Açık uçlu yanıtlar (2. sayfadaki 5 soru):**
   - **Birincil ölçüt (`#4`):** Doğru soruya bağlı, okunabilir ve boş olmayan cevaplarda toplu **CER** ve **WER**.
   - **Tanı amaçlı ek ölçütler:** Boş kutuya metin uydurma oranı, tek satırlı ve çok satırlı yanıtların ayrı sonuçları.
3. **İş Akışı Ölçütleri ([`#4` başarı ölçütleri](ornekler-ve-basari-olcutleri.md#3-başarı-ölçütleri) ile ayrı raporlanır):**
   - **Otomatik kabul kapsamı:** Otomatik kabul edilen el yazısı alan/yanıt sayısı / beklenen tüm el yazısı alan/yanıt sayısı.
   - **Otomatik kabullerde hata:** Yanlış değerle, yanlış alan/soru kimliğiyle ya da inceleme gerekirken otomatik kabul edilen çıktı sayısı / otomatik kabul edilen çıktı sayısı.
   - **İnsan incelemesi vakalarını yakalama ve iş yükü:** İncelemeye yönlendirilen gerekli vakalar / tüm inceleme gerektiren vakalar; ayrıca toplam yönlendirilen vaka sayısı ve form başına inceleme sayısı (operatör iş yükü).
   - **Eksik çıktı:** Otomatik kabul veya inceleme kaydı oluşmayan beklenen el yazısı alan/yanıt sayısı.
4. **Donanım ve Süre Ölçütleri (4 GB VRAM doğrulaması):**
   - **Tepe VRAM Kullanımı (GB)** ve OOM durumu (hem kırpılmış alan hem tam sayfa koşulunda).
   - **200 Formluk Sınav Sonrası Toplu İşlem Süresi (dakika):** Hizalama/kırpma + tüm el yazısı alanlarının uçtan uca okunma süresi.

## Belirsizlikler ve açık sorular

Aşağıdaki noktalar **henüz doğrulanmamış varsayımlar veya ölçülmemiş iddialardır**:

1. **Gerçek Türkçe el yazısı doğruluğu ölçülmedi:** Qwen2.5-VL-3B, Qwen3-VL-2B/4B, PaddleOCR-VL, PP-OCR ve DeepSeek-OCR modellerinin kurum anketlerindeki tipik Türkçe el yazısı (ayrık/bitişik yazı, kalem kontrastı) üzerindeki gerçek CER/WER değerleri ölçülmemiştir.
2. **4 GB VRAM üzerinde gerçek tepe bellek ve hız ölçülmedi:** Ekip varsayımı olan 4 GB VRAM kartın kesin modeli (CUDA/Vulkan desteği, bant genişliği), görsel token sayısına bağlı tepe VRAM kullanımı ve 200 form için gerçek çalışma süresi henüz doğrulanmamıştır.
3. **Başka baskı veya sürüm farkları doğrulanmadı (#1):** [Form envanteri](../form/README.md) yalnızca 24 Kasım 2026'da paylaşılan iki boş form fotoğrafındaki tek düzeni (`Bölümü`, `Programı`, `Uyruk`, `Cinsiyet` ve 5 açık uçlu soru) doğrulamaktadır; farklı baskı veya soru sürümleri bulunup bulunmadığı açık kalmaktadır.
4. **Kısaltma ve yazım varyantı sıklığı bilinmiyor:** Katılımcıların `Bölümü`, `Programı` ve `Uyruk` alanlarında kullandığı kısaltmaların ne ölçüde standart dışı olduğu ve sözlük eşleştirme eşiğinin nasıl belirleneceği sentetik/pilot örneklerde görülmelidir.
5. **Hacim varsayımı:** Sınav sonrası ~200 form / aylık ~300 form hacmi ekip varsayımıdır; kurumun dönemlik pik hacimleri netleştiğinde toplu işlem süresi bütçesi gözden geçirilmelidir.
6. **Lisans ve kurumsal uyumluluk:** Aday modellerin (özellikle Chandra ve üçüncü parti ince ayar ağırlıklarının) ticari/kurumsal kullanım lisansları karar öncesi tek tek doğrulanmalıdır.

## Karara etkisi

- Bu araştırma notu, el yazısı tanıma motoru seçimi için açılacak **karar kaydına (ADR)** girdi sağlar; şu aşamada herhangi bir model ekip kararı olarak kabul edilmemiştir.
- **Bağlantılı sonraki adımlar:**
  - `#1` kapsamında başka baskı/sürüm farkları ortaya çıkarsa kırpılacak el yazısı alanları ve kutu sınırları güncellenmelidir.
  - `#4` planına uygun sentetik Türkçe el yazısı test örnekleri üzerinde, aynı 4 GB donanım ve kırpım koşullarında öncelikli olarak **Qwen2.5-VL-3B (Q4_K_M)**, **Qwen3-VL-2B (Q4_K_M)**, **PaddleOCR-VL**, **DeepSeek-OCR (4-bit)** ve referans olarak **PaddleOCR (PP-OCR)** karşılaştırılmalıdır.
