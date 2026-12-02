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

## 5. Karar 0004 ve sonraki adımlar için öneri

- **[Öneri — Karar 0004 adayı]:** Yerel el yazısı tanıma motoru olarak birincil aday **`ollama:qwen3.5:4b` (`think=False`)** olmalıdır. 3.4 GB ağırlığıyla 4 GB VRAM sınıfına yaklaşır *(kesin VRAM ve OOM testi kurum PC'de doğrulanmalıdır — [Varsayım])*, gerçek taramada en düşük açık uçlu hata (`0.266` CER), en yüksek kısa alan tutarlılığı (`4/20` Tr-küçük) ve toplu işleme uygun hız (`0.66 sn/alan`, ~20 dk / 200 form) sunar.
- **[Doğrulanmış / Öneri] Otomatik kabul kesinlikle kapalı kalmalı:** En iyi modelin dahi gerçek el yazısında kısa alan ham doğruluğu `%15` (`3/20`) ve açık uçlu CER'i `%26.6` olduğundan, el yazısı alanlarında üretilen metin yalnızca **insan incelemesinde ön-doldurma (taslak öneri)** olarak sunulmalı; `#18` inceleme kuyruğundan insan onayı geçmeden kesinleşmiş yanıt (`katman_b.csv`) olarak yazılmamalıdır.
- **[Öneri] İnce ayar / sertleştirme fikirleri:**
  1. `vlm_metin_temizle` içine yönerge yankısı (`"Basılı kutu çerçevesini yok say"`, `"Bu görselde bir anket formunun"`) süzgeci eklenmeli ve silik leke kutuları için ön filtrede bileşen/kenar yoğunluğu testi değerlendirilmelidir (`form-01 ACIK_04`).
  2. Eğer kurumda 8 GB+ VRAM GPU'lu bir makine sağlanabilirse `qwen3.5:9b` ve `qwen3-vl:8b-instruct` modelleri aynı `kiyasla.py` komutuyla kıyaslanmalıdır.
  3. Kurum bilgisayarına (Windows + GPU) kurulduğunda `tesseract` (Turkish `tur` paketi) dahil aynı ölçüm yeniden koşturularak gerçek VRAM ve hız kaydedilmelidir.

---

## 6. Tekrar üretme komutları

**macOS / Linux:**
```bash
python -m prototip.elyazisi.kiyasla --hedef hepsi --motor kirpma --motor ollama:qwen3.5:4b --motor ollama:qwen3-vl:4b-instruct
```

**Windows (PowerShell):**
```powershell
.venv\Scripts\python.exe -m prototip.elyazisi.kiyasla --hedef hepsi --motor kirpma --motor ollama:qwen3.5:4b --motor ollama:qwen3-vl:4b-instruct --json olcum.json
```
