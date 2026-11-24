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
