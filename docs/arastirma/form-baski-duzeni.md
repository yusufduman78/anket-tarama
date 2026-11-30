# Anketin baskı düzenini iyileştirme önerisi

- **Durum — Öneri**
- **Tarih — 24 Kasım 2026**

Proje sahibi, okuma performansını iyileştirmek için formun görsel yerleşiminde küçük değişiklikler yapılabileceğini belirtti. Pilotta mevcut sorular, seçenekler ve üst bilgi alanları korunur. Kâğıttaki yerleşimin işaret ve el yazısı tanımaya etkisi ölçülür. [Kurum bilgisi #14](https://github.com/yusufduman78/anket-tarama/issues/14#issuecomment-7130057985) · [Baskı önerisi #16](https://github.com/yusufduman78/anket-tarama/issues/16)

## Sınanacak değişiklikler

| Bölüm | Öneri | Ölçülecek etki |
| --- | --- | --- |
| Ölçek | Beş seçenek için eş boyutlu, içi boş işaret kutuları kullan. Soru metni birkaç satıra yayılsa da kutuların her sütundaki yatay konumu ve soru satırıyla bağı korunsun. Kutu içini basılı metin ve tablo çizgilerinden uzak tut. | Dar sütunda yanlış seçeneğe bağlanan ve komşu hücreye taşan işaretlerin oranı. |
| Üst bilgiler | Alan etiketlerini yazma alanının dışında tut. Kısa alanların içinde yazının kenara değmeden sığabileceği boşluk bırak. | Tam alan eşleşmesi, boş alana metin yazma ve komşu alana taşma oranı. |
| Açık uçlu cevaplar | Her soru için belirgin, geniş bir yazma alanı ayır. Açık uçlu alanlarda boş iç yüzey ile hafif yazma çizgilerini ayrı adaylar olarak sınayabilirsin. | CER, WER, doğru soruya bağlanan yanıt oranı ve katılımcının yazma alanını rahat kullanması. |
| Hizalama | Dört köşeye, yazdırılabilir ve taranabilir alan içinde yeterli kenar payı bırakarak hizalama işaretleri eklemeyi dene. | Hizalama başarısızlığı, yanlış hücre bulma ve kırpma kaynaklı inceleme yükü. |
| Sayfa tanıma | Görünür şablon sürümü ve sayfa numarası ekle. QR veya basılı kodun aynı bilgiyi makineye aktarmasını ayrı bir baskı seçeneği olarak dene. | Sürüm ve sayfa tanıma hataları, okunamayan kod oranı ve karışık deste işleme süresi. |

Şablon sürümü ve sayfa numarası aynı baskıdaki kopyalarda tekrar eder. Ayrı kâğıtlar karışabiliyorsa aynı doldurulmuş nüshanın iki sayfasına ortak, nüshaya özgü bir kimlik basılması ayrıca değerlendirilebilir. Kimlik alanında katılımcı bilgisi kullanılmaz. [Sayfa eşleme araştırması #15](https://github.com/yusufduman78/anket-tarama/issues/15) · [SDAPS sayfa gruplama belgeleri](https://sdaps.org/documentation/)

Basılı çizgi ve etiketleri işaret bölgesinden uzak tutma önerisi, optik işaret tanımada kutu içinin ve baskı izlerinin etkisine dayanır. Eş boyutlu kutuların ve daha seyrek yazma alanı çizgilerinin bu anket üzerindeki etkisi pilotta ölçülecek. [Loke vd. işaret tanıma çalışması](https://doi.org/10.1371/journal.pone.0206420) · [SDAPS işaret tanıma belgesi](https://sdaps.org/documentation/recognition/)

## Pilot karşılaştırması

Mevcut düzeni iki koşulda ölç. Fotoğraflarla eşleşen sayfa dağılımını kontrollü başlangıç örneği olarak kullan. Aynı Word kaynağının başlık veya soru satırı farklı sayfaya taşınan çıktılarını da dayanıklılık örneği olarak dene. Sonuçları iki koşul için ayrı raporla. Her ikisinde hata ve inceleme hedefleri karşılanırsa mevcut düzenle devam edilebilir. Tekrarlanan yanlış hücre eşleşmesi, taşma veya el yazısı okuma hatası görülürse ilgili yerleşim değişikliğini aday baskıda sınayabilirsin. [Sayfalama gözlemi](../form/README.md#düzenlenebilir-kaynak-ve-sayfalama) · [Sayfa geçişi senaryoları](ornekler-ve-basari-olcutleri.md#sayfa-geçişi-senaryoları)

1. **Mevcut baskı.** Fiziksel örnekteki yerleşime uyumu doğrulanan baskıyı başlangıç ölçümü olarak kullan. [Form envanteri](../form/README.md)
2. **Yerleşimi düzenlenmiş baskı.** Aynı içerikle eş boyutlu işaret kutularını ve daha belirgin yazma alanlarını dene.
3. **Hizalama ve kimlik eklenmiş baskı.** Düzenlenmiş baskıya önce köşe işaretlerini, baskı akışı elveriyorsa ayrıca sürüm ve sayfa kodunu ekle. #16’daki seçeneklerin katkısını değerlendirmek için soru ve yanıt alanlarının yerleşimini, tarama koşullarını ve sentetik yanıt senaryolarını aynı tut.

Önce aynı okuma yöntemi ve tarama koşullarıyla baskı düzenlerini karşılaştır. Sonra model adaylarını aynı baskı ve örnek kümesi üzerinde karşılaştır. Doğru soru ve seçenek eşleşmesini, otomatik kabul hatasını, insan incelemesi yükünü, el yazısı doğruluğunu ve sayfa eşleme hatalarını ayrı raporla. Baskı süresi, sayfa sayısı ve doldurma kolaylığını da kaydet. [Ortak değerlendirme planı](ornekler-ve-basari-olcutleri.md)

Pilot örneklerinde kullanılan dönüştürme uygulamasını, baskı ölçeğini, kullanılabilir kenar boşluklarını ve tek ya da çift taraflı basımı kaydet. Baskı seçimini pilot sonuçları ve kurumun basım süreci üzerinden #16’da kayda al. [Pilot öncesi kurum bilgileri](kurum-bilgileri.md)

## Köşe işaretleriyle sentetik hizalama ön ölçümü

25 Kasım 2026’da temiz pilot formunun iki sayfasına dört siyah kare eklendi. Her kare 11 pt genişliğinde ve merkezi kenarlardan 36 pt içeride. 150 dpi piksel karşılaştırmasında değişiklikler dış köşelerde kaldı. Sorular, hücreler ve sentetik yanıtlar aynı. [Temiz pilot formu](pilot-ornekleri/temiz.pdf) · [Köşe işaretli pilot formu](pilot-ornekleri/kose-isaretli-pilot.pdf)

Her koşulda yöntemlere aynı iki sayfa verildi ve sayfa kimliği önceden biliniyordu. A, soru metni bölgesinden ORB özellikleri ve RANSAC homografisi kullandı. C, dış köşelerdeki dört siyah karenin merkezinden homografi hesapladı. Tablo hücreleri yeniden bulunmadı. Bilinen görüntü dönüşümüyle 130 ölçek hücresinin merkezleri bozulmuş görüntüye taşındı. Her yöntemin hesapladığı hizalamayla referans düzlemine geri yansıtılan merkezlerin başlangıç konumlarına uzaklığı ölçüldü. Tablodaki p90, hücrelerin yüzde 90’ını kapsayan hata sınırı. [Hizalama seçenekleri](../kararlar/0001-olcek-hizalama-ve-hucre-bulma.md)

| Sentetik koşul | A · p90 | C · p90 | Hizalanan sayfa A / C |
| --- | ---: | ---: | ---: |
| Düz görüntü | 0,00 px | 0,00 px | 2/2 · 2/2 |
| 7° dönüş ve %90 ölçek | 4,87 px | 0,28 px | 2/2 · 2/2 |
| Perspektif | 5,00 px | 0,28 px | 2/2 · 2/2 |
| Perspektif, %55’e küçültme ve geri büyütme, bulanıklık ve yatay parlaklık farkı | 3,80 px | 1,05 px | 2/2 · 2/2 |
| Perspektif, sağ alt işaret görünmüyor | 5,00 px | — | 2/2 · 0/2 |

OpenCV 5.1.0 ile A ölçümünde en fazla 3.000 ORB özelliği, 0,77 eşleşme oranı eşiği, 3 px RANSAC eşiği ve en az 20 uyumlu nokta kullanıldı. C, gri seviyesi 100’ün altında kalan, köşe bölgelerindeki kareye yakın bağlı bileşenleri aradı ve dört köşenin her birinde tek aday bekledi. Perspektif denemesinde görüntü köşeleri, genişlik ve yüksekliğin oranı olarak saat yönünde sol üstten başlayarak (0,065, 0,065), (0,910, 0,025), (0,975, 0,935) ve (0,030, 0,975) konumlarına taşındı. Düşük çözünürlük denemesinde görüntü küçültülüp geri büyütüldü, ardından 0,85 sigma ile bulanıklaştırıldı ve soldan sağa 0,82–1,04 parlaklık çarpanı uygulandı. Son koşulda perspektifli görüntünün sağ alt %14 × %14 bölgesi beyazlatıldı.

**Gözlem.** Dört köşe göründüğünde C bu örneklerde daha düşük konum hatası verdi. Bir köşe görünmediğinde dört işaret gerektiren C hizalama üretemedi. A her iki sayfayı da hizaladı. Piksel farkının yanlış soru veya yanlış seçenek eşleşmesine etkisi, fiziksel baskı ve tarama, telefon fotoğrafı, el yazısı ve sayfa kimliği bu ölçümün dışında.

**Pilot önerisi.** Aynı yanıtları taşıyan mevcut ve köşe işaretli baskıları fiziksel taramada karşılaştır. Hatalı soru ve seçenek eşleşmeleriyle incelemeye giden sayfaları birlikte ölç. Köşe işareti görünmediğinde A’ya geçmenin sonucunu da kaydet. Form ve sayfa kimliğinin katkısını karışık sayfa testinde ayrıca ölç. Baskı değişikliği bu ön ölçümde karara bağlanmadı. [Necmettin’in #16’daki önerisi](https://github.com/yusufduman78/anket-tarama/issues/16#issuecomment-7156346052)

## Aday vektör baskı düzeni (aday-v1) ve #53 tarama taklidi karşılaştırması

30 Kasım 2026’da, ekip tarafından anket şablonunun yeniden tasarlanabileceği bilgisinin (`#16`) ardından, mevcut formdaki tüm soru, seçenek ve üst bilgi içeriklerini birebir koruyan makineyle okumaya uygun vektör bir aday şablon (`aday-v1`) ve bunu bildirim tabanlı üreten servis betikleri hazırlandı. [Aday form klasörü](pilot-ornekleri/aday-form/README.md) · [Boş aday PDF](pilot-ornekleri/aday-form/aday-form-bos.pdf)

### Değişen sorulara dayanıklılık ve şablon üretici servisi yaklaşımı

Gelecekte soruların güncellenmesi, eklenmesi/çıkarılması veya bir yönetim arayüzünden yeni anket tanımlanması durumunda formun ve okuyucunun bozulmaması için aday şablon sabit bir 26 soruluk düzen yerine **bildirimsel tanım dosyasından çalışan servis (`tanim.json → PDF + geometri.json`)** olarak kurgulandı (`[Öneri]`):

- **Dinamik sarma ve sayfalama:** Her ölçek sorusunun metin genişliğine göre kaç satıra sığacağı gerçek yazı tipi ölçümüyle (`min 11,6 mm`, `\n` satır sonu ve uzun kelime destekli) hesaplanır; soru sayısı `100` ve üzerine çıktığında numara sütunu genişliği otomatik büyür; üst bilgi alanları çok sayfaya sığacak kayan `y` imleciyle dizilir; `2..12` ölçek seçeneği için kutu boyutu sütun genişliğine göre ölçeklenir (`<= 7` seçenekte `5,0 × 5,0 mm` korunur) ve güvenli alt sınıra (`y <= 276,0 mm`) sığmayan öğeler otomatik olarak yeni sayfaya aktarılır. Mevcut 26 soru + 5 açık uçlu soru tanımında ([`aday-form-tanim.json`](pilot-ornekleri/aday-form/aday-form-tanim.json)) bu kural otomatik olarak 2 sayfalık (`15 + 11` ve `5` açık uçlu) düzeni üretir.
- **16 bitlik dinamik optik kod ve köşe kareleri:** Her sayfada `12 mm` içeride dört `4,5 × 4,5 mm` köşe karesi ve sağ üstte 16 bitlik `[1, 1] + 6-bit şablon kodu + 6-bit sayfa numarası + parite + [0]` şeridi (`3,2 mm` kareler, `4,2 mm` adım) basılır. Bu yapı **`1..63` şablon** ve **`1..63` sayfa (~1.000+ soru)** aralığını sayfa sayısından bağımsız `O(1)` sürede doğrudan çözer; sayfa `180°` baş aşağı taransa bile yön ve sayfa numarası otomatik algılanır.
- **Eşit hücre alanı ve şablon farkı:** Beş seçenek sütunu eşit (`18,0 mm`), kutular tek tip (`5,0 × 5,0 mm`, aralarında `13,0 mm` yatay koruma koridoru) tutulur. `#16`’daki basılı kutu kenarının işaret sayılması sorununu önlemek için okuyucu boş şablon farkı + kutu içi `0,6 mm` payla ölçüm yapar. Üst bilgi kutuları (`85,0 × 10,5 mm`, etiketler kutu dışında) ve açık uçlu kutular (`111,0 × 17,2 mm`) büyütülüp standartlaştırılmıştır.

### #53 tarama taklidiyle ölçülen 8 deney (sentetik ölçüm)

Karşılaştırmalar `tarama_taklidi.py` betiğinin 300 dpi (`±0,7°`, `1,5–2,0 mm`, JPEG 85) ve 200 dpi (`±1,25°`, `2,0–3,0 mm`, JPEG 60) profilleri üzerinde [`karsilastir.py`](pilot-ornekleri/aday-form/karsilastir.py) ile yürütüldü (`[Ölçüm — sentetik]`). Kaynak çözünürlüğü farkını ayırmak için `aday-v1` ayrıca `150 dpi` raster ara adımdan geçirilerek de ölçüldü.

1. **Hizalama ve `PILOT-A` (Deney 1 & 3):** Mevcut `prototip/olcek/okuyucu.py` hizalamasız olarak `0/2` sayfa tanıdı. ORB hizalama (PR `#48` parametreleri) ile mevcut form `2/2` sayfada **300 dpi’de `111,4 ms` (`p90 = 0,089 mm`)**, **200 dpi’de `106,7 ms` (`p90 = 0,183 mm`)** ile `25/26` otomatik kabul + `1` çoklu inceleme (`0` hata) verdi. Aday vektör form ise `2/2` sayfada **300 dpi’de `42,5 ms` (`p90 = 0,062 mm`)**, **200 dpi’de `42,0 ms` (`p90 = 0,159 mm`)** ile aynı `25/26 + 1` doğruluğu yakaladı (`150 dpi` raster kontrolü: `p90 = 0,120 mm` ve `0,231 mm`, `25/26 + 1`).
2. **Boş form kontrolü (Deney 2):** Şablon farkı ve iç pay olmadan ham eşikle okunduğunda `aday-form-bos.pdf` üzerinde **130/130 hücre (`26/26` satır)** yanlışlıkla işaretli (`0,160–0,216` doluluk) sayıldı. Boş şablon farkı + `0,6 mm` iç pay ile **300 ve 200 dpi’de `0/130` yanlış pozitif (`max = 0,0000`)** elde edildi.
3. **Stres testi — ince kurşun kalem tiki ve kayık çarpı (Deney 4):** İki forma da birebir aynı `3,5 × 3,5 mm` (`0,42 mm` çizgi, gri `95`) 4 tik yerleştirildiğinde mevcut formda hücre alanları `7,44×` değiştiği için **300 dpi’de `2/4`, 200 dpi’de `1/4`** doğru otomatik kabul çıktı (uzun sorulardaki `OLCEK_06` ve `OLCEK_21` boş sanıldı, `OLCEK_18` 200 dpi’de belirsiz kaldı). Aday formda **her iki profilde `4/4` doğru otomatik kabul** ve tutarlı doluluk (`1,07×` / `1,03×` oran) elde edildi. Kayık çarpılarda (`OLCEK_08, 10, 12, 20`) her iki form da `4/4` doğru okudu; aday form `0,131–0,174` bandında daha yüksek sinyal korudu.
4. **`180°` ters tarama ve köşe kaybı (Deney 5):** `180°` ters çevrilmiş sayfalarda hem mevcut ORB hem aday köşe + 16-bit kod (`[True, True]` yön düzeltmesiyle) `25/26 + 1` doğru okudu. Sağ alt köşe `%12 × %12` kapatıldığında yalnızca köşe hizalaması `0/2` sayfa hizalarken, ORB yedeğine geçildiğinde `2/2` sayfa hizalanıp `25/26 + 1` okundu.
5. **El yazısı kırpımları (Deney 6):** Mevcut formda hizalamasız kırpıcı `0/9` alan buldu; ORB hizalama sonrası `9/9` kırptı ancak `UST_CINSIYET` **`3,22 mm`** yüksekliğinde dar kaldı ve etiketler kutu içinde kaldı. Aday formda `9/9` alan tek tip boyutlarda (`UST_*`: `83,4 × 8,9 mm`; `ACIK_*`: `109,4 × 15,6 mm`) sıfır etiket sızıntısıyla kırpıldı.
6. **Dinamik çok sayfalı dayanıklılık testi (Deney 7):** `aday-form-tanim.json` üzerine 4 satırlık uzun bir soru dahil **32 ölçek sorusu** ve **7 açık uçlu soru** eklenerek (`aday-v2-test`, `sablon_kodu = 2`) sıfır kod değişikliğiyle üretilen PDF otomatik olarak **3 sayfaya** (`15 + 17 + 0` ölçek; `0 + 1 + 6` açık uçlu) bölündü; uzun soru satırı `18,4 mm`’ye genişledi, sıfır sınır taşması oldu ve 200 dpi tarama taklidinde **`3/3` sayfa hizalanıp `[1, 2, 3]` kodlarıyla tanındı (`41,24 ms/sayfa`), `32/32` ölçek sorusu ve `11/11` el yazısı alanı doğru okundu/kırpıldı**.
7. **Yüksek soru/sayfa/seçenek ölçeği dayanıklılığı (Deney 8):** İlk 12-bit tasarımda 7 sayfayla sınırlı kalan kod 16 bite (`1..63` sayfa), üst bilgi alanları çok sayfalı imlece ve numara sütunu 3+ basamağa uyarlandıktan sonra 200 dpi tarama taklidinde iki uç senaryo doğrulandı:
   - **Deney 8a (`130` ölçek sorusu + `10` açık uçlu + `6` üst alan, `aday-v3-130soru`, `sablon_kodu = 37`):** Form otomatik olarak **8 sayfaya** (`14 + 20 + 20 + 20 + 20 + 20 + 16 + 0` ölçek; `7.` ve `8.` sayfalarda açık uçlu) dağıldı; `100.`–`130.` 3 basamaklı numaralar taşmasız dizildi (`sinir_tasimi = 0`), sayfa başı **`41,45 ms`** (`O(1)`) sürede **`8/8` sayfa (`[1..8]`) hizalandı**, **`130/130` ölçek sorusu** (boş ve çoklu dahil) ve **`16/16` el yazısı alanı** doğru okundu/kırpıldı, 8. sayfa `180°` ters taramada da doğru tanındı.
   - **Deney 8b (`7` seçenek + `30` üst bilgi alanı + `20` ölçek sorusu + `3` açık uçlu, `aday-v4-7secenek`, `sablon_kodu = 63`):** Üst bilgi alanları **2 sayfaya**, toplam form **3 sayfaya** (`sinir_tasimi = 0`) yayıldı; `5,0 × 5,0 mm` 7 seçenekli tabloda **`3/3` sayfa (`[1, 2, 3]`, `42,08 ms/sayfa`)**, **`20/20` ölçek sorusu** ve **`33/33` el yazısı alanı** doğru okundu/kırpıldı.

**Durum:** Baskı değişikliği kararı henüz **Öneri** durumundadır ve `#16` üzerinden ekip incelemesine sunulmaktadır.
