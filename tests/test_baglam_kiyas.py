"""#154, sentetik sınır ve belirteç örnekleri. Model gerektirmez."""
import math
import unittest

import numpy as np

from prototip.elyazisi.baglam_kiyas import esle, oner, sayfa, tereddutler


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
