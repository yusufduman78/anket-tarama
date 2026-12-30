"""Uyruk alanı için ülke listesi eşleştirmesi: öneri üretir, onayı operatöre bırakır."""
from __future__ import annotations

import os
import unittest

import numpy as np

from prototip.elyazisi.motor import MotorSonucu
from prototip.elyazisi.okuyucu import oku, sozluk_eslestir
from prototip.elyazisi.sozluk import ULKELER, UYRUK_KISALTMALARI, varsayilan_sozlukler

PILOT_KLASOR = os.path.join("docs", "arastirma", "pilot-ornekleri")


class _Motor:
    """Ollama gibi güven puanı vermeyen sahte motor; isteğe bağlı Türkçe düzeltme önerisi döndürür."""

    ad = "sahte"

    def __init__(self, harita: dict[str, str], oneriler: dict[str, str] | None = None):
        self.harita = harita
        self.oneriler = oneriler or {}

    def oku_kirpim(self, goruntu: np.ndarray, alan_kodu: str, bolum: str) -> MotorSonucu:
        return MotorSonucu(
            metin=self.harita.get(alan_kodu, ""),
            guven=None,
            sure_sn=0.01,
            oneri=self.oneriler.get(alan_kodu),
        )


def _uyruk(motor: _Motor) -> dict:
    sonuc = oku(
        os.path.join(PILOT_KLASOR, "ters-sira.pdf"),
        motor=motor,
        sayfa_gruplamasi="doğrulanmış",
        sozlukler=varsayilan_sozlukler(),
    )
    return {a["alan_kodu"]: a for a in sonuc["alanlar"]}["UST_UYRUK"]


