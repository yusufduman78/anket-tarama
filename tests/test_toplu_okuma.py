"""#106 çok sayfalı taramayı nüsha numarasına göre formlara bölme (`toplu_oku`) testleri."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
import pymupdf

from prototip.birlesik import akisi
from prototip.inceleme import depo
from prototip.sozlesme import nusha_kodu as nk
from prototip.sozlesme import okuyucu as o
from prototip.sozlesme import olc

KLASOR = Path("docs") / "arastirma" / "pilot-ornekleri"
ADAY = KLASOR / "aday-form"


def _sentetik_nusha_sayfalari(
    s_v2: o.Sozlesme,
    nusha_no: int,
    kaydirma: int,
) -> tuple[list[np.ndarray], dict[str, dict]]:
    """Boş `aday-form-bos.pdf` üzerine farklı yanıt örüntüsü + nüsha kodu basar."""
    nc = s_v2.geometri["nusha_kodu"]
    satirlar = s_v2.geometri["olcek_satirlari"]
    ref: dict[str, dict] = {}
    with pymupdf.open(ADAY / "aday-form-bos.pdf") as doc:
        for i, satir in enumerate(satirlar):
            sec = ((i + kaydirma) % 5) + 1
            olc._carpi(doc[satir["sayfa"] - 1], satir["kutular"][sec - 1])
            ref[satir["alan_kodu"]] = {"durum": "tek seçim", "deger": str(sec)}
        goruntuler: list[np.ndarray] = []
        for page in doc:
            nk.nusha_kodu_ciz(page, nusha_no, nc)
            pix = page.get_pixmap(dpi=o.DPI, colorspace=pymupdf.csGRAY, alpha=False)
            goruntuler.append(
                np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()
            )
    return goruntuler, ref


def _pdf_yaz(goruntuler: list[np.ndarray], hedef: Path) -> None:
    """Gri sayfa görüntülerinden yerel sentetik PDF üretir."""
    with pymupdf.open() as dst:
        for g in goruntuler:
            h, w = g.shape
            ok, buf = cv2.imencode(".png", g)
            if not ok:
                raise RuntimeError("PNG kodlanamadı")
            page = dst.new_page(width=w * 72.0 / o.DPI, height=h * 72.0 / o.DPI)
            page.insert_image(page.rect, stream=buf.tobytes())
        dst.save(hedef)


class _SayanKilit:
    def __init__(self) -> None:
        self.giris = 0

    def __enter__(self) -> None:
        self.giris += 1

    def __exit__(self, *exc) -> None:
        return None


class TopluOkumaTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.s_v1 = o.sozlesme_yukle(ADAY / "aday-form-geometri.json", ADAY / "aday-form-bos.pdf")
        cls.s_v2 = o.Sozlesme(
            nk.aday_v2_sentetik_sozlesme(cls.s_v1.geometri),
            cls.s_v1.sablonlar,
            kaynak=cls.s_v1.kaynak,
        )
        cls.nc = cls.s_v2.geometri["nusha_kodu"]
        cls.g37, cls.ref37 = _sentetik_nusha_sayfalari(cls.s_v2, 37, kaydirma=0)
        cls.g38, cls.ref38 = _sentetik_nusha_sayfalari(cls.s_v2, 38, kaydirma=1)
        cls.g39, cls.ref39 = _sentetik_nusha_sayfalari(cls.s_v2, 39, kaydirma=2)
        with pymupdf.open(ADAY / "aday-form-sentetik.pdf") as d:
            cls.v1_sentetik = olc._sayfa_goruntuleri(d)

    def _yanit_haritasi(self, form: dict) -> dict[str, tuple[str, str | None, str, str | None]]:
        return {
            a["alan_kodu"]: (a["inceleme_karari"], a["deger"], a["durum"], a.get("inceleme_gerekcesi"))
            for a in form["alanlar"]
        }

    def test_karisik_destede_uc_nusha_dogru_ayrilir_ve_yanlis_birlestirme_sifir(self) -> None:
        for profil in ("300 dpi", "200 dpi"):
            with self.subTest(profil=profil):
                t37 = olc.tarama_taklidi(self.g37, profil)
                t38 = olc.tarama_taklidi(self.g38, profil)
                t39 = olc.tarama_taklidi(self.g39, profil)
                karisik = [t39[1], t37[0], t38[1], t37[1], t39[0], t38[0]]

                sonuc = o.toplu_oku(karisik, self.s_v2)
                self.assertEqual(sonuc["sablon_surumu"], "aday-v2")
                self.assertEqual(sonuc["eslesmeyen_sayfalar"], [])
                self.assertEqual(
                    sonuc["ozet"],
                    {"form_sayisi": 3, "eksik_nushalar": [], "aralik_disi": [], "tekrarlanan_nushalar": [],
                     "eksik_sayfali_formlar": []},
                )

                beklenen_sira = [
                    (37, "N-000037", [2, 4], self.ref37),
                    (38, "N-000038", [6, 3], self.ref38),
                    (39, "N-000039", [5, 1], self.ref39),
                ]
                for form, (no, etiket, kaynaklar, ref) in zip(sonuc["formlar"], beklenen_sira):
                    self.assertEqual(form["form_id"], etiket)
                    self.assertEqual(form["nusha_no"], no)
                    self.assertEqual(form["nusha_kodu"], etiket)
                    self.assertEqual(form["birlesik_form_sayisi"], 1)
                    self.assertEqual(form["kaynak_sayfalar"], kaynaklar)
                    karsilastirma = olc.form_karsilastir(form, ref)
                    self.assertEqual(karsilastirma["yanlis"], [], f"{profil} {etiket}")
                    self.assertEqual(karsilastirma["otomatik"], 26, f"{profil} {etiket}")

    def test_birden_cok_pdf_dosyasinda_kumulatif_kaynak_sayfalar_korunur(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "deste1.pdf"
            p2 = Path(td) / "deste2.pdf"
            _pdf_yaz([self.g38[1], self.g37[0]], p1)
            _pdf_yaz([self.g37[1], self.g38[0]], p2)

            sonuc = o.toplu_oku([p1, p2], self.s_v2)
            self.assertEqual(sonuc["ozet"]["form_sayisi"], 2)
            self.assertEqual([f["kaynak_sayfalar"] for f in sonuc["formlar"]], [[2, 3], [4, 1]])
            self.assertEqual(olc.form_karsilastir(sonuc["formlar"][0], self.ref37)["yanlis"], [])
            self.assertEqual(olc.form_karsilastir(sonuc["formlar"][1], self.ref38)["yanlis"], [])

    def test_eksik_sayfali_nusha_digerlerini_bozmaz(self) -> None:
        karisik = [self.g37[0], self.g38[0], self.g39[1], self.g37[1], self.g39[0]]
        sonuc = o.toplu_oku(karisik, self.s_v2)
        self.assertEqual(sonuc["ozet"]["form_sayisi"], 3)
        f37, f38, f39 = sonuc["formlar"]
        self.assertEqual(f37["eksik_sayfalar"], [])
        self.assertEqual(f39["eksik_sayfalar"], [])
        self.assertEqual(f38["eksik_sayfalar"], [2])
        self.assertEqual(f38["kaynak_sayfalar"], [2])
        alanlar_38 = self._yanit_haritasi(f38)
        sayfa2_kod = next(r["alan_kodu"] for r in self.s_v2.geometri["olcek_satirlari"] if r["sayfa"] == 2)
        sayfa1_kod = next(r["alan_kodu"] for r in self.s_v2.geometri["olcek_satirlari"] if r["sayfa"] == 1)
        self.assertEqual(alanlar_38[sayfa2_kod], (o.INCELEME, None, "görüntü eksik", "eksik_sayfa"))
        self.assertEqual(alanlar_38[sayfa1_kod], (o.KABUL, self.ref38[sayfa1_kod]["deger"], "tek seçim", None))

    def test_tekrarlanan_sayfa_ve_fotokopi_senaryosu_reddedilir(self) -> None:
        # Aynı nüshanın 1. sayfası iki kez -> yalnız o nüsha tekrarlanan_nusha
        sonuc = o.toplu_oku([self.g37[0], self.g38[0], self.g38[0], self.g37[1]], self.s_v2)
        self.assertEqual(sonuc["ozet"]["form_sayisi"], 1)
        self.assertEqual(sonuc["ozet"]["tekrarlanan_nushalar"], [38])
        f37, f38 = sonuc["formlar"]
        self.assertEqual(f37["birlesik_form_sayisi"], 1)
        self.assertEqual((f38["birlesik_form_sayisi"], f38["inceleme_gerekcesi"]), (0, "tekrarlanan_nusha"))
        self.assertEqual(f38["kaynak_sayfalar"], [2, 3])
        self.assertEqual(f38["alanlar"], [])

        # Fotokopi: iki farklı kişinin farklı cevaplı formları aynı 37 numarasıyla taranmış
        kisi_b, _ = _sentetik_nusha_sayfalari(self.s_v2, 37, kaydirma=3)
        fotokopi = o.toplu_oku([self.g37[0], self.g37[1], kisi_b[0], kisi_b[1]], self.s_v2)
        self.assertEqual(fotokopi["ozet"]["form_sayisi"], 0)
        self.assertEqual(fotokopi["ozet"]["tekrarlanan_nushalar"], [37])
        self.assertEqual(fotokopi["formlar"][0]["birlesik_form_sayisi"], 0)
        self.assertEqual(fotokopi["formlar"][0]["inceleme_gerekcesi"], "tekrarlanan_nusha")
        self.assertEqual(fotokopi["formlar"][0]["alanlar"], [])

    def test_ters_tarama_ve_okunamayan_sayfalar_dogru_ayrilir(self) -> None:
        t37 = olc.tarama_taklidi(self.g37, "300 dpi")
        t38 = olc.tarama_taklidi(self.g38, "300 dpi")

        # Bozuk nüsha kodlu sayfa (düz şablon koordinatında bozup tarama taklidi uygula)
        ham_bozuk_nusha = self.g37[0].copy()
        bitler = nk.nusha_bitleri_uret(37, self.nc)
        dolu_idx = next(i for i in range(2, 23) if bitler[i] == 1)
        x0, y0, x1, y1 = self.s_v2.kutu_px(
            {"x_mm": self.nc["x0_mm"] + dolu_idx * self.nc["adim_mm"], "y_mm": self.nc["y0_mm"],
             "w_mm": self.nc["boyut_mm"], "h_mm": self.nc["boyut_mm"]},
            pay_mm=-0.3,
        )
        ham_bozuk_nusha[y0:y1, x0:x1] = 255
        bozuk_nusha = olc.tarama_taklidi([ham_bozuk_nusha], "300 dpi")[0]

        # Bozuk üst sayfa (optik) kodlu sayfa
        ham_bozuk_optik = self.g38[1].copy()
        oc = self.s_v2.geometri["optik_kod"]
        optik_dolu_idx = next(i for i in range(2, oc["bit_sayisi"] - 1) if oc["sayfalar"]["2"][i] == 1)
        ox0, oy0, ox1, oy1 = self.s_v2.kutu_px(
            {"x_mm": oc["x0_mm"] + optik_dolu_idx * oc["adim_mm"], "y_mm": oc["y0_mm"],
             "w_mm": oc["boyut_mm"], "h_mm": oc["boyut_mm"]},
            pay_mm=-0.3,
        )
        ham_bozuk_optik[oy0:oy1, ox0:ox1] = 255
        bozuk_optik = olc.tarama_taklidi([ham_bozuk_optik], "300 dpi")[0]

        # 38'in 1. sayfası 180° ters; 37 tam; 2. ve 5. sayfalar eşleşmeyen
        ters_38_1 = cv2.rotate(t38[0], cv2.ROTATE_180)
        sonuc = o.toplu_oku([t37[0], bozuk_nusha, ters_38_1, t37[1], bozuk_optik], self.s_v2)

        self.assertEqual(len(sonuc["eslesmeyen_sayfalar"]), 2, sonuc["eslesmeyen_sayfalar"])
        self.assertEqual(
            [(e["kaynak_sayfa"], e["gerekce"]) for e in sonuc["eslesmeyen_sayfalar"]],
            [(2, "nusha_kodu_okunamadi"), (5, "optik_kod_okunamadi")],
        )
        self.assertEqual(len(sonuc["formlar"]), 2)
        f37, f38 = sonuc["formlar"]
        self.assertEqual((f37["form_id"], f37["kaynak_sayfalar"], f37["ters_sayfalar"]), ("N-000037", [1, 4], []))
        self.assertEqual(olc.form_karsilastir(f37, self.ref37)["yanlis"], [])
        self.assertEqual((f38["form_id"], f38["kaynak_sayfalar"], f38["ters_sayfalar"]), ("N-000038", [3], [1]))
        self.assertEqual(f38["eksik_sayfalar"], [2])
        self.assertEqual(
            sonuc["ozet"]["eksik_sayfali_formlar"],
            [{"form_id": "N-000038", "nusha_no": 38, "eksik_sayfalar": [2]}],
        )
        # Kodu okunamayan sayfanın şablon sayfası biliniyorsa operatöre gösterilir.
        self.assertEqual(sonuc["eslesmeyen_sayfalar"][0]["sayfa"], 1)  # 37. nüshanın 1. sayfası

    def test_beklenen_aralik_eksik_ve_aralik_disi_nushalari_raporlar(self) -> None:
        g45, _ = _sentetik_nusha_sayfalari(self.s_v2, 45, kaydirma=4)
        girdi = [*self.g37, *self.g38, *self.g39, *g45]
        sonuc = o.toplu_oku(girdi, self.s_v2, beklenen_aralik=range(37, 42))
        self.assertEqual(sonuc["ozet"]["form_sayisi"], 4)
        self.assertEqual(sonuc["ozet"]["eksik_nushalar"], [40, 41])
        self.assertEqual(sonuc["ozet"]["aralik_disi"], [45])

    def test_aday_v1_geriye_donuk_uyum_ve_oncelik_1_listesi(self) -> None:
        t300 = olc.tarama_taklidi(self.v1_sentetik, "300 dpi")
        tek = o.oku(t300, self.s_v1)
        toplu = o.toplu_oku(t300, self.s_v1)
        self.assertEqual(toplu["eslesmeyen_sayfalar"], [])
        self.assertEqual(toplu["ozet"]["form_sayisi"], 0)
        self.assertEqual(toplu["formlar"][0]["inceleme_gerekcesi"], tek["inceleme_gerekcesi"])
        self.assertIsNone(toplu["formlar"][0]["nusha_no"])

        tek_dogrulanmis = o.oku(t300, self.s_v1, "doğrulanmış")
        toplu_dogrulanmis = o.toplu_oku(t300, self.s_v1, sayfa_gruplamasi="doğrulanmış")
        self.assertEqual(toplu_dogrulanmis["ozet"]["form_sayisi"], 1)
        self.assertEqual(toplu_dogrulanmis["formlar"][0]["alanlar"], tek_dogrulanmis["alanlar"])

        self.assertIn("tekrarlanan_nusha", depo.ONCELIK_1_GEREKCELERI)
        self.assertIn("tekrarlanan_nusha", akisi.ONCELIK_1_GEREKCELERI)
        self.assertEqual(depo._oncelik_hesapla({"bolum": "ust_bilgi", "inceleme_gerekcesi": "tekrarlanan_nusha"}), 1)


    def test_form_isleyici_her_formu_alir_ve_goruntuler_birikmez(self) -> None:
        karisik = [self.g38[1], self.g37[0], self.g37[1], self.g38[0]]
        gelenler: list[tuple[str, list[int]]] = []
        toplamlar: list[int] = []

        def isle(form: dict) -> None:
            self.assertEqual(toplamlar, [2])
            gelenler.append((form["form_id"], sorted(form["hizali_sayfalar"])))

        sonuc = o.toplu_oku(
            karisik, self.s_v2, hizali_sayfalari_ekle=True, form_isleyici=isle,
            gruplama_tamamlandi=toplamlar.append,
        )
        self.assertEqual(gelenler, [("N-000037", [1, 2]), ("N-000038", [1, 2])])
        for form in sonuc["formlar"]:
            self.assertNotIn("hizali_sayfalar", form)
        self.assertEqual(olc.form_karsilastir(sonuc["formlar"][0], self.ref37)["yanlis"], [])

    def test_pdf_sayfalari_istenince_yuklenir(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            yol = Path(td) / "deste.pdf"
            _pdf_yaz([self.g38[1], self.g37[0], self.g37[1]], yol)
            yukleyiciler = o.sayfa_yukleyicileri([yol, self.g38[0]])
            self.assertEqual(len(yukleyiciler), 4)
            hepsi = o.girdi_goruntuleri([yol, self.g38[0]])
            for yukle, beklenen in zip(yukleyiciler, hepsi):
                self.assertTrue(np.array_equal(yukle(), beklenen))
            kilit = _SayanKilit()
            sonuc = o.toplu_oku([yol, self.g38[0]], self.s_v2, pdf_kilidi=kilit)
            self.assertEqual([f["kaynak_sayfalar"] for f in sonuc["formlar"]], [[2, 3], [4, 1]])
            # Sayfa sayımı + 1. geçişte 4 sayfa + 2. geçişte 4 sayfa
            self.assertEqual(kilit.giris, 9)


if __name__ == "__main__":
    unittest.main()
