# İşaret Çeşitliliği ve Yöntem/Eşik Ölçümü (`#50` · `#16`)

Bu klasör, [elle doldurma planı İkinci Tur](../elle-doldurma-plani.md#i̇kinci-tur--i̇şaret-çeşitleri) (`26` satır: tik, `X`, daire, kısa eğik çizgi, dolu hücre, hafif kurşun kalem, taşma/sınır, çift işaret, silme/üstü çizili iptal ve boş kontrol) matrisini hem mevcut formda hem [aday baskı düzeninde (`aday-v1`)](../aday-form/README.md) karşılaştıran betiği içerir.

- [isaret_karsilastir.py](isaret_karsilastir.py): `#53` tarama taklidi (`300 dpi düz` ve `200 dpi gölgeli + fotokopi lekeli`) profillerinde **Hücre Doluluk Oranı (%)** ile **Yerel Kontrast + Bağlı Kalem İzi (`mm²`, satır koridoru denetimli)** yöntemlerini aynı ön işlemle kıyaslar ve `tarama-2026-11-30/` gerçek tarama ön gözlemini raporlar.
- [sozlesme_esik_olc.py](sozlesme_esik_olc.py): Üretim sözleşme okuyucusunu (`prototip/sozlesme/okuyucu.py`) 6 eşik profiliyle hem sentetik 26 satır işaret matrisinde hem de `tarama-2026-12-01/` (78 fiziksel `aday-v1` ölçek satırı) üzerinde ölçer.
- Ölçüm sonuçları ve değerlendirme: [İşaret çeşitleri ve yöntem karşılaştırması](../../isaret-okuma-olcumu.md).

## Çalıştırma (Windows / macOS / Linux)

```bash
# macOS / Linux
python docs/arastirma/pilot-ornekleri/isaret-olcumu/isaret_karsilastir.py --cikti olcum-50-isaret.json
python docs/arastirma/pilot-ornekleri/isaret-olcumu/sozlesme_esik_olc.py
```

```powershell
# Windows (PowerShell)
.\.venv\Scripts\python.exe docs\arastirma\pilot-ornekleri\isaret-olcumu\sozlesme_esik_olc.py
```
