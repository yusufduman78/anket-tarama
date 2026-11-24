# İki sayfanın aynı forma eşlenmesi

## İlgili issue ve tarih

- **İlgili issue:** [#15](https://github.com/yusufduman78/anket-tarama/issues/15)
- **Bağlantılı issue ve belgeler:** [#1](https://github.com/yusufduman78/anket-tarama/issues/1) ([Form envanteri](../form/README.md)), [#2](https://github.com/yusufduman78/anket-tarama/issues/2) ([Ölçek işaret okuma](olcek-isaret-okuma.md)), [#4](https://github.com/yusufduman78/anket-tarama/issues/4) ([Örnekler ve başarı ölçütleri](ornekler-ve-basari-olcutleri.md)), [#14](https://github.com/yusufduman78/anket-tarama/issues/14) ([Pilot öncesi kurum bilgileri](kurum-bilgileri.md)), [#16](https://github.com/yusufduman78/anket-tarama/issues/16) ([Baskı düzeni önerisi](form-baski-duzeni.md)), [#17](https://github.com/yusufduman78/anket-tarama/issues/17) ([Çıktı biçimi](cikti-bicimi.md)), [#18](https://github.com/yusufduman78/anket-tarama/issues/18), [#20](https://github.com/yusufduman78/anket-tarama/issues/20)
- **Tarih:** 2026-11-24

İşaretler: **[Kaynak]** doğrudan okunan dış birincil belgeden aktarılan bilgi, **[Gözlem — #1 / #14]** ekibin boş anket fotoğrafları veya Word kaynağı üzerinden doğruladığı yapı, **[Çıkarım]** kaynaklara ve gözlemlere dayalı teknik değerlendirme, **[Varsayım]** kurumdan henüz doğrulanmamış kabul, **[Öneri]** pilot ve sonraki aşamalar için önerilen kural veya ölçüm. Bu belgedeki tüm form kimlikleri (`ANK-20261124-0001`, `Form A/B`, `S1_A/S2_A`) **yalnızca sentetik örnektir**.

## Araştırma sorusu

Basılı sayfa numarası, sürüm kodu ve nüsha kimliği bulunmayan iki sayfalık bir kâğıt ankette taranan sayfalar aynı katılımcı formuna güvenle nasıl bağlanabilir; sayfa kaybı, çift (yinelenen) sayfa ve sırası karışmış deste durumları nasıl tespit edilir ve pilotta hangi ölçütlerle sınanır?

## İncelenen kaynaklar ve yöntem

### Proje içi dayanak belgeleri

- **[Form envanteri](../form/README.md)** (`#1`): Boş *Öğrenci Memnuniyet ve Katılım Anketi* fotoğraflarında basılı sayfa numarası ve sürüm kodu görünmediği; Sayfa 1'de üst bilgi alanlarının (`Bölümü`, `Programı`, `Uyruk`, `Cinsiyet`) ve ölçek başlangıcının, Sayfa 2'de ölçek devamı ile 5 açık uçlu sorunun yer aldığı bilgisi için dayanak alındı. *Örneklem sınırı:* Fiziksel fotoğraflar tek bir baskı düzenini gösterir.
- **[Pilot öncesi kurum bilgileri](kurum-bilgileri.md)** (`#14`): `Öğrenci Anketi.docx` dosyasının LibreOffice ile PDF'ye dönüştürülmesinde tekrar eden ölçek başlığının 1. sayfanın sonuna kaydığı ve 16. sorunun iki sayfaya bölünebildiği gözlemi ile kurumun önlü-arkalı ya da ayrı kâğıt basımına ilişkin açık soruları için dayanak alındı.
- **[Ölçek işaret okuma](olcek-isaret-okuma.md)** (`#2`), **[Örnekler ve başarı ölçütleri](ornekler-ve-basari-olcutleri.md)** (`#4`), **[Baskı düzeni önerisi](form-baski-duzeni.md)** (`#16`) ve **[Çıktı biçimi](cikti-bicimi.md)** (`#17`): Sayfa tanıma hatalarının sınıflandırılması (sıra hatası, eksik/kırpılmış sayfa, belirsiz form eşleşmesi), sayfa geçişi senaryoları, `durum` / `inceleme_karari` / `inceleme_gerekcesi` şema alanları ve sentetik pilot değerlendirme çerçevesi için dayanak alındı.

### Dış birincil kaynaklar

Tüm dış kaynaklar doğrudan okunarak doğrulandı; ölçüm koşulu belirsiz doğruluk iddiaları alınmadı.

| # | Kaynak | Doğrudan desteklediği nokta |
| --- | --- | --- |
| K1 | SDAPS belgeleri: [Examinations](https://sdaps.org/documentation/examinations/) ve [Scanning](https://sdaps.org/documentation/scanning/) | Tek bir çift taraflı (duplex) yaprak kullanılmadığında çok sayfalı belgelerde katılımcı sayfalarının bir arada tutulması gerektiği; sayfalar karışırsa bir katılımcının yanıtlarının başkasına atanabileceği uyarısı; varsayılan yığın (batch) sayfa sayısı kabulü ve dubleks ADF ile 300 dpi tarama önerisi. |
| K2 | SDAPS LaTeX sınıfı belgeleri (CTAN): [`sdapsclassic`](https://ctan.math.washington.edu/tex-archive/macros/latex2e/contrib/sdaps/html/sdapsclassic.html) ve [SSS (`FAQ`)](https://ctan.math.washington.edu/tex-archive/macros/latex2e/contrib/sdaps/html/FAQ.html) | Her sayfaya benzersiz nüsha kimliği basma (`print_questionnaire_id`), belge/şablon kimliği (`globalid`), ön/arka yüz barkod yerleşimi (`twoside_barcode`: `both`/`front`/`back`, `code128` veya `qr`) ve önceden basılı kimlik olmadığında barkod etiketi (*barcode sticker* / `codeboxes`) kullanma seçeneği. |
| K3 | SDAPS kaynak kodu: [`add/__init__.py`](https://github.com/sdaps/sdaps/blob/master/sdaps/add/__init__.py) ve [`reorder/__init__.py`](https://github.com/sdaps/sdaps/blob/master/sdaps/reorder/__init__.py) | İçe aktarmada toplam sayfa sayısının beklenen form sayfa sayısının tam katı (`num_pages % c == 0`) olmasının denetlenmesi (`--force` yoksa reddetme); `reorder` adımında aynı form grubunda farklı `questionnaire_id`/`global_id`, yinelenen `page_number` veya eksik görüntü (`len(sheet.images) != image_count`) bulunduğunda kaydın bozuk (`broken`) işaretlenip kimliğe göre yeniden gruplanması. |
| K4 | [TWAIN Belirtimi `twain.h`](https://github.com/twain/twain-dsm/blob/master/TWAIN_DSM/src/twain.h) ve SANE [`sane-canon_dr(5)`](http://www.sane-project.org/man/sane-canon_dr.5.html) kılavuzu | ADF çift taraflı tarama (`CAP_DUPLEX`, `TWDX_1PASSDUPLEX`, `CAP_DUPLEXENABLED`, `--source "ADF Duplex"`), ultrasonik/uzunluk tabanlı çift yaprak çekme algılama (`CAP_DOUBLEFEEDDETECTION`: `TWDF_ULTRASONIC`, `TWDF_BYLENGTH`, `CAP_DOUBLEFEEDDETECTIONRESPONSE`, `--page-height`) ve otomatik boş sayfa atlama (`ICAP_AUTODISCARDBLANKPAGES`: `TWBP_DISABLE`, `TWBP_AUTO`) mekanizmaları. |

## Bulgular

### 1. Ön koşul: Sayfa tipini tanıma ile nüsha eşlemenin farkı

- **[Gözlem — #1]** İncelenen boş anketin 1. sayfasının üstünde 4 satırlık kısa el yazısı tablosu (`Bölümü`, `Programı`, `Uyruk`, `Cinsiyet`) ve ardından ölçek tablosu; 2. sayfasında ise ölçek devamının ardından 5 soruluk açık uçlu yanıt tablosu bulunur.
- **[Gözlem — #14]** `Öğrenci Anketi.docx` dosyası LibreOffice ile PDF'ye çevrildiğinde ölçek satırlarının sayfa sınırı kayabilse de (ör. 16. sorunun iki sayfaya bölünmesi) üst bilgi tablosu yalnızca Sayfa 1'de, açık uçlu soru tablosu ise yalnızca Sayfa 2'de yer alır ([Word kaynağı ve sayfalama](../form/README.md#düzenlenebilir-kaynak-ve-sayfalama)).
- **[Çıkarım]** Görsel veya metin tabanlı bölüm tespitiyle her taranmış görüntü güvenle `S1` (Sayfa 1), `S2` (Sayfa 2) veya tanınamazsa `belirsiz_tip` olarak etiketlenebilir (`#2`). Ancak **sayfa tipini (`S1`/`S2`) tanımak, iki görüntünün aynı katılımcı nüshasına ait olduğunu kanıtlamaz**: iki farklı katılımcıya ait sayfalar `(S1_A, S2_B)` şeklinde yan yana geldiğinde sayfa tipi dizisi yine geçerli `(S1, S2)` görünür (**sessiz yanlış eşleşme**).
- **[Çıkarım]** Sayfa eşleme problemi bu nedenle iki bağımsız soruyu birlikte çözmelidir:
  1. **Sayfa rolü:** Bu görüntü anketin 1. sayfası mı, 2. sayfası mı?
  2. **Nüsha bağı:** Bu `S1` ile bu `S2` aynı katılımcının doldurduğu tek forma mı ait?

### 2. Eşleme yaklaşımlarının karşılaştırması

| Yaklaşım | Sayfa tipi nasıl çözülür? | Nüsha bağı neye dayanır? | Baskı / tarama öncesi ek iş | Sessiz yanlış eşleşme riski |
| --- | --- | --- | --- | --- |
| **1. Çift taraflı (önlü-arkalı) tek yaprak + tek geçişli dubleks tarama** | Görsel bölüm (`S1`/`S2`) ile ön-arka tespiti | Fiziksel tek yaprağın iki yüzü olması | Kurum önlü-arkalı basmalı; ekstra etiket yok | **Çok düşük** (boş sayfa atlama kapalı ve çift yaprak çekme algılama açıkken) |
| **2. Ayrı kâğıtlarda tarama sırasına dayalı eşleme** | Görsel bölüm (`S1`/`S2`) | Ardışık `(2k-1, 2k)` tarama sırası | Zımba sökme ve deste sırasını koruma | **Yüksek** (aynı tipler arası takas veya tek yaprak çift çekme yakalanamaz) |
| **3. Tarama öncesinde elle numara, kaşe veya barkod/QR etiketi** | Görsel bölüm (`S1`/`S2`) + etiket/sayfa kodu | İki sayfaya verilen ortak geçici nüsha kodu | Her forma (200 form = 400 sayfa) etiket/numara uygulama | **Çok düşük** (etiket çifti doğru forma uygulandığı sürece) |
| **4. Yeni baskılarda basılı form ve sayfa kimliği (`#16`)** | Basılı sayfa/şablon kodu (`globalid` + `sayfa_no`) | Baskıda üretilen benzersiz `form_id` | Mevcut formda uygulanamaz; yeni baskı kararı (`#16`) gerekir | **Sıfıra yakın** (makinece deterministik `reorder` yapılabilir) |

#### Yaklaşım 1 — Çift taraflı (önlü-arkalı) tek yaprak baskı ve dubleks tarama

- **[Kaynak K1, K4]** Form tek bir A4 yaprağının ön ve arka yüzüne basılıp tek geçişli dubleks otomatik belge besleyici (`ADF Duplex`, TWAIN `TWDX_1PASSDUPLEX`) ile tarandığında her yaprak için ardışık `(ön, arka)` görüntü çifti üretilir; fiziksel bağ kâğıdın kendisidir.
- **[Çıkarım]** Yaprak besleyiciye baş aşağı veya ters yüzle (`S2` önce) konulsa bile, tek yapraktan gelen iki yüz aynı fiziksel nüshaya aittir. Bölüm tespiti `(S2_A, S1_A)` görürse `#2` notundaki **sıra hatası** kuralıyla güvenle `(S1_A, S2_A)` sırasına çevrilebilir ve form doğru eşlenir.
- **[Kaynak K4 + Çıkarım]** Bu yöntemin güvenliği iki tarayıcı ayarının zorunlu olarak denetlenmesine bağlıdır:
  1. **Otomatik boş sayfa atlama (`ICAP_AUTODISCARDBLANKPAGES`) kapalı (`TWBP_DISABLE`) olmalıdır.** Katılımcı 2. sayfayı boş bıraktığında veya kurşun kalemle çok silik işaretlediğinde sürücü arka yüzü "boş sayfa" sayıp atarsa, tüm devam eden tarama akışında `(S1, S2)` çiftleri kayar.
  2. **Çift yaprak çekme (double-feed) algılama açık olmalıdır.** ADF iki yaprağı üst üste çekerse üstteki formun ön yüzü (`S1_A`) ile alttaki formun arka yüzü (`S2_B`) aynı yaprağın ön-arka yüzü gibi taranıp sessiz yanlış eşleşmeye yol açabilir. Ultrasonik (`TWDF_ULTRASONIC`) veya uzunluk tabanlı (`TWDF_BYLENGTH` / `--page-height`) algılama ile durdurma (`TWDP_STOP`) bu riski tarama anında engeller.
- **[Varsayım]** Kurumun formu hâlihazırda önlü-arkalı basıp basmadığı ve tarayıcının tek geçişli dubleks + ultrasonik çift çekme desteğine sahip olup olmadığı `#14` kapsamında doğrulanmamıştır.

#### Yaklaşım 2 — Ayrı kâğıtlarda tarama sırasına dayalı eşleme (ardışık sayfa çiftleri)

- **[Kaynak K1, K3]** İki sayfa iki ayrı A4 yaprağına basılıyorsa ve sayfalarda nüsha kimliği yoksa yazılım yalnızca tarama sırasındaki ardışık `(2k-1, 2k)` çiftlerini eşler ve toplam sayfa sayısının çift olduğunu (`num_pages % 2 == 0`) denetler.
- **[Kaynak K1 + Çıkarım]** Bu yöntem dört seçenek arasındaki **en kırılgan** yaklaşımdır:
  - Zımbalı formlarda tarama öncesi zımba sökülürken köşenin yırtılması ADF sıkışmasını ve çift yaprak çekmeyi artırır.
  - Deste içinde bir sayfanın düşmesi veya çift çekilmesi parti sonuna kadar tüm form eşleşmelerini kaydırır.
  - İki formun sayfaları birbiriyle takas edilirse (`S1_A, S2_B, S1_B, S2_A`) toplam görüntü sayısı çift kalır ve sayfa tipi sırası da `(S1, S2, S1, S2)` görünür; yazılım hatayı **hiçbir şekilde fark edemez**.
- **[Öneri]** Kurum ayrı kâğıtlarla devam etmek zorundaysa ve etiketleme yapılamıyorsa, 200 formu (~400 sayfa) tek seferde beslemek yerine **sabit küçük partiler** (ör. 10 veya 20 form = 20 veya 40 sayfa; her partide beklenen sayfa sayısı kontrolü ve partiler arası belirgin ayırıcı sayfa) kullanılmalıdır. Bu yaklaşım kayma hatasını önlemez, ancak etki yarıçapını tüm sınav yerine tek bir küçük partiyle sınırlar.

#### Yaklaşım 3 — Tarama öncesinde elle numara, kaşe veya barkod/QR etiketi ekleme

- **[Kaynak K1, K2 + Çıkarım]** Mevcut kimliksiz ve ayrı kâğıda basılı formlar taranmadan önce, zımbalı veya birlikte duran her iki sayfaya aynı geçici nüsha kodu verilir. Üç alt uygulama vardır:
  1. **Çift basılı hazır barkod/QR etiketi (sticker):** Önceden ikiz üretilen rastgele/sıralı `ANK-20261124-0001` etiket çiftinin biri Sayfa 1'e, ikincisi Sayfa 2'ye yapıştırılır ([Kaynak K2]'deki *barcode sticker* yaklaşımı).
  2. **Mekanik çift baskılı numaratör kaşe:** Her iki sayfaya aynı seri numarasını basar; mürekkep bulaşması veya basım silikliği OCR doğruluğunu düşürebilir.
  3. **Keçeli kalemle sabit kutucuğa sıra numarası yazma:** Ekipman maliyeti sıfırdır; ancak her iki sayfada da rakam OCR hatası ve operatör okuma belirsizliği üretir.
- **[Çıkarım]** Kimlik veya etiket eklendiğinde sayfalar taramada karışsa bile SDAPS `reorder` mantığıyla (`[Kaynak K3]`) aynı koda sahip `S1` ve `S2` görüntüleri deterministik olarak yeniden eşlenebilir. Kod katılımcı kimliği yerine rastgele veya sıra numarası taşıdığından kişisel veri üretmez (`#19`).
- **[Varsayım / Çıkarım]** Aday uygulamalar arasında **ikiz barkod/QR etiketi** makinece okunabilirlikte el yazısı numaraya ve kaşeye göre belirgin biçimde daha güvenilirdir. Ancak 200 form (400 sayfa) için elle etiketleme/numaralama süresi gerekir; ayrıca operatörün iki ayrı forma aynı etiketi yapıştırması veya 2. sayfaya etiket yapıştırmayı unutması insan hatası kaynağıdır. Mevcut formda etiket/numara mutlaka üst veya alt kenar boşluğuna, tablo çizgilerini, soru metnini ve yanıt alanlarını kapatmayacak sabit bir alana yerleştirilmelidir (`#1`).

#### Yaklaşım 4 — Yeni baskılarda basılı form ve sayfa kimliği (`#16`)

- **[Kaynak K1, K2, K3 + Çıkarım]** Form yeniden basılacaksa, her nüshaya baskı sırasında benzersiz bir `form_id` (ör. `print_questionnaire_id`) ve her sayfaya şablon sürümü + sayfa numarası (`globalid` + `sayfa_no`, ör. QR veya Code128 + insan tarafından okunabilir kısa kod) basılması sayfa tipini, sayfa geçişi/baskı sürümünü ve nüsha bağını aynı anda çözer ([Baskı düzeni önerisi](form-baski-duzeni.md)).
- **[Çıkarım]** Nüshaya özgü basılı kimlik kullanıldığında sayfalar tarama sırasında tamamen karışsa bile yazılım kimlik çiftine göre formları güvenle yeniden birleştirebilir (`[Kaynak K3]`). Bununla birlikte kurumun yeniden basım maliyeti, her kopyayı ayrı kimlikle basma (ör. mail-merge / PDF damgalama) kapasitesi ve geçiş dönemi nedeniyle karar önerisi `#16` kapsamında değerlendirilmektedir.

### 3. Hata durumları, tespit edilebilirlik ve sistem davranışı

Aşağıdaki kurallar `#2`, `#4` ve `#17` belgelerindeki durum ve inceleme şemalarıyla uyumludur. Sayfa eşleme katmanı, alan/hücre okumadan önce çalışan bir **parti doğrulama kapısı (batch QC)** olarak tanımlanmalıdır (`[Öneri]`).

| Hata durumu | Örnek görüntü akışı | Çift taraflı tek yaprak (dubleks) | Ayrı kâğıt — yalnızca sıra | Ayrı kâğıt — eş etiket / basılı kimlik | Sistem davranışı ve `#17` / `#18` kaydı (`[Öneri]`) |
| --- | --- | --- | --- | --- | --- |
| **Tek yaprakta yön / sıra tersliği** | `S2_A, S1_A` | **Tespit edilir ve güvenle düzeltilir** (tek yaprağın iki yüzü). | **Tespit edilir ama otomatik düzeltilmez** (`S2` önceki formdan kalmış olabilir). | **Tespit edilir ve güvenle düzeltilir** (kimlik eşleşmesi doğrulanır). | Dubleks veya eş kimlik doğrulamasında `(S1_A, S2_A)` sıralanır, `duzeltilen_sira_hatasi` sayılır (`#2`). Kimliksiz ayrı kâğıtta `belirsiz_eslesme` ile `#18` incelemesine gider. |
| **Tek sayfa kaybı (eksik sayfa)** | `S1_A, S1_B, S2_B` (toplam tek sayı) | Yalnızca sürücü boş sayfa atarsa veya yaprak kırpılırsa oluşur; tek görüntü sayısıyla tespit edilir. | `num_pages % 2 != 0` ve `(S1, S1)` kırılmasıyla tespit edilir. | Aynı `form_id` altında `len != 2` (`[Kaynak K3]`) ile tam formda tespit edilir. | Eşlenemeyen yaprak ve komşu şüpheli çift incelemeye düşer. Karşılığı bulunamayan formun eksik sayfa alanları Katman A'da `durum = görüntü eksik`, `inceleme_karari = insan incelemesi gerekli`, `inceleme_gerekcesi = eksik_sayfa` olur (`#4`, `#17`). |
| **Tam form (2 sayfa) kaybı** | `Form B` hiç taranmamış | Yalnızca beklenen form adedi (`2 × N`) girilmişse sayı farkıyla anlaşılır. | Yalnızca parti hedef sayfa sayısı girilmişse anlaşılır. | Sıralı kimlik/etiket kullanılmışsa seri boşluğu ile tespit edilir. | Parti adedi girildiyse parti uyarısı üretilir; tekil kimlik yoksa sessiz kayıp yaşanabilir (`[Çıkarım]`). |
| **Çift / yinelenen sayfa** | `S1_A, S1_A, S2_A` | Nadirdir (aynı yaprak iki kez beslenmedikçe). | `(S1, S1)` dizi bozulması ve komşu görüntülerin yüksek görsel benzerliğiyle tespit edilir. | Aynı `(form_id, sayfa_no)` çiftinin tekrarıyla (`page_number in pages`, `[Kaynak K3]`) kesin tespit edilir. | Yinelenen görüntü otomatik silinmez; operatörün hangi kopyayı koruyacağını seçmesi için `yinelenen_sayfa` gerekçesiyle `#18` incelemesine gönderilir. |
| **Karışık deste — farklı tipler yan yana** | `S1_A, S1_B, S2_A, S2_B` | Tek yaprakta fiziksel olarak oluşmaz. | `(S1, S1)` ve `(S2, S2)` dizisiyle **tespit edilir**, fakat eşleşme çözülemez. | `form_id` üzerinden otomatik yeniden gruplanır (`reorder`, `[Kaynak K3]`). | Kimlik yoksa ilgili aralık `belirsiz_eslesme` ile `#18` incelemesine gider; kimlik varsa otomatik yeniden sıralanır ve raporlanır. |
| **Karışık deste — aynı tipler takas edilmiş** | `S1_A, S2_B, S1_B, S2_A` | Tek yaprakta fiziksel olarak oluşmaz. | **Yazılımla tespit edilemez** (sessiz yanlış eşleşme). | `form_id` uyuşmazlığıyla %100 tespit edilir ve doğru çiftler birleştirilir. | Kimliksiz ayrı kâğıtta en yüksek riskli durumdur; yalnızca fiziksel tarama öncesi disiplinle veya etiket/kimlikle önlenir. |
| **ADF çift yaprak çekme (*double-feed*)** | `S1_A` (üst ön) + `S2_B` (alt arka) | Donanımsal ultrasonik/uzunluk sensörü yoksa **sessiz yanlış eşleşme** üretebilir. | İki form atlanıp kalanı kaydırabilir. | İki sayfada farklı `form_id` görülünce **tespit edilir** ve durdurulur. | Tarayıcıda `TWDF_ULTRASONIC` / `TWDF_BYLENGTH` ve `TWDP_STOP` zorunlu tutulmalıdır (`[Kaynak K4]`). Etiket/kimlik ikinci güvenlik katmanı sağlar. |

### 4. Yardımcı görsel ipuçları ve kullanım sınırı

- **[Çıkarım / Öneri]** Aşağıdaki görsel sinyaller hiçbir zaman tek başına otomatik eşleme kanıtı olarak kullanılmamalıdır; ancak insan incelemesi (`#18`) ekranında operatöre yardımcı ipucu veya şüphe uyarısı olarak sunulabilir:
  - **Bölünmüş satır sürekliliği:** `#14` (PR #28) gözlemindeki gibi 16. sorunun iki sayfaya bölündüğü çıktılarda Sayfa 1 alt kenarındaki kesik metin/işaret izinin Sayfa 2 üstündeki devamıyla görsel uyumu.
  - **Kalem rengi ve çizgi kalınlığı tutarlılığı:** Siyah tükenmezle doldurulmuş `S1` ile mavi keçeli kalemle doldurulmuş `S2` yan yana gelirse otomatik eşleme yerine `belirsiz_eslesme` uyarısı üretmek. *Sınır:* Sınav salonunda birden çok katılımcı aynı tip kalem (ör. standart kurşun veya siyah tükenmez kalem) kullanabileceği için renk uyumu doğru eşleşmeyi kanıtlamaz; ayrıca Sayfa 2'deki açık uçlu alanlar tamamen boş bırakılmış olabilir (`#1`, `#4`).

### 5. Pilotta sınanabilecek değerlendirme ve ölçüm planı

Ölçüm düzeni `#4` ([Örnekler ve başarı ölçütleri](ornekler-ve-basari-olcutleri.md)) planındaki sentetik veri ve karşılaştırma kurallarıyla uyumludur.

#### Aday yöntemlerin sınama kümeleri (`[Öneri]`)

1. **Temel eşleme kümesi:** Bilinen referans çift kimliğine sahip 25–30 tam sentetik form (50–60 sayfa). Kurumun seçeceği baskı ve besleme biçimine göre normal sırada ve (ayrı kâğıt söz konusuysa) 10'ar formluk partiler halinde taranır.
2. **Kontrollü hata enjeksiyonu kümesi:** Aynı sentetik formlarla oluşturulan ayrı tarama koşularında bilinen sayfa konumlarına şu 5 hata sınıfı yerleştirilir:
   - Ters yönlü yaprak (`S2, S1`),
   - Çıkarılmış tek sayfa (`S1` veya `S2` eksik),
   - İki kez taranmış tek sayfa (yinelenen görüntü),
   - Ardışık iki form arasında `S2` takası (`S1_A, S2_B, S1_B, S2_A`),
   - Sayfa geçişi kaymış / 16. sorusu iki sayfaya bölünmüş baskı (`#14`, `#4`).
   - Ayrı kâğıt akışı sınanacaksa, **yalnızca tarama sırasına dayalı eşleme** ile **tarama öncesi ikiz barkod/QR etiketi** aynı hata enjeksiyonu kümesinde karşılaştırılır.

#### Pilot ölçütleri (pay ve payda tanımları)

Her ölçüt, `#4` planında olduğu gibi pay ve paydası açık yazılarak raporlanır:

1. **Doğru eşlenen form oranı:** İki sayfası da doğru referans nüshaya ve doğru `(S1, S2)` sırasına bağlanan tam form sayısı / referans tam form sayısı.
2. **Sessiz yanlış eşleşme oranı *(birincil güvenlik ölçütü)*:** İki farklı nüshaya ait sayfaların (`S1_A` ile `S2_B`) inceleme uyarısı üretilmeden tek `form_id` altında otomatik birleştirildiği form sayısı / otomatik eşlenen form sayısı *(hedef: `0`)*.
3. **Eşleme kaynaklı incelemeye düşen form oranı *(iş yükü ölçütü)*:** `belirsiz_eslesme`, `eksik_sayfa` veya `yinelenen_sayfa` gerekçesiyle `#18` insan incelemesi kuyruğuna yönlendirilen form sayısı / beklenen toplam form sayısı.
4. **Enjekte edilen hataları yakalama oranı:** Sistem tarafından doğru hata sınıfıyla (`duzeltilen_sira_hatasi`, `eksik_sayfa`, `yinelenen_sayfa`, `belirsiz_eslesme`) tespit edilen enjekte hata sayısı / toplam enjekte hata sayısı (her hata türü için ayrı pay/payda ile raporlanır).
5. **Operasyonel hazırlık ve tarama süresi:** 200 form (400 sayfa) ölçeğine yansıtılan zımba sökme, etiket/numara uygulama, parti ayırma ve tarama süresi (dakika).

## Belirsizlikler ve açık sorular

Aşağıdaki sorular kurumdan `#14` kapsamında doğrulanana kadar sayfa eşleme politikası kesinleştirilmemelidir:

1. Mevcut anketler çift taraflı (önlü-arkalı) tek A4 yaprağına mı, yoksa iki ayrı A4 yaprağına (zımbalı ya da gevşek) mı basılıyor? (`#14`)
2. Kurumun kullandığı tarayıcıda tek geçişli dubleks ADF ve donanımsal ultrasonik/uzunluk çift yaprak çekme algılaması var mı; sürücüdeki otomatik boş sayfa atlama ayarı kapatılabiliyor mu? (`#14`)
3. Tarayıcı çıktıyı tüm deste için tek bir çok sayfalı PDF/TIFF dosyası olarak mı, yoksa parti bazlı ayrı dosyalar halinde mi teslim ediyor? (`#14`)
4. Hâlihazırda ayrı kâğıtlara basılmış veya doldurulmuş mevcut form stoku varsa, tarama öncesinde barkod etiketi ya da numaratör kaşe uygulanmasına kurum iş akışı ve zaman bütçesi izin veriyor mu? (`#14`, `#18`)

## Karara etkisi

- **[#16](https://github.com/yusufduman78/anket-tarama/issues/16) (Yeni baskılara köşe işareti ve form/sayfa kimliği eklenmesi):** Kurum ayrı kâğıt basmaya devam edecekse sessiz yanlış eşleşme riskini sıfırlamak için nüshaya özgü makinece okunabilir kimlik (veya önlü-arkalı tek yaprak baskıya geçiş) güçlü biçimde gerekir. Önlü-arkalı tek yaprak ve ultrasonik çift çekme korumalı dubleks ADF kullanılıyorsa yalnızca şablon sürümü ve sayfa numarası (`globalid` + `sayfa_no`) eklenmesi yön, sayfa geçişi ve baskı varyantı belirsizliklerini çözmeye yetebilir.
- **[#17](https://github.com/yusufduman78/anket-tarama/issues/17) (Çıktı biçimi) ve [#18](https://github.com/yusufduman78/anket-tarama/issues/18) (İnsan incelemesi akışı):** Sayfa eşleme adımı, alan/hücre okumadan önce çalışan bir parti doğrulama kapısı olmalıdır. Eşleme kaynaklı `eksik_sayfa`, `yinelenen_sayfa` ve `belirsiz_eslesme` vakaları Katman A'daki durum ve gerekçe kodlarıyla birlikte `#18` inceleme ekranına tam sayfa küçük resimleri olarak aktarılmalıdır.
- **[#20](https://github.com/yusufduman78/anket-tarama/issues/20) (Ölçek hizalama ve hücre bulma):** Sayfa geçişi kayması nedeniyle bölünen 16. soru satırının (`#14`) iki sayfa arasında birleştirilmesi ve 1–26 soru kimliğinin atanması yalnızca iki sayfanın aynı `form_id` altında güvenle eşlendiği durumlarda çalıştırılmalıdır.
