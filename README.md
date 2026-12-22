# Anket Tarama

Anket Tarama, kurumda kullanılan kâğıt anketleri sayısallaştırmayı amaçlayan projenin ana deposudur. Araştırma notları, teknik kararlar, prototipler ve uygulama kodu burada tutulur.

Proje uygulama geliştirme ve pilot hazırlığı aşamasında. Ana ürün [yerel web uygulamasıdır](uygulama/README.md): taranmış formları bilgisayardan çıkarmadan okur, bakılması gereken alanları operatöre gösterir ve sonuçları Excel olarak verir. Okuma motoru [`prototip/`](prototip/README.md) klasöründedir; okuma yöntemi ve eşik ölçümleri issue'lar üzerinden sürüyor.

## Üzerinde çalıştığımız form

- İlk sayfada Bölümü, Programı, Uyruk ve Cinsiyet için el yazısı alanları var.
- Ölçek tablosu iki sayfaya yayılıyor. Her soru satırında beş seçenek var ve satır yüksekliği soru uzunluğuyla değişiyor.
- İkinci sayfanın altında beş açık uçlu soru ve her biri için ayrı bir yanıt alanı var.

Bu yapı paylaşılan boş örnekte gözlendi. Satır sırası ve seçenek başlıkları [form envanterinde](docs/form/README.md) kayıtlı.

## Nereye yazılır?

| Konu | Yer |
| --- | --- |
| Araştırma ve geliştirme işleri, kararlar ve tartışmalar | [GitHub Issues](../../issues) |
| Kaynak, yöntem, bulgu ve açık sorular | [Araştırma notları](docs/arastirma/README.md) |
| Formun alanları ve şablonla ilgili gözlemler | [Form envanteri](docs/form/README.md) |
| Önerilen ve alınan teknik kararlar | [Karar kayıtları](docs/kararlar/README.md) |

Bir issue seç, kapsamı ve beklenen çıktıyı kontrol et, ardından değişikliği bir PR ile öner. Katkı akışı için [CONTRIBUTING.md](CONTRIBUTING.md), ajan yönergeleri için [AGENTS.md](AGENTS.md) ile başla.

## Lisans

Anket Tarama [GNU AGPL-3.0](LICENSE) ile lisanslıdır. Kullanabilir, değiştirebilir ve dağıtabilirsiniz; dağıttığınız ya da değiştirip ağ üzerinden sunduğunuz sürümün kaynak kodunu da aynı lisansla vermeniz gerekir. PDF işlemlerinde kullanılan [PyMuPDF](https://github.com/pymupdf/PyMuPDF) de AGPL-3.0 ile lisanslıdır. Diğer bağımlılıklar kendi lisanslarına tabidir.
