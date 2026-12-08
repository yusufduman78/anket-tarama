"""Nüsha kodu tarama dayanıklılık ölçümü ve fiziksel tarama kontrolü testleri (#105)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import cv2
import numpy as np

from prototip.sozlesme import nusha_dayaniklilik as nd
from prototip.sozlesme import nusha_kodu as nk

ALT_KUME_NUSHA_NOLARI = (1, 37, 255, 4095, 21845, 65535)


class NushaDayaniklilikTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rapor = nd.dayaniklilik_olc(
            nusha_nolari=ALT_KUME_NUSHA_NOLARI,
            rastgele_adet=60,
            tohum=nd.VARSAYILAN_TOHUM,
        )
        cls.senaryolar = cls.rapor["senaryolar"]

    def _bul(self, kategori: str, siddet: str | None = None) -> list[dict]:
        return [
            s
            for s in self.senaryolar
            if s["kategori"] == kategori and (siddet is None or s["siddet"] == siddet)
        ]

    def test_makul_bozulmalarda_yuzde_yuz_dogru_ve_yanlis_sifir(self) -> None:
        makul_siddetler = [
            ("cozunurluk", "300 dpi"),
            ("cozunurluk", "200 dpi"),
            ("jpeg", "Q=90"),
            ("jpeg", "Q=70"),
            ("dondurme", "+0.5°"),
            ("dondurme", "-0.5°"),
            ("dondurme", "+1.0°"),
            ("dondurme", "-1.0°"),
            ("kayma", "(+2, +0) mm"),
            ("kayma", "(+0, -2) mm"),
        ]
        for kategori, siddet in makul_siddetler:
            eslesen = self._bul(kategori, siddet)
            self.assertEqual(len(eslesen), 1, f"{kategori} / {siddet}")
            s = eslesen[0]
            self.assertEqual(s["yanlis_numara"], 0, f"{kategori} / {siddet}")
            self.assertEqual(s["dogru"], s["toplam"], f"{kategori} / {siddet}: {s}")

    def test_tum_senaryo_ve_rastgele_birlesimlerde_yanlis_numara_sifir(self) -> None:
        self.assertEqual(self.rapor["toplam_yanlis_numara"], 0)
        for s in self.senaryolar:
            self.assertEqual(s["yanlis_numara"], 0, f"{s['kategori']} / {s['siddet']}")
            self.assertEqual(s["yanlis_ornekler"], [])

        rastgele = self._bul("rastgele_birlesim")[0]
        self.assertEqual(rastgele["toplam"], 60)
        self.assertEqual(rastgele["yanlis_numara"], 0)
        makul_alt = rastgele["alt_dagilim"]["makul_kesimsiz"]
        self.assertGreater(makul_alt["toplam"], 0)
        self.assertEqual(makul_alt["dogru"], makul_alt["toplam"])

    def test_olcume_dayali_kirilma_esikleri(self) -> None:
        # 8 mm alt kırpma köşelere/şeride değmediği için %100 okunur; 12 mm köşeleri böler.
        self.assertEqual(self._bul("alt_kirpma_beyaz", "8 mm")[0]["dogru"], len(ALT_KUME_NUSHA_NOLARI))
        kirp_12_beyaz = self._bul("alt_kirpma_beyaz", "12 mm")[0]
        self.assertEqual(kirp_12_beyaz["dogru"], 0)
        self.assertEqual(kirp_12_beyaz["gerekceler"].get("kose_bulunamadi"), len(ALT_KUME_NUSHA_NOLARI))

        kirp_12_kesik = self._bul("alt_kirpma_kesik", "12 mm")[0]
        self.assertEqual(kirp_12_kesik["dogru"], 0)
        self.assertEqual(kirp_12_kesik["gerekceler"].get("kose_bulunamadi"), len(ALT_KUME_NUSHA_NOLARI))

        # Salt siyah Bayer yarım ton %100 okunurken açık toner (0.35+) eklendiğinde köşeler düşer.
        self.assertEqual(
            self._bul("yarim_ton", "Bayer 4×4 (siyah)")[0]["dogru"], len(ALT_KUME_NUSHA_NOLARI)
        )
        yt_toner = self._bul("yarim_ton", "Bayer 4×4 + gri 0.35")[0]
        self.assertEqual(yt_toner["dogru"], 0)
        self.assertEqual(yt_toner["gerekceler"].get("kose_bulunamadi"), len(ALT_KUME_NUSHA_NOLARI))

        # Şerit üstü kalem, leke ve zımba engelleri CRC-5 / bit çerçevesiyle reddedilir.
        for s in self._bul("serit_bozulma"):
            self.assertEqual(s["dogru"], 0, s["siddet"])
            self.assertEqual(
                s["gerekceler"].get("nusha_kodu_okunamadi"),
                len(ALT_KUME_NUSHA_NOLARI),
                s["siddet"],
            )

    def test_gercek_tarama_kontrol_ters_ve_fotokopi_yakalar(self) -> None:
        s, nc = nd.sozlesme_hazirla()
        g37 = nk.nusha_kodlu_goruntuler(nd.VARSAYILAN_BOS_PDF, 37, nc, dpi=200)
        g38 = nk.nusha_kodlu_goruntuler(nd.VARSAYILAN_BOS_PDF, 38, nc, dpi=200)
        ters_sayfa = cv2.rotate(g38[0], cv2.ROTATE_180)
        fotokopi_sayfa = g37[0].copy()

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            p1 = tmp_dir / "s1.png"
            p2 = tmp_dir / "s2_ters.png"
            p3 = tmp_dir / "s3_fotokopi.png"
            cikti_json = tmp_dir / "tarama_sonuc.json"
            for yol, img in ((p1, g37[0]), (p2, ters_sayfa), (p3, fotokopi_sayfa)):
                ok, buf = cv2.imencode(".png", img)
                self.assertTrue(ok)
                yol.write_bytes(buf.tobytes())

            geo_v2 = tmp_dir / "v2_geometri.json"
            geo_v2.write_text(json.dumps(s.geometri, ensure_ascii=False), encoding="utf-8")

            rc = nd.main(
                [
                    "--tara",
                    str(p1),
                    str(p2),
                    str(p3),
                    "--geometri",
                    str(geo_v2),
                    "--bos",
                    str(nd.VARSAYILAN_BOS_PDF),
                    "--json",
                    str(cikti_json),
                ]
            )
            self.assertEqual(rc, 0)
            sonuc = json.loads(cikti_json.read_text(encoding="utf-8"))

        self.assertEqual(sonuc["toplam_sayfa"], 3)
        self.assertEqual(sonuc["okunan_sayfa"], 3)
        self.assertEqual(sonuc["okunamayan_sayfa"], 0)
        self.assertEqual(sonuc["sayfalar"][0]["nusha_no"], 37)
        self.assertFalse(sonuc["sayfalar"][0]["dondurme_180"])
        self.assertEqual(sonuc["sayfalar"][1]["nusha_no"], 38)
        self.assertTrue(sonuc["sayfalar"][1]["dondurme_180"])
        self.assertEqual(
            sonuc["tekrarlanan_nusha_sayfalar"],
            [{"nusha_no": 37, "sayfa": 1, "kaynak_sayfalar": [1, 3]}],
        )

    def test_cli_help_cp1252_guvenli(self) -> None:
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        tamam = subprocess.run(
            [sys.executable, "-m", "prototip.sozlesme.nusha_dayaniklilik", "--help"],
            capture_output=True,
            text=True,
            encoding="cp1252",
            env=env,
            cwd=str(nd.DEPO_KOKU),
        )
        self.assertEqual(tamam.returncode, 0, tamam.stderr)
        self.assertIn("--tara", tamam.stdout)
        self.assertIn("--json", tamam.stdout)


if __name__ == "__main__":
    unittest.main()
