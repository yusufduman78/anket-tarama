# 0004 — El yazısı okuma için yerel model seçimi ve hibrit akış

- **Durum** — Kabul edildi (kurum donanımı doğrulaması kurulum öncesi koşul olarak açık)
- **Tarih** — 2026-12-07 (öneri ve kabul)
- **Dayanak** — #91 (ekip karar konusu), #3 (Türkçe el yazısı araştırması), #4 (başarı ölçütleri), #17 (çıktı biçimi), #18 (insan incelemesi), #19 (yerel veri işleme ve 4 GB VRAM kısıtı), #34 (uçtan uca prototip), #74 (ilk model kıyası), #81 (doğruluk artırma ve hibrit deneyler), #87 (sözleşme ve web entegrasyonu), #102 (kör test), [el yazısı model ölçüm raporu](../arastirma/el-yazisi-model-olcumu.md), [0003 sözleşme kararı](0003-soru-turu-kutuphanesi.md)

İşaretler: **[Doğrulanmış]** depo test ve ölçüm çıktılarında gözlenen bulgu; **[Varsayım]** henüz kurum bilgisayarında doğrulanmamış donanım/hacim kabulü; **[Karar]** ekip onayıyla kabul edilen seçim.

## Bağlam ve ölçütler

- **[Doğrulanmış] Veri ve ortam:** Değerlendirmeler `tarama-2026-11-30/` (6 form, form başına 4 üst kısa alan + 5 açık uçlu alan = **54 kutu**: `9` boş, `20` kısa el yazısı, `25` açık uçlu el yazısı) ve `aday-v1` (2 sentetik form, **18 kutu**) üzerinde; Apple M5 (16 GB birleşik bellek, macOS) ve yerel Ollama `0.40.19` (`127.0.0.1:11434`) ile tamamen çevrimdışı koşuldu. Bu makinede `tesseract` CLI kurulu olmadığı için klasik OCR temel çizgisi çalıştırılamadı.
- **[Doğrulanmış] Başlangıç sorunu:** #74'te tek geçişli ham kırpımlarla 4B sınıfındaki en iyi yerel model (`ollama:qwen3.5:4b`) gerçek taramalarda **%26,6 açık uçlu CER** ve **3/20 (`4/20` Türkçe-küçük) kısa alan tam eşleşmesi** verdi. Temel nedenler ince uzun şerit kırpımlardaki beyaz boşluk fazlalığı, kısa alanlarda başlık bağlamının yokluğu ve genel VLM'lerin bitişik Türkçe el yazısındaki harf kaymalarıydı.
- **Karar ölçütleri:**
  1. **Gizlilik ve donanım (#19):** Tüm işlem `127.0.0.1` / yerel makinede çevrimdışı kalmalı; kurumsal PC hedefi **4 GB VRAM** sınıfı olmalı (gerekirse CPU/motorsuz geri dönüş bulunmalı).
  2. **Sıfır yanlış otomatik kabul (#4, #17, #18):** Dolu el yazısı alanlarında otomatik kabul kapalı kalmalı, `ham_deger` hiçbir zaman ezilmemeli, zayıf izler (`supheli_zayif_iz`) ve uzunluk kesilmeleri (`yanit_kesildi`) insan incelemesine ayrılmalı.
  3. **Okuma doğruluğu ve halüsinasyon:** Boş kutularda sıfır uydurma metin; kısa ve açık uçlu alanlarda operatör düzeltme yükünü azaltacak en düşük CER/WER.
  4. **Toplu tarama süresi (#35):** ~200 formluk (1.800 el yazısı kutusu) pilot oturumunun kurum PC'sinde pratik sürede tamamlanması ve iki model kullanılıyorsa VRAM takasına yol açmaması.

## Değerlendirilen seçenekler

Tablodaki ölçüm değerleri `tarama-2026-11-30/` (54 kutu, veri sızıntısı olmadan) üzerinde `#74` ve `#81` kapsamında doğrulanmıştır:

| Seçenek | Model / Yöntem | Ağırlık ve 4 GB VRAM | Boş doğru / Halüsinasyon | Kısa tam (Ham / Öneri) | Açık CER / WER | Hız ve 200 form |
|---|---|---|---|---|---|---|
| **A. Motorsuz kırpım (`kirpma`)** | Şablon farkı boş ön filtresi + PNG kırpımı | 0 GB (Tam CPU uyumlu) | `8/9` / `0` | Taslak yok | — | `0.00 sn` (`~0 dk`) |
| **B. Tekil 4B yerel VLM (`E3_hibrit`)** | `ollama:qwen3.5:4b` (sıkı kırpım + kısa alan bağlamı + kısa öneri) | `3.4 GB` (`Q4_K_M`, 4 GB VRAM sınırına uyumlu) | `8/9` / `0`* | `9/20` (`12/20` — %60) | `0.216` / `0.631` | `0.46–0.57 sn/alan` (`~14–20 dk`) |
| **C. İki geçişli hibrit kurulum** | Kısa: `qwen3.5:4b` + 2. katman öneri · Açık: `hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0` | `≤3.4 GB` / geçiş (`MoganOCR` `3.2 GB`, Apache-2.0; bellekte tek model) | `8/9` / **`0`** | **`9/20` (`12/20` — %60)** | **`0.123`** (**%12,3**) / **`0.462`** | `0.68 sn/alan` (`~20.4 dk`; `MoganOCR` `0.47 sn/alan`) |
| **D. 9B genel VLM (`E3_hibrit`)** | `ollama:qwen3.5:9b` | `7.6 GB` (4 GB VRAM'e sığmaz) | `8/9` / `0` | `8/20` (`12/20`) | `0.195` / `0.477` | `1.11–1.24 sn/alan` (`~33–37 dk`) |
| **E. Diğer denenenler ve klasik OCR** | `qwen3-vl:2b/4b-instruct`, `qwen2.5vl:3b`, `glm-ocr`, `deepseek-ocr`, `gemma3:4b`, `tesseract` (`tur`) | `1.9–6.7 GB` / CPU | `8/9` / `0–1` (`glm`/`qwen2.5` tekrar arızalı) | `1/20`–`6/20` (`gemma3`: `8/20`) | `0.211`–`4.793` | `3.3–4.2 sn/alan` (`instruct`), `tesseract` kurum PC'de eksik |

*\*`qwen3.5:4b` ile ilk `E3_hibrit` deneyinde silik lekeli `form-01 ACIK_04` kutusunda 1 boş halüsinasyon gözlenmiş; üretim koduna eklenen yönerge-yankısı ve `<figure/>` süzgeci sonrası son doğrulamada `0` olarak ölçülmüştür.*

- **D ve E neden ana aday değil:** `qwen3.5:9b` (`7.6 GB`) iki kat yavaş olmasına ve 4 GB VRAM'e sığmamasına rağmen açık uçluda 2B Türkçe belge OCR modeli `MoganOCR-TR-1.5`'in gerisinde kaldı (`0.195` vs `0.123` CER). `qwen3-vl:*-instruct` ailesi `5–6` kat yavaş kaldı; `qwen2.5vl:3b`, `glm-ocr` ve `deepseek-ocr` gerçek Türkçe el yazısında tekrar veya prompt yankısı arızaları üretti; `tesseract` (`tur`) klasik baseline'ı ise Windows kurum kurulumunda ayrıca ölçülecektir.

## Karar ve gerekçe

**[Karar] Birincil kurulum olarak Seçenek C (iki geçişli hibrit yerel akış), tek-model sade kurulum olarak Seçenek B (`ollama:qwen3.5:4b`), GPU'suz veya sıkışık donanım için geri dönüş olarak Seçenek A (`kirpma`) seçildi.** Dolu el yazısı alanlarında operatör onayı sürer.

1. **Ortak ön filtre, ön işleme ve güvenlik zinciri:** Tüm el yazısı okumalarında şablon farkı boş ön filtresi (`Bos_mu`), zayıf iz ara bandı (`supheli_zayif_iz`), `done_reason == "length"` (`yanit_kesildi`) tespiti ve `on_isle_el_yazisi` (sıkı mürekkep kırpımı + `gamma=1.65` + büyütme + beyaz kenar) aktif olsun (`#81`, `PR #84`).
2. **Kısa bilgi alanları (`kisa_yazi`):** `ollama:qwen3.5:4b` ile alan başlığı bağlamı (`ALAN_BAGLAMI`) ve isteğe bağlı muhafazakâr 2. katman Türkçe düzeltme (`--son-duzeltme` / web onay kutusu) kullanılsın; ham VLM çıktısı (`ham_deger`) her zaman korunup öneri yalnızca `norm_deger` alanında gösterilsin (`#17`, `#87`).
3. **Açık uçlu alanlar (`acik_uclu`):** Türkçe belge OCR ince ayarlı `hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0` (`<figure/>` temizliğiyle %12,3 CER, 0 boş halüsinasyon) kullanılsın. Toplu taramada 4 GB VRAM'de model değişimini teke indirmek için `toplu_kirpim_oku` ile önce kısa alanlar (1. geçiş), ardından açık uçlu alanlar (2. geçiş) okunsun (`#81`, `#87`).
4. **Otomatik kabul ve insan incelemesi (#17, #18):** Yalnız belirgin boş kutular (`bos_mu=True` ve `supheli_iz=False`) otomatik boş kabul edilsin; tüm dolu el yazısı kutuları insan incelemesi kuyruğuna gitsin ve operatör tek tıkla **"Öneriyi Onayla"** ya da **"Ham Değeri Onayla"** seçebilsin (`PR #88`).
5. **Form tasarımı iyileştirmesi (`0003` devamı):** Yeni hazırlanacak şablonlarda yalnız `Cinsiyet` alanı el yazısı yerine işaretleme kutusuna (`tek_secim` / OMR) taşınması için kuruma önerilir (#14). `Uyruk` ve `Programı` serbest yazı olarak kalmalıdır; bu alanlarda el yazısı okuma hatası (kör testte kısa alanlar `7/12`) model ve ön işleme iyileştirmeleriyle azaltılır, okunan değer her durumda operatör onayından geçer. Bu zayıflık, daha iyi model veya yöntem arayışının gerekçelerinden biridir.

## Kör test ve 4 GB Windows doğrulaması

Karar, seçim sırasında hiç kullanılmamış `tarama-2026-12-01` kümesinde (3 `aday-v1` formu; 12 kısa + 15 açık uçlu alan, 391 grafem, boş kutu yok) **ayar değiştirilmeden** ölçüldü. Cevap anahtarını formları dolduranlar yazdı (#102, [ölçüm raporu §7](../arastirma/el-yazisi-model-olcumu.md)).

| Ortam | Seçenek | Açık CER / WER | Kısa tam (Ham / Öneri) | Boş halüsinasyon | GPU bellek tepesi |
|---|---|---|---|---|---|
| Windows 11, RTX 4050 Laptop 6 GB, Ollama `0.40.21` | B. `qwen3.5:4b` | `0.110` / `0.451` | `6/12` / `7/12` | ölçülmedi¹ | — |
| Windows 11, RTX 4050 Laptop 6 GB, Ollama `0.40.21` | **C. hibrit** | **`0.074`** / `0.451` | `6/12` / `7/12` | ölçülmedi¹ | `3842 MiB` |
| Windows 11 Pro, RTX 3050 Ti Laptop **4 GB**, Ollama `0.40.21` | B. `qwen3.5:4b` | `0.102` / `0.451` | `5/12` / `6/12` | ölçülmedi¹ | `2569 MiB` |
| Windows 11 Pro, RTX 3050 Ti Laptop **4 GB**, Ollama `0.40.21` | **C. hibrit** (iki geçiş) | **`0.074`** / `0.451` | `6/12` / `7/12` | ölçülmedi¹ | `2571 MiB` |

¹ Kör kümede boş kutu yok; boş kutu davranışı aşağıda 30 Kasım kümesi için ayrıca verilmiştir.

- **[Doğrulanmış]** Açık uçlu alanlarda C, kör kümede **%7,4 CER** verdi; kararın %12,3'ünün ve %20 yeniden açma eşiğinin altında. 4 GB kartta sonuç aynı çıktı (`29/391` grafem hata).
- **[Doğrulanmış]** 4 GB kartta C, 27 alanın tamamını motor hatası veya kesilme olmadan işledi (iki geçişte toplam `49,38 sn`). Ollama iki modelin bir bölümünü sistem belleğinde tuttu.
- **[Doğrulanmış] Boş kutu davranışı (30 Kasım kümesi, 9 boş + 45 dolu alan):** 4 GB kartta C ile `8/9` boş alan doğru sınıflandı; `0/9` boş alanda uydurma metin ve `0/45` yanlış boş kabul gözlendi. Kör kümede boş kutu bulunmadığı için bu davranış orada ölçülemedi.
- **[Doğrulanmış]** Kısa alanlar zayıf kaldı (`7/12`, ör. `Anket Tarama → Anket Toronun`). `Cinsiyet` 5. madde uyarınca işaretleme kutusuna taşınabilir; serbest yazı kalan `Uyruk` ve `Programı` için okuma iyileştirmesi gerekiyor.
- **[Doğrulanmış]** `tarama-2026-11-30` tekrar ölçümü kararla birebir aynı çıkmadı (C: `0.142`, karar `0.123`; B bir boş kutuda uydurma metin üretti). Fark büyük olasılıkla Ollama sürümü (`0.40.19` → `0.40.21`) ve CUDA/Metal farkından kaynaklanıyor [Varsayım]. Bu yüzden kurulumda Ollama sürümü sabitlenmelidir.

### Model kaynağı

İki model de Apache-2.0 lisanslıdır. Kurulumda yalnız aşağıdaki özetlerle eşleşen ağırlıklar kullanılır (Ollama `/api/tags`, SHA-256; 6 GB ve 4 GB Windows makinelerinde aynı çıktı):

| Model | SHA-256 | Boyut |
|---|---|---|
| `qwen3.5:4b` | `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04` | 3 324 173 934 bayt |
| `hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0` | `7bec71fd6bc7f31e993d4c7ff2857ceb0f664199470735369339c21ffab0cc47` | 3 220 583 777 bayt |

### Ekip kararı

- Baran: kabul ölçütü olarak kör testi önerdi; sonuç kayıttaki %12,3'e yakın ya da daha iyi çıkarsa karar olduğu gibi kabul edilecekti ([yorum](https://github.com/yusufduman78/anket-tarama/issues/91#issuecomment-7480540240)). Kör testi yaptı ve sonuçları paylaştı ([yorum](https://github.com/yusufduman78/anket-tarama/issues/91#issuecomment-7481321136)).
- Yusuf: kabul yönünde görüş ([yorum](https://github.com/yusufduman78/anket-tarama/issues/91#issuecomment-7482327661)).
- Necmettin: C'yi kurum pilotunun birincil adayı olarak onayladı ve 4 GB Windows ölçümünü ekledi ([yorum](https://github.com/yusufduman78/anket-tarama/issues/91#issuecomment-7482696654)).

## Etkiler ve yeniden değerlendirme koşulları

- **Kurum donanımı doğrulama kapısı (kurulum öncesi koşul):** 4 GB bir dizüstü kartta akış çalıştı, ancak kurumun kendi bilgisayarında ölçülmeden saha kurulumu kesinleşmez. Pilot öncesinde ([Necmettin'in listesi](https://github.com/yusufduman78/anket-tarama/issues/91#issuecomment-7482696654)):
  1. Hedef Windows bilgisayarında aynı Ollama sürümü ve yukarıdaki model özetleriyle soğuk başlangıç, tepe VRAM ve RAM kullanımı, CPU'ya aktarım ve bellek yetersizliğinde geri dönüş ölçülür. `tesseract` (`tur`) aynı örneklerle karşılaştırılır.
  2. Kurumun kullanacağı uygulama akışında 200 form iki geçişte çalıştırılır; toplam süre ve model geçişleri kaydedilir. Operatörün form başına inceleme süresi ve önerilerin düzeltme yükü ayrıca ölçülür.
  3. Üretim tarayıcısından çıkan boş, lekeli ve silik yazılı alanlarda boş alana metin üretme, dolu alanı yanlışlıkla boş kabul etme ve incelemeye yönlendirme sonuçları ayrı sayılır.
- **Yeniden değerlendirme koşulları:**
  - Kurum 4 GB VRAM GPU'sunda `Q8_0` (`3.2 GB`) OOM verirse `MoganOCR-TR-1.5`'in daha düşük nicelemeli (ör. `Q4_K_M`) sürümü denenir veya tüm el yazısı tekil `qwen3.5:4b` (Seçenek B) / motorsuz kırpım (Seçenek A) akışına çekilir.
  - Kurumda ayrık GPU bulunmazsa (`CPU` üzeri VLM hızı operatör süresini geçerse) varsayılan kurulum Seçenek A (`kirpma`) + `tesseract` (`tur`) kıyaslamasına göre güncellenir.
  - **Daha iyi bir model veya yöntem çıkarsa:** Bu karar seçilen modeli ve hibrit yapıyı kalıcı kılmaz. Yeni aday (başka bir model, istem, eşik, farklı ön işleme veya geçiş düzeni) mevcut kümelerde (`tarama-2026-11-30`, `tarama-2026-12-01`) aynı ölçütlerle (açık uçlu CER, kısa alan tam eşleşme, boş kutu halüsinasyonu, 4 GB VRAM'e sığma, süre) karşılaştırılabilir; bu kümeler artık karşılaştırma ölçümüdür. Seçim veya ayar bu sonuçlara bakılarak yapılırsa son doğrulama, seçimde ve ayarda hiç kullanılmamış **yeni bir kör kümeyle** yapılır. Belirgin üstünlük bu kümede de görülürse yeni bir karar kaydı açılır ve bu kayıt `Yerine yeni karar alındı` durumuna getirilir. Uygulama motor seçimini zaten ayar olarak aldığı için değişiklik kod yapısını bozmaz.
  - Gerçek kurum taramalarından oluşan kör test kümesinde açık uçlu CER `%20`'nin üstüne çıkar veya boş kutularda halüsinasyon gözlenirse prompt, eşik ve model seçimi bu karara ek ölçümle yeniden açılır.
- **Ekip görüşü:**
  - `@BaranMata`: Şablon tasarımında kısa alanların OMR (`tek_secim`) seçeneğine taşınması ve okuma önizleme akışıyla uyum.
  - `@necmettinsnmz`: İnceleme kuyruğunda 2. katman öneri (`norm_deger`) ve toplu iki geçişli yürütmenin operatör deneyimi.
  - `@yusufduman78`: Kurum Windows PC'sinde `tesseract` (`tur`) + `qwen3.5:4b` + `MoganOCR-TR-1.5` gerçek VRAM/hız ölçümü.

### Ölçümü tekrarlama

```bash
# macOS / Linux (göreli proje yolları)
python -m prototip.elyazisi.kiyasla --hedef hepsi --motor kirpma --motor ollama:qwen3.5:4b --motor "hibrit:ollama:qwen3.5:4b+ollama:hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0" --son-duzeltme
```

```powershell
# Windows (PowerShell)
.\.venv\Scripts\python.exe -m prototip.elyazisi.kiyasla --hedef hepsi --motor kirpma --motor ollama:qwen3.5:4b --motor "hibrit:ollama:qwen3.5:4b+ollama:hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0" --son-duzeltme --json olcum.json
```

YZ katkısı: taslak Antigravity / Gemini ile hazırlandı; kabul güncellemesi (kör test, model özetleri, ekip kararı ve kurulum öncesi koşullar) Claude Code (Claude) ile yazıldı.
