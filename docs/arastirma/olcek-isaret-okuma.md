# Ölçek tablosundaki işaretleri okuma yöntemleri

## İlgili issue ve tarih

- Issue: #2
- İlgili: [#1](https://github.com/yusufduman78/anket-tarama/issues/1) form envanteri ([PR #10](https://github.com/yusufduman78/anket-tarama/pull/10)), [#4](https://github.com/yusufduman78/anket-tarama/issues/4) örnekler ve başarı ölçütleri
- Hizalama ve hücre bulma kararı: [#20](https://github.com/yusufduman78/anket-tarama/issues/20); sayfa geçişi gözlemi: [#14](https://github.com/yusufduman78/anket-tarama/issues/14), [PR #28](https://github.com/yusufduman78/anket-tarama/pull/28)
- Tarih: 2026-11-24 (form düzeni ve sayfa geçişi güncellemeleri aynı gün)

İşaretler:
- **[Kaynak]** kaynaktan aktarılan bilgi.
- **[Gözlem — #1]** ekibin boş form fotoğraflarından [form envanterine](../form/README.md) kaydettiği yapı. Bu notun yazarı formu doğrudan incelemedi.
- **[Çıkarım]** kaynaklardan veya gözlemden yapılan yorum ya da öneri.
- **[Varsayım]** doğrulanmamış kabul.

## Form düzeninin özeti

**[Gözlem — #1]** Envanter (PR #10) iki boş "Öğrenci Memnuniyet ve Katılım Anketi" sayfasını kaydediyor. Okuma yöntemini doğrudan etkileyen noktalar:

- Ölçek tablosu iki sayfaya yayılıyor. Fotoğraflardaki baskıda sayfa 1'de 15, sayfa 2'de 11 olmak üzere 26 soru satırı var. Sayfa 2'de tablonun başlıkları tekrarlanıyor.
- **[Gözlem — #14, PR #28]** Formun Word kaynağı LibreOffice ile A4 PDF'e dönüştürüldüğünde tekrar eden başlık sayfa 1'in sonuna kaydı ve 16. soru iki sayfaya bölündü. Bu yüzden 15 + 11 ayrımı yalnızca o baskıya ait; aynı içerik farklı çıktılarda farklı sayfalara dağılabilir.
- Her satırda soldan sağa beş seçenek var: Kesinlikle katılıyorum, Katılıyorum, Fikrim yok, Katılmıyorum, Kesinlikle katılmıyorum. Bir formda toplam 130 işaret hücresi bulunuyor.
- Satır yüksekliği soru metninin uzunluğuna göre değişiyor. Seçenek sütunları eşit genişlikte değil; **Fikrim yok** sütunu belirgin biçimde dar.
- Ölçek soruları numaralandırılmamış. Basılı sayfa numarası veya sürüm kodu görünmüyor.
- Yönerge her soru için görüşü en iyi yansıtan seçeneğin işaretlenmesini istiyor. Belirli bir işaret biçimi tarif edilmiyor.

## Araştırma sorusu

Sabit formdaki ölçek seçeneklerini okurken tarama hizalaması ve işaret tanıma için hangi yöntemler değerlendirilmeli? Boş, çoklu, silinmiş veya belirsiz işaretler nasıl ele alınabilir?

## Varsayımlar

- **[Varsayım]** Tüm formlar envanterdeki tek düzeni kullanıyor. Envanter yalnızca bir düzen gösteriyor; farklı baskılar varsa her biri için ayrı şablon gerekir.
- **[Gözlem — #1 / Varsayım]** Yönerge her soruda tek bir görüşün işaretlenmesini istiyor. Bu yüzden her satırda tek seçim beklenir. Kurumun çoklu ve iptal edilmiş işaretleri nasıl yorumladığı henüz bilinmiyor.
- **[Varsayım]** İşaretler serbest elle konuyor: tik, çarpı, karalama ya da yuvarlak içine alma. Envanterde belirli bir işaret biçimi görünmüyor ve hücreler optik okuyucu kabarcığı değil, tablo hücresi.
- **[Varsayım]** Görüntüler masaüstü tarayıcıdan gelir. Telefon fotoğrafı ihtimali ayrıca ele alındı.
- **[Gözlem — #1 / Varsayım]** Envanterde basılı sayfa numarası veya sürüm kodu yok. Köşe işareti veya ArUco gibi referans işaretlerinden söz edilmiyor; bunların da bulunmadığı varsayılıyor.

## İncelenen kaynaklar ve yöntem

Kaynaklar web aramasıyla bulundu. Makaleler ve belgeler doğrudan okundu; yalnızca özet görülen iddialar nota alınmadı.

| # | Kaynak | Desteklediği iddia |
| --- | --- | --- |
| K1 | Loke, Kasmiran, Haron. "A new method of mark detection for software-based optical mark recognition." *PLoS One* 13(11):e0206420, 2018. [doi:10.1371/journal.pone.0206420](https://doi.org/10.1371/journal.pone.0206420) | Tik ve çarpı işaretleri için uyarlamalı eşik ve iki eşikli karar kuralı. Piksel sayma ve sabit eşikle karşılaştırma. Gerçek formlarda ölçüm. |
| K2 | Hernández-Mier vd. "Unsupervised Optical Mark Recognition on Answer Sheets for Massive Printed Multiple-Choice Tests." *J. Imaging* 11(9):308, 2025. [doi:10.3390/jimaging11090308](https://doi.org/10.3390/jimaging11090308) | Eğitimsiz klasik görüntü işleme hattı. Referans dikdörtgenlerle eğim ve perspektif düzeltme. Her soru için tek, çoklu (M) ve boş (X) çıktısı. Literatürdeki veri seti eksikliği eleştirisi. |
| K3 | [OMRChecker (GitHub)](https://github.com/Udayraj123/OMRChecker) ve [örnek 6 belgesi](https://embed.cocalc.com/github/Udayraj123/OMRChecker/blob/master/samples/sample6/readme.md) | Açık kaynak OMR aracı. Öznitelik temelli hizalama örneği. README'deki doğruluk iddiaları. |
| K4 | [PyImageSearch: Image alignment and registration with OpenCV (2020)](https://pyimagesearch.com/2020/08/31/image-alignment-and-registration-with-opencv/) | Taranmış formu ORB ve homografi ile boş şablona hizalama. |
| K5 | [LearnOpenCV: Feature Based Image Alignment](https://learnopencv.com/feature-based-image-alignment-using-opencv-c-python/) | Telefonla çekilmiş formun şablona hizalanması. ORB seçiminin gerekçesi. |
| K6 | [OpenCV ArUco algılama belgesi](https://docs.opencv.org/4.x/d5/dae/tutorial_aruco_detection.html) | Referans işaretinin köşe ve kimlik bilgisiyle algılanması. |
| K7 | [OpenCV eşikleme belgesi](https://docs.opencv.org/4.x/d7/d4d/tutorial_py_thresholding.html) | Otsu ve uyarlamalı eşikleme, düzensiz aydınlatmadaki farkları. |
| K8 | [IBM Datacap: Check box recognition methods](https://www.ibm.com/docs/en/SSZRWV_9.1.4/com.ibm.dc.develop.doc/dcdev207.htm) | Ticari üründe bölgedeki siyah piksel yüzdesine dayalı eşik yöntemi. |
| K9 | [SDAPS SSS](https://ctan.math.washington.edu/tex-archive/macros/latex2e/contrib/sdaps/html/FAQ.html) | Formu kendisi üreten sistemlerde köşe işaretlerinin kullanımı. |
| K10 | [Wikipedia: Optical mark recognition](https://en.wikipedia.org/wiki/Optical_mark_recognition) (ikincil kaynak) | Piksel sayımı, en az ve en çok piksel sınırları, silinmiş işaret sorunu. |

## Bulgular

### 1. Form hizalama

**[Çıkarım]** Önerilen akışta boş şablon ile tablo çizgilerinin rolleri ayrı:

- **Boş şablon (her sayfa için bir tane):** Taranan sayfanın tipini tanımak, sayfayı şablon düzlemine hizalamak ve beklenen soru düzenini doğrulamak için kullanılır. Beklenen düzen; beş seçenek sütunu, seçenek başlıkları ve formun tamamındaki 26 sorunun sırasıdır. Sayfa başına satır sayısı sabit kabul edilmez (bkz. "Sayfa geçişi ve bölünmüş satırlar"). Şablon hücre sınırları için yalnızca yaklaşık bir arama bölgesi verir.
- **Tablo çizgileri:** Hizalanmış görüntüde hücre sınırlarını bulmak ve doğrulamak için kullanılır. İki sayfada bulunan satırlar, birleştirilen bölünmüş satırla birlikte 26 soruyu sırasıyla tam karşılamıyorsa form insan incelemesine gider.
- **Sabit şablon koordinatları:** Hizalanmış sayfada hücreleri şablondaki sabit konumlardan almak, pilotta ayrı bir karşılaştırma adayı olarak ölçülür (bkz. 4). **[Çıkarım]** Bu aday yalnızca şablonla aynı sayfa dağılımında çalışabilir. Sayfa geçişi kaymış çıktılarda yanlış soruya bağlanma beklenir; bu yüzden iki koşulda ayrı ölçülmeli.

| Yaklaşım | Nasıl çalışır | Bu form için durum |
| --- | --- | --- |
| Referans işaretleri (köşe kareleri, ArUco) | **[Kaynak K6]** ArUco algılayıcı aday kareleri bulur, iç kodlarını çözer ve köşe koordinatlarıyla kimliği döndürür. **[Kaynak K9]** SDAPS gibi formu kendisi üreten araçlar köşe işaretleri basar. | **[Çıkarım]** En sağlam yöntem bu, ama formun yeniden basılmasını gerektirir. Mevcut formlarda işaret yoksa ancak yeni baskılarda kullanılabilir. |
| Öznitelik eşleme ve homografi (ORB, SIFT, AKAZE) | **[Kaynak K4, K5]** Taranan sayfa ile boş şablonda anahtar noktalar bulunur ve eşleştirilir. Bunlardan homografi hesaplanıp sayfa şablon düzlemine çevrilir. K5, telefonla çekilmiş bir formun bu yolla hizalandığını gösteriyor. **[Kaynak K3]** OMRChecker belgesine göre 532 formluk bir toplulukta hizalamasız 156 form hatalı okundu, öznitelik temelli hizalamayla tümü doğru okundu. Aynı belge şablon görüntüsünden kabarcıkların temizlenmesini ve metni bol formların tercih edilmesini öneriyor. | **[Çıkarım]** Formda soru metni ve başlıklar bol olduğu için baskıyı değiştirmeden uygulanabilecek ilk aday bu. Ancak doldurulmuş el yazısı alanları ve tekrarlayan tablo çizgileri yanlış eşleşmelere yol açabilir. Eşleşme yalnızca sabit metin bölgelerinde yapılmalı ve RANSAC ile aykırı eşleşmeler ayıklanmalı. |
| Tablo çizgisi ve kontur tespiti | **[Kaynak K2]** Sayfadaki referans dikdörtgenler bulunur, ardından eğim ve perspektif düzeltilir. | **[Çıkarım]** Ölçek tablosunun dış çerçevesi ve ızgara çizgileri referans olarak kullanılabilir. Satır yükseklikleri ve sütun genişlikleri değişken olduğu için hücre sınırlarını doğrudan veren bu yöntemin önemi artıyor. Öznitelik eşlemeden sonra ince ayar için kullanılmalı. Çizgiler kesik veya soluk basılmışsa kırılgan olur. |
| Hizalamasız, sabit koordinat | Kaynak gerekmiyor. | **[Çıkarım]** Tarayıcıdaki küçük kayma ve dönmeler bile hücre kenarlarını kaydırır (K3'teki 156/532 örneği). Değişken satır yükseklikleri kaymanın etkisini aşağı satırlara doğru biriktirir. Tek başına önerilmez. |

**[Çıkarım]** Formun düzeni (bkz. "Form düzeninin özeti") hizalamaya iki ek gereksinim getiriyor:

- **Sayfa tanıma:** İki sayfada ölçek başlıkları aynı ve basılı sayfa numarası yok. Sayfa, kendine özgü bölümlerinden tanınabilir: sayfa 1'de üst bilgi alanları, sayfa 2'de açık uçlu soru tablosu var. Her sayfa için ayrı bir şablon tutulmalı. Sayfa sorunları üç ayrı durum olarak ele alınmalı:
  - **Sıra hatası:** İki sayfa okunabiliyor ve güvenle aynı forma bağlanabiliyorsa, sayfa tipine göre yeniden sıralanır. Sıra hatası ayrıca sayılır ve satırlar normal biçimde okunur.
  - **Eksik veya kırpılmış sayfa:** O sayfanın satırları `görüntü eksik` olarak kaydedilir.
  - **Belirsiz form eşleşmesi:** Sayfaların aynı forma ait olduğu belirsizse form insan incelemesine gider. İki sayfanın taramada aynı forma nasıl bağlanacağı açık bir soru (bkz. açık sorular).
- **Sayfa geçişi ve bölünmüş satırlar:** **[Çıkarım]** Sayfa sınırı baskıdan baskıya kayabildiği için soru kimliği sayfadaki satır konumundan değil, formun tamamındaki sıradan çıkarılmalı:
  - Sayfa 1'deki ve sayfa 2'deki ölçek satırları yukarıdan aşağıya tek bir sırada sayılır. İlk satır 1. soru, son satır 26. soru olur.
  - Altında soru satırı olmayan tekrar eden başlık (ör. sayfa 1'in sonuna kaymış başlık) satır sayılmaz.
  - Sayfa 1'in son satırı alt kenarda kesiliyor ve sayfa 2 başlıktan sonra bir satır devamıyla başlıyorsa, iki parça aynı soru olarak birleştirilir. Bir seçenek için iki parçadaki hücre bölgeleri birlikte değerlendirilir.
  - **Doğrulama:** Basılı soru metni basılı metin tanıma ile okunup form envanterindeki soru sırasıyla karşılaştırılabilir. Basılı ve düzenli metin olduğu için el yazısına göre kolay bir iş. Sıra ile metin uyuşmuyorsa veya bölünmüş satırın parçaları güvenle birleştirilemiyorsa ilgili satırlar incelemeye gider.
  - #4 planındaki beklentiyle uyumlu olarak hiçbir yanıt yanlış soruya bağlanmamalı ya da iki kez kaydedilmemeli. [Sayfa geçişi senaryoları, PR #28](https://github.com/yusufduman78/anket-tarama/pull/28)
- **Satır ve sütun eşlemesi:** Önerilen akışta hücre sınırları şablondaki sabit piksel konumlarından değil, hizalanmış görüntüdeki tablo çizgilerinden çıkarılır. Sütunlar seçenek başlıklarına, satırlar soru sırasına bağlanmalı. Envanter de bu fotoğraflardaki piksel koordinatlarının örneğe özgü olduğunu belirtiyor.

**[Çıkarım]** Telefon fotoğrafı kabul edilecekse perspektif bozulması, gölge ve bulanıklık eklenir. Bu durumda homografi zorunlu hale gelir ve eşiklemede uyarlamalı yöntem gerekir (bkz. 2). OMRChecker README'si de mobil görüntülerde doğruluğun belirgin şekilde düştüğünü belirtiyor (aşağıdaki "Hazır araçlar" maddesine bakın).

### 2. Bölge temelli işaret algılama

Hizalamadan sonra her seçenek hücresinin içi (kenar çizgileri ve basılı etiket dışarıda bırakılarak) ayrı bir bölge olarak değerlendirilir.

**[Çıkarım]** Hücreler farklı boyutlarda olduğundan doluluk mutlak piksel sayısıyla değil, hücre alanına oranla ölçülmeli. Aynı işaret dar **Fikrim yok** hücresinde daha yüksek oran, geniş bir hücrede daha düşük oran verir. Ayrıca dar hücrede işaretin komşu sütuna taşma olasılığı daha yüksek. Bu yüzden eşikler ve taşma kontrolü sütun bazında da sınanmalı.

- **Doluluk oranı ve sabit eşik.** **[Kaynak K8]** IBM Datacap bölgedeki siyah piksel yüzdesini hesaplayıp bir eşikle karşılaştırıyor. Örnekte %20 ve altı "seçilmemiş" sayılıyor. **[Kaynak K10]** Ticari sistemlerde iki tonlu görüntü ve piksel sayımı yaygın; en az ve en çok piksel sınırlarıyla istenmeyen izler eleniyor.
- **Otsu ve uyarlamalı eşikleme.** **[Kaynak K7]** Otsu tek bir küresel eşik hesaplıyor. Uyarlamalı eşik her pikselin eşiğini çevresindeki küçük bir bölgeden belirlediği için düzensiz aydınlatmada daha iyi sonuç veriyor.
- **İki eşikli karar ve belirsizlik bölgesi.** **[Kaynak K1]** Loke vd. tik ve çarpı için Gaussian uyarlamalı eşik kullanıyor (300 dpi'de 11 piksellik blok). Hücredeki piksel toplamı ve sayısı iki eşiğin de üstündeyse işaret var, belirli bir oranın altındaysa yok kabul ediliyor. Aradaki belirsiz durumlarda RANSAC ile çizgi kestirimi yapılıp karar veriliyor. Gerçek formlarda ölçülen sonuçlar:
  - Genel duyarlılık %99,73, özgüllük %99,98, doğruluk %99,94.
  - Temiz formlarda piksel sayma %96,1, sabit eşikleme %99,8 doğrulukta kaldı.
  - Baskı kusurlu formlarda sabit eşiklemenin özgüllüğü %38,3'e düştü, önerilen yöntem %99,1'de kaldı.
- **Boş şablonla fark.** **[Çıkarım]** Hizalanmış sayfadan boş şablon çıkarılırsa basılı etiketler ve çizgiler bastırılır. K1 de basılı iç etiketleri şablon maskesiyle kaldırıyor. Hizalama kusursuz değilse çizgi kalıntıları yapay doluluk üretir. Bu yüzden hücre kenarından içeri doğru bir pay bırakılmalı.
- **Hücre sınıflandırıcı.** **[Çıkarım]** Hücre görüntülerini işaretli, boş ve silinmiş olarak ayıran küçük bir model en esnek seçenek. Ancak etiketli veri ister ve bu proje kapsamı dışında kalan model çalışması gerektirir. İncelenen kaynaklar kural tabanlı yöntemlerle yüksek doğruluk bildiriyor (K1, K2). Bu nedenle sınıflandırıcı ancak kural tabanlı yöntem değerlendirmede yetersiz kalırsa gündeme gelmeli.
- **Hazır araçlar.** **[Kaynak K3]**
  - OMRChecker açık kaynak (MIT). README'si iyi taramalarda "nearly 100% accurate", mobil görüntülerde "about 90%" doğruluk iddia ediyor, ancak test setini ve ölçüm yöntemini belirtmiyor.
  - Araç kabarcık formları için tasarlandı. Serbest el tik ve çarpılar için uygunluğu sınanmadan bilinemez **[Çıkarım]**.

### 3. Boş, çoklu, silinmiş ve belirsiz işaretler

Her soru satırı için olası sonuçlar aşağıda. Satırdaki hücreler birbiriyle karşılaştırılarak değerlendirilir. Durum adları #4 notundaki referans etiketleriyle uyumlu: `tek seçim`, `boş`, `çoklu`, `belirsiz`, `görüntü eksik`. Silme, iptal izi ve taşma bu etiketlere ek gözlem olarak tutulur.

| Durum | Kaynaktaki yaklaşım | Öneri |
| --- | --- | --- |
| Boş | **[Kaynak K2]** Her soru için ayrı bir "işaret yok" (X) çıktısı var. | **[Çıkarım]** Satırın tüm hücreleri alt eşiğin altındaysa "boş" kaydedilir ve gerçek boş yanıt olarak saklanır. |
| Çoklu | **[Kaynak K2]** Çoklu işaret ayrı bir çıktı (M). **[Kaynak, [patent US5420407](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/5420407)]** Bazı okuyucular yalnızca en koyu yanıtı alıyor, bu yüzden diğer işaretlenmiş seçenekler kaçırılıyor. | **[Çıkarım]** En koyusunu otomatik seçmek yerine "çoklu" olarak işaretlenmeli. Hücreler arasındaki doluluk farkı büyükse (ör. biri silinmiş) aday yanıt önerilip insan incelemesine gönderilmeli. |
| Silinmiş | **[Kaynak K10]** Kirli silgi izleri ve fikir değiştirme piksel sayımında sorun çıkarıyor; gri tonlu okuma bu yüzden kullanılıyor. **[Kaynak K1]** Hataların bir kısmı silme yerine üstünü çizerek iptalden kaynaklandı. | **[Çıkarım]** Kâğıt anketlerde silgiden çok üstünü çizme ve karalama beklenir. Karalanmış hücre doluluk açısından gerçek işaretten koyu görünebilir. Bu yüzden doluluk tek başına yetmez. Satırda birden fazla dolu hücre varsa insan incelemesine gönderilmeli. |
| Görüntü eksik (kırpılmış, eksik sayfa) | **[Kaynak #4 notu]** Taramada görülemeyen satırlar ayrı bir `görüntü eksik` etiketiyle tutuluyor. | **[Çıkarım]** Hizalama sonrası hücrenin bir kısmı sayfa dışında kalıyorsa satır okunmaz, `görüntü eksik` olarak inceleme kuyruğuna gönderilir. |
| Belirsiz (eşikler arasında, hücre dışına taşan) | **[Kaynak K1]** Belirsiz bölgede ikinci bir yöntemle (RANSAC çizgi kestirimi) karar veriliyor. | **[Çıkarım]** Her hücre için bir güven puanı üretilmeli. Puanı belirsiz aralıkta kalan satırlar ya da işareti hücre kenarını aşan satırlar inceleme kuyruğuna alınmalı. İnceleme ekranında satırın kırpılmış görüntüsü gösterilmeli. |

**[Çıkarım]** Satır içi göreli karşılaştırma tek bir küresel eşikten daha dayanıklı olabilir: satırdaki en dolu hücrenin ikinciye oranı, işaretin baskınlığını ölçer. Bu yaklaşım incelenen kaynaklarda bu biçimde ölçülmedi, değerlendirmede sınanmalı.

### 4. Sonradan sınanabilecek değerlendirme yöntemi

**[Çıkarım]** K2, birçok OMR çalışmasının veri setini ve ölçüm koşullarını açıklamadığını eleştiriyor. Bu yüzden değerlendirme baştan tanımlanmalı.

Örnekler, referans etiketleri, birincil ölçütler ve karşılaştırma düzeni tüm form bölümleri için [#4](https://github.com/yusufduman78/anket-tarama/issues/4) kapsamındaki `docs/arastirma/ornekler-ve-basari-olcutleri.md` notunda tanımlanıyor. Bu not o planı tekrar etmiyor. Ölçek satırı için birincil ölçüt oradaki tanıma göre satır düzeyinde doğru durum ve seçenek eşleşmesi. İş akışı da otomatik kabul kapsamı, otomatik kabullerdeki hata, inceleme vakalarını yakalama ve eksik çıktıyla ölçülüyor.

Ölçek bölümüne özgü olarak **[Çıkarım]** şu eklemeler önerilir:

1. **Hizalama ölçümü:** Hücre merkezindeki piksel kayması ve başarısız hizalama oranı. #4 planındaki tam sayfa ile önceden kırpılmış hücre ayrımı, hizalama hatasını okuma hatasından ayırmak için kullanılır.
2. **Hücre düzeyinde tanı ölçütü:** Hücre düzeyinde duyarlılık ve özgüllük, satır düzeyindeki birincil ölçüte ek tanı amaçlı raporlanır. Bu, sonuçları K1'deki ölçütlerle karşılaştırılabilir kılar.
3. **Ölçeğe özgü zor örnekler:** Farklı kalemler (tükenmez, kurşun kalem, keçeli) ve işaret türleri (tik, çarpı, karalama, yuvarlak). Çözünürlük farkı (ör. 200 ve 300 dpi) ayrı bir tarama koşulu olarak denenir. Dar **Fikrim yok** sütununa ve çok satırlı uzun sorulara konan işaretler ile komşu sütuna taşan işaretler ayrıca örneklenir.
4. **Sütun ve satır tipine göre raporlama:** Sonuçlar seçenek sütununa (özellikle dar **Fikrim yok** sütunu) ve satır yüksekliğine (tek satırlık ve çok satırlı sorular) göre ayrıca raporlanır. Sayfa tanıma hataları, düzeltilen sıra hataları, eksik sayfalar ve insan incelemesine giden belirsiz form eşleşmeleri ayrı sayılır. Bir tam form 26 satır ve 130 hücre içerir.
5. **Sayfa geçişi koşulları:** Sonuçlar fotoğraflardaki 15 + 11 dağılımı (kontrollü başlangıç örneği) ile sayfa geçişi kaymış çıktılar (başlığı kaymış, satırı bölünmüş) için ayrı raporlanır. Her koşulda yanlış soruya bağlanan, iki kez kaydedilen ve incelemeye giden satırlar ayrı sayılır. Dönüştürme uygulaması ve baskı ölçeği her örnek için kaydedilir.
6. **Karşılaştırılacak yöntemler:** Hücre bulma için iki aday sınanır: hizalanmış sayfada sabit şablon koordinatları ve tablo çizgilerinden hücre çıkarma. İşaret kararı için aynı örneklerde en az sabit eşik, Otsu, uyarlamalı eşik ile iki eşikli karar ve satır içi göreli karar sınanır. Eşikler #4 planındaki gibi ayar kümesinde seçilip sabit test kümesinde ölçülür.

## Sınırlamalar

- Ölçülen sonuçlar başka formlardan geliyor: K1 sağlık çalışması formları, K2 çoktan seçmeli sınav kâğıtları. Bizim formumuzdaki hücre boyutu, işaret türü ve doldurucu profili farklı olabilir.
- K1 ve K2 kendi formlarını tasarlayabilen çalışmalar. Mevcut bir formu değiştirmeden okumak daha zor olabilir.
- OMRChecker ve Wikipedia'daki doğruluk iddialarının ölçüm koşulları belirtilmemiş, karşılaştırma için kullanılmamalı.
- Silinmiş ve üstü çizilmiş işaretler için eşik değerine bağlı nicel sonuç veren bir kaynak bulunamadı.

## Belirsizlikler ve açık sorular

Form ve tarama koşullarıyla ilgili sorular [#1](https://github.com/yusufduman78/anket-tarama/issues/1) (form envanteri) ve [#4](https://github.com/yusufduman78/anket-tarama/issues/4) notundaki açık sorularla ortak. Ölçek bölümü için öne çıkanlar:

Form envanteri (PR #10) seçenek sayısını, sayfa düzenini ve hücre yapısını yanıtladı. Kalan sorular:

- Aynı formun farklı baskıları veya soru düzenleri var mı? (#1)
- İki sayfa çift taraflı mı, ayrı kâğıtlarda mı? Taramada aynı forma nasıl bağlanacak? (#1)
- Kurum PDF'yi ve baskıyı hangi uygulama ve ayarlarla alıyor? Dolaşımdaki formlarda sayfa geçişi tek tip mi? (#14)
- Kurum çoklu ve iptal edilmiş işaretleri nasıl yorumluyor? (#1)
- Formlar hangi cihazla ve çözünürlükle taranacak? Telefon fotoğrafı kabul edilecek mi? (#4)
- İnsan incelemesi için kabul edilebilir iş yükü ne? Bu oran eşik seçimini belirler. (#4)

## Karara etkisi

**[Çıkarım]** Henüz karar önerisi yok. Bu not şu iki karar konusu için girdi sağlar:

1. **Hizalama yöntemi:** Mevcut formlar için sayfa tanıma, öznitelik eşleme ve tablo çizgisinden hücre çıkarma mı, yoksa yeni baskılarda referans işaretleri mi?
2. **İşaret karar kuralı ve inceleme politikası:** Hangi durumların otomatik kabul edileceği, hangilerinin insan incelemesine gideceği.

Boş şablon artık envanterde belgelendi (PR #10). Kalan açık sorular yanıtlanınca ve pilot sonuçları alınınca bu konular için karar issue'su açılabilir.
