"""Geometri sözleşmesi tabanlı kırpım ve soru türü inceleme testleri (#69)."""
from __future__ import annotations

import csv
import json
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pymupdf

from prototip.birlesik import (
    sozlesme_alan_haritasi,
    sozlesme_alan_kirpimlari_uret,
)
from prototip.inceleme import IncelemeDeposu, sunucu_olustur

ADAY_KLASOR = Path("docs") / "arastirma" / "pilot-ornekleri" / "aday-form"
ADAY_GEOMETRI = ADAY_KLASOR / "aday-form-geometri.json"
ADAY_SENTETIK_PDF = ADAY_KLASOR / "aday-form-sentetik.pdf"


def _katman_a_satir(
    form_id: str,
    bolum: str,
    alan_kodu: str,
    sayfa_no: int = 1,
    ham_deger: str | None = None,
    durum: str = "belirsiz",
    gerekce: str = "belirsiz_isaret",
    kirpim_referansi: str | None = None,
    sablon_surumu: str = "aday-v1",
) -> dict:
    return {
        "form_id": form_id,
        "sablon_surumu": sablon_surumu,
        "sayfa_no": sayfa_no,
        "bolum": bolum,
        "alan_kodu": alan_kodu,
        "ham_deger": ham_deger,
        "norm_deger": None,
        "son_deger": None,
        "durum": durum,
        "guven_puani": None,
        "inceleme_karari": "insan incelemesi gerekli",
        "inceleme_gerekcesi": gerekce,
        "duzelten_kullanici": None,
        "duzeltme_zamani_utc": None,
        "kaynak_goruntu": "aday-form-sentetik.pdf",
        "kirpim_referansi": kirpim_referansi,
    }


def _jsonl_yaz(yol: Path, satirlar: list[dict]) -> None:
    with open(yol, "w", encoding="utf-8") as f:
        for s in satirlar:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")


