# Prototipler

Bu klasör [#34](https://github.com/yusufduman78/anket-tarama/issues/34) kapsamındaki uçtan uca okuma prototipinin parçalarını tutar. Prototipler yalnızca sentetik örneklerle çalıştırılır. Gerçek doldurulmuş formlar için [veri işleme ortamı notundaki](../docs/arastirma/veri-isleme-ortami.md) kurallar geçerlidir: gerçek tarama, kırpım veya çıktı bu depoya eklenmez.

## Kurulum

Python 3.11 veya üstü gerekir.

```
pip install -r requirements.txt
```

## Ölçek okuyucu (`olcek/`)

[Karar kaydı 0001](../docs/kararlar/0001-olcek-hizalama-ve-hucre-bulma.md)'deki A yönteminin temel sürümü. Ölçek tablosundaki 26 sorunun işaretlerini okur, [sentetik pilot örnekleriyle](../docs/arastirma/pilot-ornekleri/README.md) karşılaştırır.

```
python -m prototip.olcek.olc docs/arastirma/pilot-ornekleri
```

Komut her senaryo için `beklenen.json`'daki kontrolleri çalıştırır ve Markdown rapor yazdırır. Bir kontrol başarısız olursa çıkış kodu 1 olur. `--json dosya.json` ayrıntılı alan kayıtlarını (durum, değer, inceleme kararı, hücre doluluk oranları) yazar.

### Nasıl çalışır

1. **Sayfa yapısı:** Her sayfada yatay ve dikey tablo çizgileri bulunur.
   - Ölçek başlığı, yalnızca seçenek sütunlarında görünen çizgiden tanınır.
   - Seçenek sütunları dikey çizgilerden çıkarılır.
   - Sayfa tipi şöyle belirlenir: üst bilgi satırları varsa sayfa 1, açık uçlu tablo varsa sayfa 2.
2. **Sayfa sırası ve eksik sayfa:** Sayfalar tipe göre sıralanır. Ters sıra kaydedilir. Eksik sayfanın soruları `görüntü eksik` olur.
3. **Bölünen satır:** Sayfa 1 tekrar eden bir başlıkla ve yarım bir satırla bitiyor, sayfa 2 de başlıksız başlıyorsa, iki parça tek soru olarak birleştirilir.
4. **Soruya bağlama:** Bulunan satırların yükseklikleri, şablondaki 26 sorunun beklenen yükseklikleriyle sırasıyla hizalanır.
   - Bir satır iki ya da üç şablon satırını kapsıyorsa çizgi eksik demektir; bu sorular `satir_siniri_dogrulanamadi` gerekçesiyle incelemeye gider.
   - Böylece eksik çizgiden sonraki sorular kaymaz.
5. **İşaret:** Her hücrede kenardan 8 piksel içeride koyu piksel oranı ölçülür.
   - `≥ 0,020`: işaretli; `0,008–0,020`: belirsiz.
   - Tek işaret `tek seçim`, birden fazlası `çoklu` (incelemeye), hiç işaret yoksa `boş` olur.
6. **Sayfa gruplaması:** Çok sayfalı bir girdi, sayfaların aynı nüshaya ait olduğu açıkça bildirilmedikçe (`sayfa_gruplamasi="doğrulanmış"`) birleştirilmez; form `belirsiz_eslesme` ile incelemeye gider. Ölçümde bu bilgi `beklenen.json`'daki `girdi_baglami`'ndan gelir; eksikse doğrulanmış sayılmaz.
7. **Eksik sayfa:** Görünen sayfa, şablondaki kendi soru aralığına hizalanır (ör. sayfa 1 için 1–15). Aralık bulunan satır sayısından çıkarılmaz; böylece aynı sayfadaki eksik bir çizgi son soruyu "görüntü eksik" yapmaz. Yerleşim aralıkla eşleşmezse o aralık `yerlesim_belirsiz` ile incelemeye gider.

### Ölçümde neler kontrol ediliyor

- Her senaryonun `beklenen.json`'daki özel beklentileri: incelemeye gidecek alanlar, görüntü eksik alanlar, bölünen satır, sayfa sırası.
- **Kimlik kümesi:** `OLCEK_01`–`OLCEK_26` alanlarının her biri tam bir kez kayıtlı olmalı.
- **Zorunlu doğru okuma:** İnceleme, görüntü eksik ya da "doğru okunursa kabul edilebilir" listelerinde olmayan her referans alanı, doğru değer ve durumla otomatik kabul edilmeli. Hiç okumayan ya da alan kodunu değiştiren bir çıktı bu kontrolde başarısız olur.
- **Otomatik kabullerde hata:** Otomatik kabul edilen hiçbir alanın değeri referanstan farklı olmamalı.
- **Güvenli varsayılan:** Çok sayfalı her girdi gruplama bilgisi verilmeden de okunur. Hiçbiri tek form olarak birleştirilmemeli ve hiçbir alan otomatik kabul edilmemeli.

### Sınırlar

- **Şablon kaynağı:** Şablon satır yükseklikleri şimdilik `temiz.pdf`'ten alınıyor. Pilotta boş formdan alınmalı.
- **Çözünürlük:** Görüntülerin aynı çözünürlükte olduğu varsayılıyor. Fotoğraf ve taramalar için hizalama (homografi) ve ölçek normalizasyonu henüz yok.
- **Eşikler:** 150 dpi temiz sentetik örneklerde ayarlandı. Gerçek kalem işaretleri, silgi izi ve tarama gürültüsüyle yeniden ayarlanmalı.
- **OCR yok:** Basılı soru metni okunmuyor. Soru metni doğrulaması (0001'deki "Soru satırını doğrulama") ikinci adımda eklenecek.
- **Kapsam:** Üst bilgi ve açık uçlu alanlar `olcek/` kapsamında değil, aşağıdaki `elyazisi/` modülünde ele alınır.

## El yazısı okuyucu (`elyazisi/`)

[Türkçe el yazısı araştırması](../docs/arastirma/turkce-el-yazisi-tanima.md) (#3), [çıktı biçimi](../docs/arastirma/cikti-bicimi.md) (#17) ve [veri işleme ortamı](../docs/arastirma/veri-isleme-ortami.md) (#19) notlarına uygun olarak Sayfa 1'deki 4 üst kısa alanı (`UST_BOLUM`, `UST_PROGRAM`, `UST_UYRUK`, `UST_CINSIYET`) ve Sayfa 2'deki 5 açık uçlu yanıt alanını (`ACIK_01`–`ACIK_05`) kırpar ve yerel bir motorla okur.

```
# Motorsuz: yalnızca alan kırpma, boş kutu ön filtresi ve #15/#17 güvenlik kontrolleri
python -m prototip.elyazisi.olc docs/arastirma/pilot-ornekleri

# Yerel Ollama VLM ile (yalnızca localhost/127.0.0.1 kabul edilir)
python -m prototip.elyazisi.olc docs/arastirma/pilot-ornekleri --motor ollama --model qwen2.5vl:3b

# Yerel Tesseract CLI ile (sentetik/basılı baseline)
python -m prototip.elyazisi.olc docs/arastirma/pilot-ornekleri --motor tesseract
```

### Nasıl çalışır

1. **Bölge kırpma (`kirpici.py`):** Tablo çizgilerinden Sayfa 1'deki 4 üst bilgi satırını (basılı etiket payı çıkarılarak) ve Sayfa 2'deki 5 açık uçlu yanıt kutusunu kırpar. İki sayfa arasında kayma olsa da (`bolunen-satir.pdf`) açık uçlu tablo sol dış çerçevenin ikinci parçasından dinamik olarak bulunur.
2. **Boş kutu ön filtresi:** Koyu piksel sayısı ve oranı eşik altında kalan kutular VLM/OCR motoruna gönderilmeden `boş` olarak işaretlenir; böylece boş kutularda halüsinasyon önlenir ve 4 GB VRAM'de süre kazanılır.
3. **Takılabilir yerel motorlar (`motor.py`):** `SadeceKirpmaMotoru` (varsayılan, dolu kutuları otomatik kabul etmez), yerel `OllamaMotoru` (`localhost` dışına istek atmayı reddeder, kırpımı en fazla 1024 px'e ölçekler) ve `TesseractMotoru` (CLI).
4. **İnsan incelemesi:** Ollama ve Tesseract adaptörleri güven puanı üretmediğinden dolu alanların ham metni ve varsa sözlük önerisi incelemeye gider. İnceleme bekleyen metin kesinleşmiş değer olarak işlenmez.
5. **Ölçüm (`olc.py`):** `beklenen.json` üzerindeki 9 metin alanını `#4` kurallarıyla ve `#15` güvenli sayfa gruplamasıyla doğrular. Ham metin kısa alanlarda tam eşleşme, açık uçlu alanlarda toplam düzenleme hatasının toplam referans grafem veya kelime sayısına bölünmesiyle ölçülür.

### Sınırlar

- **Çözünürlük ve fotoğraf hizalama:** `olcek/` ile aynı 150 dpi düz görüntü varsayımını paylaşır; gerçek fotoğraflar için hizalama (homografi) entegrasyonu PR #48 sonrasında bağlanacaktır.
- **Gerçek el yazısı ölçümü:** Programatik sentetik PDF'ler kırpma ve boru hattı doğrulaması sağlar; gerçek Türkçe el yazısı CER/WER değerleri elle doldurulmuş sentetik nüshalar (`#35`) ve yerel VLM ile ölçülecektir.

## Birleşik okuyucu ve `#17`/`#18` çıktıları (`birlesik/`)

`olcek/` ve `elyazisi/` modüllerini değiştirmeden tek komutta birleştirir; 35 alanın tamamı için [çıktı biçimi](../docs/arastirma/cikti-bicimi.md) (`#17`) ve [insan incelemesi](../docs/arastirma/insan-incelemesi.md) (`#18`) dosyalarını üretir.

```
# Pilot klasöründeki tüm senaryoları okuyup #17 Katman A/B ve #18 inceleme kuyruğu üret
python -m prototip.birlesik.calistir docs/arastirma/pilot-ornekleri --cikti cikti_pilot

# Tek bir sentetik PDF üzerinde yerel Ollama motoruyla çalıştır
python -m prototip.birlesik.calistir --pdf docs/arastirma/pilot-ornekleri/temiz.pdf \
    --sablon docs/arastirma/pilot-ornekleri/temiz.pdf --gruplama doğrulanmış \
    --motor ollama --model qwen2.5vl:3b --cikti cikti_tek
```

`--cikti` verildiğinde dört dosya yazılır:
- `katman_a.csv` (UTF-8 BOM, RFC 4180) ve `katman_a.jsonl`: Alan bazlı uzun tablo (16 standart `#17` sütunu).
- `katman_b.csv` (UTF-8 BOM): Form bazlı geniş analiz tablosu. Yalnızca `otomatik kabul` alanlarının `son_deger` verisini taşır; inceleme bekleyen ham çıktılar analiz tablosuna yazılmaz.
- `inceleme_kuyrugu.csv` (UTF-8 BOM): `#18` dört aşamalı öncelik sırasıyla (`1` sayfa/form, `2` ölçek, `3` kısa alan, `4` açık uçlu) sıralanmış inceleme listesi.

## İnsan incelemesi arayüzü (`inceleme/`)

`birlesik/` çıktılarındaki inceleme kuyruğunu tamamen yerel (`127.0.0.1`) ve çevrimdışı bir tarayıcı ekranında operatöre sunar (`#18`, `#19`).

```
# Birleşik çıktıları ve kırpım PNG'lerini ürettikten sonra inceleme arayüzünü başlat
python -m prototip.inceleme.sunucu --cikti cikti_pilot --kirpim-klasoru kirpimlar
```

- **Güvenlik (`#19`):** Sunucu yalnızca `127.0.0.1` / `localhost` adreslerine bağlanır; görsel önizleme yalnızca `--cikti` ve `--kirpim-klasoru` içindeki dosyalarla sınırlıdır; arayüz haricî ağ isteği yapmaz.
- **Karar kaydı (`#18`, `#17`):** Operatör onay veya düzeltmelerinde `ham_deger` ve `guven_puani` değişmeden kalır; `duzelten_kullanici` ve UTC zaman damgası yazılır, `katman_a.jsonl`, `katman_a.csv`, `inceleme_kuyrugu.csv` ve kesinleşen `son_deger` verileriyle `katman_b.csv` anında güncellenir.
- **Klavye kısayolları:** Ölçek sorularında `1`–`5`, genel olarak `Enter` (Onayla), `B` (Boş), `C` (Çoklu), `O` (Okunaksız), `G` (Görüntü Eksik), `S` (Atla).
