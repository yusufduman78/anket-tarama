# Açık uçlu el yazısında ikinci okumanın getirisi

16 Aralık 2026 · [#154](https://github.com/yusufduman78/anket-tarama/issues/154) · [Karar 0004](../kararlar/0004-el-yazisi-yerel-model-secimi.md) · [Ölçüm kümesi](el-yazisi-olcum-kumesi.md)

## Araştırma sorusu

Operatöre daha doğru bir ilk metin sunmak için her kutuyu tekrar okutmak, satırlara ayırmak ya da iki modelin ayrıştığı yerleri vurgulamak ne kazandırıyor?

**İlk deney.** İlk okumada kutuyu bütün olarak MoganOCR'a verelim. Uzun yanıtlarda eksik satır şüphesi varsa ikinci okumayı deneyelim. Mevcut küçük örneklemde her alanı üç kez okumak, 812 karakterde yalnız iki düzenlemeyi önledi. Dolu alanlarda insan kararı sürüyor. Bu çalışma bir geliştirme deneyi, yöntem seçimi için yeni yazanlarla doğrulama gerekiyor.

**İkinci deney.** Aynı nüshanın cevaplarını iki farklı sırada birlikte okutunca 82 karakter hatası 72’ye düştü. İki doğal çift satırlı yanıtta bir ek hata çıktı. Uzun yanıt için uygulama kararı açık.

## Örneklem ve deney

- 30 Kasım ve 1 Aralık için kayıtlı anahtarlarda 38 tek satır, 2 çift satır, 5 boş açık uçlu kutu var. Üç veya daha çok satır içeren örnek yok. Her iki küme geliştirme amacıyla kullanıldı. 9 Aralık taramaları deney dışında tutuldu.
- Kaynak `9307c11`, macOS arm64, Python 3.13.13, yerel Ollama 0.40.19. MoganOCR-TR-1.5-GGUF Q8_0 özeti `7bec71fd6bc7f31e993d4c7ff2857ceb0f664199470735369339c21ffab0cc47`, Qwen3.5 4B özeti `2a654d98e6fba55d452b7043684e9b57a947e393bbffa62485a7aac05ee4eefd`. Qwen özeti 0004 kaydından farklı. Tablodaki yöntemler bu oturumda tekrar ölçüldü.
- Aynı PDF'ler, aynı alanlar ve boşluk filtresiyle üç okuma yapıldı. İlk ikisi MoganOCR ile ön işlem açık ve kapalı, üçüncüsü Qwen ile ön işlem açık. Motorlar sırayla çalıştırıldı. Model çağrısında sıcaklık 0, çıktı sınırı 160 belirteç. Tekrar ölçümde model sürümü ve özeti kaydedilmeli.
- Temel metin üzerinde her alternatifin değişiklikleri ayrı hizalanır. İki alternatif aynı aralıkta aynı değişikliği önerirse uygulanır. Herhangi bir okuma boşsa temel korunur. Sözcük ve grafem (görünür karakter) düzeyinde ayrı denenir. İki okuma aynı modele ait olduğundan kanıtlar ilişkili. Bu kural [ROVER'ın hizalama fikrinden](https://www.nist.gov/publications/post-processing-system-yield-reduced-word-error-rates-recognizer-output-voting-error) esinlenen basit bir deneydir. [Reul vd.](https://arxiv.org/abs/1711.09670) basılı metinde karakter alternatiflerini güven puanlarıyla oyluyor. İlk koşuda bu puanlar istenmedi. İkinci deneyde belirteç puanlarını ayrıca aldık.

## Ölçüm sonuçları

Karakter hata oranı (CER) ve kelime hata oranı (WER) tüm düzenlemelerin referans uzunluğuna bölünmesiyle hesaplandı. Büyük harfler ve noktalama korundu. Satır sonları puanlamada boşluk sayıldı. Boş kutular ayrıca sayıldı.

| Yöntem | 30 Kasım CER / WER | 1 Aralık CER / WER | Toplam karakter hatası | Birebir doğru alan |
| --- | --- | --- | ---: | ---: |
| MoganOCR, mevcut ön işlem | %12,35 / %46,15 | %7,67 / %49,02 | 82 | 13/40 |
| MoganOCR, ham kırpım | %18,53 / %49,23 | %10,23 / %50,98 | 118 | 10/40 |
| Qwen, mevcut ön işlem | %21,62 / %63,08 | %12,02 / %49,02 | 138 | 11/40 |
| Ortak kelime değişiklikleri | %12,35 / %46,15 | %7,42 / %45,10 | 81 | 14/40 |
| Ortak grafem değişiklikleri | %12,35 / %46,15 | %7,16 / %43,14 | 80 | 14/40 |

- Grafem birleştirmesi üç alanı değiştirdi. İkisinde birer karakter hatası azaldı, birinde düzenleme sayısı aynı kaldı. Bir alan daha birebir doğru oldu. Ham kırpım 5 boş kutunun birinde metin üretti. Temel okuma ve iki birleştirme kuralında bu sayı sıfırdı.
- Açık alanlardaki kaydedilmiş çağrı sürelerinin toplamı sırasıyla 19,071 sn, 14,467 sn ve 36,129 sn. Üçünü birlikte kullanmanın model süresi 69,667 sn, temelin 3,65 katı. Bu toplamlar PDF hazırlama, kısa alanlar, operatör süresi ve 200 formluk oturumun yükleme maliyetini temsil etmiyor. Kurum cihazında tepe VRAM ve toplam süre ölçümü açık.
- MoganOCR ve Qwen, 40 dolu açık uçlu alandan 9'unda aynı dolu metni üretti. Bunların 7'si anahtarla birebir eşleşti. İki ortak hatadan biri yalnız büyük/küçük harf farkı. #154'teki 19/21 sonucunun alan kapsamı ve normalizasyonu doğrulanmadan bu oranlar birleştirilmemeli.
- İncele ekranı için MoganOCR metninde Qwen'in farklı okuduğu sözcükleri ve eksik sözcüklerin eklenebileceği aralıkları işaretlemeyi taklit ettik. Aynı hizalamayla anahtara göre 55 konumda düzeltme gerekiyordu. 59 vurgunun 36'sı bunlarla kesişti. 19 konum gözden kaçtı, 23 fazladan vurgu çıktı. Tekrarlanan sözcüklerde hizalama değişebilir. Bu sayılar operatör hızını ölçmüyor.

### İki gerçek çift satırlı cevap

Satır bulma hatasını ayırmak için görüntüdeki boşluğa bakıp ayırıcıyı elle seçtik. Aynı gri kırpımda MoganOCR ile bütün kutuyu ve iki satırı ayrı ayrı okuttuk. İkinci denemede her satırın altına ve üstüne 16 piksel beyaz boşluk ekledik.

| Kaynak ve ayırıcı | Bütün kutu | Ayrı satırlar | Ayrı satırlar + boşluk |
| --- | ---: | ---: | ---: |
| 30 Kasım, form 04, ACIK_01, y=44 | 3/43 | 17/43 | 5/43 |
| 1 Aralık, form 03, ACIK_03, y=131 | 5/62 | 9/62 | 7/62 |

Hücreler karakter hatası / referans uzunluğudur. İlk örnekte ayrı okutulan ikinci satır boş döndü, kenar payıyla 16 karakter üretildi. Bu iki örnekte kutuyu bütün okumak daha iyi. Uzun bir paragrafta sonuç değişebilir. [Vertical Attention Network](https://arxiv.org/abs/2012.03868) paragrafın tamamındaki özelliklere sırayla satır bazında odaklanıyor. [SPAN](https://arxiv.org/abs/2102.08742) açık satır kesimi olmadan paragrafı tanıyor. İki yaklaşım da bütün görüntüyü kıyasta tutmak için gerekçe sunuyor. Bu modeller yerel deneyde çalıştırılmadı.

## İkinci deney — aynı el yazısını bir arada okumak

**Hipotez.** Bir harfin başka bir kelimede nasıl yazıldığı, aynı nüshadaki zor bir kelimeyi çözmeye yardım edebilir. [MoganOCR](https://huggingface.co/moganai/MoganOCR-TR-1.5) belge düzeyinde okuma için sunuluyor. Modeli yeniden eğitmeden, aynı nüshadaki açık uçlu alanları birlikte gösterdik. Kazancın el yazısı benzerliğinden, değişen ölçekten veya dil bağlamından hangisine bağlı olduğu henüz bilinmiyor.

1. Her kutuyu tek başına oku. İlk okuma hem karşılaştırma noktası hem de metni doğru soruya bağlamak için dayanak.
2. Aynı nüshadaki ön işlem görmüş kutuları sola hizala, sağa beyaz pay ekle ve alt alta koy. Sırayı bir kez de ters çevir. **Kutuların içindeki satırların sırasını değiştirme.** İki sayfayı aynı yerel MoganOCR'a sırayla okut. Sayfa başına uzun kenar sınırı 1024 piksel ve çıktı sınırı 160 belirteç. Farklı nüshaları asla birleştirme.
3. Bir kutunun yanıtı birden çok satıra yayılabilir. Her kutuya en az bir ardışık satır verecek dağılımları dene. İlk okumalara toplam karakter uzaklığı en küçük olanı seç. Eşitlik, eksik satır, boş ilk okuma veya başka bir sorunun metnine aynı derecede yakın parça varsa nüshadaki ilk okumaları koru. Deney 2–5 kutu ve en çok 10 çıktı satırıyla sınırlı. Bu kontrol yanlış eşleşmeyi tamamen dışlamaz.
4. Her iki sırada da aynı aralığa aynı grafem değişikliği gelirse öner. İki okuma aynı modelden geldiği için ortak bir yanlış da üretebilir. Ek okuma belirteç sınırında kesilirse o nüshanın ilk yanıtlarıyla devam edilir. Rapor, kesilen nüsha sayısını `form_ek_okuma_kesildi` alanında verir ve gerçekleşen çağrıları ek süreye katar. Ham veri ve operatör onayı korunur. Bu araç yalnız ölçüm yapıyor.

### Tam koşu

İlk deneyle aynı 40 dolu, 5 boş alan. Kırpımların tek veya çok satırlı olduğuna ilişkin ön bilgi verilmedi. Referanslar yalnız puanlamada kullanıldı. Sekiz nüshaya iki ek okuma yapıldı. Dördünde eşleştirme kontrolü öneri üretimine izin verdi. Diğer dördünde temel metin korundu. Boşluk filtresinden sonra tek aday kalan nüsha için ek okuma yapılmadı.

| Ölçüt | Tek kutu | İki sırada ortak değişiklik |
| --- | ---: | ---: |
| 30 Kasım karakter hatası | 52/421 | 46/421 |
| 1 Aralık karakter hatası | 30/391 | 26/391 |
| Toplam karakter hatası | 82/812 (%10,10) | 72/812 (%8,87) |
| Kelime hatası | 55/116 | 47/116 |
| Birebir doğru cevap | 13/40 | 14/40 |
| Boşta metin | 0/5 | 0/5 |
| Açık alan çağrıları toplamı | 17,382 sn | 51,201 sn |

Yedi alanda karakter hatası azaldı, birinde arttı. İki doğal çift satırlı cevabın toplamında 8/105 → 9/105. **Uzun cevapta kazanç gösterilmedi.** Bu Mac'teki süre 2,95 kat. Tek model yüklendi. Kurum GPU'sunda bellek ve süre henüz ölçülmedi. İlk tablodaki süreden ayrı bir koşu.

### Sonucu hangi koşul değiştiriyor?

- Yalnız bilinen 38 tek satırlı cevabı aynı form içinde 4–5 satırlık sekiz sayfada topladık. Sınırların bilindiği bu kontrolde çıktı satırlarını sırayla kutulara dağıttık. Tekil okumada 74/707 karakter hatası ve 13 tam doğru, birlikte düz sırada 56/707 ve 20 tam doğru, ters sırada 49/707 ve 19 tam doğru. Düz sırayı tekrarlayınca 38/38 çıktı aynı kaldı. Sırayı ters çevirmek 14 cevabı değiştirdi. İki sırada ortak grafem değişikliğinde 54/707 ve 18 tam doğru, 13 iyileşme ve sıfır gerileme. Bu seçilmiş alt küme, doğal paragraf veya kör test sonucu sayılmaz.
- Yalnız boyutu %65'e indirmek 40 cevapta 92/812, üste ve alta 64, yanlara 16 piksel beyaz pay eklemek 88/812 hata verdi. Ölçek değişimini tam olarak kontrol etmek için sonraki deneyde komşu kutuları beyazla maskeleyip sayfa boyutunu sabit tutalım.
- Ayrı yerel karşılaştırma olarak [PP-OCRv5 Latin](https://www.paddleocr.ai/main/en/version3.x/algorithm/PP-OCRv5/PP-OCRv5_multi_languages.html) için [ONNX dönüşümü](https://huggingface.co/monkt/paddleocr-onnx) ile 38 tek satırda 363/707 hata çıktı. Gri ön işlem çıktısı, oranı koruyarak 48 piksel yükseklik, en az 320 genişlik, üç kanal, [-1,1] normalizasyon, CTC en olası yolu ve tekrarları birleştirme kullanıldı. Basılı kontrol doğru çözüldü. Model SHA-256 `614ffc2d6d3902d360fad7f1b0dd455ee45e877069d14c4e51a99dc4ef144409`.
- [LightOnOCR-2-1B](https://huggingface.co/lightonai/LightOnOCR-2-1B) için [GGUF Q8_0 ve F16 görsel izdüşüm](https://huggingface.co/noctrex/LightOnOCR-2-1B-GGUF/tree/2c5eb6009ccfc10d7b12e99783d09b63a722405e), yerel llama-server 9960, yalnız görüntü, sıcaklık 0 ve 160 belirteç ile 40 alanda 1224/812 hata ve 3 tam doğru. Bazı kısa cevaplarda uzun biçimlendirme dizileri üretti. Eklenen karakterler nedeniyle oran %100'ü aşabilir. Her iki harici motor deneyinde de ön işlem çıktısı Ollama'nın son boyut sınırından önce kullanıldı. Bunlar bu kurulumların ön elemesi. Ürün bağımlılıklarına eklenmediler.

### Operatöre neyi vurgulayabiliriz?

[Ollama generate](https://docs.ollama.com/api/generate) çağrısında `logprobs=true` ve `top_logprobs=5` ile seçilen belirteçlerin puanlarını alabildik. Belirteç olasılığı, kelimenin kâğıda uygunluk olasılığı değildir. Türkçe harf birden fazla belirtece bölünebildiği için ham yanıtın UTF-8 baytlarıyla eşleştirdik. Çıktı değişmişse veya puan eşleşmiyorsa güven çıkarmıyoruz.

Geliştirme verisinde birkaç eşik denendi. Bir kelimede en az bir parça 0,70'in altındaysa vurgu denendi. 30 Kasım'da 36 vurguda 24, 1 Aralık'ta 23 vurguda 17 isabet çıktı. Toplam 59 vurguda 41/55 hatalı konum yakalandı. Qwen farkı aynı sayıda vurguda 36/55 bulmuştu. 18 gereksiz vurgu, 14 kaçırılan konum var. Bir dolu kutuda metin dönmedi. Hiç üretilmeyen kelimeye bu yolla puan veremeyiz. Bu eşik kör doğrulama bekliyor.

### Tekrar çalıştırma

İlk kutu okuması belirteç sınırında kesilirse kısmi metin, süre ve eksik metnin hataları rapora dahil edilir. `ilk_okuma_kesildi` alanı kesilen kutu sayısını gösterir. O nüsha için tereddüt vurgusu kesilen kutuda devre dışı kalır ve ek okuma atlanır. Sonraki nüshalar ölçülür. Bağlantı ve motor hataları koşuyu durdurur.

İlk kıyastaki tek motorlu JSON dosyalarını ve aynı çalışmadan gelen `form-01_ACIK_01.png` biçimindeki kırpımları kullan. Her JSON bir küme içermeli. Form numarası dosyadaki sırayla eşleşmeli. Yalnız bu iki geliştirme kümesine ait klasörleri ver. Komut tam koşuyu ve vurguyu tekrar ölçer. Ayrı ön eleme ve tek satır kontrollerini çalıştırmaz.

```text
python -m prototip.elyazisi.baglam_kiyas --kume kasim.json kasim-kirpim --kume aralik.json aralik-kirpim
```

### Uzun cevap için sonraki sınama

Aynı cevabın birbirini izleyen satırlarına geçelim. Örneğin dört satırlı yanıtta bütün kutuya ek olarak 1–3 ve 2–4 pencerelerini oku. Ortadaki iki satır, farklı komşularla iki kez okunur. Kenarlarda bütün kutuyu ikinci görüş olarak kullan. Bir satırın iki kez eklenmesi, tamamen atlanması ve yanlış alana aktarılmasını CER'den ayrı say. Önce sınırları elle vererek okuma katkısını ölç, sonra otomatik sınırların etkisini ayır. Özellikle bitişik ve üstü çizilen yazılarda kayma gözlenirse öneriyi gösterme. Doğal uzun yanıtlarda mevcut yöntemle karşılaştırmadan bu yaklaşımı ürüne taşıma.

## Tekrarlama

Depo kökünde her hedef için ayrı çalıştırın. İkinci turda hedefi `tarama-2026-12-01` yapıp ayrı çıktı adları kullanın. Model değişiminde önceki modeli boşaltın. Dosyalar beklenen ve okunan metni içerir, yerelde tutulur.

```sh
python -m prototip.elyazisi.kiyasla --hedef tarama-2026-11-30 --motor ollama:hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0 --json olcum-temel.json --kirpim-klasoru .yerel_oturumlar/kirpim
python -m prototip.elyazisi.kiyasla --hedef tarama-2026-11-30 --motor ollama:hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0 --ham-kirpim --json olcum-ham.json
ollama stop hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0
python -m prototip.elyazisi.kiyasla --hedef tarama-2026-11-30 --motor ollama:qwen3.5:4b --json olcum-qwen.json
ollama stop qwen3.5:4b
python -m prototip.elyazisi.acik_kiyas olcum-temel.json olcum-ham.json olcum-qwen.json
```

Kıyas aracı `ACIK_` kodlu alanları küme, form ve alan koduyla eşler. Her dosyada hedef başına tek motor bulunmalı. Dosyaların aynı tarama ve model sürümlerinden üretildiğini deney yürütücüsü doğrular. `temel_oneri` satırı, ilk dosyadaki `norm_deger` varsa onu, yoksa `ham_deger`i ayrıca puanlar. Normal açık uçlu okuma şu anda öneriyi doldurmadığından bu satır temel okumayla eşit. İki birleştirme satırı çevrimdışı üretilir.

Satır deneyinde tablodaki kırpımı gri dizi olarak yükleyin. `motor_olustur` ile aynı MoganOCR motorunu kullanın. `oku_kirpim(g, kod, "acik_uclu")` çıktısını, `g[:y]` ve `g[y:]` üzerinde aynı çağrıların metinlerini bir boşlukla birleştirerek karşılaştırın. Kenar payı koşulunda her parçayı önce `cv2.copyMakeBorder(parca, 16, 16, 0, 0, cv2.BORDER_CONSTANT, value=255)` ile hazırlayın.

## Sonraki pilot için öneri

1. [#153](https://github.com/yusufduman78/anket-tarama/pull/153) planındaki 10 yazanın her biri dört nüshada birer uzun cevap yazsın. Hedef 24 geliştirme, 16 kör uzun yanıt. Diğer alanlarda kısa, çift satırlı ve boş kontroller kalsın. İşaretli düzeltme, bitişik yazı, satır sonuna taşan kelime ve eğik satır örnekleri dağıtılsın. Doğal satır sonları anahtara işlensin.
2. Aday-v2'de beş kutunun her biri 111 × 17,2 mm. Beş satırda satır başına 3,44 mm düşüyor. Önce iki kişiyle sığma provası yapalım. Normal yazıyla sığmayan 3–5 satırlık yanıtlar için daha yüksek kutulu ayrı baskı deneyelim. Baskılar ayrı raporlansın ve kaynak şablonları kendi geometrileriyle eşleşsin.
3. Tüm kutuyu saklayıp yalnız satır atlama şüphesinde ikinci okuma deneyelim. Görseldeki ayrı yazı satırları, boş dönen dolu satır ve belirteç sınırında kesilme ayrı kaydedilsin. Satır sayısı tek başına eksik metnin kanıtı olamaz. Kelimeleri tek satırda birleştiren doğru sonuçları da ölçelim.
4. İncele ekranında ilk taslak ve kâğıt birlikte görünsün. Ayrışan sözcükler isteğe bağlı vurgulansın. Operatör tüm cevabı doğrulasın. Ham metin korunsun. Vurgulu ve sade ekranı farklı yanıtlarla dönüşümlü deneyip süre, atlanan satır ve son metinde kalan hataları karşılaştıralım.
5. Uygulama motoru nüsha başına çağırıyor. İkinci model denenecekse geçiş sayısı ve süreyi gerçek oturumda ölçelim. 4 GB cihazda tüm sayfaları bellekte biriktirmeden yalnız gereken kırpımları yerel sırada işleyelim. Yöntemi geliştirme kısmında sabitleyip dört yeni yazanın kör bölümünü son doğrulamaya ayıralım.

YZ katkısı: Codex / GPT-6.3 Astra ile yerel ölçüm, karşılaştırma aracı ve araştırma notu hazırlandı.
