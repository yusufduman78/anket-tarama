# Açık uçlu el yazısında ikinci okumanın getirisi

16 Aralık 2026 · [#154](https://github.com/yusufduman78/anket-tarama/issues/154) · [Karar 0004](../kararlar/0004-el-yazisi-yerel-model-secimi.md) · [Ölçüm kümesi](el-yazisi-olcum-kumesi.md)

## Araştırma sorusu

Operatöre daha doğru bir ilk metin sunmak için her kutuyu tekrar okutmak, satırlara ayırmak ya da iki modelin ayrıştığı yerleri vurgulamak ne kazandırıyor?

**Öneri.** İlk okumada kutuyu bütün olarak MoganOCR'a verelim. Uzun yanıtlarda eksik satır şüphesi varsa ikinci okumayı deneyelim. Mevcut küçük örneklemde her alanı üç kez okumak, 812 karakterde yalnız iki düzenlemeyi önledi. Dolu alanlarda insan kararı sürüyor. Bu çalışma bir geliştirme deneyi, yöntem seçimi için yeni yazanlarla doğrulama gerekiyor.

## Örneklem ve deney

- 30 Kasım ve 1 Aralık için kayıtlı anahtarlarda 38 tek satır, 2 çift satır, 5 boş açık uçlu kutu var. Üç veya daha çok satır içeren örnek yok. Her iki küme geliştirme amacıyla kullanıldı. 9 Aralık taramaları deney dışında tutuldu.
- Kaynak `9307c11`, macOS arm64, Python 3.13.13, yerel Ollama 0.40.19. MoganOCR-TR-1.5-GGUF Q8_0 özeti `7bec71fd6bc7f31e993d4c7ff2857ceb0f664199470735369339c21ffab0cc47`, Qwen3.5 4B özeti `2a654d98e6fba55d452b7043684e9b57a947e393bbffa62485a7aac05ee4eefd`. Qwen özeti 0004 kaydından farklı. Tablodaki yöntemler bu oturumda tekrar ölçüldü.
- Aynı PDF'ler, aynı alanlar ve boşluk filtresiyle üç okuma yapıldı. İlk ikisi MoganOCR ile ön işlem açık ve kapalı, üçüncüsü Qwen ile ön işlem açık. Motorlar sırayla çalıştırıldı. Model çağrısında sıcaklık 0, çıktı sınırı 160 belirteç. Tekrar ölçümde model sürümü ve özeti kaydedilmeli.
- Temel metin üzerinde her alternatifin değişiklikleri ayrı hizalanır. İki alternatif aynı aralıkta aynı değişikliği önerirse uygulanır. Herhangi bir okuma boşsa temel korunur. Sözcük ve grafem (görünür karakter) düzeyinde ayrı denenir. İki okuma aynı modele ait olduğundan kanıtlar ilişkili. Bu kural [ROVER'ın hizalama fikrinden](https://www.nist.gov/publications/post-processing-system-yield-reduced-word-error-rates-recognizer-output-voting-error) esinlenen basit bir deneydir. [Reul vd.](https://arxiv.org/abs/1711.09670) basılı metinde karakter alternatiflerini güven puanlarıyla oyluyor. Buradaki Ollama çıktısında bu puanlar yok.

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
