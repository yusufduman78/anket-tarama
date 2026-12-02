"""Geometri sözleşmesine dayalı okuyucu testleri (#68). Yalnızca depodaki sentetik aday-v1 girdileri."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import cv2
import numpy as np
import pymupdf

from prototip.sozlesme import okuyucu as o
from prototip.sozlesme import olc

KLASOR = Path("docs") / "arastirma" / "pilot-ornekleri"
ADAY = KLASOR / "aday-form"


class SozlesmeOkuyucuTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = o.sozlesme_yukle(ADAY / "aday-form-geometri.json", ADAY / "aday-form-bos.pdf")
        with pymupdf.open(ADAY / "aday-form-sentetik.pdf") as d:
            cls.sentetik = olc._sayfa_goruntuleri(d)
        ref = json.loads((KLASOR / "beklenen.json").read_text(encoding="utf-8"))["referans_formlar"]["PILOT-A"]
        cls.ref = {k: v for k, v in ref.items() if k.startswith("OLCEK_")}
        cls.tekil = sum(v["durum"] in ("tek seçim", "boş") for v in cls.ref.values())

    def test_taranmis_sentetik_form_dogru_okunur(self):
        c = o.oku(olc.tarama_taklidi(self.sentetik, "300 dpi"), self.s, "doğrulanmış")
        k = olc.form_karsilastir(c, self.ref)
        self.assertEqual([h["sayfa"] for h in c["hizalama"]], [1, 2])
        self.assertEqual(k["yanlis"], [])
        self.assertEqual(k["otomatik"], self.tekil)

    def test_ters_taranmis_sayfa_duzeltilir(self):
        sayfalar = [cv2.rotate(g, cv2.ROTATE_180) for g in olc.tarama_taklidi(self.sentetik, "300 dpi")]
        c = o.oku(sayfalar, self.s, "doğrulanmış")
        self.assertEqual(c["ters_sayfalar"], [1, 2])
        self.assertEqual(olc.form_karsilastir(c, self.ref)["yanlis"], [])

    def test_gri_basilmis_optik_kod_okunur(self):
        for yarim_ton in (True, False):
            c = o.oku([olc.kodu_gri_bas(self.sentetik[0], self.s, yarim_ton)], self.s)
            self.assertEqual(c["hizalama"][0]["sayfa"], 1, c["notlar"])

    def test_bozuk_optik_kod_sayfayi_reddeder(self):
        bozuk = self.sentetik[0].copy()
        oc = self.s.geometri["optik_kod"]
        x0, y0, x1, y1 = self.s.kutu_px({"x_mm": oc["x0_mm"] + 7 * oc["adim_mm"], "y_mm": oc["y0_mm"],
                                         "w_mm": oc["boyut_mm"], "h_mm": oc["boyut_mm"]}, pay_mm=-0.3)
        bozuk[y0:y1, x0:x1] = 255
        c = o.oku([bozuk], self.s)
        self.assertEqual(c["inceleme_gerekcesi"], "optik_kod_okunamadi")
        self.assertEqual(c["alanlar"], [])

    def test_kutudaki_koyu_nokta_incelemeye_gider_acik_toz_bos_kalir(self):
        sayfalar, beklenen = olc.iz_formu(ADAY / "aday-form-bos.pdf", self.s)
        c = o.oku(olc.tarama_taklidi(sayfalar, "300 dpi"), self.s, "doğrulanmış")
        alanlar = {a["alan_kodu"]: a for a in c["alanlar"]}
        for kod in ("OLCEK_02", "OLCEK_03", "OLCEK_04", "OLCEK_20"):
            self.assertEqual(alanlar[kod]["inceleme_gerekcesi"], "kutuda_iz", kod)
        self.assertEqual((alanlar["OLCEK_05"]["durum"], alanlar["OLCEK_05"]["inceleme_karari"]), ("boş", o.KABUL))
        self.assertEqual((alanlar["OLCEK_06"]["deger"], alanlar["OLCEK_06"]["inceleme_karari"]), ("2", o.KABUL))

    def test_kutu_ici_yazi_ve_koridor_tasmasi_incelemeye_gider_buyuk_carpi_kabul_edilir(self):
        sayfalar, _ = olc.emniyet_formu(ADAY / "aday-form-bos.pdf", self.s)
        c = o.oku(olc.tarama_taklidi(sayfalar, "300 dpi"), self.s, "doğrulanmış")
        alanlar = {a["alan_kodu"]: a for a in c["alanlar"]}
        for kod in ("OLCEK_02", "OLCEK_20"):
            self.assertEqual(alanlar[kod]["inceleme_gerekcesi"], "tek_iz_degil", kod)
            self.assertEqual(alanlar[kod]["inceleme_karari"], o.INCELEME, kod)
        for kod in ("OLCEK_04", "OLCEK_06", "OLCEK_21"):
            self.assertEqual(alanlar[kod]["inceleme_gerekcesi"], "koridor_tasma", kod)
            self.assertEqual(alanlar[kod]["inceleme_karari"], o.INCELEME, kod)
        self.assertEqual((alanlar["OLCEK_08"]["durum"], alanlar["OLCEK_08"]["deger"], alanlar["OLCEK_08"]["inceleme_karari"]),
                         ("tek seçim", "2", o.KABUL))
        self.assertEqual((alanlar["OLCEK_01"]["durum"], alanlar["OLCEK_01"]["inceleme_karari"]), ("boş", o.KABUL))

    def test_gruplanmamis_cok_sayfali_girdi_birlestirilmez(self):
        c = o.oku(olc.tarama_taklidi(self.sentetik, "300 dpi"), self.s)
        self.assertEqual(c["inceleme_gerekcesi"], "belirsiz_eslesme")
        self.assertEqual(c["birlesik_form_sayisi"], 0)


if __name__ == "__main__":
    unittest.main()
