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
| **A. Öznitelik eşleme + tablo çizgisinden hücre** | Sayfa tipi tanınır. Sayfa, basılı metin bölgelerindeki ORB/AKAZE eşleşmeleri ve RANSAC'lı homografi ile boş şablona hizalanır. Hücreler hizalanmış görüntüdeki tablo çizgilerinden çıkarılır. Satırlar iki sayfa boyunca 26 soruya sırayla bağlanır. | Mevcut baskıda uygulanabilir. Değişken hücrelere ve sayfa geçişi kaymasına dayanıklı. | Çizgiler soluk veya kesikse hücre bulma kırılgan. Tekrarlayan tablo çizgileri yanlış öznitelik eşleşmesine yol açabilir. |
| **B. Öznitelik eşleme + sabit şablon koordinatı** | Aynı hizalama yapılır, ancak hücreler şablonda bir kez tanımlanan sabit koordinatlardan alınır. | Uygulaması basit. Şablonla aynı sayfa dağılımında hızlı ve kararlı. | Sayfa geçişi kaydığında yanlış soruya bağlanma beklenir. Her baskı ve dağılım için ayrı şablon gerekir. |
| **C. Köşe işaretleri (yeni baskı)** | Yeni baskıya dört köşe işareti eklenir. Hizalama bu işaretlerden yapılır; hücreler A veya B ile bulunur. Sayfa kodu eklenirse sayfa tanıma da kolaylaşır. | En kararlı hizalama. Sayfa kodu ile birlikte sayfa tanıma hatalarını azaltır. | Mevcut formlarda uygulanamaz. Geçiş döneminde eski baskı için A veya B yine gerekir. Kararı #16'ya bağlı. |

**[Çıkarım]** C, A ve B'nin yerini almaz; hizalama adımını kolaylaştırır. Hücre bulma sorusu (tablo çizgisi mi, sabit koordinat mı) C seçilse de geçerli kalır.

## Karar ve gerekçe

**Henüz ekip kararı yok.** Bu kayıt pilot ölçümünden önce seçenekleri ve ölçütleri sabitlemek için açıldı.

**[Öneri]** Pilotta **A ana aday**, **B karşılaştırma adayı** olarak ölçülsün. Gerekçe:
- Mevcut formlar ve geçiş dönemi için baskı değişikliği gerektirmeyen bir yöntem şart.
- #14 ve PR #28'deki sayfa geçişi kayması, hücrelerin sabit konumdan değil tablo yapısından bulunmasını gerektiriyor.
- B, kontrollü 15 + 11 dağılımında A ile karşılaştırılabilir bir alt sınır veriyor.

**Ölçüm planı:**
- İlk karşılaştırma [#35'teki sentetik PDF'lerle](https://github.com/yusufduman78/anket-tarama/issues/35) yapılır: temiz, bölünen satır, eksik sayfa, ters sıra ve belirsiz eşleşme.
- Elle doldurulup fotoğraflanan veya taranan sentetik formlar geldiğinde ölçüm tekrarlanır.
- Baskı düzeni karşılaştırılırken yöntem, yöntem karşılaştırılırken baskı sabit tutulur (#16, #21).

Ekip kararı #20'de kaydedildiğinde bu bölüm güncellenecek ve durum `Kabul edildi` ya da `Reddedildi` olarak değiştirilecek.

## Etkiler ve yeniden değerlendirme koşulları

**Etkiler:**
- #34 prototipinin ölçek bölümü, seçilen yöntemle geliştirilir.
- Hücre bulma sonucu, işaret karar kuralının (doluluk oranı, eşikler) girdisidir. Bu kural ayrı bir karar konusu.
- Sayfa eşleme (#15), bölünen satır birleştirmesinin ön koşuludur. Eşleşme doğrulanmadan soru kimliği atanmaz.

**Yeniden değerlendirme koşulları:**
- Kurum köşe işaretli yeni baskıya geçerse (#16), hizalama adımı C'ye göre güncellenir.
- Gerçek tarayıcı koşulları (çözünürlük, renk modu, fotokopi) #14'te netleşince ölçüm tekrarlanır.
- Kurumda başka baskılar veya soru düzenleri bulunursa şablon yapısı yeniden değerlendirilir.
- Pilotta A'nın hücre bulma hatası, B'den yüksek çıkarsa veya tablo çizgileri taramada güvenilir bulunamazsa seçenekler yeniden tartılır.
