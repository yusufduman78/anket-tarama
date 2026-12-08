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
        for anahtar in ("olcek_satirlari", "acik_uclu_alanlar", "kose_isaretleri", "toplam_sayfa"):
            self.assertEqual(self.geo[anahtar], v1[anahtar], anahtar)
        # Cinsiyet el yazısından kutucuğa geçti; diğer üst alanlar v1 ile aynı yerde.
        v1_ust = [a for a in v1["ust_alanlar"] if a["alan_kodu"] != "UST_CINSIYET"]
        self.assertEqual(self.geo["ust_alanlar"], v1_ust)
        self.assertNotEqual(self.geo["sablon_kodu"], v1["sablon_kodu"])

    def test_cinsiyet_kutucuklu_tek_secim(self):
        v1 = json.loads((ADAY / "aday-form-geometri.json").read_text(encoding="utf-8"))
        v1_hucre = next(a for a in v1["ust_alanlar"] if a["alan_kodu"] == "UST_CINSIYET")
        alan = next(a for a in self.geo["alanlar"] if a["alan_kodu"] == "UST_CINSIYET")
        self.assertEqual(alan["soru_turu"], "tek_secim")
        self.assertEqual(alan["secim_kurali"], "tek")
        self.assertEqual([s["etiket"] for s in alan["secenekler"]], ["Kadın", "Erkek", "Belirtmek istemiyorum"])
        # v1'deki el yazısı hücresinin içinde kalır; ölçek tablosu yerinden oynamaz.
        self.assertEqual(
            (alan["satir_x0_mm"], alan["satir_y0_mm"], alan["satir_x1_mm"] - alan["satir_x0_mm"], alan["satir_h_mm"]),
            (v1_hucre["x_mm"], v1_hucre["y_mm"], v1_hucre["w_mm"], v1_hucre["h_mm"]),
        )
        for k in alan["kutular"]:
            self.assertGreaterEqual(k["x_mm"], alan["satir_x0_mm"])
            self.assertLessEqual(k["x_mm"] + k["w_mm"], alan["satir_x1_mm"])
            self.assertGreaterEqual(k["y_mm"], alan["satir_y0_mm"])
            self.assertLessEqual(k["y_mm"] + k["h_mm"], alan["satir_y0_mm"] + alan["satir_h_mm"])

    def _cinsiyet_oku(self, deger: str | None) -> dict:
        with pymupdf.open(self.nushalar) as d:
            tek = pymupdf.open()
            tek.insert_pdf(d, from_page=0, to_page=1)
        if deger:
            aday_form_uret.formu_sentetik_doldur(tek, self.geo, {"UST_CINSIYET": {"deger": deger}})
        sayfalar = [_gri(tek, i) for i in range(len(tek))]
        tek.close()
        sonuc = okuyucu.oku(sayfalar, self.s)
        return next(a for a in sonuc["alanlar"] if a["alan_kodu"] == "UST_CINSIYET")

    def test_cinsiyet_isaretleri_okunur(self):
        for kod in ("1", "2", "3"):
            with self.subTest(secenek=kod):
                alan = self._cinsiyet_oku(kod)
                self.assertEqual(alan["durum"], "tek seçim")
                self.assertEqual(alan["deger"], kod)
                self.assertEqual(alan["inceleme_karari"], okuyucu.KABUL)

    def test_cinsiyet_bos_ve_cift_isaret(self):
        bos = self._cinsiyet_oku(None)
        self.assertEqual(bos["durum"], "boş")
        cift = self._cinsiyet_oku("1;3")
        self.assertEqual(cift["inceleme_karari"], okuyucu.INCELEME)
        self.assertEqual(cift["inceleme_gerekcesi"], "coklu_isaret")

    def test_ust_alanda_desteklenmeyen_tur_reddedilir(self):
        tanim = json.loads((ADAY / "aday-form-v2-tanim.json").read_text(encoding="utf-8"))
        hatalilar = {
            "tur": {"soru_turu": "coklu_secim"},
            "cok_secenek": {"secenekler": ["a", "b", "c", "d", "e"]},
            "sigmayan": {"secenekler": ["Belirtmek istemiyorum", "Belirtmek istemiyorum 2", "Belirtmek istemiyorum 3"]},
        }
        for ad, degisiklik in hatalilar.items():
            with self.subTest(ad), tempfile.TemporaryDirectory() as td:
                t = json.loads(json.dumps(tanim))
                next(u for u in t["ust_alanlar"] if u["alan_kodu"] == "UST_CINSIYET").update(degisiklik)
                with self.assertRaises(ValueError):
                    aday_form_uret.sablon_uret(t, Path(td) / "x.pdf", Path(td) / "x.json")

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
