"""Bölüm ve program listesi eşleştirmesi, karışabilecek adların birlikte gösterilmesi (#184)."""
from __future__ import annotations

import unittest
from unittest.mock import patch

import numpy as np

from prototip.elyazisi.kirpici import AlanKirpimi
from prototip.elyazisi.motor import MotorSonucu, SadeceKirpmaMotoru
from prototip.elyazisi.okuyucu import _alanlari_oku, sozluk_eslestir, yakin_adaylar
from prototip.elyazisi.sozluk import (
    BOLUM_KISALTMALARI,
    BOLUMLER,
    PROGRAM_KISALTMALARI,
    ULKELER,
    varsayilan_sozlukler,
)

BOLUM = varsayilan_sozlukler()["UST_BOLUM"]
PROGRAM = varsayilan_sozlukler()["UST_PROGRAM"]
UZAKTAN = "Uzaktan Öğretim Tezsiz Yüksek Lisans"


def _oneri(ham: str, liste: list[str]) -> str | None:
    return sozluk_eslestir(ham, liste, ocr_harflerini_esle=True)[0]


class BolumSozluguTestleri(unittest.TestCase):
    def test_listeler_tekrarsiz_ve_kisaltma_hedefleri_listede(self):
        for liste in (BOLUM, PROGRAM):
            self.assertEqual(len(liste), len(set(liste)))
        for hedef in BOLUM_KISALTMALARI.values():
            self.assertIn(hedef, BOLUM)
        for hedef in PROGRAM_KISALTMALARI.values():
            self.assertIn(hedef, PROGRAM)

    def test_listedeki_her_ad_kendisine_baglanir(self):
        for liste in (BOLUM, PROGRAM):
            for ad in liste:
                with self.subTest(ad=ad):
                    self.assertEqual(_oneri(ad, liste), ad)
                    self.assertEqual(_oneri(ad.replace("i", "İ").replace("ı", "I").upper(), liste), ad)

    def test_harf_hatali_bolum_duzelir(self):
        for ham, ad in (("Adli Bilisim", "Adli Bilişim"), ("Adli Bilism", "Adli Bilişim"),
                        ("YBS", "Yönetim Bilişim Sistemleri"), ("Y.B.S.", None)):
            with self.subTest(ham=ham):
                self.assertEqual(_oneri(ham, BOLUM), ad)

    def test_listede_olmayan_bolum_zorla_eslesmez(self):
        for ham in ("Bilgisayar Mühendisliği", "Kimya Mühendisliği", "Anket Tarama", "Hukuk", "asd"):
            with self.subTest(ham=ham):
                self.assertIsNone(_oneri(ham, BOLUM))

    def test_program_turleri_ve_kisaltmalari(self):
        beklenen = {
            "Tezli": "Tezli Yüksek Lisans",
            "TEZSİZ YL": "Tezsiz Yüksek Lisans",
            "Örgün - Tezsiz YL": "Tezsiz Yüksek Lisans",
            "Uzaktan - Tezsiz YL": UZAKTAN,
            "tezsiz online": UZAKTAN,
            "Yüksek Lisans": "Yüksek Lisans",
            "Dr.": "Doktora",
            "Adli Bilisim": "Adli Bilişim",
        }
        for ham, ad in beklenen.items():
            with self.subTest(ham=ham):
                self.assertEqual(_oneri(ham, PROGRAM), ad)

    def test_program_kisaltmasi_uyruk_onerisi_uretmez(self):
        for ham in ("Tezsiz", "YBS", "Doktora"):
            with self.subTest(ham=ham):
                self.assertIsNone(_oneri(ham, list(ULKELER)))


class NoktaliKisaltmaTestleri(unittest.TestCase):
    def test_kisaltilan_ad_tek_ada_uyarsa_onerilir(self):
        for ham, ad in {
            "Bilişim Sis.": "Bilişim Sistemleri", "Halk Sağ. Hem.": "Halk Sağlığı Hemşireliği",
            "Yön.Bil.Sis.": "Yönetim Bilişim Sistemleri", "FİZ. VE REH.": "Fizyoterapi ve Rehabilitasyon",
            "İş Sag. ve Güv.": "İş Sağlığı ve Güvenliği", "Ağız Diş Çene Cer.": "Ağız Diş ve Çene Cerrahisi",
            "Doğ. Sağ. ve Hast. Hem.": "Doğum-Kadın Sağlığı ve Hastalıkları Hemşireliği",
            "Doğ.-Kad. Sağ. ve Hast. Hem.": "Doğum-Kadın Sağlığı ve Hastalıkları Hemşireliği",
        }.items():
            self.assertEqual(_oneri(ham, BOLUM), ad, ham)
        self.assertEqual(_oneri("Uzaktan Öğr. Tezsiz Y.L.", PROGRAM), UZAKTAN)
        self.assertEqual(_oneri("Bir. Arap Em.", list(ULKELER)), "Birleşik Arap Emirlikleri")
        self.assertEqual(_oneri("A.B.D.", list(ULKELER)), "Amerika Birleşik Devletleri")

    def test_belirsiz_ya_da_listede_olmayan_kisaltma_onerilmez(self):
        for ham in ("Farm. T.", "Fiz.", "B. S.", "Bilg. Müh.", "Makine Müh.", "Bilişim Sis"):
            self.assertIsNone(_oneri(ham, BOLUM), ham)

    def test_uyabilecek_adlar_birlikte_gosterilir(self):
        self.assertEqual(yakin_adaylar("Farm. T.", BOLUM), ["Farmasötik Teknoloji", "Farmasötik Toksikoloji"])
        self.assertEqual(yakin_adaylar("Tıbbi Biy.", BOLUM), ["Tıbbi Biyokimya", "Tıbbi Biyoloji ve Genetik"])


