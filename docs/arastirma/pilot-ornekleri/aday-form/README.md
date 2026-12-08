# Aday Anket Baskı Düzeni (`aday-v1`) ve Modüler Şablon Üreticisi (`#16`, `#67`)

Bu klasör, mevcut *Öğrenci Memnuniyet ve Katılım Anketi* formundaki tüm soruları ve seçenekleri koruyarak makineyle okumaya uygun tasarlanan standart `aday-v1` baskı düzenini, soru türü modüllerine ayrılmış dinamik şablon üreticisini, `geometri.json` v2 sözleşmesini ve `#53` `tarama_taklidi.py` karşılaştırmalarını içerir.

## Modüler Şablon Üretici ve Soru Türü Kütüphanesi Mimari İlkesi

Anket soruları, soru türleri, seçenek sayısı veya soru metni uzunlukları dönem içinde değişebilir. Sabit piksel koordinatlarına veya sabit 26 soruluk/2 sayfalık bir düzene bağlı kalmamak için aday tasarım **bildirimsel tanım dosyasından çalışan modüler bir şablon üretici** (`sablon_uret(tanim, hedef_pdf, geometri_json)`) olarak kurgulanmıştır:

```text
anket-tanimi.json  ──▶  sablon_uret()  ──▶  1) Baskıya hazır PDF (4 köşe karesi + 16-bit optik kod)
                        │              ──▶  2) v2 Geometri sözleşmesi (geometri.json, sema_surumu="2.0")
                        └──▶ soru_turleri/ (her soru türü için bağımsız çizim, sözleşme ve sentetik doldurma)
```

- **Referans form (`aday-v1`) korunur:** Standart 4 kısa yazı + 26 beşli ölçek + 5 açık uçlu sorulu `aday-v1` formu ana referans olmaya devam eder; modüler bölünme sonrasında PDF düzeni ve mevcut koordinatları birebir korunmuştur.
- **Soru türü modülleri ([soru_turleri/](soru_turleri/__init__.py)):** Her tür kendi doğrulama, çizim, geometri üretimi ve sentetik doldurma mantığını taşır:

| Tür (`soru_turu`) | Modül | Kullanım | Seçenek / Yapı |
| --- | --- | --- | --- |
| `kisa_yazi` | [kisa_yazi.py](soru_turleri/kisa_yazi.py) | Üst bilgi kutuları veya tekil kısa metin | `secenekler: []`, `x_mm, y_mm, w_mm, h_mm` |
| `olcek` | [olcek.py](soru_turleri/olcek.py) | 2–12 seçenekli ölçek tablosu | `secenekler: [{kod, etiket}, ...]`, `satir_y0_mm`, `satir_h_mm`, `kutular` |
| `acik_uclu` | [acik_uclu.py](soru_turleri/acik_uclu.py) | Serbest el yazısı yanıt kutuları | `secenekler: []`, `x_mm, y_mm, w_mm, h_mm` |
| `evet_hayir` | [secim.py](soru_turleri/secim.py) | 2 seçenekli tek seçim (varsayılan Evet/Hayır) | `secim_kurali: "tek"`, `secenekler`, `kutular` |
| `tek_secim` | [secim.py](soru_turleri/secim.py) | 2–12 seçenekli tek seçim kartı | `secim_kurali: "tek"`, `secenekler`, `kutular` |
| `coklu_secim` | [secim.py](soru_turleri/secim.py) | 2–12 seçenekli çoklu seçim kartı | `secim_kurali: "coklu"`, `secenekler`, `kutular` |
| `kutucuklu_sayi` | [kutucuklu_sayi.py](soru_turleri/kutucuklu_sayi.py) | 1–8 haneli, 0–9 rakam ızgaralı sayı alanı | `hane_sayisi`, `haneler`, `kutular` (`h{hane}_{rakam}`) |

- **Otomatik sayfalama ve optik kod:** Her satırın ve kartın yüksekliği gerçek yazı tipi ölçümüyle hesaplanır; güvenli alan (`y <= 276,0 mm`) dışına taşan öğeler yeni sayfaya geçirilir. Sağ üstteki **16 bitlik optik kod** (`[1, 1] + 6-bit şablon kodu + 6-bit sayfa numarası + parite + [0]`) `1..63` şablon ve `1..63` sayfa aralığını `O(1)` sürede çözer ve `180°` ters taramaları yakalar.