class UyrukSozluguTestleri(unittest.TestCase):
    def test_liste_tekrarsiz_ve_kisaltma_hedefleri_listede(self):
        self.assertEqual(len(ULKELER), len(set(ULKELER)))
        self.assertIn("Türkiye", ULKELER)
        for hedef in UYRUK_KISALTMALARI.values():
            self.assertIn(hedef, ULKELER)

    def test_yazim_ve_sifat_bicimleri_ulkeye_baglanir(self):
        ulkeler = list(ULKELER)
        beklenen = {
            "TÜRKİYE": "Türkiye",
            "turkiye": "Türkiye",
            "Türk": "Türkiye",
            "T.C.": "Türkiye",
            "Nijeryalı": "Nijerya",
            "Nigeriya": "Nijerya",
            "Faslı": "Fas",
            "Suriyeli": "Suriye",
            "ABD": "Amerika Birleşik Devletleri",
        }
        for ham, ulke in beklenen.items():
            with self.subTest(ham=ham):
                self.assertEqual(sozluk_eslestir(ham, ulkeler)[0], ulke)

    def test_ingilizce_ulke_ve_uyruk_adlari_ulkeye_baglanir(self):
        beklenen = {
            "Nigeria": "Nijerya", "NIGERIAN": "Nijerya", "Niger": "Nijer", "India": "Hindistan", "INDIAN": "Hindistan",
            "Iraqi": "Irak", "Turkish": "Türkiye", "Saudi Arabia": "Suudi Arabistan", "Austrian": "Avusturya",
            "Australian": "Avustralya",
        }
        for ham, ulke in beklenen.items():
            with self.subTest(ham=ham):
                self.assertEqual(sozluk_eslestir(ham, list(ULKELER), ocr_harflerini_esle=True)[0], ulke)
        # İki ülkeye de uyabilen ad öneri üretmez.
        self.assertIsNone(sozluk_eslestir("Korean", list(ULKELER), ocr_harflerini_esle=True)[0])

    def test_butun_kisaltmalar_tek_ulkeye_gider(self):
        # Ş/s gibi harf katlamasından sonra çakışan iki ad "Birden çok eşleşme" verirdi.
        for ad, ulke in UYRUK_KISALTMALARI.items():
            for yazim in (ad, ad.upper(), ad.capitalize()):
                with self.subTest(yazim=yazim):
                    self.assertEqual(sozluk_eslestir(yazim, list(ULKELER), ocr_harflerini_esle=True)[0], ulke)

    def test_alakasiz_kisa_kelime_ulkeye_baglanmaz(self):
        # 0.65 eşiğinde "Alevi" → "Malavi" ve "asd" → "Çad" öneriliyordu.
        for ham in ("Alevi", "asd", "Aktürk Gofret", "Mühendislik", "Kadın"):
            with self.subTest(ham=ham):
                norm, _, gerekce = sozluk_eslestir(ham, list(ULKELER), ocr_harflerini_esle=True)
                self.assertIsNone(norm)
                self.assertEqual(gerekce, "sozluk_eslesmedi")

    def test_ocr_harfleriyle_yazilan_uyruklar_ulkeye_baglanir(self):
        beklenen = {
            "TURKIYE": "Türkiye",
            "IRAN": "İran",
            "HINDISTAN": "Hindistan",
            "NIJERYALI": "Nijerya",
            "SURIYELI": "Suriye",
            "INGILTERE": "Birleşik Krallık",
            "INGILIZ": "Birleşik Krallık",
            "ISVIÇRE": "İsviçre",
        }
        for ham, ulke in beklenen.items():
            with self.subTest(ham=ham):
                norm, _, gerekce = sozluk_eslestir(ham, list(ULKELER), ocr_harflerini_esle=True)
                self.assertEqual(norm, ulke)
                self.assertEqual(gerekce, "kisaltma_eslestirme")

    def test_ocr_anahtari_birden_cok_adayi_gosterirse_eslesmez(self):
        norm, _, gerekce = sozluk_eslestir("ŞIRAK", ["Sirak", "Sırak"], ocr_harflerini_esle=True)
        self.assertIsNone(norm)
        self.assertEqual(gerekce, "sozluk_belirsiz")

    def test_belirsiz_uyruk_ulke_onerisi_uretmez(self):
        ulkeler = list(ULKELER)
        # Kore iki ülkeye uyar (operatöre "Birden çok eşleşme"); Arap tek bir ülke adı değil.
        for ham, beklenen in (("Arap", "sozluk_eslesmedi"), ("Kore", "sozluk_belirsiz"),
                              ("Koreli", "sozluk_belirsiz"), ("KORELI", "sozluk_belirsiz")):
            with self.subTest(ham=ham):
                norm, _, gerekce = sozluk_eslestir(ham, ulkeler, ocr_harflerini_esle=True)
                self.assertIsNone(norm)
                self.assertEqual(gerekce, beklenen)
        belirli = {"Suudi": "Suudi Arabistan", "Kuzey Kore": "Kuzey Kore", "Güney Kore": "Güney Kore"}
        for ham, ulke in belirli.items():
            with self.subTest(ham=ham):
                self.assertEqual(sozluk_eslestir(ham, ulkeler, ocr_harflerini_esle=True)[0], ulke)

    def test_eslesen_uyruk_yine_onaya_gider_ham_korunur(self):
        for ham, oneri in (("NIJERYALI", "Nijerya"), ("KORELI", None)):
            with self.subTest(ham=ham):
                alan = _uyruk(_Motor({"UST_UYRUK": ham}))
                self.assertEqual(alan["ham_deger"], ham)
                self.assertEqual(alan["norm_deger"], oneri)
                self.assertEqual(alan["inceleme_karari"], "insan incelemesi gerekli")
                self.assertIsNone(alan["deger"])

    def test_listede_yoksa_turkce_duzeltme_onerisi_korunur(self):
        alan = _uyruk(_Motor({"UST_UYRUK": "Aktrk Gofret"}, {"UST_UYRUK": "Aktürk Gofret"}))
        self.assertEqual(alan["norm_deger"], "Aktürk Gofret")
        self.assertEqual(alan["inceleme_gerekcesi"], "sozluk_eslesmedi")
        self.assertEqual(alan["inceleme_karari"], "insan incelemesi gerekli")

    def test_uygulama_uyruk_listesini_okuyucuya_verir(self):
        from uygulama.api import oturum

        self.assertEqual(oturum.SOZLUKLER["UST_UYRUK"], list(ULKELER))


class UyrukBasligiTestleri(unittest.TestCase):
    def test_basligi_degistirilen_alana_ulke_listesi_uygulanmaz(self):
        from prototip.elyazisi.okuyucu import alan_sozlugu
        from prototip.elyazisi.sozluk import varsayilan_sozlukler

        sozlukler = varsayilan_sozlukler()
        for etiket in (None, "Uyruk", "UYRUĞU:"):
            self.assertEqual(alan_sozlugu(sozlukler, "UST_UYRUK", etiket), sozlukler["UST_UYRUK"], etiket)
        self.assertIsNone(alan_sozlugu(sozlukler, "UST_UYRUK", "Doğduğunuz şehir"))


if __name__ == "__main__":
    unittest.main()
