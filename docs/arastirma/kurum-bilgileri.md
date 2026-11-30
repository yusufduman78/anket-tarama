# Pilot öncesi kurum bilgileri

24 Kasım 2026 · [Araştırma issue’su #14](https://github.com/yusufduman78/anket-tarama/issues/14)

## Doğrulanan bilgiler

| Konu | Bilgi | Kaynak |
| --- | --- | --- |
| İncelenen form | İki sayfa, dört kısa el yazısı alanı, 26 ölçek sorusu ve beş açık uçlu soru. Fotoğraflarda basılı sayfa numarası ve sürüm kodu görünmüyor. | [24 Kasım’da paylaşılan boş örneğin envanteri](../form/README.md) |
| Düzenlenebilir kaynak | `Öğrenci Anketi.docx` paylaşıldı. Üst alanlar ile ölçek ve açık uçlu soru sırası fotoğraflarla eşleşiyor. Yanıt alanları Word tablolarında düzenlenebilir. | [24 Kasım kaynak dosya bildirimi ve yapısal kontrol](https://github.com/yusufduman78/anket-tarama/issues/14#issuecomment-7131269987) |
| Baskı düzeni | Proje sahibi, formun okunabilirliğini artırmak için küçük yerleşim değişiklikleri yapılabileceğini belirtti. Önerilen karşılaştırmada soru, seçenek ve alan içerikleri korunuyor. | [24 Kasım proje sahibi bildirimi](https://github.com/yusufduman78/anket-tarama/issues/14#issuecomment-7130057985) · [Baskı önerisi](form-baski-duzeni.md) |
| Fiziksel yaprak | Proje sahibinin bildirimine göre değerlendirme formu genellikle tek fiziksel yaprak. İki içerik sayfasının aynı yaprağın iki yüzüne basılması ve tarayıcının iki yüzü nasıl grupladığı pilotta doğrulanacak. | [25 Kasım proje sahibi bildirimi](https://github.com/yusufduman78/anket-tarama/issues/14#issuecomment-7156953276) |
| Pilot örnekleri | Okuma pilotunda ekip üyeleri kurgu katılımcı bilgilerini ve yanıtları kâğıda elle yazıp işaretleyecek. Gerçek form işleme ortamı ayrı araştırılıyor. | [Elle doldurulmuş örnek planı #35](https://github.com/yusufduman78/anket-tarama/issues/35#issuecomment-7156817337) · [Ölçüm planı](ornekler-ve-basari-olcutleri.md) · [Veri işleme issue’su #19](https://github.com/yusufduman78/anket-tarama/issues/19) |

## Ekip varsayımları

| Konu | Çalışma varsayımı | Doğrulanacak bilgi |
| --- | --- | --- |
| Okuma hacmi | Sınav sonrası yaklaşık 200 form tek seferde okunacak. Aylık hacim yaklaşık 300 form. | Pik hacim, okuma sıklığı ve sonucun yetişmesi gereken süre. |
| Donanım | Giriş seviyesi 4 GB VRAM ekran kartı. | Kesin GPU modeli, sistem RAM’i, işletim sistemi ve çalıştırma ortamı. |
| Üretim girdisi | Proje sahibinin 30 Kasım 2026 tarihli değerlendirmesine göre toplu tarayıcı kullanımı daha olası. Pilotun ana girdi adayı taranmış PDF. [Güncelleme #14](https://github.com/yusufduman78/anket-tarama/issues/14#issuecomment-7270926758) | Kurumun kullanacağı cihaz, belge besleyici ve çift taraf desteği, PDF sayfa sırası, çözünürlük, renk modu ve otomatik görüntü düzeltme seçenekleri. |

[24 Kasım ekip bildirimi](https://github.com/yusufduman78/anket-tarama/issues/3#issuecomment-7128456085) · [El yazısı araştırması](turkce-el-yazisi-tanima.md)

## Yanıt bekleyen sorular

| Soru | Pilotta etkilediği iş |
| --- | --- |
| Tek yapraklı baskıda iki içerik sayfası önlü arkalı mı? Tarayıcı iki yüzü aynı nüsha olarak birlikte teslim ediyor mu? Ayrı kâğıt kullanılan durumlar var mı? | Mevcut sayfaları eşleme yöntemleri ve yeni baskıda nüsha kimliğine ihtiyaç. [#15](https://github.com/yusufduman78/anket-tarama/issues/15) |
| Kurum PDF’yi ve baskıyı hangi uygulama ve ayarlarla alıyor? Başka baskılar var mı? Yazıcı kenar payı ve nüshaya özgü numara basma olanağı nedir? | Kontrollü başlangıç örneği, gerçekçi sayfalama varyasyonları ve kimlik önerisinin uygulanabilirliği. [Form envanteri](../form/README.md#düzenlenebilir-kaynak-ve-sayfalama) · [#16](https://github.com/yusufduman78/anket-tarama/issues/16) |
| Kullanılan tarayıcı, çözünürlük, renk modu ve dosya türü nedir? Telefon fotoğrafı veya fotokopi üretim girdisi olacak mı? | Pilot girdileri, hizalama seçenekleri ve gerçekçi baskı koşulları. [#20](https://github.com/yusufduman78/anket-tarama/issues/20) |
| Katılımcı seçeneği nasıl işaretliyor? Üstü çizilmiş, silinmiş ve çoklu işaretler kurumda nasıl yorumlanıyor? | Referans etiketleri, yeniden baskı yönergesi ve insan incelemesine yönlendirme. [Ölçek araştırması](olcek-isaret-okuma.md) |
| İnsan incelemesine kaç kişi ve ne kadar süre ayrılabilir? Sentetik formları kim dolduracak ve bağımsız etiketlemeyi kim yapacak? | Örnek hazırlığı, inceleme kapasitesi ve kabul edilebilir otomatik hata hedefi. [#18](https://github.com/yusufduman78/anket-tarama/issues/18) |
