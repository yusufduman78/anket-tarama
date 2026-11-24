# Okunan Anket Verisi İçin Çıktı Biçimi Araştırması

## İlgili issue ve tarih

- **İlgili issue:** [#17](https://github.com/yusufduman78/anket-tarama/issues/17) (bağlantılı issue'lar: [#1](https://github.com/yusufduman78/anket-tarama/issues/1), [#2](https://github.com/yusufduman78/anket-tarama/issues/2), [#3](https://github.com/yusufduman78/anket-tarama/issues/3), [#4](https://github.com/yusufduman78/anket-tarama/issues/4), [#15](https://github.com/yusufduman78/anket-tarama/issues/15), [#18](https://github.com/yusufduman78/anket-tarama/issues/18), [#19](https://github.com/yusufduman78/anket-tarama/issues/19))
- **Tarih:** 2026-11-24

İşaretler: **[Kaynak]** resmi standart veya proje içi doğrulanmış belgeden aktarılan bilgi, **[Çıkarım]** kaynaklara dayanan teknik değerlendirme, **[Varsayım]** kurumdan henüz doğrulanmamış kabul, **[Öneri]** pilot ve sonraki aşamalar için önerilen şema veya kural. Bu nottaki tüm örnek satırlar **yalnızca sentetik veridir**.

## Araştırma sorusu

Okunan anket verisi hangi dosya biçiminde, hangi alan adları ve durum kodlarıyla, ham görüntüden son inceleme kararına kadar izlenebilirliği koruyarak teslim edilmelidir?

## İncelenen kaynaklar ve yöntem

- **[Form envanteri](../form/README.md)** (`#1`): 24 Kasım 2026'da incelenen iki boş *Öğrenci Memnuniyet ve Katılım Anketi* fotoğrafındaki alan yapısı (1. sayfada `Bölümü`, `Programı`, `Uyruk`, `Cinsiyet`; 26 ölçek sorusu ve 5 seçenek sütunu; 2. sayfada 5 açık uçlu soru) için dayanak alındı. *Örneklem sınırı:* İncelenen fotoğraflar tek bir baskı düzenini gösterir.
- **[Ölçek tablosu işaret okuma notu](olcek-isaret-okuma.md)** (`#2`) ve **[Örnekler ve başarı ölçütleri](ornekler-ve-basari-olcutleri.md)** (`#4`): Ölçek satır durumları (`tek seçim`, `boş`, `çoklu`, `belirsiz`, `görüntü eksik`), metin durumları (`okunabilir`, `boş`, `kısmen okunabilir`, `okunaksız`, `görüntü eksik`), inceleme kararları ve Unicode NFC normalizasyon kuralı için dayanak alındı.
- **[Türkçe el yazısı tanıma notu](turkce-el-yazisi-tanima.md)** (`#3`): Kısa alanlarda ham çıktı ile sözlük eşleştirme çıktısının ayrılması ve açık uçlu çok satırlı metinlerin saklanması için dayanak alındı.
- **[RFC 4180 — Common Format and MIME Type for CSV Files](https://datatracker.ietf.org/doc/html/rfc4180)**: Virgül, tırnak ve satır sonu içeren açık uçlu metinlerin CSV içinde güvenli kaçış (quoting) kuralları için incelendi.
- **[Unicode UAX #15](https://www.unicode.org/reports/tr15/)**: Türkçe özel karakterlerin (`ç, ğ, ı, İ, ö, ş, ü`) tutarlı kodlanması (UTF-8 / Unicode NFC) için incelendi.

## Bulgular

### 1. Dosya Biçimi Seçenekleri *(Kaynak + Çıkarım)*

Kurumun mevcut analiz yazılımı (Excel, SPSS, R, Python veya BI aracı) henüz doğrulanmamıştır (`[Varsayım]`). Aday dosya türlerinin ödünleşimleri aşağıdadır:

| Biçim | Güçlü Yönler | Sınırlamalar / Riskler | Uygun Kullanım *(Öneri)* |
| --- | --- | --- | --- |
| **CSV (UTF-8 with BOM, RFC 4180)** | **[Kaynak: RFC 4180]** Düz metin, sürüm kontrolü ve Python/R/SPSS ile kolay içe aktarma. UTF-8 BOM, Windows Microsoft Excel'in Türkçe karakterleri (`ç, ğ, ı, İ, ö, ş, ü`) bozmadan açmasına yardımcı olur. | Çok satırlı açık uçlu metinlerde tırnak kaçışı doğru yapılmazsa satırlar kayabilir; yerel ayarlarda ayırıcı (`,` vs `;`) farkı çıkabilir. | Ara veri aktarımı ve komut satırı / istatistik yazılımlarına veri besleme. |
| **XLSX (Excel Çalışma Kitabı)** | **[Çıkarım]** Kurum içi raporlama ve elle gözden geçirme için en yaygın biçim; Türkçe karakter, çok satırlı hücreler ve çoklu sayfa (ör. `Anketler`, `IncelemeKaydi`, `Sozluk`) doğal olarak desteklenir. | İkili (XML/ZIP) biçimdir; büyük otomatik boru hatlarında ara kayıt biçimi olarak CSV/JSONL kadar yalın değildir. | Kurumun analiz/raporlama ekibine **son teslimat** dosyası. |
| **JSONL (Satır Başına JSON)** | **[Çıkarım]** İç içe yapılar (ör. çoklu işaret kümesi `[2, 3]`, koordinat kutusu, düzeltme geçmişi) ve çok satırlı metinler kaçış sorunu olmadan saklanır. | Excel veya SPSS kullanıcıları doğrudan açamaz; son kullanıcıya teslimat için tablo dışa aktarımı gerekir. | Okuma motoru, insan incelemesi arayüzü (`#18`) ve denetim kaydı için **ham/ara kayıt biçimi**. |

### 2. İki Tamamlayıcı Şema Yaklaşımı *(Öneri)*

Tek bir tablo hem istatistiksel analizi hem de alan bazlı inceleme geçmişini (güven puanı, kim düzeltti, ne zaman, kırpım görüntüsü) taşımaya çalıştığında sütun sayısı hızla büyür (35 alan × ~5 meta sütun ≈ 175+ sütun). Bu nedenle **iki katmanlı çıktı modeli** önerilir:

1. **Katman A — Alan Bazlı Uzun Tablo (Long Format / Denetim ve İnceleme Çıktısı — CSV veya JSONL):**
   - Her satır bir formdaki **tek bir alanı veya ölçek sorusunu** temsil eder (1 form = 4 üst alan + 26 ölçek + 5 açık uçlu = **35 satır**; 200 form = 7.000 satır).
   - İnsan incelemesi (`#18`), ham/son değer karşılaştırması, düzeltme geçmişi ve ham görüntü kırpım izlenebilirliği bu katmanda kayıpsız tutulur.
2. **Katman B — Form Bazlı Geniş Tablo (Wide Format / Analiz Teslimatı — XLSX veya UTF-8 BOM CSV):**
   - Her satır **bir anket nüshasını** temsil eder (200 form = 200 satır).
   - İnceleme tamamlandıktan sonra Katman A'dan deterministik olarak üretilir; yalnızca analizde kullanılacak son değerleri, özet kalite bayraklarını ve izlenebilirlik için `form_id` / kaynak sayfa referansını içerir.

### 3. Kodlama Kuralları *(Kaynak: #1, #2, #3, #4 + Öneri)*

- **Form ve baskı kimliği:**
  - `form_id`: Kişisel veri içermeyen benzersiz nüsha kimliği (ör. `ANK-20261124-0001`). İki sayfanın eşleşme yöntemi `#15` ve `#16` kararlarına göre kesinleşir.
  - `sablon_surumu`: Okumada kullanılan şablon kimliği (ör. `mevcut-2026-11` veya yeni baskı kodu).
- **Alan ve soru kimlikleri (`[Kaynak: docs/form/README.md]`):**
  - Üst kısa alanlar (4 alan): `UST_BOLUM`, `UST_PROGRAM`, `UST_UYRUK`, `UST_CINSIYET` (incelenen örnekte ad/soyad alanı yoktur).
  - Ölçek soruları (26 soru): `OLCEK_01` – `OLCEK_15` (Sayfa 1) ve `OLCEK_16` – `OLCEK_26` (Sayfa 2); soru metinleri ve sıra eşlemesi [Form envanteri](../form/README.md) tablosuna bağlanır.
  - Açık uçlu sorular (5 soru): `ACIK_01` – `ACIK_05` (Sayfa 2).
- **Ölçek seçenek kodlaması (`[Kaynak: #1]` + `[Varsayım]`):**
  - [Form envanteri](../form/README.md) soldan sağa 5 sütunu numaralar: `1` = *Kesinlikle katılıyorum*, `2` = *Katılıyorum*, `3` = *Fikrim yok*, `4` = *Katılmıyorum*, `5` = *Kesinlikle katılmıyorum*.
  - **[Varsayım — kurumdan doğrulanacak]** Form üzerinde sayısal puan basılı değildir. Aday şemada `1..5` **sütun sırası kodu** olarak tutulur; kurumun analizde ters kodlama (`5..1`) veya metin etiketi isteyip istemediği ayrıca doğrulanmalıdır. Çoklu işaretlerde görülen sütunlar noktalı virgülle ayrılır (ör. `2;3`).
- **Kısa alanlar ve açık uçlu yanıtlar (`[Kaynak: #3, #4]`):**
  - `ham_deger`: Okuma motorunun (OCR/VLM/OMR) ham çıktısı (Unicode NFC, UTF-8).
  - `norm_deger` *(yalnızca kısa alanlar için opsiyonel)*: Kurumun bilinen bölüm/program/uyruk/cinsiyet sözlüğüyle eşleştirilmiş değer (`#3` notu). Ham değer üzerine yazılmaz; her ikisi ayrı sütunda tutulur.
  - `son_deger`: Otomatik kabul veya insan incelemesi sonrasında kesinleşen analiz değeri.
- **Durum ve inceleme alanları (`[Kaynak: #4]` + `[Öneri]`):**
  - `durum`: Ölçek için `tek seçim`, `boş`, `çoklu`, `belirsiz`, `görüntü eksik`; metin alanları için `okunabilir`, `boş`, `kısmen okunabilir`, `okunaksız`, `görüntü eksik`.
  - `inceleme_karari`: `otomatik kabul`, `insan incelemesi gerekli`, `incelemede onaylandi`, `incelemede duzeltildi`.
  - `duzelten_kullanici` ve `duzeltme_zamani_utc`: İncelemeyi yapan kurum içi kullanıcı/operatör kimliği (ör. `op_01`) ve ISO 8601 UTC zaman damgası (`2026-11-24T13:15:00Z`).
- **Ham görüntü izlenebilirliği (`[Öneri]`):**
  - `kaynak_goruntu`: Taranmış tam sayfa dosyasının göreli yolu veya benzersiz belge/sayfa kimliği (ör. `taramalar/2026-11-24/ANK-20261124-0001_s1.png`).
  - `kirpim_referansi`: İlgili hücre/alan kırpımının dosya yolu veya koordinat kutusu (`x,y,w,h`). Bu alan `#18` inceleme ekranında operatörün doğrudan kırpılmış görüntüyü görmesini ve sonradan denetim yapılmasını sağlar. Ham görüntülerin ne kadar saklanacağı `#19` kapsamında belirlenecektir.

### 4. Aday Şema Alan Tanımları (Katman A — Uzun Tablo) *(Öneri)*

| Alan Adı | Tip | Zorunlu | Açıklama |
| --- | --- | --- | --- |
| `form_id` | string | Evet | Kişisel veri içermeyen benzersiz anket nüsha kimliği. |
| `sablon_surumu` | string | Evet | Formun eşlendiği baskı/şablon sürüm kodu. |
| `sayfa_no` | integer | Evet | İlgili alanın bulunduğu sayfa numarası (`1` veya `2`). |
| `bolum` | string | Evet | `ust_bilgi`, `olcek` veya `acik_uclu`. |
| `alan_kodu` | string | Evet | `UST_BOLUM`, `OLCEK_01`, `ACIK_01` vb. standart alan/soru kimliği. |
| `ham_deger` | string / null | Hayır | Modelin/OMR'ın ürettiği ham değer (ölçekte sütun kodu, metinde ham döküm). |
| `norm_deger` | string / null | Hayır | Kısa alanlarda sözlük normalizasyonu sonrası önerilen değer; diğer alanlarda boş. |
| `son_deger` | string / null | Hayır | Analize aktarılacak kesinleşmiş değer (`boş`/`okunaksız`/`görüntü eksik` için boş). |
| `durum` | enum | Evet | `#4` ile uyumlu alan/satır durumu (`tek seçim`, `boş`, `çoklu`, `belirsiz`, `okunabilir`, `kısmen okunabilir`, `okunaksız`, `görüntü eksik`). |
| `guven_puani` | float (0–1) | Hayır | Okuma motorunun ürettiği güven/baskınlık puanı (varsa). |
| `inceleme_karari` | enum | Evet | `otomatik kabul`, `insan incelemesi gerekli`, `incelemede onaylandi`, `incelemede duzeltildi`. |
| `inceleme_gerekcesi` | string / null | Hayır | İncelemeye düşme nedeni (ör. `coklu_isaret`, `dusuk_guven`, `sozluk_eslesmedi`, `goruntu_eksik`). |
| `duzelten_kullanici` | string / null | Hayır | İncelemeyi yapan operatör kimliği (yalnızca inceleme yapıldıysa dolu). |
| `duzeltme_zamani_utc` | ISO 8601 / null | Hayır | İnceleme/düzeltme zamanı (`YYYY-AA-GGTHH:MM:SSZ`). |
| `kaynak_goruntu` | string | Evet | Ham taranmış sayfa dosya referansı (yetkili ortam içi göreli yol). |
| `kirpim_referansi` | string / null | Hayır | Kırpılmış alan görüntüsü yolu veya piksel koordinat kutusu (`x,y,w,h`). |

### 5. Sentetik Örnek Satırlar *(Yalnızca sentetik veri)*

#### Katman A — Alan Bazlı Uzun Tablo (CSV, UTF-8 BOM, RFC 4180)

```csv
form_id,sablon_surumu,sayfa_no,bolum,alan_kodu,ham_deger,norm_deger,son_deger,durum,guven_puani,inceleme_karari,inceleme_gerekcesi,duzelten_kullanici,duzeltme_zamani_utc,kaynak_goruntu,kirpim_referansi
ANK-20261124-0001,mevcut-2026-11,1,ust_bilgi,UST_BOLUM,"Bilg. Müh.","Bilgisayar Mühendisliği","Bilgisayar Mühendisliği",okunabilir,0.82,incelemede onaylandi,kisaltma_eslestirme,op_01,2026-11-24T13:15:00Z,taramalar/ANK-20261124-0001_s1.png,kirpim/0001_UST_BOLUM.png
ANK-20261124-0001,mevcut-2026-11,1,ust_bilgi,UST_CINSIYET,"Kadın","Kadın","Kadın",okunabilir,0.97,otomatik kabul,,,,taramalar/ANK-20261124-0001_s1.png,kirpim/0001_UST_CINSIYET.png
ANK-20261124-0001,mevcut-2026-11,1,olcek,OLCEK_01,2,,2,tek seçim,0.95,otomatik kabul,,,,taramalar/ANK-20261124-0001_s1.png,kirpim/0001_OLCEK_01.png
ANK-20261124-0001,mevcut-2026-11,1,olcek,OLCEK_07,"2;3",,2,çoklu,0.41,incelemede duzeltildi,coklu_isaret,op_01,2026-11-24T13:16:12Z,taramalar/ANK-20261124-0001_s1.png,kirpim/0001_OLCEK_07.png
ANK-20261124-0001,mevcut-2026-11,2,acik_uclu,ACIK_01,"Yapay zekâ ve veri görselleştirme dersi açılabilir.",,"Yapay zekâ ve veri görselleştirme dersi açılabilir.",okunabilir,0.89,otomatik kabul,,,,taramalar/ANK-20261124-0001_s2.png,kirpim/0001_ACIK_01.png
ANK-20261124-0001,mevcut-2026-11,2,acik_uclu,ACIK_04,"",,,boş,0.99,otomatik kabul,,,,taramalar/ANK-20261124-0001_s2.png,kirpim/0001_ACIK_04.png
```

#### Katman B — Form Bazlı Geniş Tablo (Analiz Teslimatı Örneği — Kısaltılmış Sütunlar)

```csv
form_id,sablon_surumu,UST_BOLUM,UST_PROGRAM,UST_UYRUK,UST_CINSIYET,OLCEK_01,OLCEK_07,ACIK_01,ACIK_04,inceleme_sayisi,eksik_alan_sayisi,kaynak_s1,kaynak_s2
ANK-20261124-0001,mevcut-2026-11,"Bilgisayar Mühendisliği","Yüksek Lisans","TC","Kadın",2,2,"Yapay zekâ ve veri görselleştirme dersi açılabilir.","",2,0,taramalar/ANK-20261124-0001_s1.png,taramalar/ANK-20261124-0001_s2.png
```

## Belirsizlikler ve açık sorular

Aşağıdaki noktalar kurumdan doğrulanmadan şema kesinleştirilmemelidir (`#14` ile hizalanacak):

1. **Analiz aracı ve beklenen teslimat dosya türü:** Anket sonuçlarını inceleyen birim veriyi doğrudan Excel (`.xlsx`), CSV (`.csv`), SPSS (`.sav`) yoksa başka bir araçta mı işliyor?
2. **Ölçek sayısal kodlama yönü:** `Kesinlikle katılıyorum` seçeneği kurum raporlarında `5` mi yoksa sütun sırasına göre `1` mi kodlanıyor; yoksa metin etiketi mi isteniyor?
3. **Belirsiz / çoklu / eksik satırların analiz dosyasında temsili:** İnceleme sonrasında bile çözülemeyen (`çoklu`, `belirsiz`, `görüntü eksik`, `okunaksız`) alanlar analiz tablosunda boş hücre olarak mı yoksa özel bir kodla mı (`BELIRSIZ`, `COKLU`, `NA`) gösterilmeli?
4. **Kısa alanların standart sözlük listesi:** `Bölümü`, `Programı`, `Uyruk` ve `Cinsiyet` için kurumun kullandığı resmi kod veya standart ad listesi mevcut mu?
5. **İnceleme geçmişinin teslimat kapsamı:** Kurum son teslimatta yalnızca temizlenmiş geniş tabloyu mu (Katman B) istiyor, yoksa denetim amaçlı uzun tabloyu (Katman A — `duzelten_kullanici`, `duzeltme_zamani_utc`) da mı talep ediyor?
6. **Görüntü referanslarının saklama süresi ve erişim yetkisi (`#19`):** `kaynak_goruntu` ve `kirpim_referansi` dosyalarının kurum içinde ne kadar süre saklanacağı ve kimlerin erişebileceği veri gizliliği araştırmasıyla (`#19`) kesinleşmelidir.

## Karara etkisi

- Bu not, çıktı şeması seçimi için açılacak **karar kaydına (ADR)** girdi sağlar; şu aşamada herhangi bir şema ekip kararı olarak kabul edilmemiştir.
- **Bağlantılı sonraki adımlar:**
  - `#18` (insan incelemesi akışı), Katman A'daki `inceleme_karari`, `inceleme_gerekcesi`, `duzelten_kullanici`, `duzeltme_zamani_utc` ve `kirpim_referansi` alanlarını doğrudan girdi olarak kullanabilir.
  - `#19` (veri işleme ortamı ve gizlilik), `kaynak_goruntu` / `kirpim_referansi` saklama politikasını ve çıktı dosyalarının erişim sınırlarını tanımlamalıdır.
  - `#14` kapsamında kurumun analiz aracı ve puanlama yönü netleştiğinde Katman B sütun kodlaması sabitlenebilir.
