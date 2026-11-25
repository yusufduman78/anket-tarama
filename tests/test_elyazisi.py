"""El yazısı okuyucu (kırpıcı, motor arayüzü, #4 metin ölçütleri ve #15/#17/#19 kuralları) testleri."""
from __future__ import annotations

import os
import tempfile
import unicodedata
import unittest
from unittest import mock

import numpy as np

from prototip.elyazisi import (
    MotorSonucu,
    OllamaMotoru,
    SadeceKirpmaMotoru,
    cer,
    kirp,
    metin_normalize,
    oku,
    wer,
)
from prototip.elyazisi.kirpici import ACIK_ALAN_KODLARI, UST_ALAN_KODLARI, AlanKirpimi, _bos_kontrol
from prototip.elyazisi.olc import senaryo_degerlendir
from prototip.elyazisi.okuyucu import sozluk_eslestir

PILOT_KLASOR = os.path.join("docs", "arastirma", "pilot-ornekleri")


class _SahteMotor:
    ad = "sahte"

    def __init__(self, harita: dict[str, str], guven: float | None = 0.95):
        self.harita = harita
        self.guven = guven
        self.cagrilanlar: list[str] = []

    def oku_kirpim(self, goruntu: np.ndarray, alan_kodu: str, bolum: str) -> MotorSonucu:
        self.cagrilanlar.append(alan_kodu)
        return MotorSonucu(metin=self.harita.get(alan_kodu, ""), guven=self.guven, sure_sn=0.01)


