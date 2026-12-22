# Prototipler

Bu klasör [#34](https://github.com/yusufduman78/anket-tarama/issues/34) kapsamındaki uçtan uca okuma prototipinin parçalarını tutar. Prototipler yalnızca sentetik örneklerle çalıştırılır. Gerçek doldurulmuş formlar için [veri işleme ortamı notundaki](../docs/arastirma/veri-isleme-ortami.md) kurallar geçerlidir: gerçek tarama, kırpım veya çıktı bu depoya eklenmez.

## Kurulum

Python 3.11 veya üstü gerekir.

```
pip install -r requirements.txt
```

Soru metni doğrulaması için [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) 5 ve Türkçe dil dosyası (`tur.traineddata`, [tessdata_best](https://github.com/tesseract-ocr/tessdata_best)) gerekir:

```
# Windows
winget install UB-Mannheim.TesseractOCR

# macOS (Homebrew)
brew install tesseract tesseract-lang
```

`tur.traineddata` dosyasını bir klasöre koyup `TESSDATA_PREFIX` ile gösterebilirsiniz; ayrıca yaygın Windows (`%LOCALAPPDATA%\tessdata`, `C:\Program Files\Tesseract-OCR\tessdata`), macOS (`/opt/homebrew/share/tessdata`, `/usr/local/share/tessdata`) ve Linux `tessdata` klasörleri otomatik aranır. Tesseract `PATH`'te değilse yolu `TESSERACT` ortam değişkeniyle verin. Tesseract ya da Türkçe dil dosyası bulunamazsa ölçüm başlamadan anlaşılır bir hatayla durur; `TESSDATA_PREFIX` verilmişse yalnızca o klasör kullanılır. Doğrulama olmadan ölçmek için `--ocrsuz` verin.

## Ölçek okuyucu (`olcek/`)

[Karar kaydı 0001](../docs/kararlar/0001-olcek-hizalama-ve-hucre-bulma.md)'deki A yönteminin temel sürümü. Ölçek tablosundaki 26 sorunun işaretlerini okur, [sentetik pilot örnekleriyle](../docs/arastirma/pilot-ornekleri/README.md) karşılaştırır.

```
python -m prototip.olcek.olc docs/arastirma/pilot-ornekleri
```

Komut her senaryo için `beklenen.json`'daki kontrolleri çalıştırır ve Markdown rapor yazdırır. Bir kontrol başarısız olursa çıkış kodu 1 olur. `--json dosya.json` ayrıntılı alan kayıtlarını (durum, değer, inceleme kararı, hücre doluluk oranları, hizalama bilgisi) yazar.

Ölçüm, PDF senaryolarına ek olarak aynı senaryoların sentetik fotoğraflarını da üretip okur (soru metni doğrulamasıyla birlikte yaklaşık 2,5 dakika). Yalnızca PDF senaryoları için `--fotografsiz`, OCR'sız çalıştırmak için `--ocrsuz` verin. Sentetik senaryolar `temiz.pdf` baskısından üretildiği için ölçüm varsayılan şablonla yapılmalı.

### Şablon: okunan baskının düz görüntüsü

Okuyucu ve hizalayıcı, formların **basıldığı baskının** düz bir görüntüsünü şablon olarak kullanır. Tablo geometrisi (sol çerçeve, seçenek sütunları, açık uçlu ayraç, başlık sınırı) ve 26 sorunun satır yükseklikleri şablondan çıkarılır (`okuyucu.geometri_cikar`, `okuyucu.sablon_yukle`). Çıkan geometri şablonun kendisinde doğrulanır: iki sayfa tipi ve 26 satır bulunmalı.

- **Normalleştirme:** Şablon yüklenirken her sayfanın küçük eğimi (en çok 5°) düzeltilir. İkinci sayfa, ölçek tablosunun sol çerçevesi birinci sayfanınkiyle aynı x'e gelecek biçimde yatayda kaydırılır (`okuyucu.sablon_normallestir`). Tarayıcı besleyicisi sayfaları 1–2° döndürebilir ve iki sayfayı farklı yönlere kaydırabilir.
- **Tablo çerçevesi:** Uzun dikey çizgiler arasından, dikey uzantıları örtüşen ve aralarında bu ortak bölümde kalan tam 5 iç çizgi (soru|1 ... 4|5) bulunan en geniş çift seçilir. Tablo dışındaki bir çizgi (kadraj ya da kâğıt kenarı) çerçeve sayılırsa iç çizgi sayısı 6 olur ve çift reddedilir; seçenek sütunları kaymaz.

**Taranmış boş form** (üretimde toplu tarayıcı daha olası, [#53](https://github.com/yusufduman78/anket-tarama/pull/53)) doğrudan şablon olarak verilebilir: `--sablon bos-tarama.pdf` ya da iki sayfa görüntüsü.

`temiz.pdf`, Word kaynağının PDF dönüşümüdür. Kâğıda basılan form ondan farklı yerleşimdedir. [PR #48 incelemesinde](https://github.com/yusufduman78/anket-tarama/pull/48) gerçek fotoğraflar `temiz.pdf`'e hizalanamadı. Gerçek formlar için şablon o baskının boş görüntüsünden hazırlanmalı:

```
python -m prototip.olcek.sablon_hazirla bos-1.jpg bos-2.jpg --cikti sablon
```

Komut her sayfa için şu düzleştirme yollarını dener:
- **Düz tarama:** Görüntü A4 oranındaysa (taranmış sayfa) yalnızca genişliğe ölçeklenir.
- **Kâğıt köşeleri:** Kâğıt koyu zeminde dört kenarıyla görünüyorsa, A4 oranında 1241 piksel genişliğe düzleştirilir.
- **Basılı tablo çizgileri:** Kâğıdın köşeleri kadraj dışındaysa ya da zemin açık renkliyse kullanılır. Önce fotoğrafın eğimi düzeltilir. Ardından içinde en az üç uzun yatay çizgi bulunan çizgi bileşenleri (tablolar) seçilir; kâğıt kenarı bu yüzden elenir. Bu bileşenlerin dış dörtgeni A4 sayfaya kenar payıyla yerleştirilir.
- **Elle verilen köşeler:** `--kose1` / `--kose2 x1,y1,x2,y2,x3,y3,x4,y4` ile kâğıdın dört köşesi fotoğraf pikselinde verilir. Köşeler kadraj dışında da olabilir.

Ters çekilmiş sayfa için 180° döndürülmüş hâli de denenir. Geometriyi doğrulayan birleşimler arasından tablo çizgileri en düz olanı seçilir; hangi yolun seçildiği yazdırılır. En düz adayın çizgileri bile 4 pikselden fazla sapıyorsa şablon reddedilir.

Komut ışığı dengeler, `sablon-1.png`, `sablon-2.png` ve kontrol için `sablon-onizleme.png` yazar. Önizlemede sütun sınırları ve numaralı 26 satır gözle kontrol edilmeli. Taranmış düz boş form doğrudan şablon olarak verilebilir. Kurumdan gelen boş form görüntüleri ve şablon çıktıları depoya eklenmez.

Bir formun fotoğraflarını okumak için:

```
python -m prototip.olcek.oku --sablon sablon/sablon-1.png sablon/sablon-2.png --dogrulanmis foto-1.jpg foto-2.jpg
```

Sayfaların aynı nüshaya ait olduğu bilinmiyorsa `--dogrulanmis` verilmez; form incelemeye gider. Python'dan:

```python
from prototip.olcek import hizalama, okuyucu
from prototip.olcek import soru_metni
sablon = okuyucu.sablon_yukle(["sablon/sablon-1.png", "sablon/sablon-2.png"])
sonuc = okuyucu.oku(["foto-1.jpg", "foto-2.jpg"], sablon, "doğrulanmış", hizalama.Hizalayici(sablon),
                    soru_metni.MetinDogrulayici())
```

### Nasıl çalışır

0. **Fotoğraf hizalama** (`hizalama.py`, yalnız hizalayıcı verilirse): [0001](../docs/kararlar/0001-olcek-hizalama-ve-hucre-bulma.md)'deki A yönteminin hizalama adımı.
   - Şablonun iki sayfasında ORB öznitelikleri çıkarılır. Doldurulan alanlar (seçenek hücreleri ve 2. sayfadaki açık uçlu cevap sütunu) maskelenir; eşleşmeler basılı metin ve tablo yapısından gelir.
   - Fotoğraf her iki şablon sayfasıyla eşlenir, RANSAC ile homografi bulunur. En çok tutarlı eşleşme veren sayfa, sayfa tipidir. Ters tutulmuş fotoğraf da hizalanır.
   - Görüntü şablon boyutuna (1241×1754) düzeltilir. Işık farkları, görüntü kâğıt parlaklığı tahminine bölünerek dengelenir.
   - Şu durumlarda sayfa okunmaz, form incelemeye gider: tutarlı eşleşme 120'den az (`hizalama_basarisiz`); iki şablon sayfası yakın skor veriyor (`sayfa_tipi_belirsiz`); eşleşmeler sayfanın küçük bir bölgesinde (`hizalama_zayif`); şablonun basılı tablo alanının bir köşesi fotoğraf dışında (`sayfa_kismen_gorunur`). Kâğıdın boş kenar payı denetlenmez: tam kadraj ya da kenarı kırpılmış kâğıt, tablo görünüyorsa okunur. Hizalamanın seçtiği sayfa tipi tablo yapısıyla çelişirse de form incelemeye gider.
1. **Sayfa yapısı:** Her sayfada yatay ve dikey tablo çizgileri, şablon geometrisinin gösterdiği bölgelerde aranır.
   - Gerçek baskıda çizgiler açık gri ve noktalı: çizgi maskesi iki yolun birleşimidir. Düz çizgiler 160 gri eşiğiyle bulunur. Noktalı çizgiler için 200 gri eşiği altında ve yerel zeminden en az 25 düzey koyu pikseller kullanılır (gölge geçişleri çizgi sayılmaz); 7 pikselden kalın bileşenler (yazı, işaret) çıkarılır ve noktalar arasındaki en çok 5 piksellik boşluklar çizgi yönünde kapatılır. Kalınlık süzgeci olmadan yazı satırları sahte çizgiye dönüşür; süzgeç yalnız noktalı yolda olduğu için yazı değen düz çizgi yine bulunur.
   - Yatay çizgi, aranan bölgenin %35'inden fazlasını kaplamalı. Gerçek taramada noktalı çizgiler seçenek bölgesinin ancak %42–77'sini kaplıyor; %50 eşiği sınırda kalıyor ve platform farkıyla (macOS, OpenCV 5.1) satır çizgisi kaçabiliyordu.
   - Ölçek tablosunun alt sınırı dört iç seçenek çizgisinin (1|2 … 4|5) birleşiminden, 30 piksellik kısa çekirdekle bulunur; seçenek bölgesindeki yatay çizgilerin en çoğunu kapsayan parça alınır. Noktalı çerçeve tek başına erken bitebiliyor; 45 piksellik son satırın kopuk dikey parçaları 60 piksellik süzgeçte kayboluyordu. İç çizgiler yalnız ölçek tablosunda olduğu için açık uçlu tablo ve tablonun üstündeki gölge kenarı karışmaz.
   - Tanınan bir sayfada hiç ölçek satırı bulunamazsa satırlar şablona hizalanmaz; görünen soru aralığı `yerlesim_belirsiz` ile incelemeye gider. Yoksa öteki sayfanın satırları bu sayfanın sorularına yayılabilir.
   - Ölçek başlığı, yalnızca seçenek sütunlarında görünen çizgiden tanınır.
   - Seçenek sütunları dikey çizgilerden çıkarılır: her sınır, şablondaki konumuna 15 piksel içinde en yakın çizgidir. Fazladan bir çizgi (gölge kenarı, işaret) sütunları kaydırmaz. Her satır kendi sayfasının sütunlarıyla ölçülür. Bir sayfada altı sınırdan biri bulunamazsa o sayfanın satırları otomatik kabul edilmez, `sutun_siniri_bulunamadi` gerekçesiyle incelemeye gider.
   - Sayfa tipi şöyle belirlenir: üst bilgi satırları varsa sayfa 1, açık uçlu tablo varsa sayfa 2.
2. **Sayfa sırası ve eksik sayfa:** Sayfalar tipe göre sıralanır. Ters sıra kaydedilir. Eksik sayfanın soruları `görüntü eksik` olur.
3. **Bölünen satır:** Sayfa 1 tekrar eden bir başlıkla ve yarım bir satırla bitiyor, sayfa 2 de başlıksız başlıyorsa, iki parça tek soru olarak birleştirilir.
4. **Soruya bağlama:** Bulunan satırların yükseklikleri, şablondaki 26 sorunun beklenen yükseklikleriyle sırasıyla hizalanır.
   - Bir satır iki ya da üç şablon satırını kapsıyorsa çizgi eksik demektir; bu sorular `satir_siniri_dogrulanamadi` gerekçesiyle incelemeye gider.
   - Böylece eksik çizgiden sonraki sorular kaymaz.
5. **İşaret:** Her hücrede kenardan 8 piksel içeride koyu piksel oranı ölçülür. Tablo çizgisi pikselleri sayılmaz; böylece hücreye giren eğik bir çizgi parçası işaret sayılmaz. Yalnız bulunan satır ayırıcılarına ve sütun sınırlarına 12 piksel yakın çizgiler çıkarılır: hücrenin ortasındaki ince yatay kalem izi çizgi maskesine girse de işaret sayılır.
   - `≥ 0,020`: işaretli; `0,0015–0,020`: belirsiz. Alt sınır gerçek taramalara göre düşürüldü: kalemle atılmış ince işaretler 0,0019–0,008, boş hücreler en çok 0,0012 ölçüldü. İşaret eşikleri #50'de belirlenecek.
   - **İz kontrolü:** Ayrıca her hücrede yerel zeminden en az 30 düzey koyu (gri < 220) ve 6 pikselden büyük bileşenlerin oranı ölçülür. İşaretli sayılmayan bir hücrede bu oran 0,004'ü aşarsa satır `belirsiz_isaret` ile incelemeye gider; açık kalem ya da bulanık görüntüde doluluk eşiğine takılmayan iz "boş" kabul edilmez. #60 anahtarıyla gerçek taramalarda boş hücreler en çok 0,0007, işaretli hücreler en az 0,013.
   - **Kenar izi:** Kenar bandı ve hücre payı nedeniyle kenara yakın iz doluluğa girmez. Her hücrenin üst ve alt kenarından içeri 12 piksellik şeritteki koyu satırlar üç dayanakla karşılaştırılır; basılı çizgi hepsinde görünür, kalem izi görünmez:
     - iki yandaki hücreler (±1 satır): çizgiye yapışık iz çizgiyi yalnız kendi hücresinde kalınlaştırır;
     - öteki dört hücrenin en az üçü (±2 satır): iki komşu hücredeki izler birbirini basılı çizgi gibi göstermez;
     - hizalamalı okumada boş şablonun aynı şeridi (±4 piksel içinde en iyi örtüşen konum): şablondaki çizgiyle (±1 satır) hiç örtüşmeyen, hücrenin kendi tarafındaki ayrık koyu satırlar. Aynı yükseklikte çok sayıda hücreye düşen ayrık izi de yakalar (karar 0002, 3. adım).
     Bir dayanakta karşılığı olmayan koyu satırı bulunan ve işaretli sayılmayan hücre satırı incelemeye gönderir.
     - **Sınır:** Çizgiye değen (kenardan ~5 piksel) ve aynı yükseklikte üç ya da daha çok hücreye düşen iz kaçabilir. Şablon karşılaştırması çizgi kalınlığına bakmaz: bulanık, eğik ya da soluk basılmış çizgi de şablondakinden kalın görünür ve satır profilinden kalem izinden ayrılamaz. Boş şablonla piksel düzeyinde karşılaştırma (karar 0002, 3. adım) bunu kapatabilir.
   - Tek işaret `tek seçim`, birden fazlası `çoklu` (incelemeye), hiç işaret yoksa `boş` olur.
6. **Sayfa gruplaması:** Çok sayfalı bir girdi, sayfaların aynı nüshaya ait olduğu açıkça bildirilmedikçe (`sayfa_gruplamasi="doğrulanmış"`) birleştirilmez; form `belirsiz_eslesme` ile incelemeye gider. Ölçümde bu bilgi `beklenen.json`'daki `girdi_baglami`'ndan gelir; eksikse doğrulanmış sayılmaz.
7. **Kâğıt kıvrımı:** Her satır sınır çizgisinin sütundan sütuna dikey sapması ölçülür. Bir sayfada 4 pikseli (hücre payının yarısı) aşarsa kâğıt kıvrık sayılır; homografi bunu düzeltemediği için o sayfanın soruları `sayfa_bukuk` ile incelemeye gider. Ölçülen değer çıktıda `cizgi_sapmasi` alanındadır.
8. **Soru metni doğrulaması** (`soru_metni.py`, yalnız doğrulayıcı verilirse): [0001](../docs/kararlar/0001-olcek-hizalama-ve-hucre-bulma.md)'deki "Soru satırını doğrulama".
   - Her satırın soru hücresi kesilir, tablo çizgileri silinir, hücre büyütülüp kendi eşiğiyle siyah-beyaza çevrilir. Bir sayfanın hücreleri aralarında boşlukla alt alta dizilip tek Tesseract (Türkçe) çağrısıyla okunur.
   - Okunan metin, [`soru_metinleri.json`](olcek/soru_metinleri.json)'daki 26 basılı soru metniyle karşılaştırılır. Karşılaştırma büyük/küçük harf, Türkçe karakter ve noktalamaya duyarsızdır.
   - **Doğrulandı:** Atanan soruya benzerlik ≥ 0,85, en iyi eşleşme atanan soru ve ikinci en iyiden en az 0,05 önde. 9. ve 11. soru gibi çok benzer sorular (normalleştirilmiş metinde 0,93) için fark şartı gerekli.
   - **Çelişki:** Metin kesin olarak atanan soruların dışında bir soruyu gösteriyor. Hizalama o sayfada kaymış olabilir; sayfanın bütün satırları `soru_metni_celiskisi` ile incelemeye gider.
   - **Doğrulanamadı:** Metin hiçbir soruya yeterince benzemiyor; yalnızca o satır `soru_metni_dogrulanamadi` ile incelemeye gider.
   - Bölünen 16. sorunun iki parçasının metni birleştirilip doğrulanır. Birleşen satırlar (eksik çizgi) zaten incelemeye gider; metinleri ilgili soruların birleşimiyle karşılaştırılır.
   - Satır kaydığında metinle yeniden konumlanma henüz yok; çelişkide sayfa incelemeye gönderilir.
9. **Eksik sayfa:** Görünen sayfa, şablondaki kendi soru aralığına hizalanır (ör. sayfa 1 için 1–15). Aralık bulunan satır sayısından çıkarılmaz; böylece aynı sayfadaki eksik bir çizgi son soruyu "görüntü eksik" yapmaz. Yerleşim aralıkla eşleşmezse o aralık `yerlesim_belirsiz` ile incelemeye gider.

### Ölçümde neler kontrol ediliyor

- Her senaryonun `beklenen.json`'daki özel beklentileri: incelemeye gidecek alanlar, görüntü eksik alanlar, bölünen satır, sayfa sırası.
- **Kimlik kümesi:** `OLCEK_01`–`OLCEK_26` alanlarının her biri tam bir kez kayıtlı olmalı.
- **Zorunlu doğru okuma:** İnceleme, görüntü eksik ya da "doğru okunursa kabul edilebilir" listelerinde olmayan her referans alanı, doğru değer ve durumla otomatik kabul edilmeli. Hiç okumayan ya da alan kodunu değiştiren bir çıktı bu kontrolde başarısız olur.
- **Otomatik kabullerde hata:** Otomatik kabul edilen hiçbir alanın değeri referanstan farklı olmamalı.
- **Güvenli varsayılan:** Çok sayfalı her girdi gruplama bilgisi verilmeden de okunur. Hiçbiri tek form olarak birleştirilmemeli ve hiçbir alan otomatik kabul edilmemeli.
- **Sentetik fotoğraflar** (`fotograf_uret.py`): Pilot PDF'leri (bölünen satır hariç) dört profilde "fotoğraflanır": düz, açılı (perspektif), gölgeli (eğimli ışık ve gölge), ters tutulmuş. Her profil döndürme, ölçek değişimi, bulanıklık, gürültü ve JPEG sıkıştırma da içerir. Görüntüler geçici klasöre yazılır, depoya eklenmez.
  - Her fotoğraf senaryosunda PDF senaryosunun bütün kontrolleri aynen geçerli.
  - **Hizalama hatası:** Üretici gerçek dönüşümü bildiği için hata piksel olarak ölçülür. Sayfanın basılı bölgesinde en fazla 4 piksel olmalı.
  - **Sayfa sınırı:** Şablonun kendi sayfaları kenar payı olmadan (tam kadraj) ve yalnız boş kenar payı kırpılmış fotoğraflar okunmalı. Basılı tablosu kırpılmış fotoğraf ve formsuz kâğıt fotoğrafı okunmamalı.
  - **Kıvrık kâğıt:** 3 ve 8 piksel kıvrımla beşer deneme. Yanlış otomatik kabul olmamalı; 8 piksel kıvrım yakalanmalı.
- **Soru metni:** Her senaryoda çelişki olmamalı. Rapordaki son sütun doğrulanan / çelişki / doğrulanamayan satır sayısıdır. Sekiz PDF senaryosunda okunan 156 satırın hepsi doğrulanır; satır değişimi senaryosu bunlara ayrıca 24 doğrulanan satır ve 2 çelişki ekler.
  - PDF senaryolarında her satır doğrulanmalı.
  - Fotoğraf senaryolarında yalnızca `soru_metni_dogrulanamadi` ile incelemeye giden bir satır, zorunlu doğru okuma kontrolünden muaftır. Bu güvenli bir sonuçtur (yanlış kabul değil, otomasyon kaybı). Ancak form başına en fazla 2 olabilir. Bu sınır yalnızca sentetik kümedeki gerilemeyi yakalamak için konmuş bir regresyon ölçütüdür; gerçek fotoğraflar için hedef değildir.
- **Satır değişimi:** Aynı yükseklikteki 1. ve 4. soru satırları işaretleriyle yer değiştirmiş bir sayfa ölçüm sırasında üretilir. Satır yükseklikleri değişmediği için hizalama bunu göremez. OCR olmadan iki yanıt yanlış soruya otomatik kabul ediliyor; doğrulamayla çelişki yakalanmalı ve iki soru da incelemeye gitmeli. `--ocrsuz` ile bu senaryo atlanır.
- **Fotoğraftan şablon hazırlama:** İki baskı denenir: `temiz.pdf` ve `fotograf_uret.farkli_baski` ile sütunları kaydırılmış, satır aralıkları doğrusal olmayan biçimde değişmiş bir baskı. Farklı baskı varsayılan geometriyle okunamamalı.
  - Her baskının fotoğrafından `sablon_hazirla` ile şablon hazırlanır; 2. sayfa ters çekilmiştir.
  - Altı çekim koşulu: düz, daraltılmış kadraj (kâğıt köşeleri görünmez), açık zemin, açık zemin ve daraltılmış kadraj, güçlü perspektif ve daraltılmış kadraj, elle verilen köşeler.
  - Her koşulda aynı baskının açılı ve gölgeli fotoğrafları bu şablonla okunur. Yanlış otomatik kabul olmamalı ve hiçbir alan yerleşim kaynaklı incelemeye gitmemeli (satır sınırı, yerleşim, kıvrım, eksik sayfa). İşaret eşiğine takılan alanlar (#50) ayrıca sayılır.
  - Soru metni doğrulaması açıkken `soru_metni_celiskisi` de yerleşim kaynaklı sayılır; yalnız OCR yüzünden incelemeye giden satırlar (`soru_metni_dogrulanamadi`) ayrıca raporlanır.
- **Taranmış şablon:** `fotograf_uret.tara`, #53'teki iki tarayıcı profilini taklit eder (300 dpi, ±0,7°, 1,5–2 mm kayma, JPEG 85; 200 dpi, ±1,25°, 2–3 mm, JPEG 60; sayfalar ters yönde). Temiz ve farklı baskının bir profildeki taraması doğrudan şablon olarak verilir; aynı baskının iki profildeki taramaları bu şablonla okunur. `temiz.pdf` şablonuyla temiz baskının taramaları da okunur. Yanlış otomatik kabul olmamalı, yerleşim kaynaklı inceleme olmamalı.
- **Sütun sınırı bulunamayan sayfa:** `temiz.pdf`'te 2. ile 3. seçenek arasındaki çizgi 1. sayfada, 2. sayfada ve ikisinde birden silinir. O sayfanın bütün soruları `sutun_siniri_bulunamadi` ile incelemeye gitmeli, yanlış otomatik kabul olmamalı. Soru metni doğrulaması açıkken de bu kontrol geçerli.
- **Ölçek satırı bulunamayan sayfa:** `temiz.pdf`'in 2. sayfasında ölçek tablosunun yatay çizgileri silinir. 2. sayfanın soruları otomatik kabul edilmemeli, yanlış otomatik kabul olmamalı.
- **Hücre içindeki ve kenara yakın ince kalem izi:** `temiz.pdf`'te boş `OLCEK_03`'e üç kısa yatay kalem parçası çizilir (PR #48 incelemesindeki ve karar 0002'deki örnekler): 1. şıkta hücre ortasında ve üst kenardan 9, 12, 15 piksel içeride; 1. ve 2. şıkta kenardan 5 ve 9 piksel; 1–4. şıkta kenardan 9 piksel (yalnız hizalamalı). Alan `boş` ya da yanlış şık olarak otomatik kabul edilmemeli.
- **Gerçek taramalar** (`tarama-2026-11-30/`, #35; fotoğraf ölçümüyle birlikte çalışır): Ters taranmış boş formdan `sablon_hazirla` ile şablon hazırlanmalı. `form-01`–`form-06`'nın her sayfası hizalanmalı, yerleşim kaynaklı inceleme olmamalı. Boş `form-01`'in 26 alanı `boş` otomatik kabul edilmeli. Her satırı işaretli `form-02`'de hiçbir alan `boş` otomatik kabul edilmemeli.
- `bolunen-satir.pdf`, Word–PDF dönüşümünden çıkan farklı bir sayfa düzeni; basılı formun fotoğrafı bu düzende olmadığı için fotoğraf ölçümüne alınmaz.

### Sınırlar

- **Fiziksel baskı yalnız taramayla denendi:** Şablon hazırlama, hizalama ve okuma #35'teki toplu tarayıcı taramalarıyla doğrulandı. Gerçek baskının fotoğrafı henüz denenmedi. Tablo çizgisi yolu, tablonun dış çerçevesinin dört kenarının da fotoğrafta göründüğünü varsayar. Görünmüyorsa köşeler elle verilmeli ya da düz bir tarama kullanılmalı.
- **Sentetik fotoğraf gerçek fotoğraf değildir:** Geometri ve ışık bozulmaları programatik. Gerçek kalem işaretleri, el yazısı, mercek bozulması, odak kayması ve parlama ile [elle doldurma planındaki](../docs/arastirma/pilot-ornekleri/elle-doldurma-plani.md) fotoğraflarla yeniden ölçülmeli. Hizalama eşikleri (120 tutarlı eşleşme, 1,5 kat skor farkı, 4 piksel çizgi sapması) bu sentetik kümede seçildi.
- **Kâğıt kıvrımı düzeltilmiyor:** Kıvrık sayfa yakalanıp incelemeye gönderiliyor, düzeltilmiyor. 3 piksel kıvrım genellikle okunuyor, daha fazlası incelemeye gidiyor. Gerçek fotoğraflarda inceleme oranı yüksek çıkarsa parçalı (yerel) hizalama ya da C yöntemi (köşe işaretleri) değerlendirilebilir.
- **Eşikler:** 150 dpi temiz sentetik örneklerde ayarlandı. Gerçek kalem işaretleri, silgi izi ve tarama gürültüsüyle yeniden ayarlanmalı.
- **Soru metinleri** `temiz.pdf`'ten OCR ile çıkarılıp görüntüyle karşılaştırılarak elle düzeltildi. Kurumdan gelen Word kaynağıyla karşılaştırılmalı. Benzerlik eşikleri (0,85 ve 0,05) sentetik kümede seçildi.
- **Kapsam:** Üst bilgi ve açık uçlu alanlar `olcek/` kapsamında değil, aşağıdaki `elyazisi/` modülünde ele alınır.

## Sözleşme okuyucu (`sozlesme/`)

[Karar 0003](../docs/kararlar/0003-soru-turu-kutuphanesi.md)'ün okuyucu tarafı (#68). Okuyucu formu yalnızca geometri sözleşmesinden ([`aday-form-geometri.json`](../docs/arastirma/pilot-ornekleri/aday-form/aday-form-geometri.json) veya [#67](https://github.com/yusufduman78/anket-tarama/issues/67) v2 sözleşmeleri) ve o sözleşmeyle üretilmiş boş baskıdan tanır. Tablo çizgisi aramaz. `olcek`, `evet_hayir`, `tek_secim`, `coklu_secim` ve `kutucuklu_sayi` türlerini okur; mevcut form okuyucusu (`olcek/`) değişmeden kalır.

```
python -m prototip.sozlesme.olc docs/arastirma/pilot-ornekleri
```

Yaklaşık 10 saniye sürer. Bir kontrol başarısız olursa çıkış kodu 1 olur.

### Nasıl çalışır

1. **Sayfa:**
   - 4 köşe karesi bulunur.
   - Dört köşe beklenen dikdörtgeni oluşturmalı: kenar ölçekleri birbirinden en çok %3 ayrılabilir, sayfa ölçeği 0,90–1,10 arasında kalmalı. Böylece yanlış kare seçimi ya da kıvrık kâğıt yakalanır.
   - Sayfa tek bir perspektif dönüşümüyle 300 dpi şablon boyutuna düzleştirilir.
   - 16 bitlik optik kod, ışık dengelemesinden önceki düz görüntüden okunur. Şunların hepsi tutmalı: başlangıç ve bitiş bitleri, parite, şablon kodu ve sözleşmedeki sayfa kodu.
   - Kod eşiği sayfanın kendi bitlerinden hesaplanır: dolu ve boş bit ortalamalarının ortası, en az 60 gri düzeyi karşıtlıkla. Gerçek baskıda kod kareleri yarım ton gri basılıyor; sabit eşik bu sayfaların hiçbirini tanımıyordu (#68).
   - 180° ters tarama, ters köşe eşlemesinde kodun tutmasıyla anlaşılır ve düzeltilir.
2. **Kutu başına yerel eşleme:** Her kutunun basılı çerçevesi şablonla ±1 mm içinde yeniden eşlenir. Eşlemede yalnız çerçeve çevresindeki şerit kullanılır; kutu içindeki büyük işaret eşlemeyi kendine çekmez. Gerçek besleyicili taramada sayfa boyunca kayma 7 piksele kadar çıktı. Bu eşleme olmadan kutu kenarı ölçüme sızıyor ve doğru satırlar gereksiz yere incelemeye gidiyordu. Çerçeve eşleşmezse ya da kayma arama sınırına dayanırsa satır `yerel_hizalama_belirsiz` ile incelemeye gider.
3. **İşaret:** Kutunun 0,6 mm içinde, şablondan farklı koyu piksellerin oranı ölçülür. `aday-form/karsilastir.py`'deki #53/#59 eşikleri kullanılır: %3,5 ve üstü işaretli, %1,5–3,5 belirsiz.
4. **İz denetimi:** İşaret sayılmayan bir kutuda küçük ama koyu bir iz (en az 0,04 mm², en koyu pikselde şablon farkı en az 150) varsa satır otomatik kabul edilmez, `kutuda_iz` ile incelemeye gider. Gerçek taramadaki kalem noktaları 9–24 piksel ve fark 240–244 çıktı. Toz ve lekeler ise 3–8 piksel ve çoğunlukla fark ≤ 100.
   - **Silik iz:** Hiç işaret bulunmayan alan `boş` sayılmadan önce kutularda bastırmadan çizilmiş iz aranır (`_silik_iz_var`). Şablon farkı 2 piksellik Gauss ile yumuşatılır; 10 düzeyin üstünde, en az 0,6 mm² ve 1,4 mm uzanan iz varsa alan `belirsiz_isaret` ile incelemeye gider. 1 ve 9 Aralık taramalarında başka şıkkı işaretli satırların 760 boş kutusunda en büyük leke 0,36 mm² ve 0,85 mm; daha önce boş kabul edilen silik çarpı (nüsha 07, soru 17) 1,15 mm² ve 2,29 mm.
5. **Kutu içi yazı / tek iz denetimi (`tek_iz_degil`):** Seçili kutuda morfolojik kapanış (5×5 elips) sonrasında 0,04 mm² üstü birden fazla parça varsa ve baskı maskeli kutu çevresindeki mürekkep genişliği 5,5 mm içinde kalıyorsa satır incelemeye gider. Böylece kutu içine yazılan kısa kelimeler (ör. "evet") otomatik kabul edilmez; çerçevesi kayık büyük çarpıların kolları ise bu denetime takılmaz.
6. **Koridor taşması (`koridor_tasma`):** Tek seçim veya boş aday satırlarında, satırın ortanca kaymasıyla hizalanmış şablon baskısı maskesi (`< 230` gri düzeyi, 11×11 genişletme) düşülür; seçili kutunun ±2,0 mm dışındaki koridorda ve seçili olmayan kutuların yerel çerçeve şeridi dışında kalan alanda 0,25 mm² üstü bileşenlerin toplamı 0,70 mm² ve üstündeyse satır incelemeye gider. Böylece iki kutu arasına çizilen ya da kutular arası koridora taşan işaretler yakalanır; kutu çerçevesinden hafifçe (~1–1,5 mm) taşan normal çarpılar korunur.
7. **Karar (`TUR_OKUYUCULARI`):**
   - `olcek`, `evet_hayir`, `tek_secim`: tek işaret `tek seçim` otomatik kabul, işaret yoksa `boş` otomatik kabul, birden çok işaret `coklu_isaret` ile incelemeye.
   - `coklu_secim`: temiz sıfır (`boş`), tek (`tek seçim`) veya birden çok (`çoklu`, `";"` ayrılmış) işaret otomatik kabul; belirsiz oran, kutuda iz, tek iz olmayan yazı ya da koridor taşması incelemeye.
   - `kutucuklu_sayi`: tüm hanelerde temiz tek rakam varsa `dolu` (baştaki sıfır korunur) otomatik kabul, tümü boşsa `boş` otomatik kabul; bir hanede birden çok işaret (`coklu_isaret`), yarım doldurulmuş sayı (`eksik_hane`) ya da öteki emniyet ihlalleri incelemeye.

**Form düzeyi:** Hizalanamayan sayfa, okunamayan kod, tekrarlanan sayfa ya da gruplama bilgisi olmayan çok sayfalı girdi formu incelemeye gönderir. Eksik sayfanın satırları `görüntü eksik` ve `eksik_sayfa` ile incelemeye gider. Çıktı kayıtları `olcek/` ile aynı biçimdedir: `alan_kodu`, `durum`, `deger`, `inceleme_karari`, `inceleme_gerekcesi`. Ek olarak şu alanlar yazılır:
- `doluluk`: kutuların oranları;
- `iz`: iz bulunan şıklar;
- `kayma_px`: kutuların yerel kayması;
- `koridor_mm2`: aday satırlarda koridorda ölçülen şablon dışı alan (mm²).

Soru türleri `TUR_OKUYUCULARI` sözlüğünden seçilir; tür alanı olmayan eski satırlar `olcek` sayılır.

### Ölçümde neler kontrol ediliyor

| Bölüm | Ne ölçülüyor |
|---|---|
| Doldurulmuş formlar | `aday-form-sentetik.pdf` (PILOT-A) ve `aday-form-zor.pdf` dört koşulda okunur: düz, #53 tarama taklidinin 300 dpi ve 200 dpi profilleri, alt kenarda %1,2 doğrusal olmayan dikey esneme. Yanlış otomatik kabul ve yerel hizalama kaynaklı inceleme olmamalı. Çoklu satırlar incelemeye gitmeli (`aday-form-zor.pdf` içinde ±3,5 mm kaydırılmış büyük çarpılardan `OLCEK_08`, `OLCEK_10`, `OLCEK_20` koridor taşması nedeniyle incelemeye ayrılır). |
| Sayfa düzeni | Ters sıra, 180° ters tarama, yarım ton ve düz gri basılmış optik kod, eksik 2. sayfa, tekrarlanan sayfa, gruplama bilgisi olmayan girdi. |
| Reddedilen sayfalar | Boş kâğıt, bozuk optik kod, köşeleri dikdörtgen olmayan sayfa okunmamalı. |
| İz denetimi | Boş baskıya çizilen 0,3 mm'lik koyu noktalar (ortada, kenara yakın, işaretli satırda, sayfa 2'de) `kutuda_iz` ile, 0,5 mm'lik nokta herhangi bir gerekçeyle incelemeye gitmeli. 0,25 mm'lik açık gri toz boş ya da tek seçim kararını değiştirmemeli. Bu bölüm üç koşulda çalışır. |
| Emniyet denetimleri | Kutu içi `"evet"` yazısı `tek_iz_degil`, kutudan koridora taşan ya da iki kutu arasına çizilen işaret `koridor_tasma` ile incelemeye gitmeli; çerçeveden ~1,2 mm taşan büyük normal çarpı `tek seçim` otomatik kabul edilmeli. Üç koşulda çalışır. |
| Yeni soru türleri | `turler-ornek-sentetik.pdf` içindeki 10 kutulu alan (`olcek`, `evet_hayir`, `tek_secim`, `coklu_secim`, `kutucuklu_sayi`) dört koşulda 10/10 otomatik kabul edilmeli; çift işaretli `evet_hayir`, dikey koridora taşan `tek_secim`, izli `coklu_secim`, tek hanesi boş `kutucuklu_sayi` (`eksik_hane`) ve çift rakamlı hane üç koşulda incelemeye gitmeli. |

Testler: `python -m unittest tests.test_sozlesme`.

### Sınırlar

- **Gerçek tarama:** `aday-v1` (ölçek satırları) yalnızca 3 formla (bir yazıcı, bir tarayıcı, 78 satır) denendi; taramalar depoya girmez:
  - açık işaretlerde yanlış otomatik kabul yok;
  - `form-01` 25/26 otomatik kabul (1 satır `tek_iz_degil`), `form-02` 26/26 otomatik kabul, `form-03` 17/26 otomatik kabul ve 9 inceleme (silik iz 1, çoklu 3, kutuda iz 3, `tek_iz_degil` 1, `koridor_tasma` 1);
  - `form-03` içindeki 05, 07, 19, 20, 21 ve 22. satırlarda dolduranın niyeti henüz cevap anahtarıyla doğrulanmadı.
  - `evet_hayir`, `tek_secim`, `coklu_secim` ve `kutucuklu_sayi` türleri şimdilik sentetik tarama profilleriyle sınandı; fiziksel baskısı henüz taranmadı.
- **Eşikler:** Sentetik kümede ve aynı 3 gerçek taramaya bakılarak seçildi; kör test (0002) henüz yapılmadı.
- **Kapsam:** Üst bilgi (`kisa_yazi`) ve açık uçlu (`acik_uclu`) metin alanları bu modülde değil `elyazisi/` modülünde okunur.

## El yazısı okuyucu (`elyazisi/`)

[Türkçe el yazısı araştırması](../docs/arastirma/turkce-el-yazisi-tanima.md) (#3), [model ölçüm raporu](../docs/arastirma/el-yazisi-model-olcumu.md) (#74), [çıktı biçimi](../docs/arastirma/cikti-bicimi.md) (#17) ve [veri işleme ortamı](../docs/arastirma/veri-isleme-ortami.md) (#19) notlarına uygun olarak Sayfa 1'deki 4 üst kısa alanı (`UST_BOLUM`, `UST_PROGRAM`, `UST_UYRUK`, `UST_CINSIYET`) ve Sayfa 2'deki 5 açık uçlu yanıt alanını (`ACIK_01`–`ACIK_05`) kırpar ve yerel bir motorla okur.

```
# Motorsuz: yalnızca alan kırpma, boş kutu ön filtresi ve #15/#17 güvenlik kontrolleri
python -m prototip.elyazisi.olc docs/arastirma/pilot-ornekleri

# Gerçek taramalarda (#35) ve aday-v1 sözleşmesinde (#67) yerel ve hibrit modellerin kıyaslanması
python -m prototip.elyazisi.kiyasla --hedef hepsi --motor kirpma --motor ollama:qwen3.5:4b --motor "hibrit:ollama:qwen3.5:4b+ollama:hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0" --son-duzeltme

# Yerel Ollama VLM ile (yalnızca localhost/127.0.0.1 kabul edilir)
python -m prototip.elyazisi.olc docs/arastirma/pilot-ornekleri --motor ollama --model qwen3.5:4b

# Yerel Tesseract CLI ile (sentetik/basılı baseline)
python -m prototip.elyazisi.olc docs/arastirma/pilot-ornekleri --motor tesseract
```

### Nasıl çalışır

1. **Üç kırpma yolu (`kirpici.py`):**
   - `kirp()`: 150 dpi mevcut form PDF/görüntülerinde tablo çizgilerinden Sayfa 1'deki 4 üst bilgi satırını (basılı etiket payı çıkarılarak) ve Sayfa 2'deki 5 açık uçlu yanıt kutusunu kırpar. İki sayfa arasında kayma olsa da (`bolunen-satir.pdf`) açık uçlu tablo sol dış çerçevenin ikinci parçasından dinamik olarak bulunur.
   - `kirp_hizali()` / `oku(..., sablon=..., hizalayici=...)`: Gerçek toplu taramaları (`#35`) `#48` `Hizalayici` ile boş şablona hizalar; şablon üzerinde satır bazlı etiket sonu sütununu bularak üst bilgi ve açık uçlu kutuları taşma payıyla keser (`tarama-2026-11-30/` içinde 54/54 kutu).
   - `kirp_sozlesme()` / `oku_sozlesme(...)`: `geometri.json` v2 sözleşmeli yeni şablonda (`#67`, `aday-v1`) `kisa_yazi` ve `acik_uclu` alanlarını 300 dpi köşe/optik-kod hizalamasıyla ve şablon farkı boş kontrolüyle kırpar (18/18 kutu).
2. **Boş kutu ön filtresi ve zayıf iz koruması:** Koyu piksel sayısı ve oranı eşik altında kalan (veya hizalı yollarda şablondan anlamlı koyu fark üretmeyen) kutular VLM/OCR motoruna gönderilmeden `boş` olarak işaretlenir; tarama gürültüsünü aşan ancak boş eşiği altında kalan silik izler (`supheli_iz`) otomatik `boş` kabul edilmek yerine `supheli_zayif_iz` ile incelemeye gönderilir.
3. **Ön işleme ve yerel/hibrit motorlar (`motor.py`, #81):** `OllamaMotoru` varsayılan olarak sıkı mürekkep kırpması + gamma/kontrast güçlendirme + 2x–3x büyütme (`on_isle_el_yazisi`), yalnızca kısa alanlarda alan bağlamı, opsiyonel 2. katman muhafazakâr Türkçe öneri (`son_duzeltme`) ve `done_reason == "length"` kesilme uyarısı (`yanit_kesildi`) uygular; `vlm_metin_temizle()` kod bloğu, `<figure/>` ve yönerge yankılarını temizler. `HibritMetinMotoru` kısa alanlar ve açık uçlu yanıtlar için ayrı yerel modelleri yönlendirebilir.
4. **İnsan incelemesi:** Ollama ve Tesseract adaptörleri güven puanı üretmediğinden dolu alanların ham metni ve varsa sözlük/2. katman önerisi (`norm_deger`, `ham_deger` değişmeden) incelemeye gider. İnceleme bekleyen metin kesinleşmiş değer olarak işlenmez.
5. **Ölçüm (`olc.py` ve `kiyasla.py`):** `olc.py`, `beklenen.json` üzerindeki 9 metin alanını `#4` kurallarıyla ve `#15` güvenli sayfa gruplamasıyla doğrular. `kiyasla.py` ise `tarama-2026-11-30` ve `aday-v1` üzerinde yerel ve `hibrit:...` motorları CER, WER, kısa alan tam/öneri eşleşmesi, boş kutu doğruluğu ve 200 form tahmini süresi açısından kıyaslar.

### Sınırlar

- **El yazısı doğruluğu:** Gerçek taramalarda (`tarama-2026-11-30/`, `#81`) `on_isle_el_yazisi` + kısa alan bağlamı + `HibritMetinMotoru` (`qwen3.5:4b` kısa + `MoganOCR-TR-1.5` açık uçlu) ile açık uçlu hata `%26.6`'dan **`%12.3` CER**'e, kısa alan eşleşmesi ise `3/20`'den **`9/20` (`öneri: 12/20`)** düzeyine çıktı. Buna karşın el yazısı alanlarında otomatik kabul kapalı kalmalı, çıktılar `#18` insan incelemesinde taslak olarak kullanılmalıdır.
- **Kapsam ve gerçek fotoğraf:** Hizalı gerçek tarama (`#35`) ve `aday-v1` v2 sözleşme (`#67`) yolları bağlandı; gerçek cep telefonu fotoğrafı ve 2. sürüm soru türlerinin birleşik inceleme akışına tam bağlanması (`#69` / `#77`) ayrıca ilerler.
- **Tesseract ve kurum donanımı:** 4 GB VRAM tepe kullanımı ile `tesseract` (`tur`) karşılaştırması henüz kurum bilgisayarında ölçülmemiştir; ayrıntılar için [model ölçüm raporuna](../docs/arastirma/el-yazisi-model-olcumu.md) bakın.

## Şablon Stüdyosu arka planı (`sablon/`)

[#76](https://github.com/yusufduman78/anket-tarama/issues/76)'daki Şablon Stüdyosu ekranının arka planı. Form tanımını denetler, önizler ve kaydeder. Baskı PDF'ini ve `geometri.json`'ı [#67'deki üretici](../docs/arastirma/pilot-ornekleri/aday-form/README.md) yapar; burada çizim kodu yoktur.

```
python -m prototip.sablon.studyo --tanim docs/arastirma/pilot-ornekleri/aday-form/aday-form-tanim.json --onizle onizleme-cikti
python -m prototip.sablon.studyo --tanim yeni-form.json --kaydet kayitli-sablonlar
```

| İşlev | Ne yapar |
|---|---|
| `soru_turleri()` | 7 soru türü, tanımdaki yerleri ve yanıtlarının şimdilik otomatik okunup okunmadığı |
| `yerlesik_tanimlar()` | Başlangıç olarak açılabilecek hazır tanımlar (`aday-v1`, `turler-ornek-v1`) |
| `bos_sablon_kodu(kok)` | Yeni form için kullanılmayan en küçük şablon kodu (en çok 63) |
| `tanimi_denetle(tanim)` | Form üretmeden bulunabilen bütün hatalar |
| `onizle(tanim, klasor, kok)` | PDF, sözleşme ve `sayfa-N.png` (110 dpi); alan konumları 0–1 oranında. Yaklaşık 0,3–0,5 saniye |
| `kaydet(tanim, kok)` | Formu `kok/<sablon_surumu>/` altına yazar; sorun varsa hiçbir şey yazmaz |

Her sorun `yol` (ör. `ek_sorular/2/secenekler/1`), `alan_kodu` ve `mesaj` taşır; ekran hatayı ilgili kutunun yanında gösterebilir.

**Engellenen hatalar:**
- **Aynı şablon kodu:** Okuyucu formu koddan tanır. Araya soru eklenmiş ama kodu `aday-v1` ile aynı kalan bir form eski sözleşmeyle okunduğunda yanıtlar bir alt soruya yazılıp otomatik kabul edildi. Bu yüzden farklı formlar kodu ve adı paylaşamaz.
- **Kaybolan yazı:** PDF kitaplığı kutusuna sığmayan metni hata vermeden basmaz. Üretilen PDF'in metni tanımla karşılaştırılır; basılmayan, sağdan taşan ya da üst üste binen yazı bildirilir. Yazı tipinde olmayan karakterler de yakalanır.
- **Okunamayan form:** Kaydetmeden önce boş ve her ölçek satırı işaretli form okuyucuya okutulur.
- **Kayıtlı formu değiştirmek:** Basılmış kâğıtlar o sözleşmeyle okunacağı için kayıtlı form değişmez. Değişiklik yeni ad ve kodla kaydedilir.

**Sınırlar:**
- Kod denetimi yalnız yerleşik şablonlara ve verilen `kok` klasörüne bakar. İki bilgisayar ayrı ayrı form kaydederse aynı kodu alabilir.
- Okuma sınaması temiz, sentetik işaretlerle yapılır; gerçek baskı ve tarayıcı denemesinin yerini tutmaz. Yalnız ölçek satırlarını kapsar, çünkü öteki türlerin okuyucusu yok.

## Birleşik okuyucu ve `#17`/`#18` çıktıları (`birlesik/`)

`olcek/` ve `elyazisi/` modüllerini değiştirmeden tek komutta birleştirir; 35 alanın tamamı için [çıktı biçimi](../docs/arastirma/cikti-bicimi.md) (`#17`) ve [insan incelemesi](../docs/arastirma/insan-incelemesi.md) (`#18`) dosyalarını üretir.

```
# Pilot klasöründeki tüm senaryoları okuyup #17 Katman A/B ve #18 inceleme kuyruğu üret
python -m prototip.birlesik.calistir docs/arastirma/pilot-ornekleri --cikti cikti_pilot

# Tek bir sentetik PDF üzerinde yerel Ollama motoruyla çalıştır
python -m prototip.birlesik.calistir --pdf docs/arastirma/pilot-ornekleri/temiz.pdf \
    --sablon docs/arastirma/pilot-ornekleri/temiz.pdf --gruplama doğrulanmış \
    --motor ollama --model qwen3.5:4b --cikti cikti_tek

# Sözleşmeli formda hibrit el yazısı motoru (kısa alan: qwen3.5:4b + açık uçlu: MoganOCR-TR-1.5) ile çalıştır
python -m prototip.birlesik.calistir --pdf docs/arastirma/pilot-ornekleri/aday-form/aday-form-sentetik.pdf \
    --geometri docs/arastirma/pilot-ornekleri/aday-form/aday-form-geometri.json \
    --sablon docs/arastirma/pilot-ornekleri/aday-form/aday-form-bos.pdf --gruplama doğrulanmış \
    --motor hibrit --son-duzeltme --cikti cikti_sozlesme
```

`--cikti` verildiğinde dört dosya yazılır:
- `katman_a.csv` (UTF-8 BOM, RFC 4180) ve `katman_a.jsonl`: Alan bazlı uzun tablo (16 standart `#17` sütunu).
- `katman_b.csv` (UTF-8 BOM): Form bazlı geniş analiz tablosu. Yalnızca `otomatik kabul` alanlarının `son_deger` verisini taşır; inceleme bekleyen ham çıktılar analiz tablosuna yazılmaz.
- `inceleme_kuyrugu.csv` (UTF-8 BOM): `#18` dört aşamalı öncelik sırasıyla (`1` sayfa/form, `2` ölçek, `3` kısa alan, `4` açık uçlu) sıralanmış inceleme listesi.

### Okuma önizleme verisi (`onizleme.py`)

[#76](https://github.com/yusufduman78/anket-tarama/issues/76)'daki Okuma Önizleme ekranının arka planı. Sözleşme okuyucusunun sonucunu, düzeltilmiş sayfa görüntüsünün üstüne çizilebilecek veriye çevirir. Kendisi karar vermez; kararlar `sozlesme/okuyucu.py`'den gelir.

```
python -m prototip.birlesik.onizleme --pdf docs/arastirma/pilot-ornekleri/aday-form/aday-form-sentetik.pdf --geometri docs/arastirma/pilot-ornekleri/aday-form/aday-form-geometri.json --sablon docs/arastirma/pilot-ornekleri/aday-form/aday-form-bos.pdf --gruplama doğrulanmış --cikti onizleme-cikti --ciz
```

Çıktı klasörüne `onizleme.json` ve taranan her sayfa için `sayfa-N.png` (en çok 200 dpi) yazılır. `--ciz` verilirse renkli katman çizilmiş `katman-N.png` de yazılır; arayüz olmadan gözle kontrol içindir.

| Alan | Anlamı |
|---|---|
| `form_okundu`, `inceleme_gerekcesi` | Form birleştirilip okundu mu; okunmadıysa nedeni |
| `eksik_sayfalar`, `gosterilemeyen_alanlar` | Hizalanmış görüntüsü olmayan form sayfaları ve üzerlerindeki alanlar |
| `ozet`, `esikler` | Renk başına alan sayısı; ekranda gösterilecek okuyucu eşikleri |
| `sayfalar[]` | Taranan sırayla `goruntu`, `genislik`, `yukseklik`, `hizalandi`, `gerekce`, `ters_cevrildi`, `alanlar` |
| `alanlar[].sinif` | `kabul` (yeşil), `inceleme` (sarı), `hata` (kırmızı: kutu hizalanamadı) |
| `alanlar[].kutular[]` | `secenek`, `etiket`, `konum`, `doluluk`, `secili`, `durum` (`isaretli`, `belirsiz`, `iz`, `bos`; ölçülmediyse `null`) |

- **Konumlar** sayfa genişliğinin ve yüksekliğinin oranıdır (0–1). Kutu konumuna okuyucunun ölçtüğü yerel kayma eklenir.
- **Hizalanamayan sayfa** ham görüntüsüyle, `hizalandi: false` ve alansız gelir; ekran sayfayı kırmızı göstermelidir.
- **Form okunmadıysa** (gruplama yok, sayfa tekrarı, hizalanamayan sayfa) hizalanan sayfaların alanları formun gerekçesiyle `inceleme` olur, hiçbiri yeşil görünmez.
- **El yazısı** sonuçları `onizleme_uret(..., ek_kayitlar=...)` ile eklenir. Ek kayıt, okuyucunun kendi okuduğu ölçek satırını değiştiremez.

Çıktı gerçek tarama görüntüsü içerir. Depoya eklemeyin, klasör eşitlemesi (OneDrive, iCloud) dışında tutun (#19).

## İnsan incelemesi arayüzü (`inceleme/`)

`birlesik/` çıktılarındaki inceleme kuyruğunu tamamen yerel (`127.0.0.1`) ve çevrimdışı bir tarayıcı ekranında operatöre sunar (`#18`, `#19`).

```
# Birleşik çıktıları ve kırpım PNG'lerini ürettikten sonra inceleme arayüzünü başlat
python -m prototip.inceleme.sunucu --cikti cikti_pilot --kirpim-klasoru kirpimlar
```

- **Güvenlik (`#19`):** Sunucu yalnızca `127.0.0.1` / `localhost` adreslerine bağlanır; görsel önizleme yalnızca `--cikti` ve `--kirpim-klasoru` içindeki dosyalarla sınırlıdır; arayüz haricî ağ isteği yapmaz.
- **Karar kaydı (`#18`, `#17`):** Operatör onay veya düzeltmelerinde `ham_deger` ve `guven_puani` değişmeden kalır; `duzelten_kullanici` ve UTC zaman damgası yazılır, `katman_a.jsonl`, `katman_a.csv`, `inceleme_kuyrugu.csv` ve kesinleşen `son_deger` verileriyle `katman_b.csv` anında güncellenir.
- **Klavye kısayolları:** Ölçek sorularında `1`–`5`, genel olarak `Enter` (Onayla), `B` (Boş), `C` (Çoklu), `O` (Okunaksız), `G` (Görüntü Eksik), `S` (Atla).
