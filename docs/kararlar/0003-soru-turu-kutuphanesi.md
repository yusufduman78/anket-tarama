# 0003 — Geometri sözleşmesine dayalı okuyucu ve soru türü kütüphanesi

- **Durum** — Öneri
- **Tarih** — 2026-12-01
- **Dayanak** — #16 (aday baskı düzeni), #50 (işaret okuma), [0001 hizalama kararı](0001-olcek-hizalama-ve-hucre-bulma.md), [0002 işaret kararı](0002-olcek-isaret-karari.md), [aday form klasörü](../arastirma/pilot-ornekleri/aday-form/README.md)

## Bağlam ve ölçütler

**Doğrulanmış gözlem (2026-12-01).** `aday-v1` baskısından üç form elle dolduruldu ve kurum tarayıcısında tek yüz, çok sayfalı PDF olarak tarandı. #48 dalındaki ölçek okuyucusu, `bos-form` taramasından kurulan mevcut form şablonuyla altı sayfanın hiçbirini hizalayamadı. Tutarlı eşleşme 11–22 arasında kaldı, eşik 120. Formlar `hizalama_basarisiz` gerekçesiyle incelemeye gitti ve yanlış okuma olmadı. Taramalar kişisel bilgi içerebileceği için depoya eklenmedi.

