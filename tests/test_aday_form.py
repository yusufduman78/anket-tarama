"""Issue #67 aday şablon üreticisi, v2 geometri sözleşmesi ve soru türü testleri."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pymupdf

KOK = Path(__file__).resolve().parents[1]
ADAY_DIR = KOK / "docs" / "arastirma" / "pilot-ornekleri" / "aday-form"
ISARET_DIR = KOK / "docs" / "arastirma" / "pilot-ornekleri" / "isaret-olcumu"
for _yol in (KOK, ADAY_DIR, ISARET_DIR):
    if str(_yol) not in sys.path:
        sys.path.insert(0, str(_yol))

import aday_form_uret  # noqa: E402
from soru_turleri import DESTEKLENEN_TURLER  # noqa: E402

# Issue #67 öncesi mevcut aday-form-geometri.json koordinatlarının kanonik SHA-256 özeti
ADAY_V1_KOORDINAT_SHA256 = "025fb12acf97534ad39caa13ed7f571df29fe350b12b89ca26159ef303fd22ce"


def _koordinat_ozeti(geo: dict) -> dict:
    return {
        "sablon_surumu": geo["sablon_surumu"],
        "sablon_kodu": geo["sablon_kodu"],
        "tanim_ozeti": geo["tanim_ozeti"],
        "toplam_sayfa": geo["toplam_sayfa"],
        "olcek_secenek_sayisi": geo["olcek_secenek_sayisi"],
        "olcek_kutu_boyut_mm": geo["olcek_kutu_boyut_mm"],
        "sayfa_boyutu_mm": geo["sayfa_boyutu_mm"],
        "guvenli_icerik_y_mm": geo["guvenli_icerik_y_mm"],
        "kose_isaretleri": geo["kose_isaretleri"],
        "optik_kod": geo["optik_kod"],
        "ust_alanlar": [
            {k: a[k] for k in ("alan_kodu", "etiket", "sayfa", "x_mm", "y_mm", "w_mm", "h_mm")}
            for a in geo["ust_alanlar"]
        ],
        "olcek_satirlari": [
            {
                "alan_kodu": s["alan_kodu"],
                "sayfa": s["sayfa"],
                "satir_y0_mm": s["satir_y0_mm"],
                "satir_h_mm": s["satir_h_mm"],
                "kutular": [
                    {k: b[k] for k in ("secenek", "x_mm", "y_mm", "w_mm", "h_mm")}
                    for b in s["kutular"]
                ],
            }
            for s in geo["olcek_satirlari"]
        ],
        "acik_uclu_alanlar": [
            {k: a[k] for k in ("alan_kodu", "sayfa", "x_mm", "y_mm", "w_mm", "h_mm")}
            for a in geo["acik_uclu_alanlar"]
        ],
    }


def _tum_geometri_alanlari(geo: dict) -> list[dict]:
    sonuc: list[dict] = []
    for anahtar in ("ust_alanlar", "olcek_satirlari", "acik_uclu_alanlar", "alanlar"):
        sonuc.extend(geo.get(anahtar, []))
    return sonuc


def _alan_kutulari_mm(alan: dict) -> list[tuple[float, float, float, float]]:
    if "kutular" in alan and alan["kutular"]:
        return [
            (float(k["x_mm"]), float(k["y_mm"]), float(k["x_mm"] + k["w_mm"]), float(k["y_mm"] + k["h_mm"]))
            for k in alan["kutular"]
        ]
    return [
        (
            float(alan["x_mm"]),
            float(alan["y_mm"]),
            float(alan["x_mm"] + alan["w_mm"]),
            float(alan["y_mm"] + alan["h_mm"]),
        )
    ]


class TestAdayFormSoruTurleri(unittest.TestCase):
    def test_aday_v1_koordinatlar_birebir_korundu(self) -> None:
        depodaki_geo = json.loads((ADAY_DIR / "aday-form-geometri.json").read_text(encoding="utf-8"))
        depodaki_hash = hashlib.sha256(
            json.dumps(_koordinat_ozeti(depodaki_geo), ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        self.assertEqual(depodaki_hash, ADAY_V1_KOORDINAT_SHA256)

        tanim = json.loads((ADAY_DIR / "aday-form-tanim.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            taze_geo = aday_form_uret.sablon_uret(tanim, td_p / "aday-v1.pdf", td_p / "aday-v1-geo.json")
            taze_hash = hashlib.sha256(
                json.dumps(_koordinat_ozeti(taze_geo), ensure_ascii=False, sort_keys=True).encode("utf-8")
            ).hexdigest()
            self.assertEqual(taze_hash, ADAY_V1_KOORDINAT_SHA256)
            self.assertEqual(taze_geo, depodaki_geo)

    def test_aday_v1_pdf_duzeni_ve_vektorleri_korundu(self) -> None:
        tanim = json.loads((ADAY_DIR / "aday-form-tanim.json").read_text(encoding="utf-8"))
        ref_pdf = ADAY_DIR / "aday-form-bos.pdf"
        with tempfile.TemporaryDirectory() as td:
            yeni_pdf = Path(td) / "aday-v1-yeni.pdf"
            aday_form_uret.sablon_uret(tanim, yeni_pdf, Path(td) / "geo.json")

            with pymupdf.open(ref_pdf) as d_ref, pymupdf.open(yeni_pdf) as d_yeni:
                self.assertEqual(len(d_yeni), 2)
                self.assertEqual(len(d_ref), len(d_yeni))

                for sayfa_idx in range(len(d_ref)):
                    p_ref = d_ref[sayfa_idx]
                    p_yeni = d_yeni[sayfa_idx]
                    self.assertAlmostEqual(p_ref.rect.width, p_yeni.rect.width, places=2)
                    self.assertAlmostEqual(p_ref.rect.height, p_yeni.rect.height, places=2)

                    cizimler_ref = p_ref.get_drawings()
                    cizimler_yeni = p_yeni.get_drawings()
                    self.assertEqual(len(cizimler_ref), len(cizimler_yeni))
                    for c1, c2 in zip(cizimler_ref, cizimler_yeni):
                        for b1, b2 in zip(c1["rect"], c2["rect"]):
                            self.assertAlmostEqual(b1, b2, delta=0.05)

                    pix1 = p_ref.get_pixmap(dpi=150, colorspace=pymupdf.csGRAY, alpha=False)
                    pix2 = p_yeni.get_pixmap(dpi=150, colorspace=pymupdf.csGRAY, alpha=False)
                    a1 = np.frombuffer(pix1.samples, np.uint8).reshape(pix1.height, pix1.width)
                    a2 = np.frombuffer(pix2.samples, np.uint8).reshape(pix2.height, pix2.width)
                    self.assertEqual(a1.shape, a2.shape)
                    mean_diff = float(np.abs(a1.astype(np.int16) - a2.astype(np.int16)).mean())
                    self.assertLess(mean_diff, 5.0)

    def test_geometri_sema_v2_sozlesmesi(self) -> None:
        for dosya_adi in ("aday-form-geometri.json", "turler-ornek-geometri.json"):
            with self.subTest(dosya=dosya_adi):
                geo = json.loads((ADAY_DIR / dosya_adi).read_text(encoding="utf-8"))
                self.assertEqual(geo.get("sema_surumu"), "2.0")
                self.assertIn("alanlar", geo)

                alanlar = _tum_geometri_alanlari(geo)
                kodlar = [a["alan_kodu"] for a in alanlar]
                self.assertEqual(len(kodlar), len(set(kodlar)))

                y_ust = geo["guvenli_icerik_y_mm"]["ust"]
                y_alt = geo["guvenli_icerik_y_mm"]["alt"]
                for alan in alanlar:
                    tur = alan.get("soru_turu")
                    self.assertIn(tur, DESTEKLENEN_TURLER)
                    self.assertTrue(str(alan.get("metin") or "").strip())
                    self.assertIsInstance(alan.get("secenekler"), list)
                    for s in alan["secenekler"]:
                        self.assertIsInstance(s, dict)
                        self.assertTrue(str(s.get("kod", "")).strip())
                        self.assertTrue(str(s.get("etiket", "")).strip())

                    self.assertGreaterEqual(alan["sayfa"], 1)
                    self.assertLessEqual(alan["sayfa"], geo["toplam_sayfa"])
                    for x0, y0, x1, y1 in _alan_kutulari_mm(alan):
                        self.assertGreaterEqual(x0, 16.0 - 0.01)
                        self.assertLessEqual(x1, 194.0 + 0.01)
                        self.assertGreaterEqual(y0, y_ust - 0.01)
                        self.assertLessEqual(y1, y_alt + 0.01)

    def test_yeni_turler_sentetik_pdf_ve_beklenen_uyumu(self) -> None:
        tanim = json.loads((ADAY_DIR / "turler-ornek-tanim.json").read_text(encoding="utf-8"))
        beklenen_veri = json.loads((ADAY_DIR / "turler-ornek-beklenen.json").read_text(encoding="utf-8"))
        referans = beklenen_veri["referans_formlar"]["TURLER-A"]

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            bos_pdf = td_p / "turler-bos.pdf"
            geo_json = td_p / "turler-geo.json"
            sen_pdf = td_p / "turler-sen.pdf"
            geo = aday_form_uret.sablon_uret(tanim, bos_pdf, geo_json)

            with pymupdf.open(bos_pdf) as doc:
                aday_form_uret.formu_sentetik_doldur(doc, geo, referans)
                doc.save(sen_pdf)

            alanlar = _tum_geometri_alanlari(geo)
            geo_kodlar = {a["alan_kodu"] for a in alanlar}
            self.assertEqual(geo_kodlar, set(referans.keys()))

            bulunan_turler = {a["soru_turu"] for a in alanlar}
            self.assertEqual(bulunan_turler, set(DESTEKLENEN_TURLER))

            # Aynı sayfadaki kutular çakışmamalı
            sayfa_kutulari: dict[int, list[tuple[str, float, float, float, float]]] = {}
            for alan in alanlar:
                for k in _alan_kutulari_mm(alan):
                    sayfa_kutulari.setdefault(alan["sayfa"], []).append((alan["alan_kodu"], *k))

            for sayfa_no, kutular in sayfa_kutulari.items():
                for i in range(len(kutular)):
                    kod_i, x0, y0, x1, y1 = kutular[i]
                    for j in range(i + 1, len(kutular)):
                        kod_j, a0, b0, a1, b1 = kutular[j]
                        cakisma_x = min(x1, a1) - max(x0, a0)
                        cakisma_y = min(y1, b1) - max(y0, b0)
                        self.assertFalse(
                            cakisma_x > 0.01 and cakisma_y > 0.01,
                            f"Sayfa {sayfa_no}: {kod_i} ve {kod_j} kutuları çakıştı",
                        )

            # Seçili kutularda koyu işaret pikseli olmalı, boş bırakılan TEK_02 kutuları beyaz kalmalı
            dpi = 150
            px_mm = dpi / 25.4
            alan_harita = {a["alan_kodu"]: a for a in alanlar}
            with pymupdf.open(sen_pdf) as sdoc:
                gri_sayfalar = [
                    np.frombuffer(p.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False).samples, np.uint8)
                    .reshape(p.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False).height,
                             p.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False).width)
                    for p in sdoc
                ]

            def _kutu_ici_koyu_oran(sayfa_no: int, kutu: dict) -> float:
                gri = gri_sayfalar[sayfa_no - 1]
                pay = 0.8
                x0 = int(round((kutu["x_mm"] + pay) * px_mm))
                y0 = int(round((kutu["y_mm"] + pay) * px_mm))
                x1 = int(round((kutu["x_mm"] + kutu["w_mm"] - pay) * px_mm))
                y1 = int(round((kutu["y_mm"] + kutu["h_mm"] - pay) * px_mm))
                bolge = gri[y0:y1, x0:x1]
                return float((bolge < 200).mean())

            # TEK_02 boş bırakıldı -> tüm kutular temiz olmalı
            tek02 = alan_harita["TEK_02"]
            for kutu in tek02["kutular"]:
                self.assertLess(_kutu_ici_koyu_oran(tek02["sayfa"], kutu), 0.01)

            # COKLU_01 ("1;3;5") -> 1, 3, 5 koyu; 2, 4 temiz olmalı
            coklu01 = alan_harita["COKLU_01"]
            for kutu in coklu01["kutular"]:
                oran = _kutu_ici_koyu_oran(coklu01["sayfa"], kutu)
                if str(kutu["secenek"]) in {"1", "3", "5"}:
                    self.assertGreater(oran, 0.05)
                else:
                    self.assertLess(oran, 0.01)

            # SAYI_02 ("2025") -> her hanede beklenen rakam koyu, diğerleri temiz
            sayi02 = alan_harita["SAYI_02"]
            for hane, beklenen_rakam in zip(sayi02["haneler"], "2025"):
                for kutu in hane["kutular"]:
                    oran = _kutu_ici_koyu_oran(sayi02["sayfa"], kutu)
                    if str(kutu["secenek"]) == beklenen_rakam:
                        self.assertGreater(oran, 0.05)
                    else:
                        self.assertLess(oran, 0.01)

    def test_otomatik_sayfalama_ve_dogrulama_hatalari(self) -> None:
        uzun_tanim = {
            "sablon_surumu": "cok-sayfali-test",
            "sablon_kodu": 3,
            "baslik": "ÇOK SAYFALI TÜR TESTİ",
            "yonerge": "Otomatik sayfalama kontrolü.",
            "ust_alanlar": [{"alan_kodu": "UST_AD", "etiket": "Program"}],
            "olcek_secenekleri": ["Katılıyorum", "Katılmıyorum"],
            "olcek_sorulari": [{"alan_kodu": "OLCEK_1", "metin": "Ölçek sorusu"}],
            "ek_sorular": [
                {
                    "alan_kodu": f"EK_{i:02d}",
                    "soru_turu": "tek_secim",
                    "metin": f"Çok sayfalı test sorusu {i}",
                    "secenekler": ["A", "B", "C", "D", "E", "F"],
                }
                for i in range(1, 14)
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            geo = aday_form_uret.sablon_uret(uzun_tanim, td_p / "uzun.pdf", td_p / "uzun-geo.json")
            self.assertGreaterEqual(geo["toplam_sayfa"], 2)
            for alan in _tum_geometri_alanlari(geo):
                for _, y0, _, y1 in _alan_kutulari_mm(alan):
                    self.assertGreaterEqual(y0, 20.0 - 0.01)
                    self.assertLessEqual(y1, 276.0 + 0.01)

        gecersiz_senaryolar = [
            {
                "sablon_surumu": "err-dup",
                "sablon_kodu": 1,
                "baslik": "Hata",
                "yonerge": "Hata",
                "ust_alanlar": [{"alan_kodu": "AYNI", "etiket": "A"}],
                "ek_sorular": [{"alan_kodu": "AYNI", "soru_turu": "evet_hayir", "metin": "Soru"}],
            },
            {
                "sablon_surumu": "err-tur",
                "sablon_kodu": 1,
                "baslik": "Hata",
                "yonerge": "Hata",
                "ek_sorular": [{"alan_kodu": "EK_1", "soru_turu": "bilinmeyen_tur", "metin": "Soru"}],
            },
            {
                "sablon_surumu": "err-eh",
                "sablon_kodu": 1,
                "baslik": "Hata",
                "yonerge": "Hata",
                "ek_sorular": [
                    {
                        "alan_kodu": "EH_ERR",
                        "soru_turu": "evet_hayir",
                        "metin": "Soru",
                        "secenekler": ["Evet", "Hayır", "Belki"],
                    }
                ],
            },
            {
                "sablon_surumu": "err-tek",
                "sablon_kodu": 1,
                "baslik": "Hata",
                "yonerge": "Hata",
                "ek_sorular": [
                    {
                        "alan_kodu": "TEK_ERR",
                        "soru_turu": "tek_secim",
                        "metin": "Soru",
                        "secenekler": ["Tek"],
                    }
                ],
            },
            {
                "sablon_surumu": "err-hane-0",
                "sablon_kodu": 1,
                "baslik": "Hata",
                "yonerge": "Hata",
                "ek_sorular": [
                    {"alan_kodu": "S_0", "soru_turu": "kutucuklu_sayi", "metin": "Yıl", "hane_sayisi": 0}
                ],
            },
            {
                "sablon_surumu": "err-hane-9",
                "sablon_kodu": 1,
                "baslik": "Hata",
                "yonerge": "Hata",
                "ek_sorular": [
                    {"alan_kodu": "S_9", "soru_turu": "kutucuklu_sayi", "metin": "Yıl", "hane_sayisi": 9}
                ],
            },
        ]
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            for idx, tanim in enumerate(gecersiz_senaryolar):
                with self.subTest(senaryo=tanim["sablon_surumu"]):
                    with self.assertRaises(ValueError):
                        aday_form_uret.sablon_uret(
                            tanim,
                            td_p / f"err_{idx}.pdf",
                            td_p / f"err_{idx}.json",
                        )

    def test_geriye_donuk_ice_aktarma_ve_cp1252_cli(self) -> None:
        import isaret_karsilastir  # noqa: F401
        import karsilastir  # noqa: F401

        for sembol in (
            "sablon_uret",
            "formu_sentetik_doldur",
            "_ciz_carpi_mm",
            "_ciz_tik_mm",
            "_mevcut_form_hucre_merkezleri",
        ):
            self.assertTrue(hasattr(aday_form_uret, sembol))

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252"
        proc = subprocess.run(
            [sys.executable, str(ADAY_DIR / "aday_form_uret.py"), "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            cwd=str(KOK),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_sablon_kodu_zorunlu_ve_tam_sayi(self) -> None:
        temel = {
            "sablon_surumu": "kod-test",
            "baslik": "Kod Doğrulama",
            "yonerge": "Test",
            "ust_alanlar": [{"alan_kodu": "UST_AD", "etiket": "Program"}],
        }
        gecersiz_degerler: list[tuple[str, dict]] = [
            ("eksik", dict(temel)),
            ("none", {**temel, "sablon_kodu": None}),
            ("bool", {**temel, "sablon_kodu": True}),
            ("str", {**temel, "sablon_kodu": "1"}),
            ("sifir", {**temel, "sablon_kodu": 0}),
            ("ust_sinir", {**temel, "sablon_kodu": aday_form_uret.MAX_SABLON_KODU + 1}),
        ]
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            for idx, (etiket, tanim) in enumerate(gecersiz_degerler):
                with self.subTest(senaryo=etiket):
                    with self.assertRaises(ValueError):
                        aday_form_uret.sablon_uret(tanim, td_p / f"k_{idx}.pdf", td_p / f"k_{idx}.json")


if __name__ == "__main__":
    unittest.main()
