"""Birleşik anket okuyucu ve #17/#18 dışa aktarıcı testleri."""
from __future__ import annotations

import csv
import json
import os
import tempfile
import unittest

import numpy as np

from prototip.birlesik import (
    INCELEME_KUYRUGU_SUTUNLARI,
    KATMAN_A_SUTUNLARI,
    TUM_ALAN_SIRASI,
    disa_aktar,
    form_oku,
    inceleme_kuyrugu,
    katman_a_satirlari,
    katman_b_satiri,
)
from prototip.elyazisi import MotorSonucu
from prototip.olcek import okuyucu as olcek_okuyucu

PILOT_KLASOR = os.path.join("docs", "arastirma", "pilot-ornekleri")


class _SahteMotor:
    ad = "sahte"

    def __init__(self, harita: dict[str, str], guven: float | None):
        self.harita = harita
        self.guven = guven

    def oku_kirpim(self, goruntu: np.ndarray, alan_kodu: str, bolum: str) -> MotorSonucu:
        return MotorSonucu(metin=self.harita.get(alan_kodu, ""), guven=self.guven, sure_sn=0.01)


class BirlesikAkisTestleri(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sablon = olcek_okuyucu.sablon_yukle(os.path.join(PILOT_KLASOR, "temiz.pdf"))
        with open(os.path.join(PILOT_KLASOR, "beklenen.json"), encoding="utf-8") as f:
            cls.beklenen = json.load(f)

    def test_tum_pilot_senaryolari_35_alan_ve_guvenli_gruplama(self):
        sonuclar = []
        for idx, senaryo in enumerate(self.beklenen["senaryolar"], 1):
            yol = os.path.join(PILOT_KLASOR, senaryo["girdi"])
            gruplama = senaryo.get("girdi_baglami", {}).get("sayfa_gruplamasi")
            sonuc = form_oku(yol, self.sablon, form_id=f"PILOT-{idx:04d}", sayfa_gruplamasi=gruplama)
            sonuclar.append((senaryo, sonuc))

            if senaryo["beklenen"].get("birlesik_form_sayisi") == 0:
                self.assertEqual(sonuc["birlesik_form_sayisi"], 0)
                self.assertEqual(len(sonuc["katman_a"]), 1)
                self.assertEqual(sonuc["katman_a"][0]["alan_kodu"], "FORM_ESLESME")
                self.assertEqual(sonuc["katman_a"][0]["bolum"], "form")
                b = katman_b_satiri(sonuc)
                self.assertEqual(b["otomatik_kabul_sayisi"], 0)
            else:
                self.assertEqual(sonuc["birlesik_form_sayisi"], 1)
                self.assertEqual([s["alan_kodu"] for s in sonuc["katman_a"]], list(TUM_ALAN_SIRASI))
                self.assertEqual(len(sonuc["katman_a"]), 35)

            # Gruplama bilgisi olmadan çok sayfalı hiçbir PDF birleştirilmemeli (#15).
            gruplamasiz = form_oku(yol, self.sablon, form_id=f"GRUPSUZ-{idx:04d}")
            if senaryo["girdi"] not in {"eksik-sayfa.pdf", "soluk-cizgi-eksik-sayfa.pdf"}:
                self.assertEqual(gruplamasiz["birlesik_form_sayisi"], 0)
                self.assertEqual(katman_b_satiri(gruplamasiz)["otomatik_kabul_sayisi"], 0)

        # Eksik sayfa ve belirsiz eşleşme kuyrukta öncelik 1 olmalı.
        eksik_sonuc = next(s for sen, s in sonuclar if sen["girdi"] == "eksik-sayfa.pdf")
        kuyruk_eksik = inceleme_kuyrugu(eksik_sonuc["katman_a"])
        eksik_satirlar = [r for r in kuyruk_eksik if r["inceleme_gerekcesi"] == "eksik_sayfa"]
        self.assertEqual(len(eksik_satirlar), 16)
        self.assertTrue(all(r["oncelik"] == 1 for r in eksik_satirlar))

    def test_guven_olmayan_ham_metin_katman_b_ye_sizmaz(self):
        referans_metinler = {
            k: v["deger"]
            for k, v in self.beklenen["referans_formlar"]["PILOT-A"].items()
            if k.startswith(("UST_", "ACIK_"))
        }
        temiz_yol = os.path.join(PILOT_KLASOR, "temiz.pdf")

        # guven=None -> ham_deger korunur ama son_deger ve Katman B boş (None) kalır.
        guvensiz_motor = _SahteMotor(referans_metinler, guven=None)
        guvensiz_sonuc = form_oku(
            temiz_yol, self.sablon, form_id="T-NONE",
            motor=guvensiz_motor, sayfa_gruplamasi="doğrulanmış",
        )
        satirlar = {s["alan_kodu"]: s for s in guvensiz_sonuc["katman_a"]}
        self.assertEqual(satirlar["UST_BOLUM"]["ham_deger"], "Bilişim")
        self.assertIsNone(satirlar["UST_BOLUM"]["son_deger"])
        self.assertEqual(satirlar["UST_BOLUM"]["inceleme_gerekcesi"], "guven_puani_yok")

        b_guvensiz = katman_b_satiri(guvensiz_sonuc)
        self.assertIsNone(b_guvensiz["UST_BOLUM"])
        self.assertIsNone(b_guvensiz["ACIK_01"])
        self.assertEqual(b_guvensiz["OLCEK_01"], "1")
        self.assertIsNone(b_guvensiz["OLCEK_02"])  # çoklu işaret sızmamalı
        self.assertEqual(b_guvensiz["otomatik_kabul_sayisi"], 25)

        # guven=0.95 -> 9 metin alanı + 25 ölçek = 34 otomatik kabul Katman B'ye aktarılır.
        guvenli_motor = _SahteMotor(referans_metinler, guven=0.95)
        guvenli_sonuc = form_oku(
            temiz_yol, self.sablon, form_id="T-OK",
            motor=guvenli_motor, sayfa_gruplamasi="doğrulanmış",
        )
        b_guvenli = katman_b_satiri(guvenli_sonuc)
        self.assertEqual(b_guvenli["UST_BOLUM"], "Bilişim")
        self.assertEqual(b_guvenli["ACIK_05"], "Daha fazla proje desteği")
        self.assertEqual(b_guvenli["otomatik_kabul_sayisi"], 34)
        self.assertEqual(b_guvenli["inceleme_sayisi"], 1)  # yalnızca OLCEK_02

    def test_disa_aktar_utf8_bom_sutunlar_ve_oncelik_sirasi(self):
        formlar = [
            form_oku(
                os.path.join(PILOT_KLASOR, "temiz.pdf"),
                self.sablon, form_id="F-001", sayfa_gruplamasi="doğrulanmış",
            ),
            form_oku(
                os.path.join(PILOT_KLASOR, "belirsiz-eslesme.pdf"),
                self.sablon, form_id="F-002", sayfa_gruplamasi="doğrulanmamış",
            ),
            form_oku(
                os.path.join(PILOT_KLASOR, "eksik-sayfa.pdf"),
                self.sablon, form_id="F-003", sayfa_gruplamasi="doğrulanmış",
            ),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            yollar = disa_aktar(formlar, tmpdir)

            # 1. Katman A CSV UTF-8 BOM ve tam 16 sütun kontrolü
            with open(yollar["katman_a_csv"], "rb") as fb:
                self.assertTrue(fb.read(3) == b"\xef\xbb\xbf")
            with open(yollar["katman_a_csv"], encoding="utf-8-sig", newline="") as f:
                okuyucu = csv.DictReader(f)
                self.assertEqual(tuple(okuyucu.fieldnames or ()), KATMAN_A_SUTUNLARI)
                a_satirlar = list(okuyucu)
            self.assertEqual(len(a_satirlar), len(katman_a_satirlari(formlar)))

            # 2. Katman A JSONL kontrolü
            with open(yollar["katman_a_jsonl"], encoding="utf-8") as f:
                jsonl_satirlar = [json.loads(line) for line in f]
            self.assertEqual(len(jsonl_satirlar), len(a_satirlar))

            # 3. Katman B CSV 35 alan sütunu kontrolü
            with open(yollar["katman_b_csv"], encoding="utf-8-sig", newline="") as f:
                b_okuyucu = csv.DictReader(f)
                for kod in TUM_ALAN_SIRASI:
                    self.assertIn(kod, b_okuyucu.fieldnames or ())
                b_satirlar = list(b_okuyucu)
            self.assertEqual(len(b_satirlar), 3)

            # 4. İnceleme kuyruğu monoton öncelik sırası (1 <= 2 <= 3 <= 4)
            with open(yollar["inceleme_kuyrugu_csv"], encoding="utf-8-sig", newline="") as f:
                k_okuyucu = csv.DictReader(f)
                self.assertEqual(tuple(k_okuyucu.fieldnames or ()), INCELEME_KUYRUGU_SUTUNLARI)
                oncelikler = [int(r["oncelik"]) for r in k_okuyucu]
            self.assertEqual(oncelikler, sorted(oncelikler))
            self.assertEqual(set(oncelikler), {1, 2, 3, 4})


if __name__ == "__main__":
    unittest.main()
