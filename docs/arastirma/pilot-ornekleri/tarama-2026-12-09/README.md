# Nüsha numaralı baskının (`aday-v2`) taranmış örnekleri · 9 Aralık 2026

[Nüsha numarası #105](https://github.com/yusufduman78/anket-tarama/issues/105) · [Toplu işleme #106](https://github.com/yusufduman78/anket-tarama/issues/106) · [Köşe bulma #129](https://github.com/yusufduman78/anket-tarama/issues/129)

`aday-v2` baskısının ilk fiziksel taramaları. Bu baskıda Cinsiyet kutucuklu tek seçim ve her kâğıdın altında benzersiz bir nüsha kodu var. Dosyalar ekip testleri için eklendi. Gerçek katılımcı formu yoktur: beş nüshayı ekip kurgu bilgilerle elle doldurdu.

## Tarama koşulu

| Özellik | Değer |
| --- | --- |
| Baskı | Uygulamanın "Form Bas" ekranından numaralı baskı, N-000006–N-000010 |
| Cihaz | Samsung MultiXpress SCX-6545 (otomatik belge besleyici) |
| Gönderim | Panelden "Sunucuya Tara" ile FTP |
| Çözünürlük | 300 dpi; her sayfa yaklaşık 2464 × 3430 piksel (A4) |
| Renk | Gri ton |
| Dosya | Çok sayfalı PDF; sayfa başına bir JPEG görüntü |

## Dosyalar

| Dosya | Nüsha |
| --- | --- |
| `nusha-06.pdf` | N-000006 |
| `nusha-07.pdf` | N-000007 |
| `nusha-08.pdf` | N-000008 |
| `nusha-09.pdf` | N-000009 |
| `nusha-10.pdf` | N-000010 |

Beş nüsha aynı besleyici koşusunda 10 sayfalık tek bir tarama olarak alındı. Dosya 2'şer sayfalık dosyalara bölündü; görüntüler yeniden sıkıştırılmadı. Her dosyanın iki sayfası da okuyucuda doğru sayfa ve nüsha koduyla eşleşiyor.

## Bilinmesi gerekenler

- **Nüsha modu.** Uygulamada beş dosya birlikte yüklenebilir. Şablon `aday-v2`, beklenen nüsha aralığı `6-10` seçilmeli. Sayfalar dosyadan bağımsız olarak nüsha koduna göre formlara ayrılır.
- **Benekli köşe karesi (#129).** Nüsha 07–10'un 1. sayfasında sol üst köşe karesi açık tonerle benekli çıktı. #130'dan önceki okuyucu bu sayfaları `kose_bulunamadi` ile reddediyordu. Düzeltmeden sonra hibrit motorla okuma sonucu: 175 alan, 114 otomatik kabul, 61 inceleme.
- **Cevap anahtarı yok.** Bu küme için henüz `beklenen.json` hazırlanmadı. Değerleri formları dolduranlar yazmalı.
- **Kurgu içerik.** Üst bilgi ve açık uçlu alanlardaki değerler kurgu. Gerçek formlar bu klasöre ve depoya eklenmez.
