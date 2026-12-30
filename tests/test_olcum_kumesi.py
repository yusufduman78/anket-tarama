"""`kiyasla --klasor`: yeni ölçüm kümelerinin kod değiştirmeden ölçülmesi."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from prototip.elyazisi import kiyasla
from prototip.elyazisi.motor import MotorSonucu

KOK = Path(__file__).resolve().parents[1]
V2_TARAMA = KOK / "docs" / "arastirma" / "pilot-ornekleri" / "tarama-2026-12-09" / "nusha-06.pdf"


def _kume(klasor: Path, bek: dict) -> Path:
    shutil.copy(V2_TARAMA, klasor / "form-01.pdf")
    (klasor / "beklenen.json").write_text(json.dumps(bek, ensure_ascii=False), encoding="utf-8")
    return klasor


class OlcumKumesiTestleri(unittest.TestCase):
    def test_v2_klasoru_sablondaki_el_yazisi_alanlariyla_olculur(self):
        with tempfile.TemporaryDirectory() as td:
            klasor = _kume(Path(td), {
                "sablon_surumu": "aday-v2",
                "dosyalar": {"F-01": "form-01.pdf"},
                "referans_formlar": {"F-01": {"UST_UYRUK": {"durum": "okunabilir", "deger": "Türk"}}},
            })
            sonuc = kiyasla.kiyasla(KOK / "docs" / "arastirma" / "pilot-ornekleri", "yok", ["kirpma"], klasorler=[klasor])
        self.assertEqual(len(sonuc), 1)
        self.assertEqual(sonuc[0]["hedef"], Path(td).name)
        ozet = sonuc[0]["ozet"]
        # v2'de Cinsiyet işaretleme; el yazısı 3 kısa + 5 açık uçlu alan.
        self.assertEqual(ozet["beklenen_kutu"], 8)
        self.assertEqual(ozet["kirpilan"], 8)
        kodlar = [a["alan_kodu"] for a in sonuc[0]["formlar"][0]["alan_ciktilari"]]
        self.assertNotIn("UST_CINSIYET", kodlar)

    def test_anahtari_olmayan_form_reddedilir(self):
        with tempfile.TemporaryDirectory() as td:
            klasor = _kume(Path(td), {"sablon_surumu": "aday-v2", "dosyalar": {"F-01": "form-01.pdf"}, "referans_formlar": {}})
            with self.assertRaises(ValueError):
                kiyasla.klasor_hazirla(klasor)

    def test_oneri_norm_degeriyle_puanlanir(self):
        cikti = {"alanlar": [{"alan_kodu": "UST_UYRUK", "durum": "okunabilir", "ham_deger": "Nijeryalı", "norm_deger": "Nijerya"}]}
        ref = {"UST_UYRUK": {"durum": "okunabilir", "deger": "Nijeryalı", "norm": "Nijerya"}}
        m = kiyasla._form_metrikleri(cikti, ref, True, ("UST_UYRUK",), ())
        self.assertEqual((m["kisa_tam"], m["kisa_oneri"]), (1, 1))
        # `norm` yoksa öneri yazılan metinle karşılaştırılır (eski davranış).
        ref_eski = {"UST_UYRUK": {"durum": "okunabilir", "deger": "Nijeryalı"}}
        m = kiyasla._form_metrikleri(cikti, ref_eski, True, ("UST_UYRUK",), ())
        self.assertEqual(m["kisa_oneri"], 0)

    def test_kisa_cer_bos_yanit_ve_motor_hatasini_ayri_sayar(self):
        referans = {alan: {"durum": "okunabilir", "deger": "Anket"} for alan in ("UST_01", "UST_02", "UST_03")}
        alanlar = [
            {"alan_kodu": "UST_01", "ham_deger": "", "inceleme_gerekcesi": "okunaksiz"},
            {"alan_kodu": "UST_02", "ham_deger": None, "inceleme_gerekcesi": "motor_hatasi"},
            {"alan_kodu": "UST_03", "ham_deger": "ANKET"},
        ]
        metrik = kiyasla._form_metrikleri({"alanlar": alanlar}, referans, True, tuple(referans), ())
        ozet = kiyasla._topla([metrik])
        self.assertEqual((ozet["kisa_hata"], ozet["kisa_grafem"], ozet["kisa_cer"]), (10, 15, 0.6667))
        self.assertEqual((ozet["kisa_bos_yanit"], ozet["kisa_motor_hatasi"]), (1, 1))

    def test_uygulama_sozlugu_cli_kisa_alan_onerisini_olcer(self):
        class SahteMotor:
            ad = "sahte"

            def oku_kirpim(self, goruntu, alan_kodu, bolum):
                return MotorSonucu(metin="NIJERYALI" if alan_kodu == "UST_UYRUK" else "")

        with tempfile.TemporaryDirectory() as td:
            ref = {"durum": "okunabilir", "deger": "NIJERYALI", "norm": "Nijerya"}
            bek = {
                "sablon_surumu": "aday-v2",
                "dosyalar": {"F-01": "form-01.pdf"},
                "referans_formlar": {"F-01": {"UST_UYRUK": ref}},
            }
            klasor = _kume(Path(td), bek)
            cikti = klasor / "sonuc.json"
            taban = ["--klasor", str(klasor), "--json", str(cikti)]
            for aktif, norm, puan in ((False, None, 0), (True, "Nijerya", 1)):
                with (
                    self.subTest(aktif=aktif),
                    patch.object(kiyasla, "motor_olustur", return_value=SahteMotor()),
                    redirect_stdout(StringIO()) as rapor,
                ):
                    args = [*taban, "--uygulama-sozlugu"] if aktif else taban
                    self.assertEqual(kiyasla.main(args), 0)
                    sonuc, = json.loads(cikti.read_text(encoding="utf-8"))
                    alan = next(a for a in sonuc["formlar"][0]["alan_ciktilari"] if a["alan_kodu"] == "UST_UYRUK")
                    self.assertEqual((alan["ham_deger"], alan["norm_deger"]), ("NIJERYALI", norm))
                    self.assertEqual(sonuc["ozet"]["kisa_tam"], 1)
                    self.assertEqual(sonuc["ozet"]["kisa_oneri"], puan)
                    self.assertEqual(sonuc["uygulama_sozlugu"], aktif)
                    if aktif:
                        self.assertIn("öneri: 1/1", rapor.getvalue())
                        sonuc["ozet"]["kisa_oneri"] = 0
                        self.assertIn("öneri: 0/1", kiyasla.rapor_markdown([sonuc]))


if __name__ == "__main__":
    unittest.main()
