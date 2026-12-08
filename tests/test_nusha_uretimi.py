"""aday-v2 numaralı nüsha üretimi: üretilen her nüsha okuyucuda kendi numarasıyla okunur (#105)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pymupdf

KOK = Path(__file__).resolve().parents[1]
ADAY = KOK / "docs" / "arastirma" / "pilot-ornekleri" / "aday-form"
if str(ADAY) not in sys.path:
    sys.path.insert(0, str(ADAY))

import aday_form_uret  # noqa: E402
from prototip.sozlesme import okuyucu  # noqa: E402


def _gri(doc: pymupdf.Document, i: int) -> np.ndarray:
    pix = doc[i].get_pixmap(dpi=300, colorspace=pymupdf.csGRAY, alpha=False)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()


class NushaUretimiTestleri(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        td = Path(cls.td.name)
        tanim = json.loads((ADAY / "aday-form-v2-tanim.json").read_text(encoding="utf-8"))
        cls.bos = td / "v2-bos.pdf"
        cls.geo_yol = td / "v2-geo.json"
        cls.geo = aday_form_uret.sablon_uret(tanim, cls.bos, cls.geo_yol)
        cls.nushalar = td / "nushalar.pdf"
        cls.liste = aday_form_uret.numarali_nushalar_uret(cls.bos, cls.geo, [37, 38, 39], cls.nushalar)
        cls.s = okuyucu.sozlesme_yukle(cls.geo_yol, cls.bos)
        with pymupdf.open(cls.nushalar) as d:
            cls.sayfalar = [_gri(d, i) for i in range(len(d))]

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def test_depodaki_v2_dosyalari_ureticiyle_ayni(self):
        depodaki = json.loads((ADAY / "aday-form-v2-geometri.json").read_text(encoding="utf-8"))
        self.assertEqual(depodaki, self.geo)
        self.assertEqual(self.geo["sablon_surumu"], "aday-v2")
        self.assertIn("nusha_kodu", self.geo)

    def test_v1_ile_ayni_soru_yerlesimi(self):
        v1 = json.loads((ADAY / "aday-form-geometri.json").read_text(encoding="utf-8"))
        for anahtar in ("olcek_satirlari", "ust_alanlar", "acik_uclu_alanlar", "kose_isaretleri", "toplam_sayfa"):
            self.assertEqual(self.geo[anahtar], v1[anahtar], anahtar)
        self.assertNotEqual(self.geo["sablon_kodu"], v1["sablon_kodu"])

    def test_bos_sablonda_eski_nusha_kutusu_yok(self):
        with pymupdf.open(self.bos) as d:
            metin = d[0].get_text().replace("\xa0", " ").replace("\xad", "-")
        self.assertNotIn("Nüsha Kodu (isteğe bağlı)", metin)
        self.assertIn("(aday-v2)", metin)

    def test_nusha_listesi_ve_sayfa_araligi(self):
        self.assertEqual([n["etiket"] for n in self.liste], ["N-000037", "N-000038", "N-000039"])
        self.assertEqual([(n["ilk_sayfa"], n["son_sayfa"]) for n in self.liste], [(1, 2), (3, 4), (5, 6)])
        self.assertEqual(len(self.sayfalar), 6)

    def test_her_nusha_kendi_numarasiyla_okunur(self):
        for i, no in enumerate((37, 38, 39)):
            with self.subTest(nusha=no):
                # Sayfalar ters sırada verilse de aynı nüsha olarak birleşir.
                sonuc = okuyucu.oku([self.sayfalar[2 * i + 1], self.sayfalar[2 * i]], self.s)
                self.assertEqual(sonuc["birlesik_form_sayisi"], 1)
                self.assertEqual(sonuc["nusha_no"], no)
                self.assertEqual(sonuc["nusha_kodu"], f"N-{no:06d}")
                self.assertTrue(sonuc["sayfa_sira_hatasi"])

    def test_farkli_nushalar_birlestirilmez(self):
        sonuc = okuyucu.oku([self.sayfalar[0], self.sayfalar[3]], self.s)
        self.assertEqual(sonuc["birlesik_form_sayisi"], 0)
        self.assertEqual(sonuc["inceleme_gerekcesi"], "farkli_nusha_kodlari")

    def test_numarasiz_bos_sablon_okunmaz(self):
        with pymupdf.open(self.bos) as d:
            sonuc = okuyucu.oku([_gri(d, 0)], self.s)
        self.assertEqual(sonuc["birlesik_form_sayisi"], 0)
        self.assertEqual(sonuc["inceleme_gerekcesi"], "nusha_kodu_okunamadi")

    def test_nusha_araligi_cozumleme(self):
        self.assertEqual(aday_form_uret.nusha_araligi_coz("1-3,10"), [1, 2, 3, 10])
        self.assertEqual(aday_form_uret.nusha_araligi_coz("37"), [37])
        for hatali in ("", "5-3", "1-3,2", "0", "70000"):
            with self.subTest(hatali=hatali), self.assertRaises(ValueError):
                aday_form_uret.nusha_araligi_coz(hatali)

    def test_nusha_kodsuz_geometriyle_uretim_reddedilir(self):
        v1_geo = json.loads((ADAY / "aday-form-geometri.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td, self.assertRaises(ValueError):
            aday_form_uret.numarali_nushalar_uret(ADAY / "aday-form-bos.pdf", v1_geo, [1], Path(td) / "x.pdf")


if __name__ == "__main__":
    unittest.main()
