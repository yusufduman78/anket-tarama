# Ölçek tablosu için hizalama ve hücre bulma yöntemi

- **Durum** — Öneri
- **Tarih** — 2026-11-25
- **Dayanak** — [#20](https://github.com/yusufduman78/anket-tarama/issues/20). Araştırma notları:
  - [Ölçek işaret okuma](../arastirma/olcek-isaret-okuma.md) (#2)
  - [Örnekler ve başarı ölçütleri](../arastirma/ornekler-ve-basari-olcutleri.md) (#4)
  - [Sayfa eşleme](../arastirma/sayfa-eslestirme.md) (#15)
  - [Baskı düzeni](../arastirma/form-baski-duzeni.md) (#16)
  - [Form envanteri](../form/README.md) (#1)
  - [Pilot öncesi kurum bilgileri](../arastirma/kurum-bilgileri.md) (#14)
  - [Sentetik pilot örnekleri](https://github.com/yusufduman78/anket-tarama/issues/35) (#35)

## Bağlam ve ölçütler

Ölçek tablosu iki sayfaya yayılan 26 soru ve beş seçenek sütunundan oluşuyor. Okuma doğruluğu, işaretin doğru soru ve seçenek hücresine bağlanmasına dayanıyor.

Envanter ve araştırma notlarından gelen kısıtlar:
- **Referans işareti yok:** Mevcut baskıda basılı sayfa numarası, sürüm kodu ve köşe işareti bulunmuyor (#1).
- **Değişken hücreler:** Satır yükseklikleri soru uzunluğuna göre değişiyor. Seçenek sütunları eşit genişlikte değil; **Fikrim yok** sütunu dar (#1).
- **Sayfa geçişi sabit değil:** Fotoğraflardaki baskıda dağılım 15 + 11. Word kaynağının PDF dönüşümünde ise başlık kayabiliyor ve 16. soru iki sayfaya bölünebiliyor (#14, PR #28).
- **Satır birleştirme koşulu:** İki sayfanın aynı forma ait olduğu güvenle bilinmeden, bölünen satır birleştirilip soru kimliği atanmamalı (#15).
- **Baskı değişebilir:** Proje sahibi küçük yerleşim değişikliklerine izin veriyor; köşe işareti ve sayfa kodu aday baskılarda sınanacak (#16).

Değerlendirme ölçütleri, [#4 planındaki](../arastirma/ornekler-ve-basari-olcutleri.md) tanımlarla:

| Ölçüt | Tanım |
| --- | --- |
| Hizalama başarısı | Başarısız hizalanan sayfa sayısı / toplam sayfa. Hücre merkezindeki piksel kayması ayrıca raporlanır. |
| Doğru soru ve seçenek eşleşmesi | Doğru soru kimliği ve seçenek kümesiyle eşleşen satır / referans satır. Dar **Fikrim yok** sütunu ve çok satırlı sorular ayrıca raporlanır. |
| Sayfa geçişi dayanıklılığı | Yanlış soruya bağlanan ve iki kez kaydedilen yanıt sayısı. Kontrollü 15 + 11 dağılımı ve kaymış çıktılar ayrı ölçülür. |
| İncelemeye düşen sayfa oranı | Hizalama veya satır sayısı uyuşmazlığı nedeniyle incelemeye giden sayfa / toplam sayfa. |
| Hata ayrıştırma | Tam sayfadan başlayan ölçüm ana sonuçtur. Önceden doğru kırpılmış hücrelerle yapılan ölçüm, hizalama hatasını okuma hatasından ayırmak için ayrıca raporlanır. |

## Değerlendirilen seçenekler

| Seçenek | Nasıl çalışır | Güçlü yön | Zayıf yön |
| --- | --- | --- | --- |
| **A. Öznitelik eşleme + tablo çizgisinden hücre** | Sayfa tipi tanınır. Sayfa, basılı metin bölgelerindeki ORB/AKAZE eşleşmeleri ve RANSAC'lı homografi ile boş şablona hizalanır. Hücreler hizalanmış görüntüdeki tablo çizgilerinden çıkarılır. Satırlar iki sayfa boyunca 26 soruya sırayla bağlanır. | Mevcut baskıda uygulanabilir. Tespit edilen çizgilerden değişken hücre sınırları çıkarılabilir. | Çizgiler soluk veya kesikse hücre bulma kırılgan. Tekrarlayan tablo çizgileri yanlış öznitelik eşleşmesine yol açabilir. |
| **B. Öznitelik eşleme + sabit şablon koordinatı** | Aynı hizalama yapılır, ancak hücreler şablonda bir kez tanımlanan sabit koordinatlardan alınır. | Uygulaması basit. Şablonla aynı sayfa dağılımında hızlı ve kararlı. | Sayfa geçişi kaydığında yanlış soruya bağlanma beklenir. Her baskı ve dağılım için ayrı şablon gerekir. |
| **C. Köşe işaretleri (yeni baskı)** | Yeni baskıya dört köşe işareti eklenir. Sayfa bu işaretlerle hizalanır ve hücreler A'daki gibi tablo çizgilerinden bulunur. | Görünür köşe işaretleri hizalama için doğrudan referans verir. | Yeni baskı ve taramada okunabilir kenar boşluğu gerektirir. Baskı kararı #16'ya bağlı. |

**[Çıkarım]** A ve C aynı hücre bulma adımını kullanabilir. Aralarındaki fark sayfa hizalamasının hangi referansla yapıldığıdır.

## Karar ve gerekçe

**Henüz ekip kararı yok.** Bu kayıt pilot ölçümünden önce seçenekleri ve ölçütleri sabitlemek için açıldı.

**[Öneri]** Önce mevcut baskıda **A**, ardından köşe işaretli aday baskıda **C** ölçülsün. Soru uzunluğu değiştiğinde sonraki satırlar ve sayfa geçişi kayabilir. Sayfa doğru hizalansa bile B'nin sabit koordinatları yanlış soru satırını gösterebilir. B ancak yerleşimi ve sayfalaması doğrulanmış sabit bir baskı için yeniden değerlendirilebilir. [Pilot önceliği tartışması](https://github.com/yusufduman78/anket-tarama/issues/20#issuecomment-7155596422)

### Ölçüm planı

1. **A ile başlangıç ölçümü.** #35'teki temiz, bölünen satır, eksik sayfa, ters sıra ve belirsiz eşleşme örneklerini kullan. Elle doldurulup fotoğraflanan veya taranan sentetik formlar geldiğinde ölçümü tekrarla. Soluk veya kesik çizgi nedeniyle hücre sınırları doğrulanamayan satırları incelemeye yönlendir.
2. **C ile hizalama karşılaştırması.** #16'daki köşe işaretli aday baskının aynı fotoğraflarını iki kez işle. İlkinde basılı metne, ikincisinde köşe işaretlerine göre hizala. Her ikisinde de aynı tablo çizgisi ve işaret okuma yöntemini kullan. Hizalama hatasını, yanlış soru veya seçenek eşleşmesini ve incelemeye düşen vaka oranını karşılaştır.
3. **Sayfa kimliği.** Şablon, sayfa ve nüsha kodunun katkısını #15 ve #16 kapsamında sayfa tanıma ve eşleme ölçümlerinde ayrıca değerlendir.

### Soru satırını doğrulama

1. Tablo çizgilerinden bulunan satırı beklenen soru sırasıyla eşleştir. İşareti kaydetmeden önce sol hücredeki basılı soru metnini OCR ile oku ve envanterdeki beklenen soru metniyle karşılaştır. Satır sınırı, basılı metin veya soru eşleşmesi doğrulanamazsa vakayı sayfa bağlamıyla insan incelemesine gönder. [Form envanteri](../form/README.md) · [İnsan incelemesi](../arastirma/insan-incelemesi.md)
2. Bölünen 16. sorunun metnini, sayfaların aynı nüshaya ait olduğu doğrulanırsa iki parçadan birleştir ve tek soru olarak doğrula. Tam formda 26 soru birer kez ve beklenen sırada bulunmalı. Bu kontrol sağlanmazsa form incelemeye gider. Eksik sayfa senaryosunda doğrulanabilen yanıtları koru ve eksik alanları ilgili #35 beklentisine göre işaretle.
3. #35'teki temiz ve bölünen satır örneklerine ek olarak soluk veya kesik çizgili bir örnekte bu kontrolü ölç. Çizgi bulunamaması ve soru metni uyuşmazlığı nedeniyle incelemeye giden satırları ayrı say. Doğru eşleştiği hâlde incelemeye giden satırların oranını ve otomatik olarak yanlış soruya bağlanan yanıt sayısını raporla. Yanlış bağlantı hedefi sıfır. Metin benzerliği eşiğini, çok satırlı soruları ve elle doldurulup fotoğraflanan formları da kapsayan pilot örnekleriyle değerlendir. A ve C karşılaştırmasında aynı doğrulamayı kullan.

[Baran'ın önerisi](https://github.com/yusufduman78/anket-tarama/issues/20#issuecomment-7155727782)

Ekip kararı #20'de kaydedildiğinde bu bölüm güncellenecek ve durum `Kabul edildi` ya da `Reddedildi` olarak değiştirilecek.

## Etkiler ve yeniden değerlendirme koşulları

**Etkiler:**
- #34 prototipinin ölçek bölümü, seçilen yöntemle geliştirilir.
- Hücre bulma sonucu, işaret karar kuralının (doluluk oranı, eşikler) girdisidir. Bu kural ayrı bir karar konusu.
- Sayfa eşleme (#15), bölünen satır birleştirmesinin ön koşuludur. Eşleşme doğrulanmadan soru kimliği atanmaz.

**Yeniden değerlendirme koşulları:**
- Kurum köşe işaretli baskıyı değerlendirdiğinde, hizalama için C'nin kullanımı pilot sonuçlarına ve #16'daki baskı kararına bağlanır.
- Gerçek tarayıcı koşulları (çözünürlük, renk modu, fotokopi) #14'te netleşince ölçüm tekrarlanır.
- Kurumda başka baskılar veya soru düzenleri bulunursa şablon yapısı yeniden değerlendirilir.
- Pilotta tablo çizgileri sık kaybolursa veya hücreler yanlış soruya bağlanırsa, hücre bulma seçenekleri yeniden değerlendirilir.
