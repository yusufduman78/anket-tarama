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

    def test_renkli_pdf_goruntusu_opencv_gri_donusumunu_korur(self):
        renkli = np.full((40, 60, 3), 255, dtype=np.uint8)
        renkli[8:32, 8:28] = (192, 63, 20)
        renkli[8:32, 36:52] = (255, 191, 255)

        for uzanti in (".jpg", ".png"):
            with self.subTest(uzanti=uzanti), pymupdf.open() as belge:
                sayfa = belge.new_page(width=60, height=40)
                basarili, veri = cv2.imencode(uzanti, renkli)
                self.assertTrue(basarili)
                xref = sayfa.insert_image(sayfa.rect, stream=veri.tobytes())
                gomulu = np.frombuffer(belge.extract_image(xref)["image"], dtype=np.uint8)
                beklenen = cv2.imdecode(gomulu, cv2.IMREAD_GRAYSCALE)
                np.testing.assert_array_equal(o._pdf_sayfa_goruntusu(belge, sayfa), beklenen)

    def test_ters_taranmis_sayfa_duzeltilir(self):
        sayfalar = [cv2.rotate(g, cv2.ROTATE_180) for g in olc.tarama_taklidi(self.sentetik, "300 dpi")]
        c = o.oku(sayfalar, self.s, "doğrulanmış")
        self.assertEqual(c["ters_sayfalar"], [1, 2])
        self.assertEqual(olc.form_karsilastir(c, self.ref)["yanlis"], [])

    def test_gri_basilmis_optik_kod_okunur(self):
        for yarim_ton in (True, False):
            c = o.oku([olc.kodu_gri_bas(self.sentetik[0], self.s, yarim_ton)], self.s)
            self.assertEqual(c["hizalama"][0]["sayfa"], 1, c["notlar"])

    def test_benekli_taranan_kose_karesi_bulunur(self):
        """Açık tonerle benekli çıkan köşe karesi doluluk eşiğine takılmamalı (#129)."""
        g = olc.tarama_taklidi(self.sentetik, "300 dpi")[0].copy()
        cx, cy = o.kose_bul(g, self.s)[0]  # tarama taklidi sayfayı kaydırır: karenin gerçek yeri
        yari = self.s.geometri["kose_isaretleri"]["boyut_mm"] * g.shape[1] / self.s.sayfa_mm[0] / 2 + 2
        x0, x1, y0, y1 = int(cx - yari), int(cx + yari), int(cy - yari), int(cy + yari)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        g[y0:y1, x0:x1][(xx + yy) % 3 == 0] = 255  # karenin üçte biri beyaz benek: doluluk ~0,67
        c = o.oku([g], self.s)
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

    def test_gercek_taramadaki_silik_carpi_bos_sayilmaz(self):
        # Nüsha 07, soru 17: 2. kutuda bastırmadan çizilmiş çarpı (doluluk 0,0128) "boş" kabul ediliyordu.
        s = o.sozlesme_yukle(ADAY / "aday-form-v2-geometri.json", ADAY / "aday-form-v2-bos.pdf")
        c = o.oku(KLASOR / "tarama-2026-12-09" / "nusha-07.pdf", s)
        a = next(a for a in c["alanlar"] if a["alan_kodu"] == "OLCEK_17")
        self.assertEqual((a["inceleme_karari"], a.get("inceleme_gerekcesi"), a["deger"]),
                         (o.INCELEME, "belirsiz_isaret", None))

    def test_silik_carpi_incelemeye_gider_bos_form_bos_kalir(self):
        for renk in (None, 0.90, 0.86):
            with pymupdf.open(ADAY / "aday-form-bos.pdf") as d:
                if renk is not None:
                    for satir in self.s.geometri["olcek_satirlari"]:
                        olc._carpi(d[satir["sayfa"] - 1], satir["kutular"][1], renk=(renk,) * 3)
                sayfalar = olc._sayfa_goruntuleri(d)
            for profil in ("300 dpi", "200 dpi"):
                c = o.oku(olc.tarama_taklidi(sayfalar, profil), self.s, "doğrulanmış")
                satirlar = [a for a in c["alanlar"] if a["alan_kodu"].startswith("OLCEK_")]
                self.assertEqual(len(satirlar), 26)
                bos = [a["alan_kodu"] for a in satirlar if a["durum"] == "boş"]
                with self.subTest(renk=renk, profil=profil):
                    self.assertEqual(len(bos), 26 if renk is None else 0, bos)

    def test_kutu_ici_yazi_ve_koridor_tasmasi_incelemeye_gider_buyuk_carpi_kabul_edilir(self):
        sayfalar, _ = olc.emniyet_formu(ADAY / "aday-form-bos.pdf", self.s)
        c = o.oku(olc.tarama_taklidi(sayfalar, "300 dpi"), self.s, "doğrulanmış")
        alanlar = {a["alan_kodu"]: a for a in c["alanlar"]}
        for kod in ("OLCEK_02", "OLCEK_20"):
            self.assertEqual(alanlar[kod]["inceleme_gerekcesi"], "tek_iz_degil", kod)
            self.assertEqual(alanlar[kod]["inceleme_karari"], o.INCELEME, kod)
        # Koridordaki kopuk izler ve işaretin iki yanına taşan iptal çizgileri incelemeye gider.
        for kod in ("OLCEK_06", "OLCEK_21", "OLCEK_12", "OLCEK_09", "OLCEK_11", "OLCEK_13"):
            self.assertEqual(alanlar[kod].get("inceleme_gerekcesi"), "koridor_tasma", kod)
            self.assertEqual(alanlar[kod]["inceleme_karari"], o.INCELEME, kod)
            self.assertIsNone(alanlar[kod]["deger"], kod)
        # İşaretten kopmadan koridora taşan tik tek işarettir; kuyruk yan kutuya girerse incelemeye gider.
        self.assertEqual((alanlar["OLCEK_04"]["deger"], alanlar["OLCEK_04"]["inceleme_karari"]), ("2", o.KABUL))
        self.assertEqual(alanlar["OLCEK_10"]["inceleme_karari"], o.INCELEME)
        self.assertEqual((alanlar["OLCEK_08"]["durum"], alanlar["OLCEK_08"]["deger"], alanlar["OLCEK_08"]["inceleme_karari"]),
                         ("tek seçim", "2", o.KABUL))
        self.assertEqual((alanlar["OLCEK_01"]["durum"], alanlar["OLCEK_01"]["inceleme_karari"]), ("boş", o.KABUL))

    def test_gruplanmamis_cok_sayfali_girdi_birlestirilmez(self):
        c = o.oku(olc.tarama_taklidi(self.sentetik, "300 dpi"), self.s)
        self.assertEqual(c["inceleme_gerekcesi"], "belirsiz_eslesme")
        self.assertEqual(c["birlesik_form_sayisi"], 0)

    def test_yeni_soru_turleri_dogru_okunur(self):
        s_turler = o.sozlesme_yukle(ADAY / "turler-ornek-geometri.json", ADAY / "turler-ornek-bos.pdf")
        ref_tum = json.loads((ADAY / "turler-ornek-beklenen.json").read_text(encoding="utf-8"))["referans_formlar"]["TURLER-A"]
        with pymupdf.open(ADAY / "turler-ornek-sentetik.pdf") as d:
            sayfalar = olc._sayfa_goruntuleri(d)
        c = o.oku(olc.tarama_taklidi(sayfalar, "300 dpi"), s_turler, "doğrulanmış")
        self.assertEqual(c["birlesik_form_sayisi"], 1)
        alanlar = {a["alan_kodu"]: a for a in c["alanlar"]}
        self.assertEqual(len(alanlar), 10)
        for kod, a in alanlar.items():
            self.assertEqual(a["inceleme_karari"], o.KABUL, f"{kod}: {a.get('inceleme_gerekcesi')}")
            self.assertEqual((a["durum"], a["deger"]), (ref_tum[kod]["durum"], ref_tum[kod]["deger"]), kod)

    def test_yeni_soru_turleri_zor_vakalar_ve_eksik_sayfa(self):
        s_turler = o.sozlesme_yukle(ADAY / "turler-ornek-geometri.json", ADAY / "turler-ornek-bos.pdf")
        sayfalar, beklenen = olc.turler_zor_formu(ADAY / "turler-ornek-bos.pdf", s_turler)
        c = o.oku(olc.tarama_taklidi(sayfalar, "300 dpi"), s_turler, "doğrulanmış")
        alanlar = {a["alan_kodu"]: a for a in c["alanlar"]}
        for kod, (gerekce, deger) in beklenen.items():
            if gerekce:
                self.assertEqual(alanlar[kod]["inceleme_gerekcesi"], gerekce, kod)
                self.assertEqual(alanlar[kod]["inceleme_karari"], o.INCELEME, kod)
            else:
                self.assertEqual(alanlar[kod]["inceleme_karari"], o.KABUL, kod)
                self.assertEqual(f"{alanlar[kod]['durum']} {alanlar[kod]['deger']}", deger, kod)

        c_eksik = o.oku([olc.tarama_taklidi(sayfalar, "300 dpi")[0]], s_turler)
        sayfa2 = {a["alan_kodu"]: a for a in c_eksik["alanlar"] if a.get("inceleme_gerekcesi") == "eksik_sayfa"}
        self.assertIn("SAYI_01", sayfa2)
        self.assertEqual(sayfa2["SAYI_01"]["durum"], "görüntü eksik")


if __name__ == "__main__":
    unittest.main()
