"""#154: Yalnız sentetik metinlerle çevrimdışı kıyas."""
import unittest

from prototip.elyazisi.acik_kiyas import alanlari_al, karsilastir, ortak_duzeltme, vurgu_olc


def ornek(ham, referans="kitap", oneri=None):
    alan = {
        "alan_kodu": "ACIK_01",
        "beklenen_durum": "okunabilir" if referans else "boş",
        "beklenen": referans,
        "ham_deger": ham,
        "norm_deger": oneri,
        "inceleme_gerekcesi": None,
        "sure_sn": 0.1,
    }
    form = {"form": "F1", "alan_ciktilari": [alan]}
    return alanlari_al([{"hedef": "deneme", "formlar": [form]}])


class AcikKiyasTestleri(unittest.TestCase):
    def test_eksik_kelime_araligi_ve_yanlis_vurgu(self):
        sonuc = vurgu_olc([("bu çok iyi", "bu iyi", "", "bu çok zor")])
        self.assertEqual(sonuc, {"isaretlenen": 1, "gereken": 1, "yakalanan": 0})
        sonuc = vurgu_olc([("bu çok iyi", "bu iyi", "", "bu gayet iyi")])
        self.assertEqual(sonuc["yakalanan"], 1)

    def test_oneri_ham_hatasini_ortmez_ortak_yanlis_dogru_sayilmaz(self):
        temel = ornek("kitp", oneri="kitap")
        sonuc = karsilastir(temel, ornek("kitap"), ornek("kitp"))
        self.assertEqual(sonuc["yontemler"]["temel"]["cer"], 0.2)
        self.assertEqual(sonuc["yontemler"]["temel_oneri"]["cer"], 0)
        self.assertEqual((sonuc["iki_motor_uyum"], sonuc["uyum_dogru"]), (1, 0))

    def test_yalniz_ortak_degisiklik_aktarilir(self):
        for kelime in (True, False):
            sonuc = ortak_duzeltme("kitp çok iyi", "kitap çok iyi", "kitap çok zor", kelime=kelime)
            self.assertEqual(sonuc, "kitap çok iyi")
            self.assertEqual(ortak_duzeltme("iyi", "kötü", "", kelime=kelime), "iyi")

    def test_bos_alan_uyum_ve_cer_disinda(self):
        bos = ornek("", referans=None)
        sonuc = karsilastir(bos, ornek("metin", referans=None), bos)
        self.assertEqual(sonuc["iki_motor_uyum"], 0)
        self.assertIsNone(sonuc["yontemler"]["temel"]["cer"])
        self.assertEqual(sonuc["yontemler"]["alternatif"]["bosta_metin"], 1)

    def test_farkli_kumeler_ve_anahtarlar_reddedilir(self):
        temel = ornek("kitap")
        with self.assertRaises(ValueError):
            karsilastir(temel, {}, temel)
        with self.assertRaises(ValueError):
            karsilastir(temel, ornek("kitap", referans="kayıt"), temel)