**Neden okunamadı.** Depodaki okuyucular (`prototip/olcek`, `prototip/elyazisi`, `prototip/birlesik`) kurumun mevcut formuna (`temiz.pdf` ve onun taraması) göre kuruldu. Hücreler tablo çizgilerinden bulunuyor; sayfa 1/2 ayrımı mevcut formun 15 + 11 satırlık düzenine dayanıyor. `aday-v1` için depoda şunlar var ama okuyucuya bağlı değiller:
- üretici (`aday_form_uret.py`);
- mm cinsinden kutu konumlarını tutan sözleşme (`aday-form-geometri.json`): köşe kareleri, 16 bitlik sayfa kodu, üst alanlar, 26 ölçek satırı × 5 kutu ve açık uçlu kutular;
- sentetik karşılaştırmalar (#53, #50).

**Ölçütler.**
- Yanlış otomatik kabul olmaması: 0002'deki ölçüt aynen geçerli.
- Soru sayısı, metni, seçenek sayısı ve sayfa sayısı değiştiğinde kod değişikliği gerekmemesi.
- Her formun yalnız kullandığı soru türlerini içerebilmesi.
- Uygulama zorluğu ve gerçek verinin kurumun ortamında kalması.

## Değerlendirilen seçenekler

| | A. aday-v1'e özel okuyucu | B. Sözleşmeye dayalı okuyucu ve tür kütüphanesi | C. Her formu kendiliğinden anlayan okuyucu |
|---|---|---|---|
| Tanım | aday-v1'in kutu yerleri koda gömülür | Okuyucu `geometri.json` okur; alanlar soru türü modülleriyle okunur | Hiç görmediği formun kutu, soru ve seçeneklerini kendisi bulur |
| Zorluk (tahmin) | Düşük | A'ya göre az fark: koordinatlar koddan değil dosyadan okunur | Çok yüksek, sonucu belirsiz bir araştırma problemi |
| Form değişince | Kod değişir | Yeni sözleşme üretilir | Gerekmez |
| Güvenilirlik | Yüksek | Yüksek | Düşük; yanlış kabul ölçülemez, çünkü gelecek formlar bilinmiyor |
| Gizlilik | Yerel | Yerel | Güçlü araçlar çoğunlukla bulut modelleri; gerçek formlar kurumdan çıkamaz |

**C neden önerilmiyor.** Anket verisinde düşük bir hata oranı bile kabul edilemiyor. C'de her formun bir insan tarafından kontrol edilmesi gerekeceği için kazanç ortadan kalkar. Formu kendimiz ürettiğimizden yapıyı tahmin etmeye de gerek yok.

## Önerilen karar

**B'yi uygulamak: okuyucu yalnızca geometri sözleşmesini tanısın, soruları türe göre ayrı modüller okusun.**

1. **Sözleşme tek kaynak olsun.** Sayfa kodu, köşe kareleri ve her alanın türü, sayfası ve mm konumu `geometri.json`'da dursun. Sözleşmenin kaynağı iki yoldan biri olabilir:
   - şablon üretici;
   - ileride yabancı bir formun boş taraması üzerinde alanların bir kez elle işaretlenmesi.
   Okuyucu kaynağın hangisi olduğuyla ilgilenmesin.
2. **Hizalama sözleşmeden yapılsın.** 4 köşe karesi bulunur, tek bir dönüşümle sayfa düzleştirilir. Sayfa ve şablon optik koddan tanınır; 180° ters taramalar da kod ile düzeltilir. Kod okunamazsa ya da kareler tutarsızsa sayfa incelemeye gider.
3. **Soru türü kütüphanesi.** Her tür bağımsız bir modüldür ve üç parçadan oluşur:
   - **çizici:** türü PDF'e basar;
   - **geometri:** türün alanlarını sözleşmeye yazar;
   - **okuyucu:** değeri ve gerekçesiyle `kabul` ya da `inceleme` döndürür.
   Form tanımı yalnız kullandığı türleri içerir; okuyucu yalnız sözleşmede geçen türlerin modüllerini çalıştırır.
4. **Ortak parçalar taşınsın.** Aşağıdakiler türlerden bağımsız olarak paylaşılsın:
   - işaret kararı ve emniyet kuralları (0002);
   - çıktı şeması;
   - inceleme kuyruğu ve kırpımlar (#61, #63);
   - el yazısı motoru.
   Kırpım konumu okuyucunun kullandığı sözleşmeden alınsın; ayrı bir yerleşim hesabı yapılmasın.
5. **Mevcut form okuyucusu kalsın.** Mevcut form okuyucusu "eski form" yolu olarak çalışmaya devam etsin; çünkü kurumda eski formla doldurulmuş stok olabilir. Eski form için sözleşme çıkarıp tek yola indirmek ayrı bir karardır.

### Soru türleri ve aşamalar

Mevcut ankette üç tür var: kısa yazı alanı (4 üst alan), 5'li ölçek (26 soru), açık uçlu yazı (5 soru).

| Aşama | Tür | Okuma yöntemi | Zorluk |
|---|---|---|---|
| 1 | Ölçek (2–12 seçenek), tek seçim, evet/hayır, çoklu seçim, matris | Kutu içinde işaret (0002) | Kolay; tek fark, bir ya da birden çok işaretin geçerli sayılması |
| 2 | Kutucuklu sayı (rakam başına 0–9 daire), tarih | Kutu içinde işaret | Kolay–orta |
| 2 | Kısa yazı (sözlük ya da seçenek listesiyle), el yazısı rakam | El yazısı motoru + sözlük eşleştirme | Orta; şüphelide inceleme |
| 3 | Açık uçlu yazı, sıralama | Başta görüntü olarak saklama ve insan incelemesi | Zor; otomatik okuma sonra |

## Etkiler ve yeniden değerlendirme koşulları

- **İlk adım (doğrulanacak varsayımlar).** Bugünkü üç `aday-v1` taramasıyla şunlar ölçülsün:
  - köşe kareleri ve optik kod gerçek taramada güvenilir bulunuyor mu;
  - kutu içi işaretler boş kutulardan ayrılıyor mu.
  Bunlar tutmazsa B'nin hizalama adımı yeniden ele alınır.
- **Kurum kararına bağlı.** Yeni baskıya geçiş kurumun kararıdır (#16, #14). Kurum mevcut formda kalırsa bu karar yalnız gelecek anketler için geçerli olur.
- **Paralel çalışma.** Mevcut form için #48, #49 ve 0002 çalışmaları sürer. Ortak parçalar (işaret kararı, çıktı şeması, inceleme kuyruğu) iki okuma yolunda da aynı kalmalı.
- **Kör test.** Aşama 1 türleri için 0002'deki kör test ve kabul ölçütü kullanılır: yanlış otomatik kabul olmaması, en fazla doğru otomatik sonuç.
- **Ekip görüşü.**
  - Yusuf: #16 üreticisi ve sözleşme biçimi.
  - Necmettin: inceleme arayüzünün tür bağımsızlığı.
  - Baran: okuyucu ve hizalama tarafı.

YZ katkısı: taslak Claude Code (Claude) ile hazırlandı.
