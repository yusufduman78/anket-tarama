# Sentetik pilot örnekleri

Bu PDF'ler, temiz sayfa düzeni ile sayfalama, eşleme ve satır sınırı hatalarını ölçmek için hazırlandı. Baskı, [doğrulanan Word kaynağındaki](../../form/README.md#düzenlenebilir-kaynak-ve-sayfalama) soru ve seçenek sırasını korur. İşaretler ve bütün cevap değerleri programatik sentetiktir. Dosyalar, 150 dpi’de sayfa görüntüsü içeren PDF’lerdir. Bu çözünürlük örnek kümesi için seçildi. El yazısı doğruluğu için ayrıca elle doldurulmuş sentetik örnekler gerekir. [Issue #35](https://github.com/yusufduman78/anket-tarama/issues/35)

| Girdi | Kontrol |
| --- | --- |
| [Temiz form](temiz.pdf) | 15 + 11 ölçek sorusu, dört üst alan ve beş açık uçlu yanıt. Boş satırlar ve iki işaretli ikinci soru da var. |
| [Bölünen satır](bolunen-satir.pdf) | Doğal Word–PDF dönüşümünde 16. sorunun metni sayfa sınırına bölünüyor. İkinci sayfadaki işaret aynı soruya bir kez bağlanır. 17. ve 26. soruların eşleşmesi de kontrol edilir. |
| [Eksik sayfa](eksik-sayfa.pdf) | İlk sayfadaki kayıtlar korunur. Eksik 11 ölçek satırı ve beş açık uçlu alan `görüntü eksik` olarak değerlendirilir. |
| [Ters sıra](ters-sira.pdf) | Kaynağı doğrulanmış iki sayfa ters sırada gelir. Beklenen yanıtlar temiz örnekle aynı. Sıra hatası ayrıca kaydedilir. |
| [Belirsiz eşleşme](belirsiz-eslesme.pdf) | Farklı iki sentetik formun birer sayfası aynı PDF’de bulunur. Nüsha eşleşmesini doğrulayan girdi bilgisi bulunmadığında tek form halinde birleştirilmesi yerine insan incelemesi beklenir. |
| [Eksik satır çizgisi](eksik-satir-cizgisi.pdf) | Temiz formun ikinci sayfasındaki 16. ve 17. sorunun ortak yatay çizgisi kaldırıldı. Her iki soru insan incelemesine gider ve 26. sorunun yanıtı kendi kimliğini korur. |
| [Soluk çizgi](soluk-cizgi.pdf) | İlk sayfada işaretli 1. ve 2. sorunun ortak çizgisi kaldırıldı. İkinci sayfada 16. ve 17. sorunun çizgisi soluklaştırılıp aralıklı kesildi. 1. ve 2. soru incelemeye gider. 16. ve 17. soru doğru okunursa kabul edilebilir. 15. ve 26. sorunun yanıtları kendi kimliğini korur. |
| [Soluk çizgi, eksik sayfa](soluk-cizgi-eksik-sayfa.pdf) | Soluk çizgi örneğinin yalnızca ilk sayfası. Çizgi eksikliği ilk sayfadaki satır sayısını 15'ten 14'e düşürür; buna rağmen 15. sorunun yanıtı görünür ve korunur. 1. ve 2. soru incelemeye gider, ikinci sayfanın alanları `görüntü eksik` olur. |

[Beklenen sonuçlar](beklenen.json), temiz formun (`PILOT-A`) 35 referans alanını ve her senaryonun beklenen sonucunu içerir. Belirsiz eşleşme PDF'indeki ikinci sayfa `PILOT-B` formuna aittir. Bu formun yalnızca 2. sayfası örneklerde bulunduğu için referansı 16 alanla sınırlıdır: `OLCEK_16`–`OLCEK_26` ve `ACIK_01`–`ACIK_05`. Bu değerler, beklenen sonuç olan insan incelemesini değiştirmez. İnceleme sonrasında iki sayfanın doğru formlara ayrılıp ayrılmadığını ölçmek için kullanılabilir. Ölçek değerleri [çıktı notundaki](../cikti-bicimi.md#3-kodlama-kuralları-kaynak-1-2-3-4--öneri) sütun sırası kodlarıdır. `girdi_baglami`, değerlendirmede okuma yöntemine verilebilecek sayfa gruplaması bilgisidir. `referans_sayfa_sirasi`, `referans_formlar` ve `beklenen` alanları yalnızca sonuçları karşılaştırmak için kullanılır.