class SozlesmeIncelemeTestleri(unittest.TestCase):
    def test_sozlesme_kirpimlari_ve_api_goruntu_sunumu(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = Path(tmp)
            cikti_dir = kok / "cikti"
            kirpim_dir = kok / "kirpimlar"
            cikti_dir.mkdir()

            geometri = json.loads(ADAY_GEOMETRI.read_text(encoding="utf-8"))
            geometri["olcek_satirlari"][0]["metin"] = "Programlama içerikleri günceldi."
            geometri["olcek_satirlari"][0]["secenekler"] = [
                "Hiç Katılmıyorum",
                "Katılmıyorum",
                "Kararsızım",
                "Katılıyorum",
                "Kesinlikle Katılıyorum",
            ]
            geom_yol = kok / "geometri.json"
            geom_yol.write_text(json.dumps(geometri, ensure_ascii=False), encoding="utf-8")

            hizali_sayfalar: dict[int, np.ndarray] = {}
            with pymupdf.open(ADAY_SENTETIK_PDF) as doc:
                for no, sayfa in enumerate(doc, start=1):
                    pix = sayfa.get_pixmap(dpi=300, colorspace=pymupdf.csGRAY, alpha=False)
                    hizali_sayfalar[no] = np.frombuffer(pix.samples, np.uint8).reshape(
                        pix.height, pix.width
                    ).copy()

            kirpimlar = sozlesme_alan_kirpimlari_uret(
                hizali_sayfalar,
                geom_yol,
                kirpim_dir,
                form_id="ADAY-01",
                alan_kodlari=["UST_BOLUM", "OLCEK_01", "ACIK_01"],
            )
            self.assertEqual(set(kirpimlar.keys()), {"UST_BOLUM", "OLCEK_01", "ACIK_01"})
            for yol in kirpimlar.values():
                self.assertTrue(Path(yol).read_bytes().startswith(b"\x89PNG"))

            _jsonl_yaz(
                cikti_dir / "katman_a.jsonl",
                [
                    _katman_a_satir(
                        "ADAY-01",
                        "olcek",
                        "OLCEK_01",
                        sayfa_no=1,
                        kirpim_referansi=kirpimlar["OLCEK_01"],
                    ),
                    _katman_a_satir(
                        "ADAY-01",
                        "ust_bilgi",
                        "UST_BOLUM",
                        sayfa_no=1,
                        ham_deger="Bilişim",
                        gerekce="dusuk_guven",
                        kirpim_referansi=kirpimlar["UST_BOLUM"],
                    ),
                ],
            )

            depo = IncelemeDeposu(
                cikti_dir,
                goruntu_kokleri=[kirpim_dir],
                geometri_yolu=geom_yol,
            )
            sunucu = sunucu_olustur(depo, host="127.0.0.1", port=0)
            port = sunucu.server_address[1]
            t = threading.Thread(target=sunucu.serve_forever, daemon=True)
            t.start()
            try:
                base = f"http://127.0.0.1:{port}"
                with urllib.request.urlopen(f"{base}/") as resp:
                    html = resp.read().decode("utf-8")
                self.assertNotIn("https://", html)
                self.assertNotIn("http://", html)
                self.assertIn("secenekSec", html)

                with urllib.request.urlopen(f"{base}/api/kuyruk") as resp:
                    kuyruk = json.loads(resp.read().decode("utf-8"))["kuyruk"]
                olcek_kayit = next(r for r in kuyruk if r["alan_kodu"] == "OLCEK_01")
                self.assertEqual(olcek_kayit["soru_turu"], "olcek")
                self.assertEqual(olcek_kayit["soru_metni"], "Programlama içerikleri günceldi.")
                self.assertEqual(len(olcek_kayit["secenekler"]), 5)
                self.assertEqual(olcek_kayit["secenekler"][0], {"kod": "1", "etiket": "Hiç Katılmıyorum"})

                q = urllib.parse.quote(olcek_kayit["kirpim_referansi"])
                with urllib.request.urlopen(f"{base}/api/goruntu?yol={q}") as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertTrue(resp.read(8).startswith(b"\x89PNG"))
            finally:
                sunucu.shutdown()
                sunucu.server_close()

    def test_soru_turu_dogrulama_kurallari_ve_dosya_korumasi(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = Path(tmp)
            cikti_dir = kok / "cikti"
            cikti_dir.mkdir()

            geometri = {
                "sablon_surumu": "sozlesme-v2",
                "toplam_sayfa": 1,
                "alanlar": [
                    {
                        "alan_kodu": "Q_TEK",
                        "sayfa": 1,
                        "soru_turu": "tek_secim",
                        "metin": "Tercih ettiğiniz ders saati?",
                        "secenekler": ["Sabah", "Öğle", "Akşam"],
                        "x_mm": 20,
                        "y_mm": 40,
                        "w_mm": 160,
                        "h_mm": 12,
                    },
                    {
                        "alan_kodu": "Q_COKLU",
                        "sayfa": 1,
                        "soru_turu": "coklu_secim",
                        "metin": "Kullandığınız araçlar?",
                        "secenekler": ["Python", "SQL", "R"],
                        "x_mm": 20,
                        "y_mm": 60,
                        "w_mm": 160,
                        "h_mm": 12,
                    },
                    {
                        "alan_kodu": "Q_EH",
                        "sayfa": 1,
                        "soru_turu": "evet_hayir",
                        "metin": "Seminere katıldınız mı?",
                        "secenekler": ["Evet", "Hayır"],
                        "x_mm": 20,
                        "y_mm": 80,
                        "w_mm": 160,
                        "h_mm": 12,
                    },
                ],
                "olcek_satirlari": [
                    {
                        "alan_kodu": "OLCEK_01",
                        "sayfa": 1,
                        "soru_turu": "olcek",
                        "metin": "Genel memnuniyet",
                        "satir_y0_mm": 100,
                        "satir_h_mm": 10,
                        "kutular": [
                            {"secenek": i, "x_mm": 90 + i * 15, "y_mm": 102, "w_mm": 5, "h_mm": 5}
                            for i in range(1, 6)
                        ],
                    }
                ],
            }
            geom_yol = kok / "geometri.json"
            geom_yol.write_text(json.dumps(geometri, ensure_ascii=False), encoding="utf-8")

            _jsonl_yaz(
                cikti_dir / "katman_a.jsonl",
                [
                    _katman_a_satir("F-100", "tek_secim", "Q_TEK", sablon_surumu="sozlesme-v2"),
                    _katman_a_satir("F-100", "coklu_secim", "Q_COKLU", sablon_surumu="sozlesme-v2"),
                    _katman_a_satir("F-100", "evet_hayir", "Q_EH", sablon_surumu="sozlesme-v2"),
                    _katman_a_satir("F-100", "olcek", "OLCEK_01", sablon_surumu="sozlesme-v2"),
                ],
            )

            depo = IncelemeDeposu(cikti_dir, geometri_yolu=geom_yol)
            depo._disa_aktar_kilitli()
            ilk_baytlar = {
                ad: (cikti_dir / ad).read_bytes()
                for ad in ("katman_a.jsonl", "katman_a.csv", "katman_b.csv", "inceleme_kuyrugu.csv")
            }

            for alan_kodu, deger in (
                ("Q_TEK", "1;2"),
                ("Q_TEK", "4"),
                ("Q_EH", "3"),
                ("Q_COKLU", "4"),
                ("Q_COKLU", "1;1"),
                ("OLCEK_01", "1;2"),
                ("OLCEK_01", "6"),
            ):
                with self.assertRaises(ValueError):
                    depo.karar_kaydet("F-100", alan_kodu, "duzelt", operator="op_01", son_deger=deger)

            for ad, bayt in ilk_baytlar.items():
                self.assertEqual((cikti_dir / ad).read_bytes(), bayt)

            # Geçerli kararlar: çoklu seçim birden çok şık kabul eder; tek seçim/evet_hayir/ölçek tek şık
            k_coklu = depo.karar_kaydet("F-100", "Q_COKLU", "duzelt", operator="op_01", son_deger="3;1")
            self.assertEqual(k_coklu["durum"], "çoklu")
            self.assertEqual(k_coklu["son_deger"], "1;3")

            k_tek = depo.karar_kaydet("F-100", "Q_TEK", "duzelt", operator="op_01", son_deger="2")
            self.assertEqual(k_tek["durum"], "tek seçim")
            self.assertEqual(k_tek["son_deger"], "2")

            k_eh = depo.karar_kaydet("F-100", "Q_EH", "duzelt", operator="op_01", son_deger="1")
            self.assertEqual(k_eh["durum"], "tek seçim")
            self.assertEqual(k_eh["son_deger"], "1")

            k_olcek = depo.karar_kaydet("F-100", "OLCEK_01", "duzelt", operator="op_01", son_deger="5")
            self.assertEqual(k_olcek["durum"], "tek seçim")
            self.assertEqual(k_olcek["son_deger"], "5")

            with open(cikti_dir / "katman_b.csv", encoding="utf-8-sig", newline="") as f:
                b_satir = next(csv.DictReader(f))
            self.assertEqual(b_satir["Q_COKLU"], "1;3")
            self.assertEqual(b_satir["Q_TEK"], "2")
            self.assertEqual(b_satir["Q_EH"], "1")
            self.assertEqual(b_satir["OLCEK_01"], "5")

    def test_sozlesme_oncelik_ve_kutucuklu_sayi_ve_kacis(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = Path(tmp)
            cikti_dir = kok / "cikti"
            cikti_dir.mkdir()

            geometri = {
                "sema_surumu": "2.0",
                "sablon_surumu": "sozlesme-v2",
                "toplam_sayfa": 1,
                "alanlar": [
                    {
                        "alan_kodu": "TEK_GENEL",
                        "sayfa": 1,
                        "soru_turu": "tek_secim",
                        "metin": "Sözleşme öncelik testi",
                        "secenekler": ["A", "B"],
                        "x_mm": 20,
                        "y_mm": 40,
                        "w_mm": 120,
                        "h_mm": 10,
                    },
                    {
                        "alan_kodu": "SAYI_01",
                        "sayfa": 1,
                        "soru_turu": "kutucuklu_sayi",
                        "metin": "Doğum yılı",
                        "secenekler": [str(i) for i in range(10)],
                        "x_mm": 20,
                        "y_mm": 60,
                        "w_mm": 120,
                        "h_mm": 10,
                    },
                ],
            }
            geom_yol = kok / "geometri.json"
            geom_yol.write_text(json.dumps(geometri, ensure_ascii=False), encoding="utf-8")

            # katman_a satırında bolum genel ("alan") verilse de öncelik sözleşmeden (2 ve 3) gelmeli.
            _jsonl_yaz(
                cikti_dir / "katman_a.jsonl",
                [
                    _katman_a_satir("F-300", "alan", "TEK_GENEL", sablon_surumu="sozlesme-v2"),
                    _katman_a_satir("F-300", "alan", "SAYI_01", sablon_surumu="sozlesme-v2"),
                ],
            )

            depo = IncelemeDeposu(cikti_dir, geometri_yolu=geom_yol)
            kuyruk = {r["alan_kodu"]: r for r in depo.kuyruk()}
            self.assertEqual(kuyruk["TEK_GENEL"]["oncelik"], 2)
            self.assertEqual(kuyruk["SAYI_01"]["oncelik"], 3)
            ozet = depo.ozet()
            self.assertEqual(ozet["oncelik_dagilimi"]["2"], 1)
            self.assertEqual(ozet["oncelik_dagilimi"]["3"], 1)

            sayi = depo.karar_kaydet("F-300", "SAYI_01", "duzelt", operator="op_01", son_deger="2026")
            self.assertEqual(sayi["durum"], "okunabilir")
            self.assertEqual(sayi["son_deger"], "2026")

            with open(cikti_dir / "katman_b.csv", encoding="utf-8-sig", newline="") as f:
                b_satir = next(csv.DictReader(f))
            self.assertEqual(b_satir["SAYI_01"], "2026")

            html = Path("prototip/inceleme/arayuz.html").read_text(encoding="utf-8")
            self.assertIn("SECENEKLI_TURLER", html)
            self.assertIn("&quot;", html)
            self.assertIn("&#39;", html)

    def test_coklu_secim_tek_secenek_ve_onay_ayrimi(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = Path(tmp)
            cikti_dir = kok / "cikti"
            cikti_dir.mkdir()

            geometri = {
                "sablon_surumu": "sozlesme-v2",
                "toplam_sayfa": 1,
                "alanlar": [
                    {
                        "alan_kodu": "Q_COKLU_TEK",
                        "sayfa": 1,
                        "soru_turu": "coklu_secim",
                        "metin": "Bildirilen diller",
                        "secenekler": ["TR", "EN", "DE"],
                        "x_mm": 20,
                        "y_mm": 40,
                        "w_mm": 120,
                        "h_mm": 10,
                    },
                    {
                        "alan_kodu": "Q_COKLU_ONAY",
                        "sayfa": 1,
                        "soru_turu": "coklu_secim",
                        "metin": "İlgi alanları",
                        "secenekler": ["Veri", "Web", "Gömülü"],
                        "x_mm": 20,
                        "y_mm": 60,
                        "w_mm": 120,
                        "h_mm": 10,
                    },
                ],
            }
            geom_yol = kok / "geometri.json"
            geom_yol.write_text(json.dumps(geometri, ensure_ascii=False), encoding="utf-8")

            harita = sozlesme_alan_haritasi(geom_yol)
            self.assertEqual(harita["Q_COKLU_TEK"]["soru_turu"], "coklu_secim")

            _jsonl_yaz(
                cikti_dir / "katman_a.jsonl",
                [
                    _katman_a_satir("F-200", "coklu_secim", "Q_COKLU_TEK"),
                    _katman_a_satir(
                        "F-200",
                        "coklu_secim",
                        "Q_COKLU_ONAY",
                        ham_deger="1;3",
                        durum="çoklu",
                    ),
                ],
            )

            depo = IncelemeDeposu(cikti_dir, geometri_yolu=geom_yol)
            tek = depo.karar_kaydet("F-200", "Q_COKLU_TEK", "duzelt", operator="op_01", son_deger="2")
            self.assertEqual(tek["durum"], "tek seçim")
            self.assertEqual(tek["son_deger"], "2")

            onay = depo.karar_kaydet("F-200", "Q_COKLU_ONAY", "onayla", operator="op_01", son_deger="3;1")
            self.assertEqual(onay["inceleme_karari"], "incelemede onaylandi")
            self.assertEqual(onay["son_deger"], "1;3")


if __name__ == "__main__":
    unittest.main()
