"""Derlenmiş pakete giren bileşenlerin lisans toplayıcısı (`uygulama/paket/lisanslar.py`) testleri (#173)."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest import mock

KOK = Path(__file__).resolve().parents[1]
_tanim = importlib.util.spec_from_file_location("lisanslar", KOK / "uygulama" / "paket" / "lisanslar.py")
lisanslar = importlib.util.module_from_spec(_tanim)
_tanim.loader.exec_module(lisanslar)


class LisanslarTesti(unittest.TestCase):
    def test_dolayli_bagimlilik_bulunur_standart_kutuphane_atlanir(self):
        adlar = [d.name.lower() for d in lisanslar.dagitimlar(["starlette", "h11", "json", "uygulama"])]
        self.assertEqual(adlar, ["h11", "starlette"])

    def test_envanterdeki_dosyalar_vardir(self):
        with tempfile.TemporaryDirectory() as gecici:
            dosyalar = lisanslar.topla(["starlette", "cv2"], Path(gecici))
            for hedef, kaynak in dosyalar:
                self.assertGreater(Path(kaynak).stat().st_size, 0, hedef)
            hedefler = [hedef for hedef, _ in dosyalar]
            self.assertEqual(len(hedefler), len(set(hedefler)))
            envanter = (Path(gecici) / lisanslar.ENVANTER).read_text(encoding="utf-8")
        self.assertIn("**starlette ", envanter)
        self.assertIn("LICENSE-3RD-PARTY.txt", envanter)
        self.assertIn("PYTHON-LICENSE.txt", hedefler)

    def test_lisanssiz_bilesen_derlemeyi_durdurur(self):
        with tempfile.TemporaryDirectory() as gecici, mock.patch.object(lisanslar, "lisans_dosyalari", return_value=[]):
            with self.assertRaisesRegex(SystemExit, "starlette"):
                lisanslar.topla(["starlette"], Path(gecici))


if __name__ == "__main__":
    unittest.main()
