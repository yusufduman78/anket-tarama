# Anket okuma için örnekler ve başarı ölçütleri

## İlgili issue ve tarih

- [Araştırma issue’su #4](https://github.com/yusufduman78/anket-tarama/issues/4)
- 24 Kasım 2026

## Araştırma sorusu

Aynı kâğıt anket üzerinde ölçek işaretlerini, kısa el yazısını ve açık uçlu cevapları okuyan yöntemleri hangi örneklerle ve ölçütlerle karşılaştırabiliriz?

## İncelenen kaynaklar ve yöntem

- İki boş sayfada üst bilgiler, beş seçenekli ölçek ve açık uçlu sorular doğrulandı. Baskı varyantları ve tarama koşulları açık. [Form envanteri](../form/README.md)
- Doğrulanan kurum bilgileri, ekip varsayımları ve pilotu etkileyen açık sorular ayrı bir notta tutuluyor. [Pilot öncesi kurum bilgileri](kurum-bilgileri.md)
- [#2 için açılan PR #5](https://github.com/yusufduman78/anket-tarama/pull/5), ölçek bölümünde silme, taşma, çoklu işaret ve tarama koşulları için aday senaryoları veriyor.
- OCR-D, metin tanımada karakter ve kelime düzeyindeki düzenleme hatalarını ve ölçüm birimlerini tanımlıyor. Unicode NFC, aynı karakterin kanonik olarak eşdeğer gösterimlerini karşılaştırmak için temel sağlıyor. [OCR-D değerlendirme belgesi](https://ocr-d.de/en/spec/ocrd_eval) · [Unicode UAX #15](https://www.unicode.org/reports/tr15/)
- Geifman ve El-Yaniv, otomatik karar verilen örneklerin payını ve bu kararlardaki hata oranını birlikte değerlendiren yaklaşımı açıklıyor. Aşağıdaki plan bu iki ölçütü form alanlarına uyarlıyor. [Selective Classification for Deep Neural Networks](https://papers.neurips.cc/paper_files/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html)

## Bulgular ve önerilen değerlendirme planı

Pilot önerisi paylaşılan boş forma dayanır. Kurumun üretim tarama koşulları henüz doğrulanmadı.

### 1. Sentetik örnekler

Sayfalama ve eşleme için ilk programatik girdiler ile beklenen sonuçlar [sentetik pilot örneklerinde](pilot-ornekleri/README.md) tutulur.

Paylaşımına izin verilmiş boş şablonu, gerçek katılımcı bilgisi içermeyen metinlerle farklı kişiler elle doldurur. Tam bir sentetik örnek iki sayfada 26 ölçek satırını, 4 üst bilgi alanını ve 5 açık uçlu yanıt alanını kapsar.

| Bölüm | Temel örnekler | Zor örnekler |
| --- | --- | --- |
| Ölçek | Her seçenek için tek işaret, tamamen boş ve çoklu işaretli satırlar | Kısa ve birden fazla satıra yayılan sorularda farklı hücre yükseklikleri, soluk tik veya çarpı, silme, taşma ve baskı lekesi |
| Kısa el yazısı | Bölümü, Programı, Uyruk ve Cinsiyet için sentetik değerler, Türkçe karakterler, birden fazla sözcük, boş alan | Kısaltmalar, benzer harfler, bitişik yazı, taşma, düzeltme, tamamen veya kısmen okunaksız metin |
| Açık uçlu | Boş, kısa, tek satırlı ve çok satırlı cevaplar | Uzun cevap, üstü çizilen kelime, satır kayması, komşu cevap alanına taşma, kısmen kırpılmış metin |
| Sayfa ve tarama | Fotoğraflardaki sayfa dağılımı ve doğru sırada tam form | PDF dönüşümünde yer değiştiren başlık veya bölünen satır; baskı ölçeği kayması, eğiklik, soluk fotokopi, kırpma, gölge, eksik, sırası karışmış ya da yinelenen sayfa. Telefon fotoğrafı yalnızca bu kanal değerlendirilecekse ayrı grupta ölçülür. |

Temiz bir temel taramadan sonra aynı kâğıdın yeniden taranması, tek bir tarama koşulunun etkisini görmeye yarar. Karışık zor örnekler ayrı raporlanır. Kasıtlı olarak zor örneklerin oranı artırılmış bir kümeden kurumun günlük hata oranı çıkarılamaz.

Farklı yükseklikteki ölçek satırlarında işaretin doğru soru ve seçenekle eşleşmesini ayrıca ölç. Birden fazla form düzeni doğrulanırsa sonuçları düzen bazında da raporla. [Form envanteri](../form/README.md)

#### Sayfa geçişi senaryoları

Aynı form içeriğini, fotoğraflardaki sayfa dağılımında ve Word–PDF dönüşümüyle oluşan farklı dağılımlarda karşılaştır. Dönüştürme aracı ve baskı ölçeğini her örnek için kaydet. Soru sırası ve yanıt kimliği aynı kalırken soru, başlık veya hücre sınırı başka bir sayfaya taşınabilir. 16. sorunun ikiye bölündüğü gözlenen çıktı ilk senaryodur. [Word kaynağı ve sayfalama gözlemi](../form/README.md#düzenlenebilir-kaynak-ve-sayfalama)

| Durum | Beklenen sonuç |
| --- | --- |
| Başlık veya tam bir soru satırı komşu sayfaya taşınmış | Görünen soru metni, soru sırası ve seçenek başlıkları üzerinden doğru soru ve seçenek eşleşir. |
| Tek soru satırı iki sayfaya bölünmüş, iki parça da okunuyor | İki parçanın aynı form ve soruya ait olduğu güvenle belirlenirse tek yanıt kaydedilir. Eşleşme belirsizse vaka incelemeye gider. |
| Sayfa veya gerekli alan kırpılmış ya da eksik | İlgili alan `görüntü eksik` olarak kaydedilir. |

Her varyasyonda yanlış soruya bağlanan, iki kez kaydedilen ve incelemeye giden yanıtları ayrı say. Sayfaların aynı forma ait olduğunu doğrulama seçenekleri ayrı araştırılıyor. [Sayfa eşleme #15](https://github.com/yusufduman78/anket-tarama/issues/15) · [Hizalama ve hücre bulma #20](https://github.com/yusufduman78/anket-tarama/issues/20)

### 2. Referans etiketleri

Her örneğe sentetik form kimliği, şablon sürümü, sayfa, soru veya alan kimliği ve tarama koşulu kaydedilir. Doldururken tasarlanan yanıt ile değerlendirilen taramada görülebilen yanıt ayrı tutulur. Örneğin kâğıtta işaretli bir satır taramada kırpılmışsa taramadaki etiket `görüntü eksik` olur.

| Alan | Tarama üzerinden etiketlenecek bilgi |
| --- | --- |
| Ölçek satırı | `tek seçim` ve seçenek kimliği, `boş`, `çoklu` ve görülen seçeneklerin kümesi, `belirsiz` veya `görüntü eksik`. Silme, iptal izi ve taşma ek gözlem olarak tutulur. |
| Kısa veya açık uçlu metin | `okunabilir` ve birebir döküm, `boş`, `kısmen okunabilir`, `okunaksız` veya `görüntü eksik`. Kısmi metnin görülen bölümü ve belirsizlik gerekçesi ayrıca tutulur. |
| İnceleme kararı | Ekip kuralına göre `otomatik kabul edilebilir` veya `insan incelemesi gerekli`. Örneğin tek seçim kuralı doğrulanırsa çoklu işaret inceleme gerektirir. |

Zor örnekleri iki kişi aday yöntemin çıktısını ve doldurma niyetini görmeden etiketler. Görüş ayrılıkları birlikte değerlendirilir ve çözülemeyenler belirsiz kalır. Kısa alanın referans etiketi yalnızca o alanda görülebilen metne dayanır.

Puanlamada iki metne de Unicode NFC uygulanır. Baştaki ve sondaki boşluklar kaldırılır, satır sonları ve art arda gelen boşluklar bir boşluğa indirilir. Türkçe harfler, büyük-küçük harf ve noktalama korunur. WER için kelimeler boşluktan ayrılır ve noktalama ait olduğu kelimeyle birlikte değerlendirilir. Bu kurallar ham metne yapılan değişiklikler olarak değil, puanlama kuralları olarak sabitlenir. [Unicode UAX #15](https://www.unicode.org/reports/tr15/)

### 3. Başarı ölçütleri

| Alan | Birincil ölçüt | Tanı amaçlı ek ölçüt |
| --- | --- | --- |
| Ölçek | Doğru soru kimliğiyle doğru durum ve varsa tam seçenek kümesi eşleşen satır sayısı / `tek seçim`, `boş` veya `çoklu` etiketli referans satır sayısı | Durumlara göre karışıklık matrisi ve çoklu işareti yakalama oranı. Tam sayfa kaymaları için doğru soru eşleşmesi ayrıca raporlanır. |
| Kısa el yazısı | Doğru alan kimliğinde tam metin eşleşmesi / okunabilir, boş olmayan referans alan sayısı | Karakter hata oranı (CER), boş alana metin yazma oranı, alan türü ve Türkçe karakter içeren örnekler için ayrı sonuç. |
| Açık uçlu | Doğru soruya bağlı, okunabilir ve boş olmayan cevaplarda toplu CER ve kelime hata oranı (WER) | Yanlış soruya bağlanan ve çıktı üretilmeyen cevap sayısı. Tek ve çok satırlı yanıtların ayrı sonuçları. |

CER ve WER için ekleme, silme ve değiştirme sayıları toplanır ve referans karakter veya kelime sayısına bölünür. CER’de birim Unicode grafem kümesidir. Okunabilir referans boşsa sınıfı `boş` olarak ölçülür. Kısmen okunabilir, okunaksız ve görüntüsü eksik örnekler insan incelemesi ölçütünde kalır. Açık uçlu cevap yanlış soruya bağlanmışsa doğru soru altında eksik çıktı sayılır. Doğru soru için metin çıkmamışsa o metindeki birimler silme olarak puanlanır. [OCR-D değerlendirme belgesi](https://ocr-d.de/en/spec/ocrd_eval)

Okuma kalitesini inceleme öncesindeki aday çıktıyla, iş akışını ise `otomatik kabul` ve `insan incelemesi` kararlarıyla ölç. Her bölüm için şu sayıları ve oranları birlikte raporla.

- **Otomatik kabul kapsamı.** Otomatik kabul edilen alan veya satır sayısı / beklenen tüm alan veya satır sayısı.
- **Otomatik kabullerde hata.** Yanlış değerle, yanlış soru veya alan kimliğiyle ya da inceleme gerekirken otomatik kabul edilen çıktı sayısı / otomatik kabul edilen çıktı sayısı. Otomatik kabul yoksa oran hesaplanamaz.
- **İnceleme vakalarını yakalama.** İncelemeye yönlendirilen gerekli vakalar / tüm inceleme gerektiren vakalar. Yönlendirilen tüm vakaların sayısı ve form başına inceleme sayısı da iş yükünü göstermek için verilir.
- **Eksik çıktı.** Otomatik kabul veya inceleme kaydı oluşmayan beklenen alan ve satır sayısı. Sayfa düzeyinde açılan inceleme, eksik sayfanın beklenen alanlarını kapsayabilir. Eksik ve yinelenen sayfaların tespitini ayrıca say.

### 4. Karşılaştırma düzeni

1. Tüm adayları aynı form görüntülerinde ve aynı referanslarla çalıştır. Tam sayfadan başlayan ölçüm ana sonuç olsun. Önceden doğru kırpılmış alanlarla yapılan ölçümü, hizalama ile okuma hatalarını ayırmak için ayrıca raporla.
2. Eşikleri bir ayar kümesinde seç ve sabit tutulan test kümesinde ölç. Aynı fiziksel formun taramalarını, kırpımlarını ve türevlerini tek kümede tut. Yeni el yazısına genelleme ölçülüyorsa aynı kişinin örneklerini de tek kümeye yerleştir.
3. Pay ve paydayı alan türü, örnek durumu ve tarama koşuluna göre göster. Bağımsız form ve yazan kişi sayısını ekle. Yalnızca otomatik kabul oranı yüksek diye bir yöntemi başarılı sayma. Bu oranı hata ve inceleme yüküyle beraber değerlendir.
4. Küçük yerleşim değişiklikleri denenirken mevcut baskı ile aday baskıları aynı form içeriği, tarama koşulları ve sentetik yanıt senaryolarıyla karşılaştır. Form düzeni değişikliğinin etkisini ölçerken okuma yöntemini sabit tut. [Baskı düzeni önerisi](form-baski-duzeni.md)

## Belirsizlikler ve açık sorular

- Aynı formun farklı baskıları veya soru düzenleri var mı? İptal edilmiş işaret ve üstü çizilmiş yazı kurumda nasıl yorumlanıyor? [Form envanteri issue’su #1](https://github.com/yusufduman78/anket-tarama/issues/1)
- Kurum hangi tarayıcıyı, çözünürlüğü ve dosya türünü kullanıyor? Telefon çekimi ve fotokopi günlük akışta var mı?
- Sentetik formları kim doldurabilir, kim bağımsız etiketleyebilir? Daha sonra kurum içinde gerçek formla doğrulamaya izin verilirse örneklere kim, hangi ortamda erişebilir?
- Alan türlerine göre kabul edilebilir yanlış otomatik kabul oranı ve form başına insan incelemesi kapasitesi nedir?

## Karara etkisi

Bu plan, ölçek işareti ve el yazısı adaylarını aynı koşullarda ölçmek için başlangıç noktasıdır. Başarı hedefleri, örnek sayısı ve kabul kuralları form doğrulandıktan ve pilot sonuçları görüldükten sonra ekip kararıyla belirlenebilir. Bu kararlar sabit test kümesi değerlendirilmeden önce kayda alınır. [Ölçek araştırması #2](https://github.com/yusufduman78/anket-tarama/issues/2) · [El yazısı araştırması #3](https://github.com/yusufduman78/anket-tarama/issues/3)
