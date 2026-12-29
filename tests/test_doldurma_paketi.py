"""El yazısı ölçüm kümesi doldurma paketi (#184)."""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import pymupdf

from prototip.elyazisi import doldurma_paketi as dp
from prototip.elyazisi import kiyasla
from prototip.elyazisi.sozluk import varsayilan_sozlukler


class PlanTestleri(unittest.TestCase):
    def test_plan_tekrarlanir_ve_yazana_gore_bolunur(self):
        plan = dp.plan_uret()
        self.assertEqual(plan, dp.plan_uret())
        formlar = plan["formlar"].values()
        self.assertEqual(len(formlar), 40)
        self.assertEqual(sum(f["kisim"] == dp.KOR for f in formlar), 16)
        gelistirme = {f["yazan"] for f in formlar if f["kisim"] == dp.GELISTIRME}
        self.assertFalse(gelistirme & {f["yazan"] for f in formlar if f["kisim"] == dp.KOR})
        self.assertEqual(len({f["nusha_no"] for f in formlar}), 40)

    def test_her_formda_bos_acik_uclu_var_ve_kor_yanitlar_gelistirmede_gecmez(self):
        metinler = {dp.GELISTIRME: set(), dp.KOR: set()}
        for f in dp.plan_uret()["formlar"].values():
            acik = [a["deger"] for k, a in f["alanlar"].items() if k.startswith("ACIK")]
            self.assertIn(acik.count(None), (1, 2))
            metinler[f["kisim"]] |= {dp.turkce_kucult(m) for m in acik if m}
        self.assertFalse(metinler[dp.GELISTIRME] & metinler[dp.KOR])

    def test_karsiliklar_uygulamanin_listesinde_disaridakiler_degil(self):
        listeler = varsayilan_sozlukler()
        for degerler, kod in ((dp.BOLUM_TAM + dp.BOLUM_BENZER, "UST_BOLUM"), (dp.PROGRAM_TAM, "UST_PROGRAM"),
                              (dp.UYRUK_TAM + dp.UYRUK_YABANCI, "UST_UYRUK"),
                              ([n for _, n in dp.BOLUM_KISA], "UST_BOLUM"), ([n for _, n in dp.PROGRAM_KISA], "UST_PROGRAM"),
                              ([n for _, n in dp.UYRUK_KISA], "UST_UYRUK")):
            for deger in degerler:
                self.assertIn(deger, listeler[kod])
        for deger in dp.BOLUM_DISI:
            self.assertNotIn(deger, listeler["UST_BOLUM"])

    def test_buyuk_harf_turkce_ve_kisaltmanin_karsiligi_yazili(self):
        self.assertEqual(dp._buyut("Bilişim ışığı"), "BİLİŞİM IŞIĞI")
        self.assertEqual(dp._alan("YBS", "Yönetim Bilişim Sistemleri", False)["norm"], "Yönetim Bilişim Sistemleri")
        self.assertNotIn("norm", dp._alan("Hemşirelik", "Hemşirelik", True))

    def test_gecersiz_sayilar_reddedilir(self):
        for ayar in ({"yazan": 2, "kor": 2}, {"ilk_no": 0}, {"ilk_no": 65535}):
            with self.assertRaises(ValueError):
                dp.plan_uret(**ayar)


class PaketTestleri(unittest.TestCase):
    def test_karisik_tarama_formlara_ayrilir_ve_olculebilir(self):
        with tempfile.TemporaryDirectory() as td:
            paket = Path(td) / "ölçüm paketi"
            plan = dp.paket_uret(paket, yazan=2, kor=1)
            with pymupdf.open(paket / "yazma-listesi.pdf") as doc:
                self.assertEqual(len(doc), 2)
                metin = " ".join(doc[0].get_text().split())
                self.assertIn("N-005001", metin)
                self.assertIn("boş bırakın", metin)
            with self.assertRaises(FileExistsError):
                dp.paket_uret(paket)

            # F-01 ve F-05 karışık sırada tam, F-02'nin tek sayfası eksik, F-03 iki kez taranmış.
            tarama = Path(td) / "tarama.pdf"
            with pymupdf.open(paket / "formlar.pdf") as kaynak, pymupdf.open() as cikti:
                for sayfa in (9, 0, 2, 8, 1, 4, 5, 4):
                    pix = kaynak[sayfa].get_pixmap(dpi=200, colorspace=pymupdf.csGRAY)
                    yeni = cikti.new_page(width=595, height=842)
                    yeni.insert_image(yeni.rect, stream=pix.tobytes("png"))
                cikti.save(tarama)
            rapor = dp.tarama_bol(paket, [tarama])
            self.assertEqual(rapor["yazilan"], ["F-01", "F-05"])
            self.assertEqual((rapor["eksik"], rapor["cift"]), (["F-02"], ["F-03"]))
            self.assertEqual(rapor["taranmayan"], ["F-04", "F-06", "F-07", "F-08"])
            self.assertEqual((rapor["okunamayan"], rapor["listede_olmayan"]), ([], []))

            bek = json.loads((paket / dp.GELISTIRME / "beklenen.json").read_text(encoding="utf-8"))
            self.assertEqual(bek["referans_formlar"]["F-01"], plan["formlar"]["F-01"]["alanlar"])
            hazir = kiyasla.klasor_hazirla(paket / dp.KOR)
            self.assertEqual([ad for _, _, ad in hazir["formlar"]], ["F-05"])
            self.assertEqual(set(hazir["kisa"] + hazir["acik"]), set(bek["referans_formlar"]["F-01"]))

    def test_komut_satiri(self):
        with tempfile.TemporaryDirectory() as td:
            hedef = str(Path(td) / "p")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(dp.main(["uret", "--hedef", hedef, "--yazan", "1", "--kor", "0"]), 0)
                self.assertEqual(dp.main(["uret", "--hedef", hedef]), 1)


if __name__ == "__main__":
    unittest.main()
