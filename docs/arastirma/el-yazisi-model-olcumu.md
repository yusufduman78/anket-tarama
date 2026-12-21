# El Yazısı Okuma Motoru ve Yerel Model Ölçümü (`#74`)

## İlgili issue'lar ve tarih

- **İlgili issue:** [#74](https://github.com/yusufduman78/anket-tarama/issues/74)
- **Bağlantılı issue'lar:** [#3](https://github.com/yusufduman78/anket-tarama/issues/3) (Türkçe el yazısı araştırması), [#4](https://github.com/yusufduman78/anket-tarama/issues/4) (başarı ölçütleri), [#17](https://github.com/yusufduman78/anket-tarama/issues/17) (çıktı biçimi), [#19](https://github.com/yusufduman78/anket-tarama/issues/19) (veri işleme ortamı ve 4 GB VRAM kısıtı), [#34](https://github.com/yusufduman78/anket-tarama/issues/34) (karar 0004 hazırlığı), [#35](https://github.com/yusufduman78/anket-tarama/issues/35) (toplu tarama pilotu), [#67](https://github.com/yusufduman78/anket-tarama/issues/67) (sözleşme v2)
- **Tarih:** 2026-12-02

İşaretler: **[Doğrulanmış]** bu oturumda doğrudan çalıştırılan kod ve ölçüm çıktılarıyla gözlemlenmiş bulgu; **[Varsayım]** henüz kurum bilgisayarında ölçülmemiş donanım/hacim kabulü; **[Öneri]** Karar 0004 ve sonraki prototip adımları için öneri.

---

## 1. Kapsam ve test ortamı

- **[Doğrulanmış] Test ortamı:** Apple M5 (16 GB birleşik bellek, macOS), Ollama `0.40.19` (`127.0.0.1:11434`, tamamen çevrimdışı yerel çağrılar). Sistemde `tesseract` CLI kurulu olmadığı için klasik OCR temel çizgisi bu makinede çalıştırılamamıştır.
- **[Doğrulanmış] Değerlendirilen iki veri kümesi:**
  1. `tarama-2026-11-30/` (`docs/arastirma/pilot-ornekleri/tarama-2026-11-30/`): Gerçek yazıcı + toplu tarayıcı çıktısı 6 form (`form-01.pdf` boş, `form-02.pdf`–`form-06.pdf` gerçek Türkçe/karma el yazısı, ters taranmış sayfalar dahil). Form başına 9 metin kutusu (`UST_BOLUM`, `UST_PROGRAM`, `UST_UYRUK`, `UST_CINSIYET` + `ACIK_01`–`ACIK_05`) olmak üzere toplam **54 kutu** (`9` boş referans, `45` dolu el yazısı referansı: `20` kısa alan + `25` açık uçlu alan).
  2. `aday-v1` (`docs/arastirma/pilot-ornekleri/aday-form/`): `geometri.json` v2 sözleşmesiyle üretilmiş `aday-form-bos.pdf` (9 boş) ve `aday-form-sentetik.pdf` (`PILOT-A`, 9 bilgisayar yazılı dolu alan) olmak üzere toplam **18 kutu**.
- **[Doğrulanmış] Puanlama (`#4`):** Kısa alanlarda `ham_deger` için tam eşleşme ve Türkçe küçük harf (`İ->i`, `I->ı`) eşleşmesi; açık uçlu alanlarda toplam grafem düzenleme hatasının toplam referans grafem sayısına bölünmesiyle mikro **CER** ve kelime düzenleme hatasıyla **WER** ölçüldü (`prototip/elyazisi/kiyasla.py`). Süre hesabı motor çağrısı yapılan dolu/ön-filtreden geçen kutular üzerinden ortalama `sn/alan` olarak ve 200 form × 9 kutu = 1.800 kutu için kaba toplu çalışma süresi (`(sn/alan × 1800) / 60`) biçiminde raporlandı.

---

## 2. Kırpma ve boş kutu ön filtresi bulguları

- **[Doğrulanmış] Eski kırpıcının gerçek taramada başarısızlığı ve çözümü:** Mevcut çizgi tabanlı `kirp()` yolu, gerçek `tarama-2026-11-30/` sayfalarındaki noktalı gri çerçeveler yüzünden 12 sayfanın 11'inde kırpma çıkaramıyordu. Yeni eklenen `kirp_hizali()` akışı `#48` `Hizalayici` ile sayfayı boş şablona hizaladıktan sonra şablondaki her üst satırda basılı etiketin (`Bölümü:`, `Programı:`, `Uyruk:`, `Cinsiyet:`) bittiği gerçek x sütununu tespit eder ve şablon farkı (`SAB_FARK_ESIK = 38`, `BOS_PIKSEL_ESIK = 25`, `BOS_ORAN_ESIK = 0.0005`) ile boş kontrolü yapar.
  - Sonuç: `tarama-2026-11-30/` içinde **54/54** kutu, `aday-v1` sözleşme yolu (`kirp_sozlesme()`) ile **18/18** kutu eksiksiz kırpıldı.
  - Başlangıçta sabit yüzde (`%11`) etiket payı `form-02` `UST_BOLUM` alanındaki `B` harfinin sol kenarını keserken, satır bazlı etiket sonu tespiti bu kesmeyi tamamen giderdi.
- **[Doğrulanmış] Boş kutu ön filtresi ve `form-01 ACIK_04` bulgusu:**
  - `aday-v1` boş formda **9/9**, `tarama-2026-11-30` boş formda (`form-01.pdf`) **8/9** boş kutu deterministik ön filtreyle yakalanarak VLM'e hiç gönderilmedi (`0–9` koyu piksel, oran `<= 0.00015`).
  - `form-01.pdf` içindeki `ACIK_04` hücresinde baskı/tarama kaynaklı silik leke nedeniyle şablon farkı `288` koyu piksel (`0.00525` oran) ölçtü; bu tek kutu ön filtreden geçerek VLM'e ulaştı.
- **[Doğrulanmış] İsteğe bağlı VLM çağrı parametreleri:** `OllamaMotoru` varsayılan olarak `"think": False`, `"temperature": 0.0`, `"num_predict": 160` ve `"keep_alive": "5m"` gönderir; görsellerin en uzun kenarı `VLM_MAX_KENAR = 1024` ile sınırlandırılır.

---

## 3. Model karşılaştırma sonuçları

### 3.1. Gerçek el yazısı taramaları (`tarama-2026-11-30/` — 6 form, 54 kutu)

| Motor | Ağırlık | 4 GB VRAM Uyumu *(Çıkarım)* | Kırpım | Boş doğru | Yanlış boş | Boş halüsinasyon | Kısa tam (Ham / Tr-küçük) | Açık CER | Açık WER | Toplam (sn/alan) | 200 form tahmini |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `kirpma` *(Motorsuz)* | - | Tam (CPU) | 54/54 | 8/9 | 0 | 0 | - | - | - | 0.0s (0.0s) | ~0 dk |
| `ollama:qwen3.5:4b` | 3.4 GB | Uygun (`~3.4 GB` Q4_K_M + görsel KV) | 54/54 | 8/9 | 0 | 1 | **3/20 (4/20)** | **0.266** | **0.646** | **30.56s (0.66s)** | **~19.8 dk** |
| `ollama:qwen3-vl:4b-instruct` | 3.3 GB | Uygun (`~3.3 GB` Q4_K_M + görsel KV) | 54/54 | 8/9 | 0 | **0** | 2/20 (2/20) | 0.316 | 0.708 | 194.38s (4.23s) | ~126.9 dk |
| `ollama:qwen3-vl:2b-instruct` | 1.9 GB | Rahat (`~1.9 GB` Q4_K_M) | 54/54 | 8/9 | 0 | 1 | 2/20 (2/20) | 0.318 | 0.739 | 153.80s (3.34s) | ~100.2 dk |
| `ollama:qwen2.5vl:3b` | 3.2 GB | Uygun (`~3.2 GB` + dinamik çöz.) | 54/54 | 8/9 | 0 | 1 | 1/20 (1/20) | 1.351 | 1.723 | 179.71s (3.91s) | ~117.3 dk |
| `ollama:glm-ocr` | 2.7 GB | Rahat (`~2.7 GB` F16, 1.3B top.) | 54/54 | 8/9 | 0 | 1 | 1/20 (1/20) | 1.644 | 2.538 | 21.96s (0.48s) | ~14.4 dk |
| `ollama:qwen3-vl:2b` *(varsayılan thinking)* | 1.9 GB | Uygun değil (token bütçesi yanıyor) | 54/54 | 8/9 | 0 | 0 | 0/20 (0/20) | 0.938 | 0.969 | 286.97s (6.24s) | ~187.2 dk |

### 3.2. Sözleşme v2 sentetik formları (`aday-v1` — 2 form, 18 kutu)

| Motor | Kırpım | Boş doğru | Yanlış boş | Boş halüsinasyon | Kısa tam (Ham / Tr-küçük) | Açık CER | Açık WER | Toplam (sn/alan) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `kirpma` *(Motorsuz)* | 18/18 | 9/9 | 0 | 0 | - | - | - | 0.0s (0.0s) |
| `ollama:qwen3.5:4b` | 18/18 | 9/9 | 0 | 0 | **4/4 (4/4)** | **0.000** | **0.000** | 7.28s (0.81s) |
| `ollama:qwen3-vl:4b-instruct` | 18/18 | 9/9 | 0 | 0 | 3/4 (3/4) | **0.000** | **0.000** | 41.46s (4.61s) |
| `ollama:qwen3-vl:2b-instruct` | 18/18 | 9/9 | 0 | 0 | **4/4 (4/4)** | 0.009 | 0.071 | 28.72s (3.19s) |
| `ollama:qwen2.5vl:3b` | 18/18 | 9/9 | 0 | 0 | 3/4 (3/4) | **0.000** | **0.000** | 37.59s (4.18s) |
| `ollama:glm-ocr` | 18/18 | 9/9 | 0 | 0 | **4/4 (4/4)** | 0.009 | 0.071 | **3.83s (0.43s)** |
| `ollama:qwen3-vl:2b` *(varsayılan thinking)* | 18/18 | 9/9 | 0 | 0 | 0/4 (0/4) | 1.000 | 1.000 | 60.17s (6.69s) |

---

## 4. Hata analizi ve gözlemler

1. **[Doğrulanmış] `qwen3-vl:2b` vs `qwen3-vl:*-instruct` Ollama şablon tuzağı:**
   - Ollama'da etiket belirtilmeden çekilen `qwen3-vl:2b` (`qwen3vl`, 2.1B) ve `qwen3-vl:4b` modelleri varsayılan olarak `qwen3-vl-thinking` şablonuyla geliyor. Yapılan doğrudan API testinde (`/api/generate` ve `/api/chat`), `"think": False` gönderilmesine rağmen her iki model de `thinking` alanına belirteç üretmeye devam etti (`64` belirteçlik denemede `qwen3-vl:2b` 187 karakterlik düşünme sonrasında `'Merhaba'`, `qwen3-vl:4b` ise 233 karakterlik düşünme sonrasında `''` döndürdü). Bu nedenle `num_predict=160` sınırında `qwen3-vl:2b` çoğu el yazısı kutusunda yanıt üretmeden boş döndü (`0/20`, `0.938` CER, `6.24 sn/alan`).
   - Aynı ailenin düşünmesiz **`-instruct`** etiketleri (`qwen3-vl:4b-instruct` ve `qwen3-vl:2b-instruct`) bu sorunu tamamen çözdü (`0.316` ve `0.318` CER).

2. **[Doğrulanmış] Hız ve doğruluk dengesi (`qwen3.5:4b` açık ara önde):**
   - `qwen3.5:4b` (`"think": False` aktifken), en iyi doğruluğu (`0.266` CER, `0.646` WER, `4/20` kısa alan eşleşmesi; sentetik `aday-v1`'de `0.000` CER ve `4/4`) en yüksek pratik hızla (`0.66 sn/alan`, 200 form için `~19.8 dk`) birleştirdi.
   - `qwen3-vl:4b-instruct` (`0.316` CER) ve `qwen3-vl:2b-instruct` (`0.318` CER) benzer hata oranlarına inse de aynı Apple M5 GPU'da **5–6 kat daha yavaş** kaldı (`4.23` ve `3.34 sn/alan`, 200 formda `~100–127 dk`).

3. **[Doğrulanmış] Kısa ve açık uçlu gerçek el yazısı hataları:**
   - **Türkçe karakterler (`ç, ğ, ı, İ, ö, ş, ü`):** Zor ve bitişik el yazılarında tüm kompakt VLM'ler benzer ses/harf kaymaları yaşadı (`qwen3.5:4b`: `"Mühendislik"` -> `"Müheendri"`, `"Türkiye"` -> `"Turbaze"`, `"Çift monitör kullanımı"` -> `"gift monitor bulunma"`, `"Su sebilinin her katta olması"` -> `"Su sebilinla her kätte almusi"`). Kısa alanlarda ham tam eşleşme en iyi modelde dahi `3/20` (Türkçe küçük harfte `4/20`) düzeyinde kaldı; bu da kurum sözlüğü (`sozluk_eslestir`) ve zorunlu insan incelemesi katmanının vazgeçilmez olduğunu doğruluyor.
   - **Çok satırlı el yazısı (`TARAMA-04 ACIK_01`):** Referans `"Ahmet mehmet ali kerem neco\nbaran enes emir"` metnini `qwen3.5:4b` tek satır birleşimiyle `0.093` CER (`"Ahmet mehmet ali terem necu baron nes emir"`) ile neredeyse eksiksiz okudu; `qwen3-vl:4b-instruct` `0.140` CER aldı; `qwen2.5vl:3b` ise tekrar döngüsüne girerek (`7.395` CER) metni bozdu.
   - **`"Yok."` yanıtı (`TARAMA-05 ACIK_02`):** Hiçbir model gerçek katılımcı yanıtı `"Yok."`'ı boş alan sanıp düşürmedi (`yanlis_bos = 0`), ancak küçük modeller tek kelimelik el yazısını okumakta zorlandı (`qwen3.5:4b`: `"yot..."`, `qwen3-vl:4b-instruct`: `"301."`, `qwen3-vl:2b-instruct`: `"yazısı yoktur."`, `qwen2.5vl:3b`: `"707"`).
   - **Tekrar / yönerge yankısı arızaları:**
     - `glm-ocr` (F16, 1.3B) basılı/sentetik `aday-v1`'de mükemmel sonuç (`4/4`, `0.009` CER, `0.43 sn/alan`) vermesine karşın Türkçe el yazısında yönerge cümlesini veya İngilizce yorumları yankılayıp tekrarladı (`"Wait, the word 'kutuda' is actually 'kutuda'..."`, `TARAMA-06 ACIK_02` CER `48.667`).
     - `qwen2.5vl:3b` birden fazla gerçek el yazısı kutusunda uydurma anket metinleri (`"Müşteri memnuniyetini ölçmek için..."`) veya tekrar döngüleri üretti (`1.351` CER).
     - `qwen3-vl:4b-instruct` yalnız `TARAMA-04 UST_BOLUM`'de `"A: B: 1: 1: ..."` tekrarına düştü; diğer alanlarda döngüye girmedi.

4. **[Doğrulanmış] Boş leke kutusu (`form-01 ACIK_04` — 288 koyu piksel) davranışı:**
   - Ön filtreden sızan silik lekeli boş kutuda `qwen3-vl:4b-instruct` boş döndürerek (`""`, `bos_halusinasyon = 0`) tek temiz davranışı sergiledi.
   - `qwen3.5:4b` (`"Bu soruya cevap veremiyorum."`), `qwen3-vl:2b-instruct` (prompt yankısı), `qwen2.5vl:3b` (`"1. Sınıfın adı:"` listesi) ve `glm-ocr` (`"Turkish text: No English text is present."`) halüsinasyon üretti.

---

## 5. Issue #81 doğruluk artırma deneyleri ve hibrit mimari (2026-12-02)

PR #79'daki taban ölçüm sonrasında [Issue #81](https://github.com/yusufduman78/anket-tarama/issues/81) kapsamında dört iyileştirme adımı (`E1`–`E4`) ile Türkçe OCR özel modelleri (`MoganOCR-TR-1.5`, `gemma3:4b`, `deepseek-ocr`) `tarama-2026-11-30/` (54 gerçek kutu) üzerinde veri sızıntısı olmadan kıyaslandı:

- **E1 (Sıkı mürekkep kırpması + gamma/kontrast + 2x–3x büyütme + beyaz kenar):** Üst bilgi kutularının sağındaki ~600 px boş alan atılıp `gamma=1.65` ile kurşun kalem izi güçlendirildi (`on_isle_el_yazisi`). Tek başına bu adım, aynı `qwen3.5:4b` modelinde açık uçlu CER'i `0.266` → `0.216`'ya düşürdü (`112` → `91` harf hatası).
- **E2 / E2_hibrit (Alan bağlamı):** Tüm alanlara soru metni eklemek açık uçlu yanıtlarda soru yankısına yol açtı (`0.216` → `0.340` CER); ancak alan bağlamı **yalnızca üst kısa alanlara** (`Bölümü`, `Programı`, `Uyruk`, `Cinsiyet`) verildiğinde (`E2_hibrit`), kısa alan tam eşleşmesi `4/20` → **`9/20`**'ye yükseldi ve açık uçlu CER `0.216` olarak korundu.
- **E3_hibrit (Yalnız kısa alanda 2. katman Türkçe düzeltme):** `ham_deger` korunarak üretilen muhafazakâr 2. katman önerisi kısa alanları `9/20` → **`12/20` (%60)** düzeyine çıkardı (`Nigeriya` → `Nijerya`, `Mihendislik` → `Mühendislik`); açık uçlu metinde ise kelimeleri aşırı düzeltme riski nedeniyle kapalı bırakıldı.
- **E4 (Büyük model vs Türkçe özel OCR modeli):** `qwen3.5:9b` (7.6 GB), `4B` modele göre açık uçlu CER'i yalnızca 2,1 puan iyileştirdi (`0.216` → `0.195`) ama 2 kat süre ve 4 GB karta sığmayan VRAM istedi. Buna karşılık Hugging Face'teki **Türkçe belge OCR fine-tune'u 2B `moganai/MoganOCR-TR-1.5-GGUF:Q8_0`** (3.2 GB, Apache-2.0) açık uçlu el yazısında `9B`'yi de geçerek **`0.123` CER (`%12,3`)**, **`0.462` WER** ve **`0` boş halüsinasyonu** (`<figure/>` süzgeciyle) elde etti (`0.47 sn/alan`, ~14 dk / 200 form). Yalnızca 5 kısa tek-kelimelik kutuda boş döndürme zafiyeti gösterdi (`7/20`).
- **Hibrit yönlendirme (`HibritMetinMotoru`):** Kısa alanlarda `qwen3.5:4b` (`E2_hibrit` + `--son-duzeltme`) ve açık uçlu alanlarda `MoganOCR-TR-1.5` birlikte kullanıldığında her iki sınıf da 4 GB VRAM bandında kalarak en yüksek ortak sonucu verdi. Toplu taramalarda 4 GB kartta model takası yaşamamak için 200 formda önce tüm üst kısa alanlar (1. geçiş, ~3 dk), ardından tüm açık uçlu alanlar (2. geçiş, ~11–17 dk) okunabilir (**tek anda bellekte yalnızca 1 model**).

### 5.1. Deney ve yeni model karşılaştırma tablosu (`tarama-2026-11-30/` — 54 kutu)

| Yapılandırma / Model | Boyut | Boş doğru | Halüsinasyon | Kısa tam (Ham / Öneri) | Açık CER | Açık WER | Hız (sn/alan) | 200 form tahmini |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Taban (`qwen3.5:4b`, ham kırpım — PR #79) | 3.4 GB | 8/9 | 1 | 3/20 (4/20) | 0.266 | 0.646 | 0.66s | ~19.8 dk |
| `E1` (`qwen3.5:4b`, sıkı kırpma/büyütme) | 3.4 GB | 8/9 | 1 | 4/20 (4/20) | 0.216 | 0.631 | 0.73s | ~21.9 dk |
| `E2` (`qwen3.5:4b`, tüm alanlara soru bağlamı) | 3.4 GB | 8/9 | 1 | 9/20 (9/20) | 0.340 | 0.769 | 0.65s | ~19.5 dk |
| `E2_hibrit` (`qwen3.5:4b`, yalnız kısa bağlam) | 3.4 GB | 8/9 | 1* | 9/20 (9/20) | 0.216 | 0.631 | 0.57s | ~17.1 dk |
| `E3_hibrit` (`qwen3.5:4b` + 2. katman kısa öneri) | 3.4 GB | 8/9 | 1* | **12/20 (12/20)** | 0.216 | 0.631 | 0.46s | ~13.8–20 dk |
| `gemma3:4b` (`E3_hibrit`) | 3.4 GB | 8/9 | 1 | 6/20 (8/20) | 0.211 | 0.600 | 0.58s | ~17.4 dk |
| `qwen3.5:9b` (`E2_hibrit` / `E3_hibrit`) | 7.6 GB | 8/9 | **0** | 8/20 (12/20) | 0.195 | **0.477** | 1.11–1.24s | ~33–37 dk |
| `deepseek-ocr` (`Free OCR.`) | 6.7 GB | 8/9 | 1 | 1/20 (1/20) | 4.793 | 7.015 | 3.66s | ~109.8 dk |
| `MoganOCR-TR-1.5-GGUF:Q8_0` *(üretim kodu)* | 3.2 GB | 8/9 | **0** | 7/20 (7/20) | **0.123** | **0.462** | **0.47s** | **~14.1 dk** |
| **`hibrit(qwen3.5:4b + MoganOCR-TR-1.5)` + `--son-duzeltme` *(üretim)*** | ≤3.4 GB | 8/9 | **0** | **9/20 (öneri: 12/20)** | **0.123** | **0.462** | 0.68s | ~20.4 dk |

*\*Üretim kodunda eklenen yönerge-yankısı filtresi ve `<figure/>` süzgeci sonrası son üretim doğrulamasında boş halüsinasyon **`0`** olarak ölçüldü.*

---

## 6. Karar 0004 ve sonraki adımlar için öneri

- **[Öneri — Karar 0004 birincil adayı]:** 4 GB VRAM sınıfı tek-model kurulumda **`ollama:qwen3.5:4b`**, hibrit (iki geçişli toplu) kurulumda ise **kısa alanlarda `ollama:qwen3.5:4b` (`oneri` katmanıyla %60 eşleşme) + açık uçlu alanlarda `hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0` (%12.3 CER, `0` halüsinasyon)** önerilir *(kesin 4 GB VRAM / OOM testi kurum PC'de doğrulanmalıdır — [Varsayım])*.
- **[Öneri — Form tasarımı]:** Yeni şablonlarda `Cinsiyet`, `Programı` ve `Uyruk` alanlarının el yazısı yerine işaretleme kutusuna (OMR) dönüştürülmesi kısa alan hatasını sıfırlayarak el yazısı yükünü yalnızca serbest açık uçlu sorulara indirir.
- **[Doğrulanmış / Öneri] Emniyet ve otomatik kabul:** Üretim kodunda `supheli_zayif_iz` ara bandı (`11 pt -` gibi zayıf izleri `otomatik kabul` yerine incelemeye ayırır) ve `done_reason == "length"` (`yanit_kesildi`) uyarısı eklendi; tüm dolu el yazısı alanlarında otomatik kabul kapalı kalmalı, çıktılar `#18` insan incelemesinde taslak öneri olarak sunulmalıdır.
- **[Öneri] Kurum donanımı doğrulaması:** Kurum bilgisayarına (Windows + GPU) kurulduğunda `tesseract` (`tur`) dahil aynı `kiyasla` ölçümü yeniden koşturularak gerçek VRAM ve hız kaydedilmelidir.

---

## 7. Kör test: `tarama-2026-12-01` (`#91`, 2026-12-07)

Karar 0004'teki ayarlar, seçim sırasında hiç kullanılmamış yeni bir küme üzerinde **ayar değiştirilmeden** ölçüldü. Küme `aday-v1` baskısının 3 taramasıdır (`form-01/02/03`). Formlarda 12 kısa alan ve 15 açık uçlu alan var, boş kutu yok; açık uçlu alanlarda toplam 391 grafem bulunuyor. Metin cevap anahtarını (`beklenen.json`) formları dolduranlar yazdı.

**Ortam [Doğrulanmış]:** Windows 11, NVIDIA RTX 4050 Laptop (6 GB), sürücü 621.24, Ollama `0.40.21`. Model özetleri (`/api/tags`, SHA-256):
- `qwen3.5:4b`: `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04` (3 324 173 934 bayt)
- `hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0`: `7bec71fd6bc7f31e993d4c7ff2857ceb0f664199470735369339c21ffab0cc47` (3 220 583 777 bayt)

| Hedef | Motor | Boş halüsinasyon | Kısa tam (Ham / Öneri) | Açık CER / WER | Süre (sn/alan) |
| --- | --- | --- | --- | --- | --- |
| `tarama-2026-12-01` (kör) | B. `qwen3.5:4b` | `0` | `6/12` / `7/12` | `0.110` / `0.451` | `0.56` |
| `tarama-2026-12-01` (kör) | **C. hibrit** | **`0`** | `6/12` / `7/12` | **`0.074`** / `0.451` | `1.46` |
| `tarama-2026-11-30` (tekrar) | B. `qwen3.5:4b` | `1` | `9/20` / `12/20` | `0.233` / `0.661` | `1.45` |
| `tarama-2026-11-30` (tekrar) | C. hibrit | `0` | `9/20` / `12/20` | `0.142` / `0.446` | `1.57` |
| `aday-v1` | B ve C | `0` | `4/4` | `0.000` / `0.000` | `0.52` / `1.47` |

Kör testte C'nin form bazında açık uçlu CER değerleri: `form-01` `1/52`, `form-02` `14/191`, `form-03` `14/148`.

**Bulgular [Doğrulanmış]:**
- Açık uçlu alanlarda C, kör kümede **%7,4 CER** verdi. Bu değer karar 0004'teki %12,3'ün altında ve yeniden açma eşiği olan %20'nin çok altında. Boş kutu halüsinasyonu ölçülemedi, çünkü bu kümede boş kutu yok.
- Bu makinede `tarama-2026-11-30` sonuçları kararla aynı çıkmadı. C'nin CER'i `0.142` (karar: `0.123`), B'ninki `0.233` (karar: `0.216`). B, bir boş kutuda halüsinasyon üretti (karar: `0`). Kısa alan sonuçları birebir aynı. Fark büyük olasılıkla Ollama sürümünden (`0.40.19` → `0.40.21`) ve CUDA/Metal çıkarım farklarından kaynaklanıyor [Varsayım].
- Kısa alanlar zayıf kaldı: `6/12` alan doğru okundu (öneri katmanıyla `7/12`). Hatalar `Kardelen → Kordelen`, `Anket Tarama → Anket Toronun`, `Aktürk Gofret → Atürk GÖRRET` gibi; ayrıca `Örgün` sözcüğünün ilk harfleri düştü. Bu sonuç, kapalı alanları OMR'ye taşıma önerisini destekliyor.
- Hız: Ölçüm aracı formları tek tek okuduğu ve her formda model değiştirdiği için C'nin süresi `1.46 sn/alan` çıktı. Bu, kararda verilen toplu iki geçişli `0.68 sn/alan` değeriyle karşılaştırılabilir değildir.
- Ölçüm sırasında GPU belleğinde en çok `3842 MiB` kullanıldı (`nvidia-smi`, 5 sn aralıkla).
- `form-03` `ACIK_03` alanında anahtar bir satır sonu içeriyor. Puanlama (`metin_normalize`) satır sonunu boşlukla aynı saydığı için modelin buraya boşluk yazması hata sayılmaz; yalnızca sözcükler bitişik yazılırsa 1 grafem hata sayılır (`tests/test_elyazisi.py`, `test_satir_sonu_bosluk_gibi_sayilir`). Bu ölçümde model çıktıları saklanmadığı için hatanın gerçek nedeni bu kayıttan doğrulanamıyor; bundan sonraki ölçümler `--kaydet` ile [`olcum-ciktilari/`](olcum-ciktilari/README.md) altında alan alan saklanır.

---

## 8. Tekrar üretme komutları

**macOS / Linux:**
```bash
python -m prototip.elyazisi.kiyasla --hedef hepsi --motor kirpma --motor ollama:qwen3.5:4b --motor "hibrit:ollama:qwen3.5:4b+ollama:hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0" --son-duzeltme
```

**Windows (PowerShell):**
```powershell
.venv\Scripts\python.exe -m prototip.elyazisi.kiyasla --hedef hepsi --motor kirpma --motor ollama:qwen3.5:4b --motor "hibrit:ollama:qwen3.5:4b+ollama:hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0" --son-duzeltme --json olcum.json
```

## 9. Kısa alan ipucunun şablondaki başlıktan üretilmesi (2026-12-16)

**Sorun.** #81'de kısa alanlara verilen ipucu ("Bu kutu anketin 'Uyruk' alanıdır") alan koduna bağlıydı (`UST_BOLUM`, `UST_PROGRAM`, `UST_UYRUK`, `UST_CINSIYET`). Yeni bir şablondaki "Dönem" gibi bir alan ipucusuz, genel komutla okunuyordu. Bir şablon `UST_UYRUK` kodunu başka bir soru için kullansaydı model yanlış ipucu alacaktı.

**Değişiklik.** Şablonun `geometri.json` dosyasındaki alan başlığı (`etiket` / `metin`) okuyucuya iletilir:
- Bilinen başlık (Bölüm/Bölümü, Program/Programı, Uyruk/Uyruğu, Cinsiyet ve "-nız" biçimleri) → #81'de ayarlanmış ipucu.
- Yeni başlık → aynı kalıpta başlıklı genel ipucu: `Bu kutu anketin 'Dönem' alanıdır. …`.
- Başlık yoksa (eski `mevcut-2026-11` taramaları) → eskisi gibi alan kodu.
- Başlıkla aynı dönen yanıtın ham metni korunur ve Ollama çıktısı operatör incelemesine gider.
- Model yalnız başlığı döndürürse ("Uyruk:") yanıt boş sayılır.
- Açık uçlu alanlara soru metni verilmez; #81'de soru yankısı CER'i `0.216` → `0.340` yapmıştı.

**Ölçüm** (`tarama-2026-11-30`, 20 dolu kısa alan, `qwen3.5:4b`, 2. katman öneri kapalı, Ollama `0.40.19`). Aynı kırpımlar, alan kodu gizlenerek üç komutla okundu:

| Komut | Tam doğru (Tr-küçük) | CER |
| --- | --- | --- |
| İpucusuz genel komut (yeni şablonda önceki davranış) | 4/20 | 0.370 |
| Başlıklı genel ipucu (yeni şablonda bu değişiklik) | **9/20** | 0.296 |
| Ayarlı ipucu (bilinen başlık) | 9/20 | **0.176** |

Bilinmeyen başlıkta yalnız başlığın verilmesi tam doğruyu ayarlı ipucu düzeyine çıkardı; ayarlı ipucu karakter hatasında hâlâ önde. Bu bir geliştirme kümesi ölçümüdür; dört başlığın gerçekten yeni olduğu bir şablonda doğrulanmadı.

**Mevcut şablonda sonuç değişmedi.** `aday-v1` ve `aday-v2` başlıkları eski komutların birebir aynısını üretiyor (`tests/test_etiket_baglami.py`). `tarama-2026-12-01` üzerinde hibrit ölçüm, `main` ile bu değişiklik arasında 27/27 alanda aynı çıktıyı verdi.

**Ölçüm notu: aynı kod iki koşuda farklı çıkabiliyor.** Aynı `main`, aynı makine ve aynı Ollama ile iki ayrı koşuda `tarama-2026-12-01`'in 27 alanından 5'i farklı okundu (açık uçlu CER `0.069` / `0.077`). Sıcaklık 0 olsa da çıkarım tam belirlenimci değil. Küçük farklar karşılaştırılırken her yöntem aynı oturumda ve birden çok koşuyla ölçülmeli.
