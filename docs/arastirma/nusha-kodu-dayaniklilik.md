# `aday-v2` Nüsha Kodu Tarama Dayanıklılığı ve Fiziksel Deneme Protokolü (#105)

> **Durum:** Sentetik tarama dayanıklılığı ölçüldü (`0` yanlış numara); fiziksel baskı ve tarama doğrulaması ekip/kurum denemesi bekliyor.  
> **İlgili kayıtlar:** [#105](https://github.com/yusufduman78/anket-tarama/issues/105), [PR #107](https://github.com/yusufduman78/anket-tarama/pull/107), [PR #112](https://github.com/yusufduman78/anket-tarama/pull/112), [#14](https://github.com/yusufduman78/anket-tarama/issues/14).

Bu belge iki bölümden oluşur:
1. [`prototip/sozlesme/nusha_dayaniklilik.py`](../../prototip/sozlesme/nusha_dayaniklilik.py) ile yürütülen sentetik tarama bozulması ölçümünün doğrulanmış bulguları ve kırılma analizi.
2. Kurum veya ekip tarafından gerçek yazıcı ve tarayıcıyla uygulanacak **Fiziksel Deneme Protokolü**.

---

## 1. Sentetik Tarama Bozulmalarına Dayanıklılık Ölçümü

### 1.1 Yöntem ve Düzenek

- **Doğrulanan okuyucu:** [`prototip/sozlesme/okuyucu.py`](../../prototip/sozlesme/okuyucu.py) (`sayfa_hizala`, `nusha_kodu_coz`) ve [`prototip/sozlesme/nusha_kodu.py`](../../prototip/sozlesme/nusha_kodu.py) (`nusha_bitlerini_coz`). Okuyucu eşik veya mantığı bu ölçümde değiştirilmemiştir.
- **Şerit ve alt köşe geometrisi (`aday-v2`):**
  - Sayfa boyutu: `210,0 × 297,0 mm` (A4).
  - Alt köşe kareleri: merkez `y = 285,0 mm`, kenar `4,5 mm` (`y = 282,75–287,25 mm`).
  - Nüsha kodu şeridi (24 bit = `[1, 1]` başlangıç + `16` bit nüsha no + `5` bit `CRC-5-USB` + `[0]` bitiş): `x = 102,0–182,8 mm`, `y = 283,7–286,3 mm`.
- **Örneklem ve üreteç:**
  - `aday_v2_sentetik_sozlesme` ve `nusha_kodlu_goruntuler` ile üretilmiş `20` farklı nüsha numarası (`1, 2, 7, 15, 37, 64, 127, 255, 512, 1024, 2048, 4095, 8192, 12345, 21845, 32768, 43690, 54321, 65000, 65535`; sayfa 1 ve sayfa 2 dönüşümlü) × `47` tekil bozulma senaryosu = `940` örnek.
  - Sabit tohum (`tohum=20260416`) ile `60` farklı nüsha havuzundan üretilen `500` rastgele çoklu bozulma birleşimi.
  - Toplam değerlendirilen sayfa: **`1.440`**.
- **Çalıştırma komutu (depo kökünden):**

```bash
python -m prototip.sozlesme.nusha_dayaniklilik --json sonuc.json
```

### 1.2 Ölçüm Sonuçları (Doğrulanmış Gözlemler)

Toplam özet: **`1.440` örnek → `1.109` doğru (`%77,0`), `331` okunamadı (`%23,0`), `0` yanlış numara (`%0,0`)**.

| Kategori | Şiddet | Toplam | Doğru | Okunamadı | Yanlış Numara | Doğru Oranı | Başlıca Gerekçe / Not |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Çözünürlük | `300 dpi` | 20 | 20 | 0 | 0 | 100,0% | - |
| Çözünürlük | `200 dpi` | 20 | 20 | 0 | 0 | 100,0% | - |
| Çözünürlük | `150 dpi` | 20 | 20 | 0 | 0 | 100,0% | - |
| Döndürme | `+0,5°` | 20 | 20 | 0 | 0 | 100,0% | - |
| Döndürme | `-0,5°` | 20 | 20 | 0 | 0 | 100,0% | - |
| Döndürme | `+1,0°` | 20 | 20 | 0 | 0 | 100,0% | - |
| Döndürme | `-1,0°` | 20 | 20 | 0 | 0 | 100,0% | - |
| Döndürme | `+2,0°` | 20 | 20 | 0 | 0 | 100,0% | - |
| Döndürme | `-2,0°` | 20 | 20 | 0 | 0 | 100,0% | - |
| Kayma | `(+2, +0) mm` | 20 | 20 | 0 | 0 | 100,0% | - |
| Kayma | `(-2, +0) mm` | 20 | 20 | 0 | 0 | 100,0% | - |
| Kayma | `(+0, +2) mm` | 20 | 20 | 0 | 0 | 100,0% | - |
| Kayma | `(+0, -2) mm` | 20 | 20 | 0 | 0 | 100,0% | - |
| JPEG sıkıştırma | `Q=90` | 20 | 20 | 0 | 0 | 100,0% | - |
| JPEG sıkıştırma | `Q=70` | 20 | 20 | 0 | 0 | 100,0% | - |
| JPEG sıkıştırma | `Q=50` | 20 | 20 | 0 | 0 | 100,0% | - |
| JPEG sıkıştırma | `Q=30` | 20 | 20 | 0 | 0 | 100,0% | - |
| Bulanıklık (Gauss) | `σ=0,5 px` | 20 | 20 | 0 | 0 | 100,0% | - |
| Bulanıklık (Gauss) | `σ=1,0 px` | 20 | 20 | 0 | 0 | 100,0% | - |
| Bulanıklık (Gauss) | `σ=1,5 px` | 20 | 20 | 0 | 0 | 100,0% | - |
| Bulanıklık (Gauss) | `σ=2,0 px` | 20 | 20 | 0 | 0 | 100,0% | - |
| Gürültü (Gauss) | `σ=8` | 20 | 20 | 0 | 0 | 100,0% | - |
| Gürültü (Gauss) | `σ=15` | 20 | 20 | 0 | 0 | 100,0% | - |
| Gürültü (Gauss) | `σ=25` | 20 | 20 | 0 | 0 | 100,0% | - |
| Gürültü (Gauss) | `σ=40` | 20 | 20 | 0 | 0 | 100,0% | - |
| Açık toner / düşük karşıtlık | `gri=0,4` | 20 | 20 | 0 | 0 | 100,0% | - |
| Açık toner / düşük karşıtlık | `gri=0,5` | 20 | 20 | 0 | 0 | 100,0% | - |
| Açık toner / düşük karşıtlık | `gri=0,6` | 20 | 20 | 0 | 0 | 100,0% | - |
| Açık toner / düşük karşıtlık | `gri=0,7` | 20 | 20 | 0 | 0 | 100,0% | - |
| Yarım ton (dither) | `Bayer 4×4 (siyah)` | 20 | 20 | 0 | 0 | 100,0% | - |
| Yarım ton (dither) | `Bayer 8×8 (siyah)` | 20 | 20 | 0 | 0 | 100,0% | - |
| Yarım ton (dither) | `Bayer 4×4 + gri 0,35` | 20 | 0 | 20 | 0 | 0,0% | `kose_bulunamadi: 20` |
| Yarım ton (dither) | `Bayer 4×4 + gri 0,55` | 20 | 0 | 20 | 0 | 0,0% | `kose_bulunamadi: 20` |
| Alt kenar boşluğu (beyaz) | `2 mm` | 20 | 20 | 0 | 0 | 100,0% | - |
| Alt kenar boşluğu (beyaz) | `5 mm` | 20 | 20 | 0 | 0 | 100,0% | - |
| Alt kenar boşluğu (beyaz) | `8 mm` | 20 | 20 | 0 | 0 | 100,0% | - |
| Alt kenar boşluğu (beyaz) | `12 mm` | 20 | 0 | 20 | 0 | 0,0% | `kose_bulunamadi: 20` |
| Alt kenar kesimi (boyut kırpık) | `2 mm` | 20 | 20 | 0 | 0 | 100,0% | - |
| Alt kenar kesimi (boyut kırpık) | `5 mm` | 20 | 20 | 0 | 0 | 100,0% | - |
| Alt kenar kesimi (boyut kırpık) | `8 mm` | 20 | 20 | 0 | 0 | 100,0% | - |
| Alt kenar kesimi (boyut kırpık) | `12 mm` | 20 | 0 | 20 | 0 | 0,0% | `kose_bulunamadi: 20` |
| Şerit üstü engel | `Kalem çizgisi (tek bit)` | 20 | 0 | 20 | 0 | 0,0% | `nusha_kodu_okunamadi: 20` (`CRC denetimi tutmuyor`) |
| Şerit üstü engel | `Kalem çizgisi (4 bit)` | 20 | 0 | 20 | 0 | 0,0% | `nusha_kodu_okunamadi: 20` (`CRC denetimi tutmuyor`) |
| Şerit üstü engel | `Leke (tek bit)` | 20 | 0 | 20 | 0 | 0,0% | `nusha_kodu_okunamadi: 20` (`CRC denetimi tutmuyor`) |
| Şerit üstü engel | `Leke (5 bit)` | 20 | 0 | 20 | 0 | 0,0% | `nusha_kodu_okunamadi: 20` (`CRC denetimi tutmuyor`) |
| Şerit üstü engel | `Zımba deliği (tek bit)` | 20 | 0 | 20 | 0 | 0,0% | `nusha_kodu_okunamadi: 20` (`CRC denetimi tutmuyor`) |
| Şerit üstü engel | `Zımba / yırtık (3 bit)` | 20 | 0 | 20 | 0 | 0,0% | `nusha_kodu_okunamadi: 20` (`CRC denetimi tutmuyor`) |
| Rastgele çoklu bozulma | `n=500, tohum=20260416` | 500 | 369 | 131 | 0 | 73,8% | `nusha_kodu_okunamadi: 101`, `kose_bulunamadi: 30` |

`500` rastgele çoklu bozulma örneğinin alt dağılımı:
- **Makul tarama alt kümesi** (`dpi ≥ 200`, `JPEG ≥ 50`, `|açı| ≤ 1,5°`, `bulanıklık ≤ 1,0 px`, `açık toner ≤ 0,45`, `kırpma ≤ 2 mm`, şerit engelsiz): **`120 / 120` doğru (`%100,0`)**, `0` okunamadı, `0` yanlış numara.
- **Sert / engelli alt küme** (şiddetli bulanıklık, `Q=30`, `8–12 mm` kırpma, yarım ton + açık toner veya şerit üstü engel içeren birleşimler): **`249 / 380` doğru (`%65,5`)**, `131` okunamadı (`90` CRC tutmazlığı, `11` bit karşıtlığı belirsizliği, `30` köşe bulunamaması), **`0` yanlış numara**.

### 1.3 Okuma Nerede ve Neden Bozuluyor?

1. **Çözünürlük, döndürme (`±2°`), kayma (`±2 mm`), JPEG (`≥30`), bulanıklık (`≤2 px`), gürültü (`≤40`):**
   - `KOSE_ARAMA_MM = 16,0 mm` penceresi `±2°` döndürme ve `±2 mm` kaymada dört köşe karesini eksiksiz yakalamaktadır.
   - `2,6 × 2,6 mm` boyutundaki bit kareleri `150 dpi`'da dahi ~`15 × 15 px` alan kapladığından (`pay_mm = 0,52 mm` iç bölge ≈ `9 × 9 px`), ortalama alma JPEG bloklanmasını, `σ = 2,0 px` bulanıklığı ve `σ = 40` Gauss gürültüsünü sönümlemiştir.
2. **Açık toner (`gri=0,4–0,7`) ve yarım ton (`dither`):**
   - Salt tekdüze açık toner `gri=0,7` düzeyine indiğinde bile siyah–beyaz farkı `255 × (1 - 0,7) ≈ 76,5` düzeyindedir ve `KOD_KARSITLIK = 60` ile `KOSE_KARSITLIK = 60` eşiklerinin üzerinde kaldığı için `%100` okunur (`gri ≥ 0,77` sonrasında `60` sınırının altına düşmesi beklenir).
   - Buna karşılık **açık toner + düzenli yarım ton (`Bayer 4×4 + gri 0,35`)** uygulandığında okuma daha ilk aşamada `kose_bulunamadi` (`20/20`) ile düşer; çünkü ikili eşikleme köşe karelerinin (`4,5 × 4,5 mm`) içine beyaz noktalar düşürerek bağlı bileşen bütünlüğünü/dörtgenliğini bozar. **Fiziksel denemede dikkat edilmesi gereken başlıca yazıcı riski budur** (lazer/mürekkep püskürtmeli yazıcının koyu gri tonu nasıl yarım tonladığı sentetik modelden farklı olabilir).
     - **Güncelleme (#129, doğrulanmış gözlem):** Risk 9 Aralık'taki fiziksel aday-v2 taramasında (SCX-6545, 300 dpi gri) görüldü. 5 formun 4'ünde 1. sayfanın sol üst köşe karesi benekli çıktı. Doluluk 0,66–0,69 ölçüldü; `0,70` eşiğinin altında kaldığı için sayfa `kose_bulunamadi` ile düştü. `kose_bul`, ikili köşe bölgesine artık 5×5 morfolojik kapatma uyguluyor. Bu değişiklikle o taramanın 10 sayfası da eşleşti. Ölçümün test alt kümesinde de `Bayer 4×4 + gri 0,35` senaryosu `6/6` doğru okundu ve hiçbir senaryoda yanlış numara çıkmadı. Bu belgedeki tablolar düzeltmeden önceki tam ölçümü gösteriyor.
3. **Alt kenar kırpılması (`2–8 mm` vs `12 mm`):**
   - Alt köşe kareleri `y = 282,75–287,25 mm`, nüsha şeridi `y = 283,7–286,3 mm` aralığındadır; sayfa altından `8 mm` (`y = 289,0 mm`) kesildiğinde henüz köşelere ve şeride ulaşılmadığı için `%100` okuma sürer.
   - `12 mm` (`y = 285,0 mm`) kesim hem alt köşe karelerini ortadan ikiye böler hem de şeridi keser; ancak `kose_bul` bozulan köşeyi anında reddettiği (`kose_bulunamadi: 20/20`) için yarım okunmuş bir şeridin yanlış numara üretmesine fırsat vermez.
4. **Şerit üstü kalem, leke ve zımba deliği (`serit_bozulma`):**
   - Hem tek bitlik hem çok bitlik (3–5 bit) engellerin tamamı (`120 / 120`) okuyucu tarafından `nusha_kodu_okunamadi` (`nüsha kodu CRC denetimi tutmuyor`) gerekçesiyle incelemeye aktarılmıştır.

### 1.4 Yanlış Numara Değerlendirmesi

- **Ölçülen yanlış numara sayısı:** Tüm `1.440` sentetik taramada **`0` yanlış numara** görülmüştür. Bu nedenle okuyucu mantığında acil bir eşik veya algoritma değişikliği gerekmemiştir.
- **Neden sıfır kaldı ve teorik sınır nedir?**
  - Okuyucuda ardışık dört koruma katmanı birlikte çalışır: (1) `kose_bul` / `kose_tutarliligi`, (2) `KOD_KARSITLIK = 60`, (3) `KOD_BIT_MARJ_ORANI = 0,10` (kararsız gri değerdeki bit varsa tüm şeridi reddeder), (4) `[1, 1] ... [0]` çerçeve bitleri + `CRC-5-USB` (tüm 1 bit, tüm 2 bit ve 5 bite kadar ardışık patlama hatalarını `%100` yakalar).
  - **Kalan varsayım (önerilen takip):** `CRC-5` doğası gereği `6` veya daha fazla bağımsız bitin aynı anda yön değiştirip tesadüfen çerçeveyi ve `5` bitlik kalanı tutturması teorik olarak `1/32` olasılıkla mümkündür (pratikte `KOD_BIT_MARJ_ORANI = 0,10` belirsiz bitlerin çoğunu zaten önceden eler). Eğer kurumun gerçek tarayıcısında kirli/düşük kaliteli baskıda yanlış numara veya yüksek `kose_bulunamadi` görülürse, yalnızca o bulguya göre marj veya köşe kapama (`morph close`) adımı ayrı bir commit ile değerlendirilmelidir.

---

## 2. Fiziksel Deneme Protokolü (Ekip / Kurum Uygulaması)

Bu protokol, sentetik ölçümden sonraki adım olarak kurumun veya ekibin gerçek yazıcı ve tarayıcısı üzerinde şeridin davranışını doğrulamak içindir. **Gizlilik kuralı:** Denemede yalnızca boş veya sentetik işaretli formlar kullanılır; gerçek katılımcı verisi kesinlikle kullanılmaz ve depoya/issue'ya yüklenmez.

### 2.1 Basılacak Dosya ve Yazıcı Ayarları

- **Seçenek A — Hazır 3 nüshalı örnek PDF ([PR #112](https://github.com/yusufduman78/anket-tarama/pull/112)):**  
  `docs/arastirma/pilot-ornekleri/aday-form/aday-form-v2-nushalar-ornek.pdf` (`N-000001`–`N-000003`, toplam 6 sayfa).
- **Seçenek B — 10 nüshalık tam fiziksel deneme destesi üretme komutu (önerilen):**  
  Depo kökünden çalıştırılır (Windows ve macOS):

```bash
python docs/arastirma/pilot-ornekleri/aday-form/aday_form_uret.py \
  --tanim docs/arastirma/pilot-ornekleri/aday-form/aday-form-v2-tanim.json \
  --cikti-pdf aday-v2-bos.pdf --cikti-geometri aday-v2-geometri.json \
  --nushalar 1-10 --cikti-nushalar fiziksel-deneme-1-10.pdf
```

- **Kaç kopya basılacak:** En az `5`, önerilen **`10` numaralı nüsha** (`N-000001`–`N-000010`, tek PDF içinde `20` sayfa A4; çift taraflı ya da tek taraflı basılabilir, ancak her sayfanın kendi ön yüzündeki alt şerit görünür olmalıdır).
- **Yazıcı ayarları:**
  - Kâğıt boyutu: **A4** (`210 × 297 mm`), standart `80 g/m²` ofis kâğıdı.
  - Ölçek: **%100 (Gerçek boyut / Actual size)** — **"Sayfaya sığdır / Fit to page" KESİNLİKLE KAPALI**.
  - Renk: **Siyah-beyaz / Gri tonlama**, standart kalite (ekonomi/tasarruf kipi kapalı; isteğe bağlı ek kontrol için 1 kopya tasarruf kipinde denenebilir).
  - **Önemli:** Formlar **fotokopiyle çoğaltılmaz** (yalnızca aşağıdaki bilinçli fotokopi senaryosu için tek bir sayfa çekilir).

### 2.2 Planlı Bozma Adımları (10 Nüshalık Deste)

Basılan `10` nüshanın bir kısmına bilerek gerçek saha bozulmaları uygulanır (isteğe bağlı olarak `N-000001`–`N-000005` üzerine kurşun/tükenmez kalemle sentetik anket yanıtları işaretlenebilir):

1. **`N-000001`–`N-000005` (Temiz kontrol):** Fiziksel bozulma yok; tüm sayfaların `%100` doğru okunması beklenir.
2. **`N-000006` (Sayfa 1 — Kalem çizgisi):** Sayfa altındaki 24 bitlik nüsha şeridinin ortasından siyah/mavi tükenmez kalemle tek çizgi çekin. (*Beklenen:* yanlış numara yerine `nusha_kodu_okunamadi` ile incelemeye düşmeli.)
3. **`N-000007` (Sayfa 1 — Kahve lekesi):** Alt nüsha şeridinin bir bölümüne kahve/çay lekesi damlatıp kurutun. (*Beklenen:* leke bit karartıyorsa `nusha_kodu_okunamadi` veya zayıfsa doğru okuma; **yanlış numara 0**.)
4. **`N-000008` (180° ters koyma):** Bu nüshanın 2. sayfasını (veya tamamını) tarayıcıya baş aşağı (**180° ters**) yerleştirin. (*Beklenen:* `N-000008` doğru okunmalı ve `180° TERS` bayrağı işaretlenmeli.)
5. **`N-000009` (Fotokopi testi):** `N-000009`'un 1. sayfasından **1 adet fotokopi** çekip hem aslını hem fotokopisini aynı tarama destesine koyun. (*Beklenen:* her ikisi de `N-000009` olarak okunmalı; sistem aynı `(nüsha, sayfa)` çifti için tekrar/`tekrarlanan_nusha` uyarısı verip birleştirmeyi durdurmalı.)
6. **`N-000010` (Karışık sıra / zımba kontrolü):** Sayfa 2'yi Sayfa 1'in önüne koyun; isteğe bağlı olarak şerit dışı sol üst köşeye zımba takıp çıkarın. (*Beklenen:* doğru nüsha numarasıyla birleşmeli / okunmalı.)

### 2.3 Tarama Ayarları

Kurumun pilot donanımına ait gerçek tarayıcı ve yazıcı bilgileri **issue [#14](https://github.com/yusufduman78/anket-tarama/issues/14)** üzerinden teyit edilmelidir. Fiziksel denemede aşağıdaki matris taranır:

- **Çözünürlük:** **`200 dpi`** ve **`300 dpi`** (aynı deste iki kez, ayrı PDF dosyaları hâlinde taranır).
- **Renk kipi:** **Gri tonlama (grayscale / 8-bit)**. *(Tarayıcı varsayılanı 1-bit siyah-beyaz ise ek karşılaştırma için ayrı bir PDF olarak deneyin.)*
- **Besleme yöntemi:** Tam deste **otomatik besleyici (ADF)** ile taranır; karşılaştırma için en az `2–3` nüsha (`N-000001`, `N-000006`, `N-000009`) **düz yatak (flatbed)** ile de taranır.
- **Dosya biçimi:** **PDF** (varsa JPEG sıkıştırma kalite ayarını not edin).

### 2.4 Çalıştırma Komutu ve Çıktı Konumu

Taranan PDF'leri depo dışındaki veya geçici yerel `taramalar/` klasörüne koyup depo kökünden şu komutu çalıştırın:

```bash
python -m prototip.sozlesme.nusha_dayaniklilik \
  --tara taramalar/fiziksel-deneme-200dpi-adf.pdf \
  --geometri docs/arastirma/pilot-ornekleri/aday-form/aday-form-v2-geometri.json \
  --bos docs/arastirma/pilot-ornekleri/aday-form/aday-form-v2-bos.pdf \
  --json taramalar/fiziksel-deneme-200dpi-adf-sonuc.json
```

*(Not: Çok sayfalı PDF'i otomatik olarak nüsha formlarına bölen `toplu_oku` akışı [PR #113](https://github.com/yusufduman78/anket-tarama/pull/113) birleştikten sonra tam form birleştirme doğrulaması için ayrıca çalıştırılabilir.)*

- **Sonuçların yazılacağı yer:** Ayrıntılı sayfa bazlı JSON çıktısı yerel `taramalar/fiziksel-deneme-<dpi>-<yontem>-sonuc.json` dosyasına yazılır (PDF taramalar depoya eklenmez). Özet tablo ve varsa hata örnekleri [#105](https://github.com/yusufduman78/anket-tarama/issues/105) issue yorumunda paylaşılır ve onaylandıktan sonra aşağıdaki kayıt şablonuna işlenir.

### 2.5 Fiziksel Deneme Kayıt Şablonu

Denemeyi yapan kişi her tarama koşumu için aşağıdaki bilgileri doldurmalıdır:

- **Tarih / Uygulayan:** `...`
- **Yazıcı marka / modeli ve baskı ayarı:** `...` (ölçek `%100`, sayfaya sığdır kapalı doğrulanmış mı: Evet / Hayır)
- **Tarayıcı marka / modeli:** `...` ([#14](https://github.com/yusufduman78/anket-tarama/issues/14) ile eşleşiyor mu: Evet / Hayır)
- **Tarama ayarı:** `... dpi` · Gri tonlama / 1-bit · ADF / Düz yatak · PDF sıkıştırma: `...`
- **Genel sonuç:** Toplam sayfa `...`, Doğru okunan `...`, İncelemeye giden `...`, **Yanlış numara / yanlış birleşme:** `Yok / Var (ayrıntı)`

| Nüsha Etiketi | Form Sayfası | Uygulanan İşlem | Okunan Numara | 180° Ters İşaretlendi mi? | Gerekçe / Not | Yanlış Birleşme Var mı? |
| --- | :---: | --- | --- | :---: | --- | :---: |
| `N-000001` | 1–2 | Temiz kontrol | | | | |
| `N-000006` | 1 | Şerit üstü kalem çizgisi | | | | |
| `N-000007` | 1 | Şerit üstü kahve lekesi | | | | |
| `N-000008` | 1–2 | Sayfa 180° ters | | | | |
| `N-000009` | 1 (×2) | Asıl + fotokopi | | | | |
| `N-000010` | 2–1 | Karışık sıra | | | | |
