"""Okuma Önizleme verisi testleri (#76). Yalnızca depodaki sentetik formlar."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
import pymupdf

from prototip.birlesik.onizleme import main, onizleme_uret
from prototip.sozlesme import okuyucu as o
from prototip.sozlesme import olc

ADAY = Path("docs") / "arastirma" / "pilot-ornekleri" / "aday-form"


def _goruntu(yol: Path) -> np.ndarray:
    return cv2.imdecode(np.frombuffer(yol.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)


def _alanlar(veri: dict) -> dict[str, dict]:
    return {a["alan_kodu"]: a for s in veri["sayfalar"] for a in s["alanlar"]}


class OnizlemeTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = o.sozlesme_yukle(ADAY / "aday-form-geometri.json", ADAY / "aday-form-bos.pdf")
        with pymupdf.open(ADAY / "aday-form-sentetik.pdf") as d:
            cls.sentetik = olc._sayfa_goruntuleri(d)
        cls.tarama = olc.tarama_taklidi(cls.sentetik, "300 dpi")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.klasor = Path(tmp.name) / "önizleme çıktısı"  # Türkçe karakter ve boşluk içeren yol

    def test_kararlar_okuyucuyla_ayni_ve_alanlarin_hepsi_gorunur(self):
        veri = onizleme_uret(self.tarama, self.s, self.klasor, "doğrulanmış")
        alanlar = _alanlar(veri)
        self.assertEqual(len(alanlar), 35)
        self.assertTrue(veri["form_okundu"])
        for k in o.oku(self.tarama, self.s, "doğrulanmış")["alanlar"]:
            a = alanlar[k["alan_kodu"]]
            self.assertEqual((a["durum"], a["deger"], a["inceleme_karari"], a["inceleme_gerekcesi"]),
                             (k["durum"], k["deger"], k["inceleme_karari"], k.get("inceleme_gerekcesi")))
            self.assertEqual([b["doluluk"] for b in a["kutular"]], k["doluluk"])
        self.assertEqual(veri["ozet"], {"kabul": 25, "inceleme": 10, "hata": 0})
        self.assertEqual(alanlar["UST_BOLUM"]["inceleme_gerekcesi"], "otomatik_okuyucu_yok")
        self.assertEqual([b["secenek"] for b in alanlar["OLCEK_02"]["kutular"] if b["secili"]], ["2", "4"])
        self.assertEqual(alanlar["OLCEK_01"]["kutular"][0]["etiket"], "Kesinlikle katılıyorum")
        self.assertEqual(json.loads((self.klasor / "onizleme.json").read_text(encoding="utf-8")), veri)

    def test_kutular_esnemis_taramada_basili_cerceveye_oturur(self):
        esnek = olc.tarama_taklidi([olc.dikey_esneme(g) for g in self.sentetik], "300 dpi")
        veri = onizleme_uret(esnek, self.s, self.klasor, "doğrulanmış")
        olculen = 0
        for sayfa in veri["sayfalar"]:
            gri = _goruntu(self.klasor / sayfa["goruntu"])
            h, w = gri.shape
            self.assertEqual((w, h), (sayfa["genislik"], sayfa["yukseklik"]))
            for a in sayfa["alanlar"]:
                for b in a["kutular"]:
                    k = b["konum"]
                    for y in (k["y"] * h, (k["y"] + k["h"]) * h):  # üst ve alt çerçeve çizgisi ±2 pikselde olmalı
                        x0, x1 = int((k["x"] + k["w"] * 0.2) * w), int((k["x"] + k["w"] * 0.8) * w)
                        serit = gri[int(round(y)) - 2:int(round(y)) + 3, x0:x1]
                        self.assertLess(serit.mean(axis=1).min(), 170, f"{a['alan_kodu']} {b['secenek']}")
                        olculen += 1
        self.assertEqual(olculen, 26 * 5 * 2)

    def test_hizalanamayan_sayfa_kirmizi_ve_ham_goruntuyle_gosterilir(self):
        veri = onizleme_uret([self.tarama[0], np.full_like(self.tarama[1], 255)], self.s, self.klasor, "doğrulanmış")
        birinci, ikinci = veri["sayfalar"]
        self.assertFalse(veri["form_okundu"])
        self.assertFalse(ikinci["hizalandi"])
        self.assertEqual((ikinci["gerekce"], ikinci["alanlar"]), ("kose_bulunamadi", []))
        self.assertTrue((self.klasor / ikinci["goruntu"]).is_file())
        # Hizalanan sayfa görünür ama form okunmadığı için hiçbir alanı kabul edilmiş görünmez.
        self.assertTrue(birinci["alanlar"])
        self.assertEqual({a["sinif"] for a in birinci["alanlar"]}, {"inceleme"})
        self.assertEqual({a["inceleme_gerekcesi"] for a in birinci["alanlar"]}, {"kose_bulunamadi"})
        self.assertEqual(veri["eksik_sayfalar"], [2])

    def test_gruplamasiz_ve_tekrarlanan_sayfada_yesil_alan_yok(self):
        tekrar = [self.tarama[0], self.tarama[0]]
        for girdi, gruplama, gerekce in ((self.tarama, None, "belirsiz_eslesme"),
                                         (tekrar, "doğrulanmış", "tekrarlanan_sayfa")):
            veri = onizleme_uret(girdi, self.s, self.klasor, gruplama,
                                 ek_kayitlar=[{"alan_kodu": "UST_BOLUM", "durum": "boş", "inceleme_karari": o.KABUL}])
            self.assertEqual(veri["inceleme_gerekcesi"], gerekce)
            self.assertEqual(veri["ozet"]["kabul"], 0)
            self.assertEqual(len(veri["sayfalar"]), 2)

    def test_eksik_sayfanin_alanlari_listelenir(self):
        veri = onizleme_uret(self.tarama[:1], self.s, self.klasor)
        self.assertTrue(veri["form_okundu"])
        self.assertEqual(veri["eksik_sayfalar"], [2])
        self.assertEqual(len(veri["gosterilemeyen_alanlar"]), 16)
        self.assertEqual(len(_alanlar(veri)) + 16, 35)

    def test_ek_kayit_el_yazisini_ekler_olcek_kararini_degistirmez(self):
        veri = onizleme_uret(self.tarama, self.s, self.klasor, "doğrulanmış", ek_kayitlar=[
            {"alan_kodu": "UST_UYRUK", "durum": "okunabilir", "deger": None, "ham_deger": "Turkiye",
             "norm_deger": "Türkiye", "inceleme_karari": o.INCELEME, "inceleme_gerekcesi": "guven_puani_yok"},
            {"alan_kodu": "OLCEK_02", "durum": "tek seçim", "deger": "1", "inceleme_karari": o.KABUL},
        ])
        alanlar = _alanlar(veri)
        self.assertEqual((alanlar["UST_UYRUK"]["ham_deger"], alanlar["UST_UYRUK"]["norm_deger"]), ("Turkiye", "Türkiye"))
        self.assertEqual((alanlar["OLCEK_02"]["sinif"], alanlar["OLCEK_02"]["deger"]), ("inceleme", "2;4"))

    def test_yedi_soru_turunun_hepsi_konumlanir(self):
        s = o.sozlesme_yukle(ADAY / "turler-ornek-geometri.json", ADAY / "turler-ornek-bos.pdf")
        veri = onizleme_uret(ADAY / "turler-ornek-sentetik.pdf", s, self.klasor, "doğrulanmış")
        alanlar = _alanlar(veri)
        self.assertEqual({a["soru_turu"] for a in alanlar.values()},
                         {"kisa_yazi", "olcek", "evet_hayir", "tek_secim", "coklu_secim", "kutucuklu_sayi", "acik_uclu"})
        for a in alanlar.values():
            for k in [a["konum"]] + [b["konum"] for b in a["kutular"]]:
                self.assertTrue(k["w"] > 0 and k["h"] > 0 and k["x"] + k["w"] <= 1.0001 and k["y"] + k["h"] <= 1.0001)
        self.assertEqual((len(alanlar["SAYI_01"]["kutular"]), alanlar["SAYI_01"]["kutular"][0]["etiket"]), (20, "0"))
        self.assertEqual(veri["ozet"], {"kabul": 10, "inceleme": 3, "hata": 0})
        self.assertEqual([b["secenek"] for b in alanlar["SAYI_01"]["kutular"] if b["secili"]], ["h1_0", "h2_6"])

    def test_komut_satiri_katmani_cizer(self):
        self.assertEqual(main(["--pdf", str(ADAY / "aday-form-sentetik.pdf"), "--geometri", str(ADAY / "aday-form-geometri.json"),
                               "--sablon", str(ADAY / "aday-form-bos.pdf"), "--gruplama", "doğrulanmış",
                               "--cikti", str(self.klasor), "--ciz"]), 0)
        self.assertTrue((self.klasor / "katman-1.png").is_file() and (self.klasor / "katman-2.png").is_file())


if __name__ == "__main__":
    unittest.main()
