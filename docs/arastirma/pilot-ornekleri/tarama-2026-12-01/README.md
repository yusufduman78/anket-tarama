# Aday baskının (`aday-v1`) taranmış örnekleri · 1 Aralık 2026

[Sözleşme okuyucusu #68](https://github.com/yusufduman78/anket-tarama/issues/68) · [Karar 0003](../../../kararlar/0003-soru-turu-kutuphanesi.md) · [Aday baskı #16](https://github.com/yusufduman78/anket-tarama/issues/16)

Yeni baskı düzeninin (`aday-v1`: 4 köşe karesi, 16 bitlik sayfa kodu, eşit kutular) ilk taranmış örnekleri. Ekip testleri için eklendi. Gerçek katılımcı formu yoktur: üç nüshayı ekip üyeleri kurgu bilgilerle elle doldurdu.

## Tarama koşulu

| Özellik | Değer |
| --- | --- |
| Baskı | `aday-form/aday-form-bos.pdf`, aynı cihazda tek yüz basıldı |
| Cihaz | Samsung MultiXpress SCX-6545 (otomatik belge besleyici) |
| Gönderim | Panelden "Sunucuya Tara" ile FTP |
| Çözünürlük | 300 dpi; her sayfa 2464 × 3424 piksel (A4) |
| Renk | Gri ton |
| Dosya | Çok sayfalı PDF; sayfa başına bir JPEG görüntü |
| Sayfa düzeni | Her nüsha 2 yaprak: 1. sayfa üst bilgi ve 1–15. sorular, 2. sayfa 16–26. sorular ve açık uçlu alanlar |

## Dosyalar

| Dosya | İçerik |
| --- | --- |
| `form-01.pdf` | Her satırda farklı bir işaret türü: X, tik, dolu daire, kısa çizgi, artı, harf, rakam, halka. |
| `form-02.pdf` | X işaretleri; bir kısmı kutunun dışına taşıyor. |
| `form-03.pdf` | Zor vakalar: iki işaretli satırlar, bilerek boş bırakılan satır, silik izler, kutuya yazılan "evet", tek nokta, kutuların arasına taşan tik. |

Üç nüsha aynı besleyici koşusunda 6 sayfalık tek bir tarama olarak alındı ve 2'şer sayfalık dosyalara bölündü. Sayfaların sırası önizlemeyle kontrol edildi; görüntüler yeniden sıkıştırılmadı.

## Bilinmesi gerekenler

- **Cevap anahtarı: `beklenen.json` (#91).** El yazısı metinleri formları dolduranlar yazdı; işaret satırları gözle doğrulandı. `form-03`'teki 05, 07, 19, 20, 21 ve 22. satırların niyeti dolduran kişiye soruldu (05=1, 07=1, 19=5, 20=1, 21 ve 22 boş). Her alanın kaynağı `deger_kaynagi` içinde yazılıdır.
- **Kör test kümesi.** Bu metinler karar 0004'teki ayarlar seçilirken kullanılmadı. Bu hedefe (`kiyasla --hedef tarama-2026-12-01`) bakılarak istem, eşik veya model ayarı değiştirilirse küme kör test olmaktan çıkar; ayar değişikliği yeni bir kümeyle doğrulanmalıdır.
- **Kurgu içerik, gerçek adlar.** Bazı açık uçlu alanlarda ekip üyelerinin ve bir öğretim üyesinin adı ile kurgu ifadeler var; ekip isteğiyle olduğu gibi eklendi. Üst bilgi alanlarındaki değerler kurgu. Bu dosyalar gerçek katılımcı verisi içermez; gerçek formlar bu klasöre ve depoya eklenmez.
- **Yarım ton sayfa kodu.** Yazıcı sayfa kodunun siyah karelerini gri noktalı bastı; sabit eşikli okuma bu sayfaları tanımıyordu (#68). Okuyucu eşiği sayfanın kendi bitlerinden hesaplar.
- **Ölçek farkı.** Besleyici sayfayı yaklaşık %0,6 büyütüyor ve kutular sayfa boyunca 7 piksele kadar kayıyor; okuyucu her kutuyu ayrıca yerine oturtur.
- **Sayfa gruplaması.** Her PDF tek kişinin iki sayfası olduğu için okurken `sayfa_gruplamasi="doğrulanmış"` verilmeli.
