# İşaret Çeşitleri ve Yöntem/Eşik Karşılaştırması (`#50` · `#16`)

* **Tarih:** 30 Kasım 2026
* **İlgili issue’lar:** [#50](https://github.com/yusufduman78/anket-tarama/issues/50) · [#16](https://github.com/yusufduman78/anket-tarama/issues/16) · [#35](https://github.com/yusufduman78/anket-tarama/issues/35) · [#52](https://github.com/yusufduman78/anket-tarama/pull/52) · [#53](https://github.com/yusufduman78/anket-tarama/pull/53)
* **Ölçüm betiği:** [isaret_karsilastir.py](pilot-ornekleri/isaret-olcumu/isaret_karsilastir.py) ([Klasör README](pilot-ornekleri/isaret-olcumu/README.md))

> İşaretler: **`[Gözlem]`** ham dosya/görüntüden doğrudan ölçülen gerçek veri, **`[Ölçüm — sentetik]`** `#53` tarama taklidi üzerinde tekrarlanabilir ölçüm çıktısı, **`[Öneri]`** ekip değerlendirmesine sunulan çıkarım.

---

## 1. Kapsam ve Gerçek Tarama Ön Gözlemi (`tarama-2026-11-30/`)

PR `#56` ile `main` dalına eklenen Samsung MultiXpress SCX-6545 (`300 dpi`, gri ton, `2464 × 3432 px`) gerçek taramaları (`bos-form.pdf`, `form-01.pdf`, `form-03.pdf`) önce incelendi (`[Gözlem]`):

* Zemin parlaklık ortalaması `252,9–255,0`, Sayfa 1 üst kısım standart sapması `17,5–18,5`.
* Mevcut `prototip/olcek/okuyucu.py` çizgi maskesiyle (`KOYU = 160`, `60 px` kesintisiz açma) üç PDF’in Sayfa 1 görüntülerinde **`0` uzun dikey çizgi** bulundu ve `sayfa_yapisi` `"sayfa tipi tanınamadı"`, `"seçenek sütunları bulunamadı"` notlarıyla durdu.
* Bu klasördeki nüshaların henüz satır bazlı cevap anahtarı bulunmadığından (`tarama-2026-11-30/README.md`), işaret türleri karşılaştırması [elle doldurma planındaki](pilot-ornekleri/elle-doldurma-plani.md#i̇kinci-tur--i̇şaret-çeşitleri) 26 satırlık İkinci Tur matrisiyle hem **mevcut form** hem **aday vektör şablon (`aday-v1`)** üzerinde yürütüldü.

> **Sonraki fiziksel pilot adımı (1. yöntem notu):** `aday-form-bos.pdf` çıktısının aynı tarayıcıyla (Samsung SCX-6545, `300 dpi`) kâğıt/mürekkep üzerinden fiziksel basım-tarama kıyası sonraki saha adımına bırakılmıştır.

---

## 2. Test Tasarımı (`26` Satır × `2` Form × `2` Tarama Koşulu)

* **İki form tabanı:** (1) `temiz.pdf` içindeki işaretlerin yalnız hücre içinden temizlenmesiyle özgün `7,44×` hücre boyutu değişimini koruyan **mevcut form**; (2) eşit `5,0 × 5,0 mm` kutulu ve `13,0 mm` beyaz koridorlu **`aday-v1`** ([aday-form](pilot-ornekleri/aday-form/README.md)).
* **İşaret matrisi (`26` satır, her iki forma aynı fiziksel mm’de çizili):**
  * `1–3`: Normal tik (`1, 3, 5`) · `4–6`: `X` (`2, 3, 4`) · `7–9`: Daire (`5, 3, 1`) · `10–12`: Kısa eğik çizgi (`1, 3, 4`) · `13–14`: İçi dolu kutu (`2, 5`) · `15–17`: Hafif kurşun kalem tik/X/kısa çizgi (`3, 1, 5`; gri `125`, `0,38 mm`) · `24–26`: Boş kontrol (`3` satır). *(Toplam `20` otomatik kabul beklenen satır; bunların `5` tanesi dar “Fikrim yok” sütununda: satır `2, 5, 8, 11, 15`.)*
  * **Zor vakalar (`18–23`, tamamında `insan incelemesi gerekli` beklenir — `6` satır):** `18` komşu sütuna taşma (`2→3`), `19` iki seçenek sınırına (`4|5`) koyulan işaret, `20` iki normal tik (`1 + 5`), `21` hafif `X` + belirgin tik (`2 + 3`), `22` silinmiş iz + tik (`2 → 4`), `23` üstü çizili iptal + tik (`1 → 5`).
* **İki tarama koşulu (`#53` `tarama_taklidi.py`):**
  1. **`300dpi_duz`:** `300 dpi`, `±0,7°`, `1,5–2,0 mm` kayma, JPEG `85`.
  2. **`200dpi_golge_leke`:** `200 dpi`, `±1,25°`, `2,0–3,0 mm` kayma, JPEG `60`, yatay `0,82–1,02` gölge eğimi ve sabit tohumla (`seed=50`) sayfa başına `90` adet `1–2 px` fotokopi nokta lekesi.
* **Ortak ön işlem:** Hizalama (mevcut: ORB; aday: 4 köşe + 16-bit kod) → `_isik_dengele` → boş şablon farkı → hücre içi güvenlik payı (`8 px` @ `150 dpi` mevcut; `0,6 mm` aday).

---

## 3. Yöntem ve Eşik Karşılaştırma Sonuçları (`[Ölçüm — sentetik]`)

Aynı ön işlenmiş hücreler üzerinde **Yöntem A (Hücre Doluluk Oranı `%`)** ile **Yöntem B (Yerel Kontrast `fark >= 22`, `< 0,15 mm²` leke filtresi ve `8`-komşuluk Bağlı Kalem İzi Alanı `mm²`)** kıyaslandı:

| Form & Koşul | Yöntem | Doğru Oto. / `26` | Yanlış Oto. / Oto. | İnceleme / `26` | Zor Vaka Yakalama / `6` | Dar Sütun (`5` soru) | Hata Kırılımı |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| **Mevcut · `300dpi_duz`** | `A1` (`%2,0 / %0,8`) | `14/26` | `1/15` | `11/26` | `5/6` | `4/5` (`1` inc.) | `1` zor vaka kaçtı (`18`) |
| **Mevcut · `300dpi_duz`** | `A2` (`%1,0 / %0,5`) | `20/26` | `1/21` | `5/26` | `5/6` | `5/5` | `1` zor vaka kaçtı (`18`) |
| **Mevcut · `300dpi_duz`** | `A3` (`%0,6 / %0,3`) | `20/26` | `1/21` | `5/26` | `5/6` | `5/5` | `1` zor vaka kaçtı (`18`) |
| **Mevcut · `300dpi_duz`** | `A4` (`%3,5 / %1,5`) | `11/26` | `4/15` | `11/26` | `4/6` | `4/5` (`1` inc.) | `2` işaretli boş + `2` zor vaka |
| **Mevcut · `300dpi_duz`** | `B1` (`1,10 / 0,30 mm²`) | `20/26` | `1/21` | `5/26` | `5/6` | `5/5` | `1` zor vaka kaçtı (`18`) |
| **Mevcut · `300dpi_duz`** | `B3` (Bağlı + Koridor) | `12/26` | `1/13` | `13/26` | `5/6` | `3/5` (`2` inc.) | Çizgi/metin kalıntısı |
| **Mevcut · `200dpi_golge_leke`** | `A2` (`%1,0 / %0,5`) | `20/26` | `1/21` | `5/26` | `5/6` | `5/5` | `1` zor vaka kaçtı (`18`) |
| **Mevcut · `200dpi_golge_leke`** | `B1` (`1,10 / 0,30 mm²`) | `15/26` | **`0/15`** | `11/26` | **`6/6`** | `5/5` | Büyük hücreye leke düştü |
| **`aday-v1` · `300dpi_duz`** | `A1`–`A4`, `B1`, `B2` | `20/26` | `2/22` | `4/26` | `4/6` | `5/5` | `18` ve `19` koridora düştü |
| **`aday-v1` · `300dpi_duz`** | **`B3` (Bağlı + Koridor)** | **`20/26`** | **`0/20`** | **`6/26`** | **`6/6`** | **`5/5`** | **Sıfır hata** |
| **`aday-v1` · `200dpi_golge_leke`** | `A1` / `A4` / `B1` / `B2` | `19/26` | `2/21` | `5/26` | `4/6` | `4/5` (`1` inc.) | `18` ve `19` koridora düştü |
| **`aday-v1` · `200dpi_golge_leke`** | `A3` (`%0,6 / %0,3`) | `18/26` | `1/19` | `7/26` | `5/6` | `4/5` (`1` inc.) | `19` koridora düştü |
| **`aday-v1` · `200dpi_golge_leke`** | **`B3` (Bağlı + Koridor)** | **`19/26`** | **`0/19`** | **`7/26`** | **`6/6`** | **`4/5` (`1` inc.)** | **Sıfır hata** |

---

## 4. Çıkarımlar ve Öneriler (`[Öneri]`)

1. **Mevcut formda eşik duyarlılığı krizi:** Büyük/değişken hücreler nedeniyle `A1 (%2,0 / %0,8)` eşiği `300 dpi` düz taramada `6` temiz soruyu gereksiz incelemeye atıyor (`14/26`), `A4 (%3,5 / %1,5)` ise `2` işaretli soruyu tamamen **`boş`** sanıyor (`4/15` hata). `aday-v1` düzeninde tüm kutular eşit (`5,0 × 5,0 mm`) olduğu için normal, kısa çizgi, daire, dolu ve hafif kurşun kalem işaretlerinin **tamamı** (`20/20` @ `300 dpi`) aynı anda yakalanıyor.
2. **Aralıklı kutularda hayati bulgu — “Kutu Dışı Koridor Kör Noktası”:** `aday-v1` iki kutu arasında `13,0 mm` beyaz koridor bırakır. Bu koridor komşu sütuna sızmayı önlerken, **yalnızca kutu içine bakan** tüm yöntemler (`A1–A4` ve `B1–B2`) 4|5 koridorunun tam ortasına koyulan `8,5 mm` `X` işaretini (`#19`) `0,0000` okuyup `boş / otomatik kabul` saydı ve kutu dışına taşan tiki (`#18`) tek seçim kabul etti (`2/22` hata).
3. **Önerilen çözüm — `B3` (Bağlı Kalem İzi `mm²` + Satır Koridoru Kontrolü):**
   * Kutular arası koridorda (`>= 0,70 mm²`, `< 0,25 mm²` gürültü elenmiş) kalem izi arayan `B3` katmanı eklendiğinde `aday-v1` hem `300 dpi`’de **`20/26` doğru · `0/20` hata · `6/6` zor vaka**, hem de `200 dpi gölgeli+lekeli` koşulda **`19/26` doğru · `0/19` hata · `6/6` zor vaka** ile tek başına tüm metrikleri kusursuz karşıladı.
   * Aynı koridor kontrolü mevcut formda tablo çizgisi ve metin kalıntıları nedeniyle gereksiz incelemeleri artırıyor (`12/26` ve `8/26`); bu durum da aralıklı ve koridorlu baskı tasarımının (`#16`) okumaya doğrudan katkı verdiğini doğruluyor.
4. **Hacim uyarısı:** Bu ölçüm `26` planlı sentetik satır üzerinden yapılmıştır; `#50` kapsamında farklı kişilerden gelecek yeni gerçek fiziksel nüshalar (ve `aday-v1`’in fiziksel tarayıcı çıktısı) eklendiğinde aynı betikle doğrulama tekrarlanmalıdır.

---

## 5. Tekrarlanabilir Çalıştırma

```bash
python docs/arastirma/pilot-ornekleri/isaret-olcumu/isaret_karsilastir.py --cikti olcum-50-isaret.json
```
