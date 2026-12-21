"""Kısa alan ipucu alan kodundan değil, şablondaki alan başlığından gelir (#154 tartışması)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from prototip.elyazisi import MotorSonucu, oku, oku_sozlesme
from prototip.elyazisi.motor import (
    ACIK_UCLU_KOMUT,
    ALAN_BAGLAMI,
    KISA_ALAN_KOMUT,
    HibritMetinMotoru,
    OllamaMotoru,
    duzeltme_baglami,
    etiket_sadelestir,
    kisa_alan_komutu,
    toplu_kirpim_oku,
)
from prototip.sozlesme import okuyucu as sozlesme_okuyucu

ADAY = Path("docs/arastirma/pilot-ornekleri/aday-form")


class _KayitliOllama(OllamaMotoru):
    """Ollama'ya gitmeden gönderilen komutları kaydeder ve sıradaki yanıtı döndürür."""

    def __init__(self, yanitlar: list[str], **kw):
        super().__init__(**kw)
        self.yanitlar = list(yanitlar)
        self.komutlar: list[str] = []

    def _istek_gonder(self, govde: dict) -> dict:
        self.komutlar.append(govde["prompt"])
        return {"response": self.yanitlar.pop(0) if self.yanitlar else "", "done_reason": "stop"}


def _kutu() -> np.ndarray:
    g = np.full((120, 600), 255, np.uint8)
    g[50:70, 40:300] = 0
    return g


class KomutSecimiTestleri(unittest.TestCase):
    def test_mevcut_sablon_etiketleri_eski_komutla_birebir_ayni(self):
        for sablon in ("aday-form-geometri.json", "aday-form-v2-geometri.json"):
            geo = json.loads((ADAY / sablon).read_text(encoding="utf-8"))
            for alan in geo["ust_alanlar"]:
                with self.subTest(sablon=sablon, alan=alan["alan_kodu"]):
                    self.assertEqual(
                        kisa_alan_komutu(alan["alan_kodu"], alan["etiket"]),
                        ALAN_BAGLAMI[alan["alan_kodu"]],
                    )

    def test_etiketsiz_eski_sablonda_alan_koduna_donulur(self):
        self.assertEqual(kisa_alan_komutu("UST_UYRUK"), ALAN_BAGLAMI["UST_UYRUK"])
        self.assertEqual(kisa_alan_komutu("UST_DONEM"), KISA_ALAN_KOMUT)

    def test_yeni_baslik_komuta_girer(self):
        komut = kisa_alan_komutu("UST_DONEM", "Dönem")
        self.assertIn("'Dönem' alanıdır", komut)
        self.assertEqual(duzeltme_baglami("UST_DONEM", "Dönem"), "'Dönem' alanı")

    def test_etiket_alan_kodunu_ezer(self):
        # Yeni şablon UST_UYRUK kodunu başka soru için kullansa bile ülke ipucu verilmez.
        komut = kisa_alan_komutu("UST_UYRUK", "Memleket")
        self.assertIn("'Memleket'", komut)
        self.assertNotIn("Uyruk", komut)
        self.assertEqual(duzeltme_baglami("UST_UYRUK", "Memleket"), "'Memleket' alanı")
        # Farklı kodla da olsa bilinen başlık ayarlanmış ipucunu alır.
        self.assertEqual(kisa_alan_komutu("ALAN_7", "UYRUĞU:"), ALAN_BAGLAMI["UST_UYRUK"])
        self.assertEqual(duzeltme_baglami("ALAN_7", "Uyruğunuz"), "uyruk / ülke adı")

    def test_etiket_tek_satira_iner_ve_sinirlanir(self):
        self.assertEqual(etiket_sadelestir('  Doğum\n"yeri" : '), "Doğum yeri")
        self.assertLessEqual(len(etiket_sadelestir("a" * 500)), 60)
        self.assertNotIn("\n", kisa_alan_komutu("X", "Satır\nbir"))