class ElYazisiTestleri(unittest.TestCase):
    def test_metin_normalize_turkce_ve_nfc(self):
        # Unicode NFD -> NFC, büyük-küçük harf ve Türkçe karakter korunur (#4).
        nfd = unicodedata.normalize("NFD", "  Bilişim\n  Enstitüsü\tİleri  Işık  ")
        sonuc = metin_normalize(nfd)
        self.assertEqual(sonuc, unicodedata.normalize("NFC", "Bilişim Enstitüsü İleri Işık"))
        self.assertIn("İ", sonuc)
        self.assertIn("I", sonuc)
        self.assertIn("ş", sonuc)

    def test_cer_ve_wer_olcutleri(self):
        self.assertEqual(cer("Veri Görselleştirme", "Veri Görselleştirme"), 0.0)
        self.assertEqual(wer("Daha fazla proje desteği", "Daha fazla proje desteği"), 0.0)
        self.assertAlmostEqual(cer("Bilişin", "Bilişim"), 1 / 7)
        self.assertAlmostEqual(wer("Uygulamalı Veri Bilim", "Uygulamalı Veri Bilimi"), 1 / 3)
        self.assertEqual(cer("", ""), 0.0)
        self.assertEqual(cer("Metin", ""), 1.0)
        self.assertEqual(cer("a", "a👩‍🔬"), 0.5)

    def test_olcum_ham_metni_ve_toplu_referans_uzunlugunu_kullanir(self):
        uzun = "b c d e f g h i 👩‍🔬"
        referans = {
            "UST_BOLUM": {"durum": "okunabilir", "deger": "Bilişim"},
            "ACIK_01": {"durum": "okunabilir", "deger": "a"},
            "ACIK_02": {"durum": "okunabilir", "deger": uzun},
        }
        motor = _SahteMotor({"UST_BOLUM": "Bilişim", "ACIK_02": uzun}, guven=None)
        cikti = oku(os.path.join(PILOT_KLASOR, "temiz.pdf"), motor=motor,
                    sayfa_gruplamasi="doğrulanmış")
        sonuc = senaryo_degerlendir({"beklenen": {}}, cikti, referans, motor_aktif=True)
        self.assertEqual(sonuc["otomatik_kabul"], 0)
        self.assertEqual(sonuc["kisa_tam_eslesme"], "1/1")
        self.assertEqual(sonuc["acik_cer"], "0.056")
        self.assertEqual(sonuc["acik_wer"], "0.100")

    def test_guven_puani_olmayan_metin_onaylanmaz_ve_ham_saklanir(self):
        ham = "Bilişim\n  Enstitüsü"
        motor = _SahteMotor({"ACIK_01": ham}, guven=None)
        sonuc = oku(os.path.join(PILOT_KLASOR, "temiz.pdf"), motor=motor,
                    sayfa_gruplamasi="doğrulanmış")
        alan = next(a for a in sonuc["alanlar"] if a["alan_kodu"] == "ACIK_01")
        self.assertEqual(alan["inceleme_karari"], "insan incelemesi gerekli")
        self.assertEqual(alan["inceleme_gerekcesi"], "guven_puani_yok")
        self.assertEqual(alan["ham_deger"], ham)
        self.assertIsNone(alan["deger"])

    def test_bos_kutu_on_filtresi(self):
        beyaz = np.full((60, 400), 255, dtype=np.uint8)
        koyu, oran, bos_mu = _bos_kontrol(beyaz)
        self.assertEqual(koyu, 0)
        self.assertEqual(oran, 0.0)
        self.assertTrue(bos_mu)

        # Küçük tarama tozu (5 piksel) hâlâ boş sayılmalı.
        tozlu = beyaz.copy()
        tozlu[10:15, 20] = 0
        _, _, bos_mu_toz = _bos_kontrol(tozlu)
        self.assertTrue(bos_mu_toz)

        # Kısa yazı öbeği boş sayılmamalı.
        yazili = beyaz.copy()
        yazili[20:32, 30:40] = 60  # 120 koyu piksel
        _, _, bos_mu_yazi = _bos_kontrol(yazili)
        self.assertFalse(bos_mu_yazi)

    def test_bos_kutu_motoru_cagirmadan_otomatik_bos_kabul_edilir(self):
        # Ön filtre doğrulaması: boş kutuda motor hiç çağrılmamalı (sıfır halüsinasyon).
        bos_kirpim = AlanKirpimi(
            alan_kodu="ACIK_01", bolum="acik_uclu", sayfa_tipi=2, sayfa_indeksi=0,
            kutu=(0, 0, 200, 60), goruntu=np.full((60, 200), 255, dtype=np.uint8),
            koyu_piksel=0, doluluk_orani=0.0, bos_mu=True,
        )
        sahte_kirpma = {
            "girdi": "sentetik.pdf",
            "sayfa_sayisi": 1,
            "sayfalar": [{"indeks": 0, "tip": 2, "kirpimlar": [bos_kirpim], "notlar": []}],
        }
        motor = _SahteMotor({"ACIK_01": "Uydurma metin"})
        with mock.patch("prototip.elyazisi.okuyucu.kirp", return_value=sahte_kirpma):
            sonuc = oku("sentetik.pdf", motor=motor, sayfa_gruplamasi="doğrulanmış")
        alanlar = {a["alan_kodu"]: a for a in sonuc["alanlar"]}
        self.assertEqual(motor.cagrilanlar, [])
        self.assertEqual(alanlar["ACIK_01"]["durum"], "boş")
        self.assertIsNone(alanlar["ACIK_01"]["deger"])
        self.assertEqual(alanlar["ACIK_01"]["inceleme_karari"], "otomatik kabul")

    def test_kirpma_temiz_ve_bolunen_satir(self):
        for ad in ("temiz.pdf", "bolunen-satir.pdf", "soluk-cizgi.pdf"):
            sonuc = kirp(os.path.join(PILOT_KLASOR, ad))
            self.assertEqual(sonuc["sayfa_sayisi"], 2)
            sayfa1 = next(s for s in sonuc["sayfalar"] if s["tip"] == 1)
            sayfa2 = next(s for s in sonuc["sayfalar"] if s["tip"] == 2)
            self.assertEqual([k.alan_kodu for k in sayfa1["kirpimlar"]], list(UST_ALAN_KODLARI))
            self.assertEqual([k.alan_kodu for k in sayfa2["kirpimlar"]], list(ACIK_ALAN_KODLARI))
            self.assertTrue(all(not k.bos_mu for k in sayfa1["kirpimlar"]))
            self.assertTrue(all(not k.bos_mu for k in sayfa2["kirpimlar"]))

    def test_guvenli_sayfa_gruplamasi_ve_eksik_sayfa(self):
        # Gruplama bilgisi olmadan çok sayfalı PDF birleştirilmez (#15).
        sonuc = oku(os.path.join(PILOT_KLASOR, "belirsiz-eslesme.pdf"))
        self.assertEqual(sonuc["birlesik_form_sayisi"], 0)
        self.assertEqual(sonuc["inceleme_karari"], "insan incelemesi gerekli")
        self.assertEqual(sonuc["inceleme_gerekcesi"], "belirsiz_eslesme")
        self.assertEqual(sonuc["alanlar"], [])

        # Eksik 2. sayfada açık uçlu alanlar `görüntü eksik` olmalı.
        eksik = oku(os.path.join(PILOT_KLASOR, "eksik-sayfa.pdf"), sayfa_gruplamasi="doğrulanmış")
        alanlar = {a["alan_kodu"]: a for a in eksik["alanlar"]}
        self.assertEqual(len(alanlar), 9)
        for kod in ACIK_ALAN_KODLARI:
            self.assertEqual(alanlar[kod]["durum"], "görüntü eksik")
            self.assertEqual(alanlar[kod]["inceleme_gerekcesi"], "eksik_sayfa")
        for kod in UST_ALAN_KODLARI:
            self.assertEqual(alanlar[kod]["inceleme_gerekcesi"], "motor_yapilandirilmadi")

    def test_sahte_motor_kirpim_kaydi_ve_sozluk_eslestirme(self):
        harita = {
            "UST_BOLUM": "Bilişim",
            "UST_PROGRAM": "Yüksek Lisans",
            "UST_UYRUK": "Türkiye",
            "UST_CINSIYET": "Belirtmek istemiyorum",
            "ACIK_01": "Veri Görselleştirme",
            "ACIK_02": "Uygulamalı Veri Bilimi",
            "ACIK_03": "Ders çeşitliliği",
            "ACIK_04": "Ders saatlerinin çakışması",
            "ACIK_05": "Daha fazla proje desteği",
        }
        motor = _SahteMotor(harita, guven=0.95)
        with tempfile.TemporaryDirectory() as tmpdir:
            sonuc = oku(
                os.path.join(PILOT_KLASOR, "ters-sira.pdf"),
                motor=motor,
                sayfa_gruplamasi="doğrulanmış",
                sozlukler={"UST_BOLUM": ["Bilişim", "Bilgisayar Mühendisliği"]},
                kirpim_klasoru=tmpdir,
            )
            alanlar = {a["alan_kodu"]: a for a in sonuc["alanlar"]}
            self.assertTrue(os.path.isfile(alanlar["UST_BOLUM"]["kirpim_referansi"]))
            self.assertTrue(os.path.isfile(alanlar["ACIK_05"]["kirpim_referansi"]))

        self.assertTrue(sonuc["sayfa_sira_hatasi"])
        self.assertEqual(len(motor.cagrilanlar), 9)
        self.assertEqual(alanlar["UST_BOLUM"]["deger"], "Bilişim")
        self.assertEqual(alanlar["UST_BOLUM"]["norm_deger"], "Bilişim")
        self.assertEqual(alanlar["UST_BOLUM"]["inceleme_karari"], "otomatik kabul")

        # Kısaltma eşleştirme -> ham_deger korunur, inceleme gerekçesi üretilir (#17/#18).
        norm, _, gerekce = sozluk_eslestir("Bilg. Müh.", ["Bilgisayar Mühendisliği", "Bilişim"])
        self.assertIn(gerekce, {"kisaltma_eslestirme", "sozluk_eslesmedi"})
        self.assertIn(norm, {None, "Bilgisayar Mühendisliği"})

    def test_ollama_yerel_sunucu_guvenlik_kurali(self):
        # #19 gizlilik kuralı: localhost dışındaki adres reddedilmeli.
        with self.assertRaises(ValueError):
            OllamaMotoru(url="https://api.ornek-bulut.com")
        yerel = OllamaMotoru(model="qwen2.5vl:3b", url="http://127.0.0.1:11434")
        self.assertEqual(yerel.ad, "ollama:qwen2.5vl:3b")
        self.assertEqual(SadeceKirpmaMotoru().ad, "kirpma")


if __name__ == "__main__":
    unittest.main()
