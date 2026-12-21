"""#154, sentetik sınır ve belirteç örnekleri. Model gerektirmez."""
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from prototip.elyazisi.baglam_kiyas import esle, olc, oner, sayfa, tereddutler
from prototip.elyazisi.motor import MotorSonucu


class BaglamTestleri(unittest.TestCase):
    def test_turkce_baytlar_bolunse_de_kelimeyi_bul(self):
        ham = "iyi\nşık\u00a0örnek"
        veri = ham.encode()
        kayit = [
            {"bytes": [b], "logprob": math.log(0.4 if i == 5 else 0.8)}
            for i, b in enumerate(veri)
        ]
        self.assertEqual(tereddutler(ham, kayit), {1})
        self.assertIsNone(tereddutler(ham, kayit[:-1]))

    def test_eksik_veya_gecersiz_puani_guvenilir_sayma(self):
        self.assertIsNone(tereddutler("", []))
        self.assertIsNone(tereddutler("a", []))
        self.assertIsNone(tereddutler("a", [{"bytes": [97]}]))
        self.assertIsNone(tereddutler("a", [{"bytes": [256], "logprob": -1}]))
        self.assertIsNone(tereddutler("a", [{"bytes": [97], "logprob": math.nan}]))

    def test_sayfa_yazilari_degistirmez(self):
        g = np.array([[8, 9], [10, 11]], dtype=np.uint8)
        sonuc = sayfa([g, g[:, :1]])
        np.testing.assert_array_equal(sonuc, [[8, 9], [10, 11], [8, 255], [10, 255]])

    def test_cok_satirli_alani_tek_cevaba_bagla(self):
        temel = ["masa", "ilk satır devamı", "kalem"]
        self.assertEqual(esle(temel, "masa\nilk satır\n\ndevamı\nkalem"), temel)

    def test_eksik_ters_veya_tekrarlanan_satirda_oneri_yok(self):
        temel = ["kitap", "kalem"]
        for cevap in ["kitap", "kalem\nkitap", "kitap\nkitap"]:
            self.assertIsNone(esle(temel, cevap))
        self.assertIsNone(esle(["evet", "evet"], "evet\nevet"))
        self.assertIsNone(esle(["", "kalem"], "kitap\nkalem"))
        self.assertIsNone(esle(temel, "x\n" * 11))

    def test_esit_maliyetli_bolunmeyi_reddet(self):
        self.assertIsNone(esle(["a", "b"], "a\nx\nb"))

    def test_sadece_iki_sirada_ortak_degisen_harfi_oner(self):
        temel = ["kitp", "kalem"]
        sonuc, uygun = oner(temel, "kitap\nkalem", "kalem!\nkitap")
        self.assertTrue(uygun)
        self.assertEqual(sonuc, ["kitap", "kalem"])
        self.assertEqual(temel[0], "kitp")
        self.assertEqual(oner(temel, "kitap\nkalem", "kalem"), (temel, False))

    def test_okuma_kesilirse_olcum_surer(self):
        with TemporaryDirectory() as tmp:
            kok = Path(tmp)
            formlar = []
            goruntu = np.full((30, 50), 255, dtype=np.uint8)
            cv2.line(goruntu, (5, 6), (42, 24), 0, 3)
            _, png = cv2.imencode(".png", goruntu)
            for no in (1, 2):
                form = f"form-{no:02d}"
                alanlar = []
                for kod, beklenen in (("ACIK_01", "kitap"), ("ACIK_02", "kalem")):
                    (kok / f"{form}_{kod}.png").write_bytes(png.tobytes())
                    alanlar.append({
                        "alan_kodu": kod,
                        "beklenen_durum": "okunabilir",
                        "beklenen": beklenen,
                        "durum": "okunabilir",
                        "inceleme_gerekcesi": None,
                    })
                formlar.append({"form": form, "alan_ciktilari": alanlar})
            girdi = kok / "girdi.json"
            girdi.write_text(json.dumps([{"hedef": "sentetik", "formlar": formlar}]), encoding="utf-8")

            for once_duz_okuma in ([], [MotorSonucu(metin="kitap\nkalem", sure_sn=2)]):
                with self.subTest(ters_okuma=bool(once_duz_okuma)), patch(
                    "prototip.elyazisi.baglam_kiyas.OlcumMotoru"
                ) as motor_sinifi:
                    motor = motor_sinifi.return_value
                    motor.ham = ""
                    motor.oku_kirpim.side_effect = [
                        MotorSonucu(metin="kitp"), MotorSonucu(metin="kalem"),
                        *once_duz_okuma,
                        MotorSonucu(metin="kitap", sure_sn=3, gerekce="yanit_kesildi"),
                        MotorSonucu(metin="kitp"), MotorSonucu(metin="kalem"),
                        MotorSonucu(metin="kitap\nkalem", sure_sn=5),
                        MotorSonucu(metin="kalem\nkitap", sure_sn=7),
                    ]
                    sonuc = olc([(girdi, kok)])
                    self.assertEqual(sonuc["form_deneme"], 2)
                    self.assertEqual(sonuc["form_eslesen"], 1)
                    self.assertEqual(sonuc["form_ek_okuma_kesildi"], 1)
                    self.assertEqual(sonuc["temel"]["karakter_hatasi"], 2)
                    self.assertEqual(sonuc["oneri"]["karakter_hatasi"], 1)
                    self.assertEqual(sonuc["ek_sn"], 17 if once_duz_okuma else 15)

            with self.subTest(ilk_okuma=True), patch(
                "prototip.elyazisi.baglam_kiyas.OlcumMotoru"
            ) as motor_sinifi:
                motor = motor_sinifi.return_value
                motor.ham = "kit"
                motor.puanlar = [{"bytes": list(b"kit"), "logprob": -2}]
                motor.oku_kirpim.side_effect = [
                    MotorSonucu(metin="kit", sure_sn=3, gerekce="yanit_kesildi"),
                    MotorSonucu(metin="kalem", sure_sn=2),
                    MotorSonucu(metin="kitp", sure_sn=2),
                    MotorSonucu(metin="kalem", sure_sn=2),
                    MotorSonucu(metin="kitap\nkalem", sure_sn=5),
                    MotorSonucu(metin="kalem\nkitap", sure_sn=7),
                ]
                sonuc = olc([(girdi, kok)])
                self.assertEqual(sonuc["ilk_okuma_kesildi"], 1)
                self.assertEqual(sonuc["form_ek_okuma_kesildi"], 0)
                self.assertEqual(sonuc["form_deneme"], 1)
                self.assertEqual(sonuc["form_eslesen"], 1)
                self.assertEqual(sonuc["temel"]["karakter_hatasi"], 3)
                self.assertEqual(sonuc["oneri"]["karakter_hatasi"], 2)
                self.assertEqual(sonuc["vurgu"], 0)
                self.assertEqual(sonuc["temel_sn"], 9)
                self.assertEqual(sonuc["ek_sn"], 12)

            with self.subTest(motor_hatasi=True), patch(
                "prototip.elyazisi.baglam_kiyas.OlcumMotoru"
            ) as motor_sinifi:
                motor_sinifi.return_value.oku_kirpim.return_value = MotorSonucu(
                    metin="", gerekce="motor_hatasi"
                )
                with self.assertRaisesRegex(RuntimeError, "motor_hatasi"):
                    olc([(girdi, kok)])
