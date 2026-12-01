# 0002 — Ölçek satırlarında otomatik karar ve operatör incelemesi

- **Durum** — Öneri
- **Tarih** — 2026-12-01
- **Dayanak** — #50, #34, #48, #60, #61 ve [hizalama kararı](0001-olcek-hizalama-ve-hucre-bulma.md)

## Sorun ve fiziksel pilot

Altı kurgu anketin tarayıcı çıktısında 156 ölçek satırı var. Birinci şıktan beşinciye hücre alanları ve sorudan soruya satır yükseklikleri değişiyor. Aynı tik, geniş bir hücrede daha düşük doluluk üretiyor. Öte yandan hücre içine yazılmış bir kelime yüksek doluluğa ulaşıyor. Sadece eşik değiştirerek bu iki sorunu birlikte çözemedik.

Mac/OpenCV 5.1'de #48'in `3e712ee` sürümü ve #60'ın insan doğrulamalı anahtarı ile ölçtük. Yöntemler aynı altı formu kullanıyor. Her koşuda yalnız işaretli sayma eşiği veya belirtilen ek kontrol değişiyor. İncelemelik 10 satırın anahtardaki durumu belirsiz veya çoklu. Formların biri tamamen boş.

| Yöntem | Doğru otomatik | Yanlış otomatik | İnceleme | Yakalanan incelemelik satır |
|---|---:|---:|---:|---:|
| Mevcut %2 | 60 | 4 | 92 | 6/10 |
| %1 | 99 | 4 | 53 | 6/10 |
| %0,5 | 136 | 4 | 16 | 6/10 |
| %0,5 + seçilen hücrede tek, kompakt iz | 82 | 0 | 74 | 10/10 |
| Aynı kontrol + yakın iz parçalarını birleştirme | 81 | 0 | 75 | 10/10 |

Tek iz kontrolü, temel okuyucunun otomatik tek seçim adaylarına uygulanır. Yerel kontrastla bulunan, en az 6 piksel büyüklüğündeki bileşenlerden tam biri kalmalı. Kalan bileşenin alanı en az 12 piksel, en uzun kenarı en fazla 53 piksel ve hücre sınırlarına mesafesi en az 6 piksel olmalı. Bunlar 150 dpi hizalı görüntü için keşif değerleridir. Son satırdaki ek işlem 5×5 eliptik morfolojik kapamadır. İki aday da `form-02 / OLCEK_01` ince tikini otomatik olarak 2. şık okudu. Dört yanlış kabulün ikisi hücre içi yazı, ikisi birden fazla satıra taşan X'ti. Tek iz kontrolü bu dört satırı incelemeye aldı.

## Önerilen okuma akışı

1. **Önce sayfa ve satırı doğrula.** #48'in sütun ve satır kontrollerini kullan. Basılı soru kimliği denetleniyorsa #49'un sonucu da geçerli olmalı. Yerleşim belirsizken şık seçme.
2. **Seçeneği bul, ardından otomatik karar için izi kontrol et.** İlk fiziksel pilot adayı %0,5 + tek iz olsun. Kural tik, X veya daireye isim vermeyi gerektirmiyor. Kopuk veya büyük bir işarette operatör karar veriyor. Karşılaştırmada mevcut okuyucunun boş kararları aynen kullanıldı. #48'de iki komşu hücrede kenara yakın izlerin birlikte boş kabul edildiği örnek hâlâ açık.
3. **Boş kararını ayrıca doğrula.** Hizalanmış boş baskıyla karşılaştırmayı, satırın beş hücresini ve üst/alt ayırıcıların iki tarafını kapsayacak biçimde dene. Bir baskı çizgisini çıkarmak için boş şablonda aynı yerde çizgi olduğunu doğrula. İki komşu şıkta iz görülmesi tek başına çizgi kanıtı olmasın. Yerel hizalama güvenilmezse veya bir iz başka satıra/sütuna taşıyorsa incelemeye gönder. Bu adım yukarıdaki sayılara dahil değildir.
4. **İnceleme kaydına kararın kanıtını ekle.** Birleşik okuyucu #61'e soru ve beş şıkkı içeren kırpımı, taşmada komşu satırları ve açık gerekçeyi aktarsın. Şık adları form tanımından gelsin. Operatör fotoğrafa bakıp 1–5 ile sonucu kaydedebilsin. Tek iz adayının 74 incelemesinde, yalnız bir şıkkın %0,15'i geçmesine dayanarak öneri verilseydi 61 öneri doğru, 4 yanlış olurdu ve 9 kart önerisiz kalırdı. Aday şıkkı görselde işaretleme ile operatöre önerisiz görüntü sunmayı süre ve insan hatası açısından karşılaştır. Öneriyi kendiliğinden kesinleştirme.

## Alternatifler ve geçiş

- **Mevcut baskıyı kullanmak** için yukarıdaki seçici okuyucuyu mevcut sürümle paralel çalıştırmayı öneriyoruz. Aynı altı nüsha aday geliştirmede görüldü. Bu sonuç kör test başarısı olarak kullanılamaz.
- **Formu yeniden basabiliyorsak** #16'daki eşit boyutlu kutuları ve kutular arası boşluğu tarayan #59 yöntemini aynı yazarların doldurduğu iki baskıda fiziksel olarak karşılaştıralım. Aday baskı iki sentetik tarama koşulunda 6/6 zor vakayı yakaladı. Baskı değişikliği kurumun kararıdır. [Sentetik karşılaştırma](../arastirma/isaret-okuma-olcumu.md)
- **Kuralların ayıramadığı satırlar** için yeterli sayıda farklı yazardan etiketli örnek birikirse beş şıkkı ve komşu satır bağlamını birlikte gören küçük bir yerel görüntü modeli denenebilir. Sağlayacağı ek doğru kabulü, kaçırdığı zor vakaları ve yerel çalışma maliyetini aynı testte ölçelim.

**Karar kapısı.** Yeni kişilerden ve farklı kalemlerden alınan formları baştan kör test için ayıralım. Aynı kâğıdın bütün görüntüleri aynı grupta kalsın. Normal ince tik, X, kısa çizgi, daire, yazı, silik ikinci iz, iki komşu kenar izi, dev X, boş ve lekeli hücre olsun. Her aday için yanlış otomatik / otomatik, doğru otomatik / toplam, yakalanan zor vaka / zor vaka, ayrıca operatörün form başına harcadığı süre ve düzeltme hatası raporlansın. #50'nin pilot ölçütüyle, kör testte yanlış otomatik kabulü olmayan adaylar arasından en fazla doğru otomatik sonuç vereni seçelim. Kurumun saha hedefi #14'te belirlenir.

**Ekip görüşü.** Baran'dan #48 sonrası aynı geometriden çalışan yöntem seçimi ve kenar kontrolünü, Necmettin'den #61'de kırpım ve karar gerekçesini değerlendirmesini istiyoruz. Yusuf #50 üzerinden kör pilot sonucunu ve seçim gerekçesini kaydeder.

## Ölçümü tekrarlama

#48'in `3e712ee` kaynak kopyasını ve #60 anahtarının bulunduğu fiziksel pilot klasörünü kullan. OpenCV, NumPy ve PyMuPDF kurulu ortamda, bu PR'ın kökünden çalıştır.

```sh
python docs/arastirma/pilot-ornekleri/isaret-olcumu/fiziksel_karar_kiyasi.py --okuyucu-koku ../anket-pr48 --tarama docs/arastirma/pilot-ornekleri/tarama-2026-11-30
```
