# El yazısı ölçüm kümesi

## İlgili issue ve tarih

2026-12-15 · [Karar 0004](../kararlar/0004-el-yazisi-yerel-model-secimi.md) · [El yazısı model ölçümü](el-yazisi-model-olcumu.md) · [Başarı ölçütleri #4](ornekler-ve-basari-olcutleri.md)

## Araştırma sorusu

El yazısı okumasında bir değişikliğin (model, istem, ön işleme, sözlük) gerçekten iyileştirme olup olmadığını nasıl güvenilir biçimde ölçeriz?

## Neden yeni bir küme

Bugünkü kümeler bir değişikliğin etkisini ayırt etmeye yetmiyor:

| Küme | Form | Kısa alan | Açık uçlu alan |
| --- | ---: | ---: | ---: |
| `tarama-2026-11-30` (eski form) | 6 | 20 | 25 |
| `tarama-2026-12-01` (kör test, `aday-v1`) | 3 | 12 | 15 (391 grafem) |

- **Kısa alan:** 12 alanda %60 doğruluğun %95 güven aralığı yaklaşık ±28 puandır. Bir yöntem 7/12'den 8/12'ye çıktığında iyileşme mi şans mı, bilinemez.
- **Ortam oynaması:** Aynı model ve ayarla yalnız Ollama sürümü değiştiğinde 30 Kasım kümesinde açık uçlu CER %12,3'ten %14,2'ye çıktı (karar 0004). Küme küçük olduğu için birkaç kelimedeki fark oranı büyük oynatıyor.
- **Yazan sayısı:** Kör kümede üç kişinin yazısı var. Model bir kişinin yazısında iyi, başka birininkinde kötü olabilir.
- **Kör kümeye bakıldı:** `tarama-2026-12-01` anahtarındaki değerler artık ayar seçerken görüldü (ör. Uyruk listesi bu değerler bilinerek yazıldı). Yeni bir değişikliği bu kümeyle doğrulamak kör test sayılmaz.

## Önerilen küme

**40 nüsha, 10 farklı yazan, her yazan 4 nüsha.** Yeni baskı (`aday-v2`) kullanılır; Cinsiyet bu baskıda işaretleme olduğu için el yazısı alanları 3 kısa (Bölümü, Programı, Uyruk) ve 5 açık uçludur.

- **Büyüklük:** 120 kısa alan ve boş bırakılanlar düşüldükten sonra yaklaşık 150 dolu açık uçlu alan. Kısa alanda güven aralığı ±9 puana iner; 10 puanlık bir fark görülebilir hâle gelir.
- **İkiye bölme (yazana göre):** 6 kişinin 24 nüshası **geliştirme**, 4 kişinin 16 nüshası **kör** kısımdır. Ayarlar yalnız geliştirme kısmına bakılarak seçilir. Kör kısma yalnız karar öncesi son doğrulamada bakılır. Bölmenin yazana göre yapılması, sonucun yeni bir el yazısında da geçerli olup olmadığını ölçer.

### Doldurma rehberi

Bilgiler kurgu olmalı; gerçek ad, numara veya kişisel bilgi yazılmaz. Her yazan kendi kalemini ve doğal yazısını kullanır. Dört nüshaya aşağıdaki çeşitlilik dağıtılır:

| Alan | Çeşitlilik |
| --- | --- |
| Uyruk | Ülke adı (Türkiye), sıfat (Nijeryalı, Suriyeli), kısa yazım (Türk, T.C.), tamamen büyük harf, bir nüshada yabancı bir ülke |
| Bölümü, Programı | Gerçekçi bölüm ve program adları; bir nüshada kısaltma (Bilg. Müh., YL) |
| Açık uçlu | Tek satır, 2–3 satır, tamamen büyük harf, bitişik el yazısı, ç/ğ/ı/İ/ö/ş/ü yoğun cümle, bir yerde üstü çizilerek düzeltilmiş kelime |
| Boş alan | Her nüshada 1–2 açık uçlu alan boş; bir nüshada bir kısa alan boş |
| Kalem | En az bir nüsha kurşun kalemle, biri tükenmez kalemle |

Ölçek soruları bu ölçümde kullanılmaz; doldurmak isteğe bağlıdır.

### Hazır doldurma paketi

Yukarıdaki dağılımı elle kurmak yerine paket üretilebilir. [#184](https://github.com/yusufduman78/anket-tarama/issues/184)

```powershell
.\.venv\Scripts\python.exe -m prototip.elyazisi.doldurma_paketi uret --hedef paket
```

Komut klasöre üç dosya yazar:

- `yazma-listesi.pdf`: Kişi başına bir sayfa. Hangi numaralı forma ne yazılacağını gösterir.
- `formlar.pdf`: Aynı sırada numaralanmış 40 nüsha (80 sayfa).
- `anahtar.json`: Cevap anahtarı. Listeden farklı yazılan yer taramadan önce ya da sonra burada düzeltilir.

Kişi sayısı `--yazan` ve `--kor` ile değişir (ör. 5 kişi için `--yazan 5 --kor 2`). Nüsha numaraları 5001'den başlar. Uygulamadan bu numaralar basıldıysa `--ilk-no` ile başka bir başlangıç verilir.

`--isaret` eklenirse her kişinin ilk nüshası için bir sayfa daha çıkar ve 26 ölçek satırına hangi işaretin (tik, X, daire, hafif kurşun, çift işaret, iptal, kutuya yazı …) konacağını söyler. Böylece aynı kâğıtlar [#50](https://github.com/yusufduman78/anket-tarama/issues/50) için de örnek olur. Sonuç, işaret türüne göre şöyle sayılır:

```powershell
.\.venv\Scripts\python.exe -m prototip.sozlesme.isaret_ornekleri paket\gelistirme
```

Dairenin geçerli seçim sayılıp sayılmayacağı kurumla netleşmedi ([#14](https://github.com/yusufduman78/anket-tarama/issues/14)). Anahtarda şimdilik geçerli seçimdir.

Bölüm ve program adları Bilişim ve Sağlık Bilimleri enstitülerinin listesinden gelir. Kişi başına bir nüshada listede olmayan bir bölüm vardır. Okuyucunun buna öneri vermemesi beklenir. Kör kısımdaki açık uçlu yanıtlar geliştirme kısmında geçmez.

Formlar tek PDF olarak, karışık sırada taranabilir:

```powershell
.\.venv\Scripts\python.exe -m prototip.elyazisi.doldurma_paketi bol --paket paket --tarama tarama.pdf
```

Sayfalar nüsha koduna göre ayrılır. `gelistirme/` ve `kor/` klasörleri yalnız o koşuda tamamlanan formlarla yazılır. Eksik, hiç taranmamış, yinelenmiş veya okunamayan formlar raporlanır ve komut 2 koduyla çıkar. Tam formlar yine işlenir. Anahtar veya tarama düzeltilince önceki ölçümü korumak için `--hedef ikinci-olcum` gibi yeni bir çıktı klasörü kullanın.

### Tarama

`tarama-2026-12-01` ile aynı koşul: 300 dpi, gri ton, otomatik belge besleyici. Her nüsha 2 sayfalık ayrı bir PDF olarak kaydedilir (`form-01.pdf`, `form-02.pdf` …). Tek seferde taranan çok nüshalı PDF'ler nüsha sınırından bölünür.

### Cevap anahtarı

Her alt klasörde bir `beklenen.json`. Metni formu dolduran kişi yazar; başka bir ekip üyesi taramayla karşılaştırıp doğrular.

```json
{
  "sablon_surumu": "aday-v2",
  "yazanlar": {"F-01": "Y1", "F-02": "Y1"},
  "dosyalar": {"F-01": "form-01.pdf", "F-02": "form-02.pdf"},
  "referans_formlar": {
    "F-01": {
      "UST_BOLUM": {"durum": "okunabilir", "deger": "Bilgisayar Mühendisliği"},
      "UST_PROGRAM": {"durum": "okunabilir", "deger": "YL"},
      "UST_UYRUK": {"durum": "okunabilir", "deger": "Nijeryalı", "norm": "Nijerya"},
      "ACIK_01": {"durum": "okunabilir", "deger": "Yapay zekâ\nVeri madenciliği"},
      "ACIK_02": {"durum": "boş", "deger": null}
    }
  }
}
```

- `deger`: kâğıtta yazan metin, harfi harfine. Satır sonları `\n` ile yazılır. Üstü çizili kelime yazılmaz.
- `norm` (isteğe bağlı, kısa alanlarda): yazılanın listedeki karşılığı. Öneriler buna göre puanlanır; yoksa `deger` kullanılır.
- `yazanlar`: kişi yerine kısa kod (Y1, Y2 …). Ölçüm aracı bunu okumaz; form bazlı sonuçları sonradan yazana göre ayırabilmek içindir.
- Listelenen her form için anahtar zorunludur; eksikse ölçüm başlamaz.

### Klasör düzeni

```
docs/arastirma/pilot-ornekleri/tarama-<tarih>-elyazisi/
  README.md          tarama koşulu, yazan sayısı, sapmalar
  gelistirme/        beklenen.json + form-01.pdf …
  kor/               beklenen.json + form-01.pdf …
```

### Ölçüm

```powershell
.\.venv\Scripts\python.exe -m prototip.elyazisi.kiyasla --klasor docs\arastirma\pilot-ornekleri\tarama-<tarih>-elyazisi\gelistirme --motor "hibrit:ollama:qwen3.5:4b+ollama:hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0" --kaydet
```

`--klasor` birden çok kez verilebilir. `--kaydet` Ollama sürümünü, model SHA-256 özetlerini ve commit'i her alanın çıktısıyla birlikte `docs/arastirma/olcum-ciktilari/` altına yazar.

Uygulamanın uyruk sözlüğüyle de ölçmek için aynı komutu `--uygulama-sozlugu` ile çalıştır. Sözlük varsayılan olarak kapalıdır. JSON'daki `uygulama_sozlugu` alanı kullanılan modu gösterir. Öneri doğruluğunu ölçerken `beklenen.json`'da uyruk önerisinin kanonik karşılığını `norm` olarak ver. Ham metin `deger` üzerinden puanlanır. [#160](https://github.com/yusufduman78/anket-tarama/issues/160)

**İki ölçüm yalnız aynı Ollama sürümü ve aynı model özetleriyle karşılaştırılır.** Sürüm değişirse önce eski ayar yeni sürümde yeniden ölçülür.

[#175](https://github.com/yusufduman78/anket-tarama/issues/175) için beyaz kenar deneyi aynı kısa alanları iki kez ölçer. İlk koşuda `--kisa-kenar-px 0`, ikinci koşuda `--kisa-kenar-px 120` kullanın. Açık uçlu görüntüler değişmez. Her koşuda aynı model, sözlük ve cevap anahtarı kullanılmalı. Çıktıda kenar payı, kısa alan CER’i, dolu kutuya boş OCR yanıtı ve motor hatası ayrı görünür. Ayarı geliştirme kümesinde seçin ve seçilen ayarı kör kümede bir kez doğrulayın.

## Belirsizlikler ve açık sorular

- **Depo açık (public):** Taramalar ve el yazıları herkese açık olur. Kurgu bilgiler kişisel veri içermez, ama yazanın el yazısı da yayımlanmış olur. Bunu istemeyen ekip üyesi katılmaz ya da küme depo dışında tutulur (`--klasor` her yolu kabul eder; o durumda yalnız ölçüm sonuçları depoya eklenir).
- **Yazan sayısı:** Ekip üç kişi. 10 farklı yazı için ekip dışından gönüllü gerekir; o kişilerin taramanın yayımlanmasına onayı alınmalıdır.
- **Kurum yazıları farklı olabilir:** Gerçek katılımcıların yazısı bu kümeden farklı olacaktır. Gerçek formlarla ölçüm, karar 0004'teki kurum doğrulama kapısında, kurum ortamında yapılır; o formlar depoya eklenmez.

## Karara etkisi

Karar 0004'ün "daha iyi bir model veya yöntem çıkarsa" koşulundaki yeni kör küme bu kümedir. Uyruk listesi, Türkçe düzeltmenin varsayılan açılması, satır satır okuma veya iki model uyuşması gibi değişiklikler önce geliştirme kısmında, sonra kör kısımda ölçülür.
