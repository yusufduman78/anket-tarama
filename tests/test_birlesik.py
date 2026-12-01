"""Birleşik anket okuyucu ve #17/#18 dışa aktarıcı testleri."""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import tempfile
import unittest

import cv2
import numpy as np
import pymupdf

from prototip.birlesik import (
    INCELEME_KUYRUGU_SUTUNLARI,
    KATMAN_A_SUTUNLARI,
    TUM_ALAN_SIRASI,
    disa_aktar,
    form_oku,
    inceleme_kuyrugu,
    katman_a_satirlari,
    katman_b_satiri,
    olcek_satir_kirpimlari_uret,
)
from prototip.elyazisi import MotorSonucu
from prototip.olcek import okuyucu as olcek_okuyucu

PILOT_KLASOR = os.path.join("docs", "arastirma", "pilot-ornekleri")


def _png_oku(yol: str | Path) -> np.ndarray:
    veri = Path(yol).read_bytes()
    goruntu = cv2.imdecode(np.frombuffer(veri, np.uint8), cv2.IMREAD_GRAYSCALE)
    if goruntu is None:
        raise AssertionError(f"PNG okunamadı: {yol}")
    return goruntu


def _goruntulerden_pdf_yaz(goruntuler: list[np.ndarray], hedef_pdf: Path) -> None:
    doc = pymupdf.open()
    try:
        for gri in goruntuler:
            h, w = gri.shape[:2]
            ok, tampon = cv2.imencode(".png", gri)
            if not ok:
                raise AssertionError("PNG kodlanamadı")
            sayfa = doc.new_page(width=w * 72.0 / 150.0, height=h * 72.0 / 150.0)
            sayfa.insert_image(sayfa.rect, stream=tampon.tobytes())
        doc.save(str(hedef_pdf))
    finally:
        doc.close()


class _SahteMotor:
    ad = "sahte"

    def __init__(self, harita: dict[str, str], guven: float | None):
        self.harita = harita
        self.guven = guven

    def oku_kirpim(self, goruntu: np.ndarray, alan_kodu: str, bolum: str) -> MotorSonucu:
        return MotorSonucu(metin=self.harita.get(alan_kodu, ""), guven=self.guven, sure_sn=0.01)


