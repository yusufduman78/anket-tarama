"""Numaralı nüsha baskısı: SQLite defteri, API ve Stüdyo'da numaralı form kaydı (#105)."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest import mock

import numpy as np
import pymupdf
from fastapi.testclient import TestClient

from prototip.sablon import studyo
from prototip.sozlesme import okuyucu
from prototip.sozlesme.nusha_kodu import MAX_NUSHA_NO
from uygulama.api import baski
from uygulama.api.baski import BaskiDefteri, BaskiHatasi
from uygulama.api.oturum import ADAY_FORM_KLASORU
from uygulama.api.sunucu import uygulama_olustur

V2_GEO = ADAY_FORM_KLASORU / "aday-form-v2-geometri.json"
V2_PDF = ADAY_FORM_KLASORU / "aday-form-v2-bos.pdf"
V1_GEO = ADAY_FORM_KLASORU / "aday-form-geometri.json"
V1_PDF = ADAY_FORM_KLASORU / "aday-form-bos.pdf"


def _gri(sayfa: pymupdf.Page) -> np.ndarray:
    pix = sayfa.get_pixmap(dpi=300, colorspace=pymupdf.csGRAY, alpha=False)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()


class BaskiDefteriTestleri(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.kok = Path(self._td.name)
        self.defter = BaskiDefteri(self.kok)

    def tearDown(self):
        self._td.cleanup()

    def test_ardisik_baskilar_kaldigi_yerden_devam_eder(self):
        self.assertEqual(self.defter.sonraki_no(), 1)
        a = self.defter.bas("aday-v2", V2_GEO, V2_PDF, 3)
        b = self.defter.bas("aday-v2", V2_GEO, V2_PDF, 2)
        self.assertEqual((a["ilk_no"], a["son_no"], a["sayfa_sayisi"]), (1, 3, 6))
        self.assertEqual((b["ilk_no"], b["son_no"]), (4, 5))
        self.assertEqual((b["ilk_etiket"], b["son_etiket"]), ("N-000004", "N-000005"))
        self.assertEqual(self.defter.sonraki_no(), 6)
        self.assertEqual([k["id"] for k in self.defter.listele()], [b["id"], a["id"]])

    def test_defter_yeniden_acilinca_numaralar_korunur(self):
        self.defter.bas("aday-v2", V2_GEO, V2_PDF, 4)
        self.assertEqual(BaskiDefteri(self.kok).sonraki_no(), 5)

    def test_basilan_pdf_her_kagida_dogru_numarayi_basar(self):
        self.defter.bas("aday-v2", V2_GEO, V2_PDF, 2)
        kayit = self.defter.bas("aday-v2", V2_GEO, V2_PDF, 2)
        s = okuyucu.sozlesme_yukle(V2_GEO, V2_PDF)
        with pymupdf.open(self.defter.pdf_yolu(kayit)) as d:
            self.assertEqual(len(d), 4)
            okunan = [(h.sayfa, h.nusha_no) for h in (okuyucu.sayfa_hizala(_gri(p), s) for p in d)]
        self.assertEqual(okunan, [(1, 3), (2, 3), (1, 4), (2, 4)])

    def test_nusha_kodsuz_sablon_reddedilir_ve_numara_harcanmaz(self):
        with self.assertRaises(BaskiHatasi):
            self.defter.bas("aday-v1", V1_GEO, V1_PDF, 5)
        self.assertEqual(self.defter.sonraki_no(), 1)

    def test_gecersiz_adet_reddedilir(self):
        for adet in (0, -1, baski.EN_FAZLA_ADET + 1, True, 2.5):
            with self.subTest(adet=adet), self.assertRaises(BaskiHatasi):
                self.defter.bas("aday-v2", V2_GEO, V2_PDF, adet)
        self.assertEqual(self.defter.listele(), [])

    def test_numara_tasmasi_reddedilir(self):
        with self.defter._baglan() as db:
            db.execute(
                "INSERT INTO baskilar (sablon_id, sablon_surumu, ilk_no, son_no, adet, sayfa_sayisi, dosya, olusturma_utc)"
                " VALUES ('x', 'x', 1, ?, ?, 0, 'x.pdf', '2026-01-01T00:00:00+00:00')",
                (MAX_NUSHA_NO - 1, MAX_NUSHA_NO - 1),
            )
        with self.assertRaises(BaskiHatasi):
            self.defter.bas("aday-v2", V2_GEO, V2_PDF, 2)
        self.assertEqual(self.defter.bas("aday-v2", V2_GEO, V2_PDF, 1)["son_no"], MAX_NUSHA_NO)

    def test_uretim_hatasinda_numara_harcanmaz(self):
        uretici = baski._uretici()
        with mock.patch.object(uretici, "numarali_nushalar_uret", side_effect=RuntimeError("disk dolu")):
            with self.assertRaises(RuntimeError):
                self.defter.bas("aday-v2", V2_GEO, V2_PDF, 3)
        self.assertEqual(self.defter.sonraki_no(), 1)
        self.assertEqual(list(self.defter.pdf_klasoru.glob("*.pdf")) if self.defter.pdf_klasoru.exists() else [], [])

    def test_es_zamanli_baskilar_cakismaz(self):
        sonuclar: list[dict] = []
        hatalar: list[BaseException] = []

        def bas():
            try:
                sonuclar.append(self.defter.bas("aday-v2", V2_GEO, V2_PDF, 2))
            except BaseException as exc:  # pragma: no cover - testi düşürmek için toplanır
                hatalar.append(exc)

        iplikler = [threading.Thread(target=bas) for _ in range(4)]
        for t in iplikler:
            t.start()
        for t in iplikler:
            t.join()
        self.assertEqual(hatalar, [])
        numaralar = sorted(n for k in sonuclar for n in range(k["ilk_no"], k["son_no"] + 1))
        self.assertEqual(numaralar, list(range(1, 9)))


class BaskiApiTestleri(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        tmp = Path(self._td.name)
        app = uygulama_olustur(oturum_koku=tmp / "oturumlar", web_dist=tmp / "bos_dist")
        self.c = TestClient(app, base_url="http://127.0.0.1")

    def tearDown(self):
        self._td.cleanup()

    def test_sablon_listesinde_nusha_bilgisi(self):
        nusha = {s["id"]: s["nusha_kodlu"] for s in self.c.get("/api/sablonlar").json()["sablonlar"]}
        self.assertTrue(nusha["aday-v2"])
        self.assertFalse(nusha["aday-v1"])

    def test_baski_olustur_listele_indir(self):
        self.assertEqual(self.c.get("/api/baskilar").json(), {"sonraki_no": 1, "baskilar": []})
        r = self.c.post("/api/baskilar", json={"sablon_id": "aday-v2", "adet": 2})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["sonraki_no"], 3)
        kayit = r.json()["baski"]
        self.assertEqual(kayit["dosya"], "aday-v2-N-000001-N-000002.pdf")
        liste = self.c.get("/api/baskilar").json()
        self.assertEqual([k["id"] for k in liste["baskilar"]], [kayit["id"]])
        pdf = self.c.get(f"/api/baskilar/{kayit['id']}/pdf")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.headers["content-type"], "application/pdf")
        with pymupdf.open(stream=pdf.content, filetype="pdf") as d:
            self.assertEqual(len(d), 4)

    def test_hatali_istekler(self):
        self.assertEqual(self.c.post("/api/baskilar", json={"sablon_id": "aday-v1", "adet": 2}).status_code, 422)
        self.assertEqual(self.c.post("/api/baskilar", json={"sablon_id": "aday-v2", "adet": 0}).status_code, 422)
        self.assertEqual(self.c.post("/api/baskilar", json={"sablon_id": "yok", "adet": 1}).status_code, 404)
        self.assertEqual(self.c.get("/api/baskilar/99/pdf").status_code, 404)
        self.assertEqual(self.c.get("/api/baskilar").json()["sonraki_no"], 1)


class StudyoNushaTestleri(unittest.TestCase):
    def test_numarali_form_kaydedilir_ve_basilabilir(self):
        tanim = json.loads((ADAY_FORM_KLASORU / "aday-form-tanim.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            kok = Path(td)
            tanim.update(sablon_surumu="numarali-deneme", sablon_kodu=studyo.bos_sablon_kodu(kok / "sablonlar"),
                         nusha_kodu=True)
            k = studyo.kaydet(tanim, kok / "sablonlar")
            geo = json.loads(Path(k["geometri"]).read_text(encoding="utf-8"))
            self.assertIn("nusha_kodu", geo)
            kayit = BaskiDefteri(kok).bas("numarali-deneme", Path(k["geometri"]), Path(k["sablon_pdf"]), 1)
            self.assertEqual(kayit["sablon_surumu"], "numarali-deneme")


if __name__ == "__main__":
    unittest.main()
