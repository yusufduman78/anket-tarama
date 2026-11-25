# Anketin baskı düzenini iyileştirme önerisi

- **Durum — Öneri**
- **Tarih — 24 Kasım 2026**

Proje sahibi, okuma performansını iyileştirmek için formun görsel yerleşiminde küçük değişiklikler yapılabileceğini belirtti. Pilotta mevcut sorular, seçenekler ve üst bilgi alanları korunur. Kâğıttaki yerleşimin işaret ve el yazısı tanımaya etkisi ölçülür. [Kurum bilgisi #14](https://github.com/yusufduman78/anket-tarama/issues/14#issuecomment-7130057985) · [Baskı önerisi #16](https://github.com/yusufduman78/anket-tarama/issues/16)

## Sınanacak değişiklikler

| Bölüm | Öneri | Ölçülecek etki |
| --- | --- | --- |
| Ölçek | Beş seçenek için eş boyutlu, içi boş işaret kutuları kullan. Soru metni birkaç satıra yayılsa da kutuların her sütundaki yatay konumu ve soru satırıyla bağı korunsun. Kutu içini basılı metin ve tablo çizgilerinden uzak tut. | Dar sütunda yanlış seçeneğe bağlanan ve komşu hücreye taşan işaretlerin oranı. |
| Üst bilgiler | Alan etiketlerini yazma alanının dışında tut. Kısa alanların içinde yazının kenara değmeden sığabileceği boşluk bırak. | Tam alan eşleşmesi, boş alana metin yazma ve komşu alana taşma oranı. |
| Açık uçlu cevaplar | Her soru için belirgin, geniş bir yazma alanı ayır. Açık uçlu alanlarda boş iç yüzey ile hafif yazma çizgilerini ayrı adaylar olarak sınayabilirsin. | CER, WER, doğru soruya bağlanan yanıt oranı ve katılımcının yazma alanını rahat kullanması. |
| Hizalama | Dört köşeye, yazdırılabilir ve taranabilir alan içinde yeterli kenar payı bırakarak hizalama işaretleri eklemeyi dene. | Hizalama başarısızlığı, yanlış hücre bulma ve kırpma kaynaklı inceleme yükü. |
| Sayfa tanıma | Görünür şablon sürümü ve sayfa numarası ekle. QR veya basılı kodun aynı bilgiyi makineye aktarmasını ayrı bir baskı seçeneği olarak dene. | Sürüm ve sayfa tanıma hataları, okunamayan kod oranı ve karışık deste işleme süresi. |

Şablon sürümü ve sayfa numarası aynı baskıdaki kopyalarda tekrar eder. Ayrı kâğıtlar karışabiliyorsa aynı doldurulmuş nüshanın iki sayfasına ortak, nüshaya özgü bir kimlik basılması ayrıca değerlendirilebilir. Kimlik alanında katılımcı bilgisi kullanılmaz. [Sayfa eşleme araştırması #15](https://github.com/yusufduman78/anket-tarama/issues/15) · [SDAPS sayfa gruplama belgeleri](https://sdaps.org/documentation/)

Basılı çizgi ve etiketleri işaret bölgesinden uzak tutma önerisi, optik işaret tanımada kutu içinin ve baskı izlerinin etkisine dayanır. Eş boyutlu kutuların ve daha seyrek yazma alanı çizgilerinin bu anket üzerindeki etkisi pilotta ölçülecek. [Loke vd. işaret tanıma çalışması](https://doi.org/10.1371/journal.pone.0206420) · [SDAPS işaret tanıma belgesi](https://sdaps.org/documentation/recognition/)

## Pilot karşılaştırması

Mevcut düzeni iki koşulda ölç. Fotoğraflarla eşleşen sayfa dağılımını kontrollü başlangıç örneği olarak kullan. Aynı Word kaynağının başlık veya soru satırı farklı sayfaya taşınan çıktılarını da dayanıklılık örneği olarak dene. Sonuçları iki koşul için ayrı raporla. Her ikisinde hata ve inceleme hedefleri karşılanırsa mevcut düzenle devam edilebilir. Tekrarlanan yanlış hücre eşleşmesi, taşma veya el yazısı okuma hatası görülürse ilgili yerleşim değişikliğini aday baskıda sınayabilirsin. [Sayfalama gözlemi](../form/README.md#düzenlenebilir-kaynak-ve-sayfalama) · [Sayfa geçişi senaryoları](ornekler-ve-basari-olcutleri.md#sayfa-geçişi-senaryoları)

1. **Mevcut baskı.** Fiziksel örnekteki yerleşime uyumu doğrulanan baskıyı başlangıç ölçümü olarak kullan. [Form envanteri](../form/README.md)
2. **Yerleşimi düzenlenmiş baskı.** Aynı içerikle eş boyutlu işaret kutularını ve daha belirgin yazma alanlarını dene.
3. **Hizalama ve kimlik eklenmiş baskı.** Düzenlenmiş baskıya önce köşe işaretlerini, baskı akışı elveriyorsa ayrıca sürüm ve sayfa kodunu ekle. #16’daki seçeneklerin katkısını değerlendirmek için soru ve yanıt alanlarının yerleşimini, tarama koşullarını ve sentetik yanıt senaryolarını aynı tut.

Önce aynı okuma yöntemi ve tarama koşullarıyla baskı düzenlerini karşılaştır. Sonra model adaylarını aynı baskı ve örnek kümesi üzerinde karşılaştır. Doğru soru ve seçenek eşleşmesini, otomatik kabul hatasını, insan incelemesi yükünü, el yazısı doğruluğunu ve sayfa eşleme hatalarını ayrı raporla. Baskı süresi, sayfa sayısı ve doldurma kolaylığını da kaydet. [Ortak değerlendirme planı](ornekler-ve-basari-olcutleri.md)

Pilot örneklerinde kullanılan dönüştürme uygulamasını, baskı ölçeğini, kullanılabilir kenar boşluklarını ve tek ya da çift taraflı basımı kaydet. Baskı seçimini pilot sonuçları ve kurumun basım süreci üzerinden #16’da kayda al. [Pilot öncesi kurum bilgileri](kurum-bilgileri.md)

## Köşe işaretleriyle sentetik hizalama ön ölçümü

25 Kasım 2026’da temiz pilot formunun iki sayfasına dört siyah kare eklendi. Her kare 11 pt genişliğinde ve merkezi kenarlardan 36 pt içeride. 150 dpi piksel karşılaştırmasında değişiklikler dış köşelerde kaldı. Sorular, hücreler ve sentetik yanıtlar aynı. [Temiz pilot formu](pilot-ornekleri/temiz.pdf) · [Köşe işaretli pilot formu](pilot-ornekleri/kose-isaretli-pilot.pdf)

Her koşulda yöntemlere aynı iki sayfa verildi ve sayfa kimliği önceden biliniyordu. A, soru metni bölgesinden ORB özellikleri ve RANSAC homografisi kullandı. C, dış köşelerdeki dört siyah karenin merkezinden homografi hesapladı. Tablo hücreleri yeniden bulunmadı. Bilinen görüntü dönüşümüyle 130 ölçek hücresinin merkezleri bozulmuş görüntüye taşındı. Her yöntemin hesapladığı hizalamayla referans düzlemine geri yansıtılan merkezlerin başlangıç konumlarına uzaklığı ölçüldü. Tablodaki p90, hücrelerin yüzde 90’ını kapsayan hata sınırı. [Hizalama seçenekleri](../kararlar/0001-olcek-hizalama-ve-hucre-bulma.md)

| Sentetik koşul | A · p90 | C · p90 | Hizalanan sayfa A / C |
| --- | ---: | ---: | ---: |
| Düz görüntü | 0,00 px | 0,00 px | 2/2 · 2/2 |
| 7° dönüş ve %90 ölçek | 4,87 px | 0,28 px | 2/2 · 2/2 |
| Perspektif | 5,00 px | 0,28 px | 2/2 · 2/2 |
| Perspektif, %55’e küçültme ve geri büyütme, bulanıklık ve yatay parlaklık farkı | 3,80 px | 1,05 px | 2/2 · 2/2 |
| Perspektif, sağ alt işaret görünmüyor | 5,00 px | — | 2/2 · 0/2 |

OpenCV 5.1.0 ile A ölçümünde en fazla 3.000 ORB özelliği, 0,77 eşleşme oranı eşiği, 3 px RANSAC eşiği ve en az 20 uyumlu nokta kullanıldı. C, gri seviyesi 100’ün altında kalan, köşe bölgelerindeki kareye yakın bağlı bileşenleri aradı ve dört köşenin her birinde tek aday bekledi. Perspektif denemesinde görüntü köşeleri, genişlik ve yüksekliğin oranı olarak saat yönünde sol üstten başlayarak (0,065, 0,065), (0,910, 0,025), (0,975, 0,935) ve (0,030, 0,975) konumlarına taşındı. Düşük çözünürlük denemesinde görüntü küçültülüp geri büyütüldü, ardından 0,85 sigma ile bulanıklaştırıldı ve soldan sağa 0,82–1,04 parlaklık çarpanı uygulandı. Son koşulda perspektifli görüntünün sağ alt %14 × %14 bölgesi beyazlatıldı.

**Gözlem.** Dört köşe göründüğünde C bu örneklerde daha düşük konum hatası verdi. Bir köşe görünmediğinde dört işaret gerektiren C hizalama üretemedi. A her iki sayfayı da hizaladı. Piksel farkının yanlış soru veya yanlış seçenek eşleşmesine etkisi, fiziksel baskı ve tarama, telefon fotoğrafı, el yazısı ve sayfa kimliği bu ölçümün dışında.

**Pilot önerisi.** Aynı yanıtları taşıyan mevcut ve köşe işaretli baskıları fiziksel taramada karşılaştır. Hatalı soru ve seçenek eşleşmeleriyle incelemeye giden sayfaları birlikte ölç. Köşe işareti görünmediğinde A’ya geçmenin sonucunu da kaydet. Form ve sayfa kimliğinin katkısını karışık sayfa testinde ayrıca ölç. Baskı değişikliği bu ön ölçümde karara bağlanmadı. [Necmettin’in #16’daki önerisi](https://github.com/yusufduman78/anket-tarama/issues/16#issuecomment-7156346052)