Eksik sayfa senaryosunda `görüntü_eksik_alanlar`, temel referanstaki ilgili alanların durumunu değiştirir ve beklenen okuma değeri boş kalır. Çift kayıt, yanlış soru eşleşmesi ve insan incelemesine giden vakalar [pilot planına](../ornekler-ve-basari-olcutleri.md#sayfa-geçişi-senaryoları) göre ayrı sayılır.

## Eksik satır çizgisi ölçümü

Temiz formla karşılaştırıldığında yalnızca 16. ve 17. soruyu ayıran yatay çizgi eksiktir. İlk sayfa, soru metinleri, yanıt işaretleri ve doğrulanmış sayfa gruplaması aynıdır. Yatay çizgilerin piksel kontrolünde temiz sayfada 11, bu örnekte 10 soru bölgesi bulundu. 16. ve 17. sorunun incelemeye yönlendirilmesi, sayfa düzeyinde açılmış tek bir kayıtla da karşılanabilir. Temiz formda zaten çoklu işaretli olan 2. soru kendi inceleme kaydını korur. 26. sorunun 5. seçeneğinin başka bir soruya kaymadığını kontrol et. [Soru satırı doğrulama planı](../../kararlar/0001-olcek-hizalama-ve-hucre-bulma.md#soru-satırını-doğrulama)

## Soluk çizgi ölçümü

Eksik satır çizgisi örneğini iki durumla tamamlar:
- **İşaretli satırların birleşmesi:** İlk sayfada 1. ve 2. soru tek bölge gibi görünür ve bu bölgede üç işaret vardır (1. soruda bir, 2. soruda iki). Satırlar ayrılamazsa iki soru da incelemeye gider. İşaretlerin hiçbiri tahminle birine yazılmaz. Birleşen satırdan sonra 15. sorunun yanıtının bir soru kaymadığı da kontrol edilir.
- **Soluk ve kesik çizgi:** İkinci sayfadaki çizgi silinmemiştir, açık gri ve aralıklıdır. Yöntem çizgiyi bulursa 16. ve 17. soru doğru okunabilir; bulamazsa iki soru incelemeye gider. İki durumda da yanlış soru eşleşmesi kabul edilmez.

Eksik satır çizgisi örneğinde olduğu gibi, bu soruların incelemeye yönlendirilmesi sayfa ya da form düzeyinde açılmış tek bir kayıtla da karşılanabilir. [Soru satırı doğrulama planı](../../kararlar/0001-olcek-hizalama-ve-hucre-bulma.md#soru-satırını-doğrulama)

Örnek [soluk_cizgi_uret.py](soluk_cizgi_uret.py) ile temiz formdan yeniden üretilebilir: `python soluk_cizgi_uret.py temiz.pdf soluk-cizgi.pdf <önizleme klasörü>`. Betik yalnızca bu iki yatay çizgiyi değiştirir; işaretler, metinler ve dikey çizgiler aynı kalır. PyMuPDF ve OpenCV gerektirir.

## Elle doldurulmuş örneklerle sonraki ölçüm

Aynı boş formu kurgu değerlerle doldurup sayfaları bütün kenarları görünecek şekilde fotoğraflayın. İki sayfanın aynı nüshaya ait olduğunu ve beklenen cevapları ayrı bir kayıtla belirtin. İlk üç nüshanın doldurma tablosu, fotoğraf koşulları ve beklenen sonuçları [elle doldurma planında](elle-doldurma-plani.md). Bu fotoğraflarla yapılan el yazısı ölçümü, programatik metinli bu paketin sayfa eşleme sonuçlarından ayrı raporlanır.

## Fiziksel baskının taramaları

Mevcut baskının 30 Kasım 2026'da 300 dpi gri tonla taranmış bir boş formu ve ekip üyelerince kurgu bilgilerle elle doldurulmuş nüshaları [tarama-2026-11-30](tarama-2026-11-30/README.md) klasöründe. Bu dosyaların cevap anahtarı henüz yok; programatik sentetik örneklerden ayrı raporlanır.

Nüsha numaralı `aday-v2` baskısının 9 Aralık 2026'da taranan beş kurgu nüshası (N-000006–N-000010) [tarama-2026-12-09](tarama-2026-12-09/README.md) klasöründe. Bu kümenin de cevap anahtarı henüz yok.
