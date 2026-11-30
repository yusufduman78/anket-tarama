# Aday Anket Baskı Düzeni (`aday-v1`) ve Dinamik Şablon Üreticisi (`#16`)

Bu klasör, mevcut *Öğrenci Memnuniyet ve Katılım Anketi* formundaki tüm soruları ve seçenekleri koruyarak makineyle okumaya uygun tasarlanan aday baskı düzenini, dinamik şablon üretici servisini ve `#53` `tarama_taklidi.py` karşılaştırmalarını içerir.

## Dinamik Şablon Üretici Servisi Mimari İlkesi

Anket soruları, seçenek sayısı veya soru metni uzunlukları dönem içinde değişebilir. Sabit piksel koordinatlarına veya sabit 26 soruluk/2 sayfalık bir düzene bağlı kalmamak için aday tasarım **bildirimsel tanım dosyasından çalışan bir şablon üretici servisi** (`sablon_uret(tanim, hedef_pdf, geometri_json)`) olarak kurgulanmıştır:

```text
anket-tanimi.json  ──▶  sablon_uret()  ──▶  1) Baskıya hazır PDF (4 köşe karesi + 16-bit optik kod)
                                       ──▶  2) Okuyucu geometri sözleşmesi (geometri.json)
```

- İleride bir web veya masaüstü anket oluşturma arayüzü geliştirildiğinde kullanıcı soruları, üst bilgi alanlarını veya seçenek sayısını (`2..12`) değiştirip yenilerini eklediğinde aynı `sablon_uret` servisi çağrılarak **hem baskı PDF'si hem de okuyucunun kullanacağı koordinat sözleşmesi** bozulmadan eşzamanlı üretilebilir.
- Her satırın yüksekliği metnin kaç satıra sarıldığına göre gerçek yazı tipi ölçümüyle (`min 11,6 mm`, `\n` paragraf ve uzun kelime destekli) hesaplanır; soru sayısı `100` ve üzerine çıktığında numara sütunu genişliği dinamik büyür; sayfa altındaki güvenli alana (`y <= 276,0 mm`) sığmayan üst alanlar, ölçek satırları veya açık uçlu kutular otomatik olarak yeni sayfaya taşınır.
- Her sayfanın sağ üstündeki **16 bitlik optik kod** (`[1, 1] + 6-bit şablon kodu + 6-bit sayfa numarası + parite + [0]`) `1..63` şablon ve `1..63` sayfa (~1.000+ soru) aralığını `O(1)` sürede doğrudan çözer ve `180°` baş aşağı taramaları otomatik algılar.

## Klasör İçeriği

| Dosya | Açıklama |
| --- | --- |
| [aday-form-tanim.json](aday-form-tanim.json) | Mevcut formdaki 4 üst alan, 5 seçenek, 26 ölçek sorusu ve 5 açık uçlu soruyu içeren bildirimsel tanım dosyası. |
| [aday_form_uret.py](aday_form_uret.py) | `sablon_uret` servisi ve CLI aracı; tanım dosyasından boş PDF, geometri sözleşmesi, `PILOT-A` sentetik kopyası ve stres testi çiftlerini üretir. |
| [aday-form-bos.pdf](aday-form-bos.pdf) | `aday-form-tanim.json` üzerinden üretilmiş 2 sayfalık (`15 + 11` ve `5` açık uçlu) vektör boş aday anket PDF'si. |
| [aday-form-geometri.json](aday-form-geometri.json) | `aday-v1` için köşe kareleri, 16 bitlik optik kod, 4 üst kutu, 130 ölçek kutusu ve 5 açık uçlu kutu koordinatları. |
| [aday-form-sentetik.pdf](aday-form-sentetik.pdf) | `../beklenen.json` (`PILOT-A`) ile birebir aynı 35 sentetik yanıtı içeren dolu aday PDF. |
| [aday-form-sentetik-150dpi.pdf](aday-form-sentetik-150dpi.pdf) | Kaynak çözünürlüğünü `../temiz.pdf` (150 dpi) ile eşitleyen adil kıyas kontrol kopyası. |
| [mevcut-form-zor.pdf](mevcut-form-zor.pdf) · [aday-form-zor.pdf](aday-form-zor.pdf) | Birebir aynı fiziksel mm boyut ve kayma ofsetlerinde 4 ince kurşun kalem tiki ve 4 kayık çarpı içeren stres testi çifti ([zor-beklenen.json](zor-beklenen.json)). |
| [karsilastir.py](karsilastir.py) | `../tarama_taklidi.py` 300 dpi ve 200 dpi profilleriyle 8 karşılaştırma ve yüksek ölçek deneyini koşan betik. |

## Tekrarlanabilir Komutlar

Varsayılan aday PDF'lerini ve test çiftlerini yeniden üretmek için:

```bash
python docs/arastirma/pilot-ornekleri/aday-form/aday_form_uret.py
```

Özel bir anket tanım JSON dosyasından yeni şablon üretmek için:

```bash
python docs/arastirma/pilot-ornekleri/aday-form/aday_form_uret.py \
  --tanim ozel-anket.json \
  --cikti-pdf ozel-anket.pdf \
  --cikti-geometri ozel-geometri.json
```

`#53` tarama taklidi profilleriyle 8 karşılaştırma ve ölçek deneyini çalıştırmak için:

```bash
python docs/arastirma/pilot-ornekleri/aday-form/karsilastir.py \
  --cikti olcum-aday-karsilastirma.json \
  --onizleme /tmp/aday-onizleme
```

Ölçüm sonuçları ve ayrıntılı değerlendirme [baskı düzeni önerisinde](../../form-baski-duzeni.md#aday-vektör-baskı-düzeni-aday-v1-ve-53-tarama-taklidi-karşılaştırması) özetlenmiştir.