class YakinAdayTestleri(unittest.TestCase):
    def test_karisabilecek_adlar_birlikte_gelir_oneri_ilk_sirada(self):
        for ham, ilk, digeri in (
            ("Bilişim Sistemleri", "Bilişim Sistemleri", "Yönetim Bilişim Sistemleri"),
            ("Farmasötik Teknoloji", "Farmasötik Teknoloji", "Farmasötik Toksikoloji"),
            ("Halk Sağlığı", "Halk Sağlığı", "Halk Sağlığı Hemşireliği"),
            ("Ağız Diş ve Çene Cerrahisi", "Ağız Diş ve Çene Cerrahisi", "Ağız Diş ve Çene Radyolojisi"),
        ):
            with self.subTest(ham=ham):
                adlar = yakin_adaylar(ham, BOLUM)
                self.assertEqual(adlar[0], ilk)
                self.assertIn(digeri, adlar)

    def test_tezsiz_yazinca_tezli_ve_uzaktan_da_gosterilir(self):
        adlar = yakin_adaylar("Tezsiz YL", PROGRAM)
        self.assertEqual(adlar[0], "Tezsiz Yüksek Lisans")
        self.assertIn("Tezli Yüksek Lisans", adlar)
        self.assertIn(UZAKTAN, adlar)

    def test_oneri_yokken_okumayi_iceren_adlar_gelir(self):
        self.assertIsNone(_oneri("Farmakoloji", BOLUM))
        self.assertEqual(set(yakin_adaylar("Farmakoloji", BOLUM)), {"Farmakoloji (Ecz)", "Tıbbi Farmakoloji"})
        self.assertEqual(set(yakin_adaylar("Koreli", list(ULKELER))), {"Güney Kore", "Kuzey Kore"})

    def test_karisacak_ad_yoksa_bos(self):
        for ham, liste in (("Bilgisayar Bilimleri", BOLUM), ("Türkiye", list(ULKELER)), ("Hukuk", BOLUM),
                           ("", BOLUM), (None, BOLUM), ("Adli Bilişim", None)):
            with self.subTest(ham=ham):
                self.assertEqual(yakin_adaylar(ham, liste), [])

    def test_kart_benzer_adlari_verir_kaydi_degistirmez(self):
        from uygulama.api.sunucu import _kart_zenginlestir

        kart = {"alan_kodu": "UST_BOLUM", "ham_deger": "Bilisim Sistemleri", "norm_deger": "Bilişim Sistemleri"}
        zengin = _kart_zenginlestir("o1", kart)
        self.assertEqual(zengin["yakin_adaylar"], ["Bilişim Sistemleri", "Yönetim Bilişim Sistemleri"])
        self.assertNotIn("yakin_adaylar", kart)
        # Açık uçlu cevap listeyle karşılaştırılmaz.
        self.assertEqual(_kart_zenginlestir("o1", {**kart, "alan_kodu": "ACIK_01"})["yakin_adaylar"], [])

    def test_ozel_baslikta_kurum_listesi_okumaya_ve_karta_uygulanmaz(self):
        from uygulama.api.sunucu import _kart_zenginlestir

        kod = "UST_BOLUM"
        ham = "Bilisim Sistemleri"
        kirpim = AlanKirpimi(kod, "ust_bilgi", 1, 0, (0, 0, 20, 20),
                            np.zeros((20, 20), dtype=np.uint8), 400, 1, False, "kisa_yazi")
        sayfalar = [{"tip": 1, "kirpimlar": [kirpim]}]
        for etiket, beklenen in (("Çalıştığınız kurum", None), ("Bölümü", "Bilişim Sistemleri"),
                                (None, "Bilişim Sistemleri")):
            with self.subTest(etiket=etiket):
                with patch("prototip.elyazisi.okuyucu.toplu_kirpim_oku", return_value=[MotorSonucu(metin=ham)]):
                    alanlar, _ = _alanlari_oku(
                        [(kod, "ust_bilgi", 1)], sayfalar, [], SadeceKirpmaMotoru(), "kurgu", None,
                        varsayilan_sozlukler(), etiketler={kod: etiket} if etiket else None,
                    )
                self.assertEqual(alanlar[0]["ham_deger"], ham)
                self.assertEqual(alanlar[0]["norm_deger"], beklenen)
                kart = _kart_zenginlestir("o1", {**alanlar[0], "soru_metni": etiket})
                self.assertEqual(kart["yakin_adaylar"],
                                 [beklenen, "Yönetim Bilişim Sistemleri"] if beklenen else [])


if __name__ == "__main__":
    unittest.main()
