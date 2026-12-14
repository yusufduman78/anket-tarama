"""Uygulama ayarları: el yazısı okuma tercihleri tek yerde, oturumların yanında (#103).

Tara ekranı artık model veya motor sormaz; okuma bu dosyadaki ayarlarla yapılır. Ayar dosyası
yoksa ya da bozuksa varsayılanlar kullanılır.
"""

from __future__ import annotations

import json
from pathlib import Path
import threading

from prototip.elyazisi.motor import VARSAYILAN_ACIK_MODEL, VARSAYILAN_KISA_MODEL

# Ekranda seçilebilen el yazısı okuma biçimleri. "kapali" ve "tesseract" API'de kalır, ekranda yok.
AYAR_MOTORLARI = ("hibrit", "ollama", "kirpma")
VARSAYILAN_AYARLAR = {
    "el_yazisi_motoru": "hibrit",
    "kisa_model": VARSAYILAN_KISA_MODEL,
    "acik_model": VARSAYILAN_ACIK_MODEL,
    "turkce_duzeltme": False,
}
EN_UZUN_MODEL_ADI = 200


class AyarHatasi(ValueError):
    """Geçersiz ayar değeri."""


def _dogrula(ayarlar: dict) -> dict:
    temiz = dict(VARSAYILAN_AYARLAR)
    for anahtar, deger in ayarlar.items():
        if anahtar not in VARSAYILAN_AYARLAR:
            raise AyarHatasi(f"Bilinmeyen ayar: {anahtar}")
        if anahtar == "el_yazisi_motoru":
            if deger not in AYAR_MOTORLARI:
                raise AyarHatasi(f"Geçersiz el yazısı okuma biçimi: {deger!r}")
        elif anahtar in ("kisa_model", "acik_model"):
            if not isinstance(deger, str):
                raise AyarHatasi("Model adı metin olmalı.")
            deger = deger.strip()
            if not deger:
                deger = VARSAYILAN_AYARLAR[anahtar]
            if len(deger) > EN_UZUN_MODEL_ADI or any(c.isspace() for c in deger):
                raise AyarHatasi(f"Geçersiz model adı: {deger!r}")
        elif anahtar == "turkce_duzeltme":
            if not isinstance(deger, bool):
                raise AyarHatasi("Türkçe düzeltme açık ya da kapalı olmalı.")
        temiz[anahtar] = deger
    return temiz


class AyarDeposu:
    """`ayarlar.json` dosyasını okur ve yazar; kısmi güncellemeleri mevcut ayarlarla birleştirir."""

    def __init__(self, kok: str | Path):
        self.yol = Path(kok) / "ayarlar.json"
        self._kilit = threading.Lock()

    def oku(self) -> dict:
        try:
            ham = json.loads(self.yol.read_text(encoding="utf-8"))
            return _dogrula(ham if isinstance(ham, dict) else {})
        except (OSError, ValueError):
            return dict(VARSAYILAN_AYARLAR)

    def guncelle(self, degisiklik: dict) -> dict:
        with self._kilit:
            yeni = _dogrula({**self.oku(), **degisiklik})
            self.yol.parent.mkdir(parents=True, exist_ok=True)
            gecici = self.yol.with_suffix(".tmp")
            gecici.write_text(json.dumps(yeni, ensure_ascii=False, indent=2), encoding="utf-8")
            gecici.replace(self.yol)
            return yeni
