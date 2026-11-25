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
6. **Sayfa gruplaması:** `beklenen.json`'daki `girdi_baglami` doğrulanmamışsa sayfalar birleştirilmez; form `belirsiz_eslesme` ile incelemeye gider.

### Sınırlar

- **Şablon kaynağı:** Şablon satır yükseklikleri şimdilik `temiz.pdf`'ten alınıyor. Pilotta boş formdan alınmalı.
- **Çözünürlük:** Görüntülerin aynı çözünürlükte olduğu varsayılıyor. Fotoğraf ve taramalar için hizalama (homografi) ve ölçek normalizasyonu henüz yok.
- **Eşikler:** 150 dpi temiz sentetik örneklerde ayarlandı. Gerçek kalem işaretleri, silgi izi ve tarama gürültüsüyle yeniden ayarlanmalı.
- **OCR yok:** Basılı soru metni okunmuyor. Soru metni doğrulaması (0001'deki "Soru satırını doğrulama") ikinci adımda eklenecek.
- **Kapsam:** Üst bilgi ve açık uçlu alanlar okunmuyor.