class MotorTestleri(unittest.TestCase):
    def test_ollama_kisa_alanda_etiketi_kullanir_acikta_kullanmaz(self):
        m = _KayitliOllama(["Güz", "Bir cevap"])
        m.oku_kirpim(_kutu(), "UST_DONEM", "ust_bilgi", etiket="Dönem")
        m.oku_kirpim(_kutu(), "ACIK_01", "acik_uclu", etiket="En çok neyi beğeniyorsunuz?")
        self.assertIn("'Dönem'", m.komutlar[0])
        self.assertEqual(m.komutlar[1], ACIK_UCLU_KOMUT)

    def test_duzeltme_katmani_etiketi_kullanir(self):
        m = _KayitliOllama(["Gz", "Güz"], son_duzeltme=True)
        sonuc = m.oku_kirpim(_kutu(), "UST_DONEM", "ust_bilgi", etiket="Dönem")
        self.assertIn("(alan: 'Dönem' alanı)", m.komutlar[1])
        self.assertEqual(sonuc.oneri, "Güz")

    def test_toplu_okuma_etiketi_yalniz_destekleyen_motora_verir(self):
        class _Eski:
            ad = "eski"

            def __init__(self):
                self.kodlar = []

            def oku_kirpim(self, goruntu, alan_kodu, bolum):
                self.kodlar.append(alan_kodu)
                return MotorSonucu(metin="x")

        eski = _Eski()
        toplu_kirpim_oku([(_kutu(), "UST_DONEM", "ust_bilgi")], eski, etiketler={"UST_DONEM": "Dönem"})
        self.assertEqual(eski.kodlar, ["UST_DONEM"])

        kisa, acik = _KayitliOllama(["Güz"]), _KayitliOllama(["Metin"])
        hibrit = HibritMetinMotoru(kisa, acik)
        toplu_kirpim_oku(
            [(_kutu(), "ACIK_01", "acik_uclu"), (_kutu(), "UST_DONEM", "ust_bilgi")],
            hibrit,
            etiketler={"UST_DONEM": "Dönem", "ACIK_01": "Soru?"},
        )
        self.assertIn("'Dönem'", kisa.komutlar[0])
        self.assertEqual(acik.komutlar, [ACIK_UCLU_KOMUT])


class SablondanOkumaTestleri(unittest.TestCase):
    def test_eski_pdf_okuma_ayarlanmis_komutlari_korur(self):
        motor = _KayitliOllama(["örnek"] * 9)
        oku(str(ADAY.parent / "ters-sira.pdf"), motor=motor, sayfa_gruplamasi="doğrulanmış")
        self.assertEqual(motor.komutlar, [*ALAN_BAGLAMI.values(), *([ACIK_UCLU_KOMUT] * 5)])

    def test_yeni_sablon_basligi_motora_ulasir(self):
        class _Kaydeden:
            ad = "kaydeden"
            etiket_destekli = True

            def __init__(self):
                self.etiketler: dict[str, str | None] = {}

            def oku_kirpim(self, goruntu, alan_kodu, bolum, etiket=None):
                self.etiketler[alan_kodu] = etiket
                return MotorSonucu(metin="x")

        geo = json.loads((ADAY / "aday-form-geometri.json").read_text(encoding="utf-8"))
        for alan in geo["ust_alanlar"]:
            if alan["alan_kodu"] == "UST_UYRUK":
                alan["etiket"] = alan["metin"] = "Memleket"
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "geo.json"
            yol.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")
            sozlesme = sozlesme_okuyucu.sozlesme_yukle(yol, ADAY / "aday-form-bos.pdf")
            motor = _Kaydeden()
            oku_sozlesme(ADAY / "aday-form-sentetik.pdf", sozlesme, motor=motor, sayfa_gruplamasi="doğrulanmış")
        self.assertEqual(motor.etiketler.get("UST_UYRUK"), "Memleket")
        self.assertEqual(motor.etiketler.get("UST_BOLUM"), "Bölümü")

    def test_baslikla_ayni_yanit_ham_deger_olarak_incelemeye_gider(self):
        geo = json.loads((ADAY / "aday-form-geometri.json").read_text(encoding="utf-8"))
        uyruk = next(alan for alan in geo["ust_alanlar"] if alan["alan_kodu"] == "UST_UYRUK")
        uyruk["etiket"] = uyruk["metin"] = "Türkçe"
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "geo.json"
            yol.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")
            sozlesme = sozlesme_okuyucu.sozlesme_yukle(yol, ADAY / "aday-form-bos.pdf")
            motor = _KayitliOllama(["Türkçe"] * 9)
            sonuc = oku_sozlesme(
                ADAY / "aday-form-sentetik.pdf", sozlesme, motor=motor, sayfa_gruplamasi="doğrulanmış",
            )
        alan = next(a for a in sonuc["alanlar"] if a["alan_kodu"] == "UST_UYRUK")
        self.assertEqual(alan["ham_deger"], "Türkçe")
        self.assertIsNone(alan["deger"])
        self.assertEqual(alan["inceleme_karari"], "insan incelemesi gerekli")


if __name__ == "__main__":
    unittest.main()