class BirlesikAkisTestleri(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sablon = olcek_okuyucu.sablon_yukle(os.path.join(PILOT_KLASOR, "temiz.pdf"))
        with open(os.path.join(PILOT_KLASOR, "beklenen.json"), encoding="utf-8") as f:
            cls.beklenen = json.load(f)

    def test_tum_pilot_senaryolari_35_alan_ve_guvenli_gruplama(self):
        sonuclar = []
        for idx, senaryo in enumerate(self.beklenen["senaryolar"], 1):
            yol = os.path.join(PILOT_KLASOR, senaryo["girdi"])
            gruplama = senaryo.get("girdi_baglami", {}).get("sayfa_gruplamasi")
            sonuc = form_oku(yol, self.sablon, form_id=f"PILOT-{idx:04d}", sayfa_gruplamasi=gruplama)
            sonuclar.append((senaryo, sonuc))

            if senaryo["beklenen"].get("birlesik_form_sayisi") == 0:
                self.assertEqual(sonuc["birlesik_form_sayisi"], 0)
                self.assertEqual(len(sonuc["katman_a"]), 1)
                self.assertEqual(sonuc["katman_a"][0]["alan_kodu"], "FORM_ESLESME")
                self.assertEqual(sonuc["katman_a"][0]["bolum"], "form")
                b = katman_b_satiri(sonuc)
                self.assertEqual(b["otomatik_kabul_sayisi"], 0)
            else:
                self.assertEqual(sonuc["birlesik_form_sayisi"], 1)
                self.assertEqual([s["alan_kodu"] for s in sonuc["katman_a"]], list(TUM_ALAN_SIRASI))
                self.assertEqual(len(sonuc["katman_a"]), 35)

            # Gruplama bilgisi olmadan çok sayfalı hiçbir PDF birleştirilmemeli (#15).
            gruplamasiz = form_oku(yol, self.sablon, form_id=f"GRUPSUZ-{idx:04d}")
            if senaryo["girdi"] not in {"eksik-sayfa.pdf", "soluk-cizgi-eksik-sayfa.pdf"}:
                self.assertEqual(gruplamasiz["birlesik_form_sayisi"], 0)
                self.assertEqual(katman_b_satiri(gruplamasiz)["otomatik_kabul_sayisi"], 0)

        # Eksik sayfa ve belirsiz eşleşme kuyrukta öncelik 1 olmalı.
        eksik_sonuc = next(s for sen, s in sonuclar if sen["girdi"] == "eksik-sayfa.pdf")
        kuyruk_eksik = inceleme_kuyrugu(eksik_sonuc["katman_a"])
        eksik_satirlar = [r for r in kuyruk_eksik if r["inceleme_gerekcesi"] == "eksik_sayfa"]
        self.assertEqual(len(eksik_satirlar), 16)
        self.assertTrue(all(r["oncelik"] == 1 for r in eksik_satirlar))

    def test_guven_olmayan_ham_metin_katman_b_ye_sizmaz(self):
        referans_metinler = {
            k: v["deger"]
            for k, v in self.beklenen["referans_formlar"]["PILOT-A"].items()
            if k.startswith(("UST_", "ACIK_"))
        }
        temiz_yol = os.path.join(PILOT_KLASOR, "temiz.pdf")

        # guven=None -> ham_deger korunur ama son_deger ve Katman B boş (None) kalır.
        guvensiz_motor = _SahteMotor(referans_metinler, guven=None)
        guvensiz_sonuc = form_oku(
            temiz_yol, self.sablon, form_id="T-NONE",
            motor=guvensiz_motor, sayfa_gruplamasi="doğrulanmış",
        )
        satirlar = {s["alan_kodu"]: s for s in guvensiz_sonuc["katman_a"]}
        self.assertEqual(satirlar["UST_BOLUM"]["ham_deger"], "Bilişim")
        self.assertIsNone(satirlar["UST_BOLUM"]["son_deger"])
        self.assertEqual(satirlar["UST_BOLUM"]["inceleme_gerekcesi"], "guven_puani_yok")

        b_guvensiz = katman_b_satiri(guvensiz_sonuc)
        self.assertIsNone(b_guvensiz["UST_BOLUM"])
        self.assertIsNone(b_guvensiz["ACIK_01"])
        self.assertEqual(b_guvensiz["OLCEK_01"], "1")
        self.assertIsNone(b_guvensiz["OLCEK_02"])  # çoklu işaret sızmamalı
        self.assertEqual(b_guvensiz["otomatik_kabul_sayisi"], 25)

        # guven=0.95 -> 9 metin alanı + 25 ölçek = 34 otomatik kabul Katman B'ye aktarılır.
        guvenli_motor = _SahteMotor(referans_metinler, guven=0.95)
        guvenli_sonuc = form_oku(
            temiz_yol, self.sablon, form_id="T-OK",
            motor=guvenli_motor, sayfa_gruplamasi="doğrulanmış",
        )
        b_guvenli = katman_b_satiri(guvenli_sonuc)
        self.assertEqual(b_guvenli["UST_BOLUM"], "Bilişim")
        self.assertEqual(b_guvenli["ACIK_05"], "Daha fazla proje desteği")
        self.assertEqual(b_guvenli["otomatik_kabul_sayisi"], 34)
        self.assertEqual(b_guvenli["inceleme_sayisi"], 1)  # yalnızca OLCEK_02

    def test_disa_aktar_utf8_bom_sutunlar_ve_oncelik_sirasi(self):
        formlar = [
            form_oku(
                os.path.join(PILOT_KLASOR, "temiz.pdf"),
                self.sablon, form_id="F-001", sayfa_gruplamasi="doğrulanmış",
            ),
            form_oku(
                os.path.join(PILOT_KLASOR, "belirsiz-eslesme.pdf"),
                self.sablon, form_id="F-002", sayfa_gruplamasi="doğrulanmamış",
            ),
            form_oku(
                os.path.join(PILOT_KLASOR, "eksik-sayfa.pdf"),
                self.sablon, form_id="F-003", sayfa_gruplamasi="doğrulanmış",
            ),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            yollar = disa_aktar(formlar, tmpdir)

            # 1. Katman A CSV UTF-8 BOM ve tam 16 sütun kontrolü
            with open(yollar["katman_a_csv"], "rb") as fb:
                self.assertTrue(fb.read(3) == b"\xef\xbb\xbf")
            with open(yollar["katman_a_csv"], encoding="utf-8-sig", newline="") as f:
                okuyucu = csv.DictReader(f)
                self.assertEqual(tuple(okuyucu.fieldnames or ()), KATMAN_A_SUTUNLARI)
                a_satirlar = list(okuyucu)
            self.assertEqual(len(a_satirlar), len(katman_a_satirlari(formlar)))

            # 2. Katman A JSONL kontrolü
            with open(yollar["katman_a_jsonl"], encoding="utf-8") as f:
                jsonl_satirlar = [json.loads(line) for line in f]
            self.assertEqual(len(jsonl_satirlar), len(a_satirlar))

            # 3. Katman B CSV 35 alan sütunu kontrolü
            with open(yollar["katman_b_csv"], encoding="utf-8-sig", newline="") as f:
                b_okuyucu = csv.DictReader(f)
                for kod in TUM_ALAN_SIRASI:
                    self.assertIn(kod, b_okuyucu.fieldnames or ())
                b_satirlar = list(b_okuyucu)
            self.assertEqual(len(b_satirlar), 3)

            # 4. İnceleme kuyruğu monoton öncelik sırası (1 <= 2 <= 3 <= 4)
            with open(yollar["inceleme_kuyrugu_csv"], encoding="utf-8-sig", newline="") as f:
                k_okuyucu = csv.DictReader(f)
                self.assertEqual(tuple(k_okuyucu.fieldnames or ()), INCELEME_KUYRUGU_SUTUNLARI)
                oncelikler = [int(r["oncelik"]) for r in k_okuyucu]
            self.assertEqual(oncelikler, sorted(oncelikler))
            self.assertEqual(set(oncelikler), {1, 2, 3, 4})

    def test_olcek_cift_isaret_kirpimi_soru_ve_bes_sikki_kapsar(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            kok = Path(tmpdir)
            kirpim_dir = kok / "kirpimlar"
            cikti_dir = kok / "cikti"

            temiz_sonuc = form_oku(
                os.path.join(PILOT_KLASOR, "temiz.pdf"),
                self.sablon,
                form_id="F-TEMIZ",
                sayfa_gruplamasi="doğrulanmış",
                kirpim_klasoru=str(kirpim_dir),
            )
            ters_sonuc = form_oku(
                os.path.join(PILOT_KLASOR, "ters-sira.pdf"),
                self.sablon,
                form_id="F-TERS",
                sayfa_gruplamasi="doğrulanmış",
                kirpim_klasoru=str(kirpim_dir),
            )
            eksik_cizgi_sonuc = form_oku(
                os.path.join(PILOT_KLASOR, "eksik-satir-cizgisi.pdf"),
                self.sablon,
                form_id="F-CIZGI",
                sayfa_gruplamasi="doğrulanmış",
                kirpim_klasoru=str(kirpim_dir),
            )

            yollar = disa_aktar([temiz_sonuc, ters_sonuc, eksik_cizgi_sonuc], str(cikti_dir))

            for form_sonuc in (temiz_sonuc, ters_sonuc):
                satir_harita = {s["alan_kodu"]: s for s in form_sonuc["katman_a"]}
                self.assertIsNone(satir_harita["OLCEK_01"]["kirpim_referansi"])
                self.assertIsNone(satir_harita["OLCEK_03"]["kirpim_referansi"])

                kuyruk = inceleme_kuyrugu(form_sonuc["katman_a"])
                o2 = next(r for r in kuyruk if r["alan_kodu"] == "OLCEK_02")
                self.assertEqual(o2["oncelik"], 2)
                self.assertEqual(o2["durum"], "çoklu")
                self.assertTrue(o2["kirpim_referansi"])
                png_yolu = Path(o2["kirpim_referansi"])
                self.assertTrue(png_yolu.is_file())

                gri = _png_oku(png_yolu)
                h, w = gri.shape[:2]
                self.assertGreaterEqual(w, 950)
                self.assertGreaterEqual(h, 55)
                self.assertLessEqual(h, 80)
                self.assertGreater(int((gri[:, :260] < 160).sum()), 100)
                self.assertGreater(int((gri[:, 280:] < 160).sum()), 50)

            self.assertFalse((kirpim_dir / "F-TEMIZ_OLCEK_01.png").exists())

            cizgi_kuyruk = {r["alan_kodu"]: r for r in inceleme_kuyrugu(eksik_cizgi_sonuc["katman_a"])}
            for kod in ("OLCEK_02", "OLCEK_16", "OLCEK_17"):
                ref = cizgi_kuyruk[kod]["kirpim_referansi"]
                self.assertIsNotNone(ref)
                self.assertTrue(Path(ref).is_file())

            with open(yollar["inceleme_kuyrugu_csv"], encoding="utf-8-sig", newline="") as f:
                csv_satirlar = {
                    (r["form_id"], r["alan_kodu"]): r for r in csv.DictReader(f)
                }
            self.assertTrue(Path(csv_satirlar[("F-TEMIZ", "OLCEK_02")]["kirpim_referansi"]).is_file())

            with open(yollar["katman_a_jsonl"], encoding="utf-8") as f:
                jsonl_harita = {
                    (r["form_id"], r["alan_kodu"]): r for r in (json.loads(s) for s in f)
                }
            self.assertTrue(Path(jsonl_harita[("F-TERS", "OLCEK_02")]["kirpim_referansi"]).is_file())

            kutusuz = form_oku(
                os.path.join(PILOT_KLASOR, "temiz.pdf"),
                self.sablon,
                form_id="F-KUTU",
                sayfa_gruplamasi="doğrulanmış",
                kirpim_klasoru=None,
            )
            kutu_ref = next(s for s in kutusuz["katman_a"] if s["alan_kodu"] == "OLCEK_02")["kirpim_referansi"]
            parcalar = [int(p) for p in kutu_ref.split(",")]
            self.assertEqual(len(parcalar), 4)
            self.assertGreaterEqual(parcalar[2] - parcalar[0], 950)

    def test_olcek_eksik_sayfa_kirpimlari(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            kirpim_dir = Path(tmpdir) / "kirpimlar"

            eksik_sonuc = form_oku(
                os.path.join(PILOT_KLASOR, "eksik-sayfa.pdf"),
                self.sablon,
                form_id="F-EKSIK",
                sayfa_gruplamasi="doğrulanmış",
                kirpim_klasoru=str(kirpim_dir),
            )
            eksik_harita = {s["alan_kodu"]: s for s in eksik_sonuc["katman_a"]}
            for i in range(16, 27):
                kod = f"OLCEK_{i:02d}"
                self.assertEqual(eksik_harita[kod]["durum"], "görüntü eksik")
                self.assertIsNone(eksik_harita[kod]["kirpim_referansi"])
                self.assertFalse((kirpim_dir / f"F-EKSIK_{kod}.png").exists())

            o2_ref = eksik_harita["OLCEK_02"]["kirpim_referansi"]
            self.assertIsNotNone(o2_ref)
            self.assertTrue(Path(o2_ref).is_file())
            self.assertGreaterEqual(_png_oku(o2_ref).shape[1], 950)

            soluk_sonuc = form_oku(
                os.path.join(PILOT_KLASOR, "soluk-cizgi-eksik-sayfa.pdf"),
                self.sablon,
                form_id="F-SOLUK-EKSIK",
                sayfa_gruplamasi="doğrulanmış",
                kirpim_klasoru=str(kirpim_dir),
            )
            soluk_harita = {s["alan_kodu"]: s for s in soluk_sonuc["katman_a"]}
            for i in range(16, 27):
                self.assertIsNone(soluk_harita[f"OLCEK_{i:02d}"]["kirpim_referansi"])
            for kod in ("OLCEK_01", "OLCEK_02"):
                ref = soluk_harita[kod]["kirpim_referansi"]
                self.assertIsNotNone(ref)
                self.assertTrue(Path(ref).is_file())
                self.assertGreaterEqual(_png_oku(ref).shape[1], 950)

    def test_olcek_tasma_durumunda_komsu_satir_dahil_edilir(self):
        temiz_pdf = os.path.join(PILOT_KLASOR, "temiz.pdf")
        sayfalar = olcek_okuyucu.pdf_sayfalari(temiz_pdf)
        sy0 = olcek_okuyucu.sayfa_yapisi(0, sayfalar[0])
        y0, y1 = sy0.satirlar[1]  # OLCEK_02
        cx0, cx1 = sy0.sutunlar[1]
        mx = (cx0 + cx1) // 2

        normal_kirpim = olcek_satir_kirpimlari_uret(
            temiz_pdf,
            self.sablon,
            hedef_alanlar={"OLCEK_02"},
            sayfa_gruplamasi="doğrulanmış",
        )["OLCEK_02"]
        normal_h = normal_kirpim.goruntu.shape[0]
        self.assertFalse(normal_kirpim.ust_tasma)
        self.assertFalse(normal_kirpim.alt_tasma)
        self.assertFalse(normal_kirpim.komsu_satir_dahil)

        with tempfile.TemporaryDirectory() as tmpdir:
            kok = Path(tmpdir)

            # 1) Aşağı taşma: OLCEK_02 -> OLCEK_03
            asagi_sayfa0 = sayfalar[0].copy()
            cv2.line(asagi_sayfa0, (mx - 12, y0 + 20), (mx + 12, y1 + 25), 50, 3)
            asagi_pdf = kok / "tasma-asagi.pdf"
            _goruntulerden_pdf_yaz([asagi_sayfa0, sayfalar[1]], asagi_pdf)

            asagi_sonuc = form_oku(
                str(asagi_pdf),
                self.sablon,
                form_id="T-ASAGI",
                sayfa_gruplamasi="doğrulanmış",
                kirpim_klasoru=str(kok / "kirpim_asagi"),
            )
            asagi_o2_ref = next(s for s in asagi_sonuc["katman_a"] if s["alan_kodu"] == "OLCEK_02")["kirpim_referansi"]
            asagi_png = _png_oku(asagi_o2_ref)
            asagi_kirpim = olcek_satir_kirpimlari_uret(
                str(asagi_pdf),
                self.sablon,
                hedef_alanlar={"OLCEK_02"},
                sayfa_gruplamasi="doğrulanmış",
            )["OLCEK_02"]
            self.assertFalse(asagi_kirpim.ust_tasma)
            self.assertTrue(asagi_kirpim.alt_tasma)
            self.assertTrue(asagi_kirpim.komsu_satir_dahil)
            self.assertGreaterEqual(asagi_png.shape[0], normal_h + 70)

            # 2) Yukarı taşma: OLCEK_02 -> OLCEK_01
            yukari_sayfa0 = sayfalar[0].copy()
            cv2.line(yukari_sayfa0, (mx - 12, y0 - 25), (mx + 12, y1 - 20), 50, 3)
            yukari_pdf = kok / "tasma-yukari.pdf"
            _goruntulerden_pdf_yaz([yukari_sayfa0, sayfalar[1]], yukari_pdf)

            yukari_kirpim = olcek_satir_kirpimlari_uret(
                str(yukari_pdf),
                self.sablon,
                hedef_alanlar={"OLCEK_02"},
                sayfa_gruplamasi="doğrulanmış",
            )["OLCEK_02"]
            self.assertTrue(yukari_kirpim.ust_tasma)
            self.assertFalse(yukari_kirpim.alt_tasma)
            self.assertTrue(yukari_kirpim.komsu_satir_dahil)
            self.assertGreaterEqual(yukari_kirpim.goruntu.shape[0], normal_h + 45)

            # 3) Çift yönlü taşma: OLCEK_01 + OLCEK_02 + OLCEK_03
            cift_sayfa0 = sayfalar[0].copy()
            cv2.line(cift_sayfa0, (mx - 15, y0 - 25), (mx + 15, y1 + 25), 50, 3)
            cift_pdf = kok / "tasma-cift.pdf"
            _goruntulerden_pdf_yaz([cift_sayfa0, sayfalar[1]], cift_pdf)

            cift_kirpim = olcek_satir_kirpimlari_uret(
                str(cift_pdf),
                self.sablon,
                hedef_alanlar={"OLCEK_02"},
                sayfa_gruplamasi="doğrulanmış",
            )["OLCEK_02"]
            self.assertTrue(cift_kirpim.ust_tasma)
            self.assertTrue(cift_kirpim.alt_tasma)
            self.assertTrue(cift_kirpim.komsu_satir_dahil)
            self.assertGreaterEqual(cift_kirpim.goruntu.shape[0], 180)

        # 4) İki sayfaya bölünen satır (bolunen-satir.pdf -> OLCEK_16)
        bolunen_kirpim = olcek_satir_kirpimlari_uret(
            os.path.join(PILOT_KLASOR, "bolunen-satir.pdf"),
            self.sablon,
            hedef_alanlar={"OLCEK_16"},
            sayfa_gruplamasi="doğrulanmış",
        )["OLCEK_16"]
        self.assertEqual(len(bolunen_kirpim.sayfa_indeksleri), 2)
        self.assertGreaterEqual(bolunen_kirpim.goruntu.shape[1], 950)
        self.assertGreaterEqual(bolunen_kirpim.goruntu.shape[0], 70)


if __name__ == "__main__":
    unittest.main()
