# Fiziksel baskının taranmış örnekleri · 30 Kasım 2026

[Pilot girdileri #35](https://github.com/yusufduman78/anket-tarama/issues/35) · [Tarayıcı pilotu #53](https://github.com/yusufduman78/anket-tarama/pull/53) · [Fotoğraf ve tarama hizalaması #48](https://github.com/yusufduman78/anket-tarama/pull/48) · [İşaret yöntemi #50](https://github.com/yusufduman78/anket-tarama/issues/50)

Mevcut fiziksel baskının (15 + 11 ölçek sorusu) ilk taranmış örnekleri. Ekip testleri için eklendi. Gerçek katılımcı formu yoktur: bir nüsha boş, diğerlerini ekip üyeleri kurgu bilgilerle elle doldurdu.

## Tarama koşulu

| Özellik | Değer |
| --- | --- |
| Cihaz | Samsung MultiXpress SCX-6545 (otomatik belge besleyici) |
| Gönderim | Panelden "Sunucuya Tara" ile FTP. `bos-form.pdf` önce cihazın belge kutusuna kaydedilip oradan gönderildi. |
| Çözünürlük | 300 dpi; her sayfa 2464 × 3432 piksel (A4) |
| Renk | Gri ton |
| Dosya | Çok sayfalı PDF; sayfa başına bir JPEG görüntü |
| Sayfa düzeni | Her nüsha 2 sayfa: 1. sayfa üst bilgi ve 1–15. sorular, 2. sayfa 16–26. sorular ve açık uçlu tablo |

## Dosyalar

| Dosya | İçerik |
| --- | --- |
| `bos-form.pdf` | Boş form. İki sayfa da besleyiciye ters girdi; görüntüler 180° döndürülmüş. |
| `form-01.pdf` | Boş nüsha (işaret ve yazı yok). |
| `form-02.pdf` … `form-06.pdf` | Ekip üyelerinin kurgu bilgilerle elle doldurduğu nüshalar. Çoğunlukla tik; `form-03`'te daire, X, kısa çizgi ve karalama gibi farklı işaretler var. Açık uçlu alanlarda el yazısı var. |
| [beklenen.json](beklenen.json) | `form-01.pdf` … `form-06.pdf` için 6 × 35 = 210 alanlık görsel doğrulanmış cevap anahtarı (etiketler, el yazısı metinleri, işaret türleri ve `10` zor inceleme satırı). |

`form-01` … `form-06`, aynı besleyici koşusunda 12 sayfalık tek bir tarama olarak alındı ve 2'şer sayfalık dosyalara bölündü. Bölmeden önce sayfaların sırası (1. sayfa, 2. sayfa, …) önizlemeyle kontrol edildi; görüntüler yeniden sıkıştırılmadı.

## Bilinmesi gerekenler

- **Cevap anahtarı eklendi ([beklenen.json](beklenen.json)).** `form-01.pdf` … `form-06.pdf` için 210 alanın tamamı proje sahibi tarafından görsel olarak doğrulanıp referans kayda dönüştürüldü (`10` inceleme adayı: `form-03`'te `OLCEK_01, 02, 07, 08, 12, 13, 14, 15`; `form-06`'da `OLCEK_07, 09`). Dolduran ekip üyelerinden ek niyet düzeltmesi gelirse dosya üzerinden güncellenebilir.
- **Kurgu içerik, gerçek adlar.** Bazı açık uçlu alanlarda ekip üyelerinin adları ve kurgu ifadeler var; ekip isteğiyle olduğu gibi eklendi. Üst bilgi alanlarındaki değerler (bölüm, program, uyruk, cinsiyet) kurgu. Bu dosyalar gerçek katılımcı verisi içermez; gerçek formlar bu klasöre ve depoya eklenmez.
- **Soluk tablo çizgileri.** Basılı tablo çizgileri çok açık ve yer yer kesik. `okuyucu.sablon_yukle` bu taramalardan şablon geometrisini çıkaramıyor ("0 uzun dikey çizgi"). Çizgi tespitinin bu baskıya göre ayarlanması #48 kapsamında izleniyor.
- **Yön.** `bos-form.pdf` ters, `form-01` … `form-06` düz taranmış. Okuyucu ve şablon hazırlama ters sayfayı denemeli.