## Geometri Sözleşmesi v2 Şeması (`sema_surumu: "2.0"`)

Üretilen her `geometri.json` dosyası okuyucular ve inceleme arayüzü için aşağıdaki sözleşme yapısını taşır:

- **Üst düzey alanlar:** `sema_surumu` (`"2.0"`), `sablon_surumu`, `sablon_kodu`, `tanim_ozeti`, `toplam_sayfa`, `olcek_secenek_sayisi`, `olcek_kutu_boyut_mm`, `sayfa_boyutu_mm`, `guvenli_icerik_y_mm`, `kose_isaretleri`, `optik_kod`.
- **Alan grupları (geriye dönük uyumlu):**
  - `ust_alanlar`: Üst bilgi (`kisa_yazi`) alanları (`aday-v1`'de 4 alan).
  - `olcek_satirlari`: Ölçek tablosu (`olcek`) satırları (`aday-v1`'de 26 satır × 5 kutu).
  - `acik_uclu_alanlar`: Açık uçlu (`acik_uclu`) alanları (`aday-v1`'de 5 alan).
  - `alanlar`: Tanım dosyasındaki isteğe bağlı `ek_sorular` listesinden üretilen ek soru türü kayıtları (`aday-v1`'de `[]`; yeni tür formlarında `evet_hayir`, `tek_secim`, `coklu_secim`, `kutucuklu_sayi` vb.).
- **Her alanda zorunlu v2 meta verisi:**
  - `alan_kodu`: Form genelinde benzersiz alan kimliği.
  - `soru_turu`: `kisa_yazi`, `olcek`, `acik_uclu`, `evet_hayir`, `tek_secim`, `coklu_secim`, `kutucuklu_sayi`.
  - `metin`: Soru veya etiket metni.
  - `secenekler`: Seçenekli/sayısal alanlarda `[{"kod": "...", "etiket": "..."}, ...]`, metin alanlarında `[]`.
  - `sayfa` ve konum/kutu koordinatları (mm cinsinden).

## Klasör İçeriği

| Dosya | Açıklama |
| --- | --- |
| [aday-form-tanim.json](aday-form-tanim.json) | Standart `aday-v1` için 4 üst alan, 5 seçenek, 26 ölçek sorusu ve 5 açık uçlu soruyu içeren bildirimsel tanım dosyası. |
| [aday_form_uret.py](aday_form_uret.py) | `sablon_uret`, `formu_sentetik_doldur` ve CLI aracı; `soru_turleri/` modüllerini koordine eder. |
| [soru_turleri/](soru_turleri/__init__.py) | Soru türü modülleri (`ortak`, `kisa_yazi`, `olcek`, `acik_uclu`, `secim`, `kutucuklu_sayi`). |
| [aday-form-bos.pdf](aday-form-bos.pdf) | `aday-form-tanim.json` üzerinden üretilmiş 2 sayfalık (`15 + 11` ve `5` açık uçlu) vektör boş aday anket PDF'si. |
| [aday-form-geometri.json](aday-form-geometri.json) | `aday-v1` için v2 şemalı (`sema_surumu: "2.0"`) köşe kareleri, 16-bit optik kod, 4 üst kutu, 130 ölçek kutusu ve 5 açık uçlu kutu sözleşmesi. |
| [aday-form-sentetik.pdf](aday-form-sentetik.pdf) | `../beklenen.json` (`PILOT-A`) ile birebir aynı 35 sentetik yanıtı içeren dolu aday PDF. |
| [aday-form-sentetik-150dpi.pdf](aday-form-sentetik-150dpi.pdf) | Kaynak çözünürlüğünü `../temiz.pdf` (150 dpi) ile eşitleyen adil kıyas kontrol kopyası. |
| [aday-form-v2-tanim.json](aday-form-v2-tanim.json) · [aday-form-v2-bos.pdf](aday-form-v2-bos.pdf) · [aday-form-v2-geometri.json](aday-form-v2-geometri.json) | `aday-v2`: `aday-v1` ile aynı sorular ve yerleşim, şablon kodu `63`. Tek fark **Cinsiyet**: el yazısı yerine aynı hücrede *Kadın / Erkek / Belirtmek istemiyorum* kutucukları (`tek_secim`, geometride `alanlar` grubunda; OMR ile okunur). Alt bilgideki isteğe bağlı nüsha kutusu kaldırıldı; geometride `nusha_kodu` sözleşmesi var (#105). |
| [aday-form-v2-nushalar-ornek.pdf](aday-form-v2-nushalar-ornek.pdf) | `N-000001`–`N-000003` numaralı 3 nüshanın (6 sayfa) arka arkaya basıldığı örnek baskı dosyası. |
| [turler-ornek-tanim.json](turler-ornek-tanim.json) | Desteklenen 7 soru türünün tamamını içeren örnek anket tanım dosyası. |
| [turler-ornek-bos.pdf](turler-ornek-bos.pdf) · [turler-ornek-sentetik.pdf](turler-ornek-sentetik.pdf) | `turler-ornek-tanim.json` için 2 sayfalık boş ve sentetik doldurulmuş örnek PDF çifti. |
| [turler-ornek-geometri.json](turler-ornek-geometri.json) · [turler-ornek-beklenen.json](turler-ornek-beklenen.json) | Yeni soru türleri örneğinin v2 geometri sözleşmesi ve beklenen sentetik yanıtları (`TURLER-A`). |
| [mevcut-form-zor.pdf](mevcut-form-zor.pdf) · [aday-form-zor.pdf](aday-form-zor.pdf) | Birebir aynı fiziksel mm boyut ve kayma ofsetlerinde 4 ince kurşun kalem tiki ve 4 kayık çarpı içeren stres testi çifti ([zor-beklenen.json](zor-beklenen.json)). |
| [karsilastir.py](karsilastir.py) | `../tarama_taklidi.py` 300 dpi ve 200 dpi profilleriyle 8 karşılaştırma ve yüksek ölçek deneyini koşan betik. |

## Tekrarlanabilir Komutlar

Varsayılan aday ve örnek tür PDF/geometri/sentetik dosyalarını üretmek için:

```bash
python docs/arastirma/pilot-ornekleri/aday-form/aday_form_uret.py
```

Özel bir anket tanım JSON dosyasından (ve isteğe bağlı sentetik referanstan) yeni şablon üretmek için:

```bash
python docs/arastirma/pilot-ornekleri/aday-form/aday_form_uret.py \
  --tanim ozel-anket.json \
  --cikti-pdf ozel-anket.pdf \
  --cikti-geometri ozel-geometri.json \
  --sentetik-referans ozel-beklenen.json \
  --cikti-sentetik ozel-sentetik.pdf
```

Numaralı `aday-v2` nüshaları basmak için (ör. 200 kişilik pilot):

```bash
python docs/arastirma/pilot-ornekleri/aday-form/aday_form_uret.py \
  --tanim docs/arastirma/pilot-ornekleri/aday-form/aday-form-v2-tanim.json \
  --cikti-pdf aday-v2-bos.pdf --cikti-geometri aday-v2-geometri.json \
  --nushalar 1-200 --cikti-nushalar aday-v2-nushalar-1-200.pdf
```

Her nüshanın sayfalarının altında `N-000037` etiketi ve 24 bitlik nüsha kodu bulunur. Formlar **fotokopiyle çoğaltılmamalı**, hepsi bu PDF'ten basılmalıdır: aynı numaralı iki form okuyucuda incelemeye düşer.

Üretici, `aday-v1` koordinat eşitliği ve v2 şema testlerini çalıştırmak için:

```bash
python -m unittest discover -s tests -v
```

`#53` tarama taklidi profilleriyle 8 karşılaştırma ve ölçek deneyini çalıştırmak için:

```bash
python docs/arastirma/pilot-ornekleri/aday-form/karsilastir.py \
  --cikti olcum-aday-karsilastirma.json \
  --onizleme onizleme
```

Ölçüm sonuçları ve ayrıntılı değerlendirme [baskı düzeni önerisinde](../../form-baski-duzeni.md#aday-vektör-baskı-düzeni-aday-v1-ve-53-tarama-taklidi-karşılaştırması) özetlenmiştir.
