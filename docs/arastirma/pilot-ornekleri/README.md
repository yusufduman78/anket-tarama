# Sentetik pilot örnekleri

Bu altı PDF, temiz sayfa düzeni ile sayfalama, eşleme ve satır sınırı hatalarını ölçmek için hazırlandı. Baskı, [doğrulanan Word kaynağındaki](../../form/README.md#düzenlenebilir-kaynak-ve-sayfalama) soru ve seçenek sırasını korur. İşaretler ve bütün cevap değerleri programatik sentetiktir. Dosyalar, 150 dpi’de sayfa görüntüsü içeren PDF’lerdir. Bu çözünürlük örnek kümesi için seçildi. El yazısı doğruluğu için ayrıca elle doldurulmuş sentetik örnekler gerekir. [Issue #35](https://github.com/yusufduman78/anket-tarama/issues/35)

| Girdi | Kontrol |
| --- | --- |
| [Temiz form](temiz.pdf) | 15 + 11 ölçek sorusu, dört üst alan ve beş açık uçlu yanıt. Boş satırlar ve iki işaretli ikinci soru da var. |
| [Bölünen satır](bolunen-satir.pdf) | Doğal Word–PDF dönüşümünde 16. sorunun metni sayfa sınırına bölünüyor. İkinci sayfadaki işaret aynı soruya bir kez bağlanır. 17. ve 26. soruların eşleşmesi de kontrol edilir. |
| [Eksik sayfa](eksik-sayfa.pdf) | İlk sayfadaki kayıtlar korunur. Eksik 11 ölçek satırı ve beş açık uçlu alan `görüntü eksik` olarak değerlendirilir. |
| [Ters sıra](ters-sira.pdf) | Kaynağı doğrulanmış iki sayfa ters sırada gelir. Beklenen yanıtlar temiz örnekle aynı. Sıra hatası ayrıca kaydedilir. |
| [Belirsiz eşleşme](belirsiz-eslesme.pdf) | Farklı iki sentetik formun birer sayfası aynı PDF’de bulunur. Nüsha eşleşmesini doğrulayan girdi bilgisi bulunmadığında tek form halinde birleştirilmesi yerine insan incelemesi beklenir. |
| [Eksik satır çizgisi](eksik-satir-cizgisi.pdf) | Temiz formun ikinci sayfasındaki 16. ve 17. sorunun ortak yatay çizgisi kaldırıldı. Her iki soru insan incelemesine gider ve 26. sorunun yanıtı kendi kimliğini korur. |

[Beklenen sonuçlar](beklenen.json), temiz formun (`PILOT-A`) 35 referans alanını ve her senaryonun beklenen sonucunu içerir. Belirsiz eşleşme PDF'indeki ikinci sayfa `PILOT-B` formuna aittir. Bu formun yalnızca 2. sayfası örneklerde bulunduğu için referansı 16 alanla sınırlıdır: `OLCEK_16`–`OLCEK_26` ve `ACIK_01`–`ACIK_05`. Bu değerler, beklenen sonuç olan insan incelemesini değiştirmez. İnceleme sonrasında iki sayfanın doğru formlara ayrılıp ayrılmadığını ölçmek için kullanılabilir. Ölçek değerleri [çıktı notundaki](../cikti-bicimi.md#3-kodlama-kuralları-kaynak-1-2-3-4--öneri) sütun sırası kodlarıdır. `girdi_baglami`, değerlendirmede okuma yöntemine verilebilecek sayfa gruplaması bilgisidir. `referans_sayfa_sirasi`, `referans_formlar` ve `beklenen` alanları yalnızca sonuçları karşılaştırmak için kullanılır.

Eksik sayfa senaryosunda `görüntü_eksik_alanlar`, temel referanstaki ilgili alanların durumunu değiştirir ve beklenen okuma değeri boş kalır. Çift kayıt, yanlış soru eşleşmesi ve insan incelemesine giden vakalar [pilot planına](../ornekler-ve-basari-olcutleri.md#sayfa-geçişi-senaryoları) göre ayrı sayılır.

## Eksik satır çizgisi ölçümü

Temiz formla karşılaştırıldığında yalnızca 16. ve 17. soruyu ayıran yatay çizgi eksiktir. İlk sayfa, soru metinleri, yanıt işaretleri ve doğrulanmış sayfa gruplaması aynıdır. Yatay çizgilerin piksel kontrolünde temiz sayfada 11, bu örnekte 10 soru bölgesi bulundu. 16. ve 17. sorunun incelemeye yönlendirilmesi, sayfa düzeyinde açılmış tek bir kayıtla da karşılanabilir. Temiz formda zaten çoklu işaretli olan 2. soru kendi inceleme kaydını korur. 26. sorunun 5. seçeneğinin başka bir soruya kaymadığını kontrol et. [Soru satırı doğrulama planı](../../kararlar/0001-olcek-hizalama-ve-hucre-bulma.md#soru-satırını-doğrulama)

## Elle doldurulmuş örneklerle sonraki ölçüm

Aynı boş formu kurgu değerlerle doldurup sayfaları bütün kenarları görünecek şekilde fotoğraflayın. İki sayfanın aynı nüshaya ait olduğunu ve beklenen cevapları ayrı bir kayıtla belirtin. İlk örnekte kısa bir üst alan, bir açık uçlu cevap, bir tek işaret ve bir boş satır olması temel ölçüm için yeterli. Bu fotoğraflarla yapılan el yazısı ölçümü, programatik metinli bu paketin sayfa eşleme sonuçlarından ayrı raporlanır.
