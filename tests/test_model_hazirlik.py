"""Arka planda Ollama kurulumu ve model indirmesi (#163)."""
from __future__ import annotations

import io
import json
import unittest
from pathlib import Path
from unittest import mock

from uygulama.api import model_hazirlik as mh


class SahteOllama:
    """Sırayla yanıt veren `listele` ve çağrıları kaydeden kur/başlat/çek."""

    def __init__(self, listeler, komut="ollama", kurulan=None):
        self.listeler = iter(listeler)
        self.komut = komut
        self.kurulan = kurulan
        self.cekilen: list[str] = []
        self.baslatilan: list[str] = []
        self.kuruldu = False

    def hazirlayici(self, **ek) -> mh.ModelHazirlayici:
        return mh.ModelHazirlayici(
            listele=lambda: next(self.listeler),
            komut_bul=lambda: self.komut,
            sunucu_baslat=lambda k: self.baslatilan.append(k) or True,
            kur=self._kur,
            cek=self._cek,
            acilis_bekleme_sn=5.0,
            **ek,
        )

    def _kur(self, ilerleme):
        self.kuruldu = True
        ilerleme(50, 100)
        return self.kurulan

    def _cek(self, model, ilerleme):
        ilerleme(1, 2)
        ilerleme(2, 2)
        self.cekilen.append(model)


def calistir(h: mh.ModelHazirlayici) -> dict:
    with mock.patch.object(mh.time, "sleep"):
        h._calis_guvenli()
    return h.durum()


class ModelHazirlayiciTesti(unittest.TestCase):
    def test_kapali_ollamayi_acar_ve_eksik_modeli_indirir(self) -> None:
        sahte = SahteOllama([(False, []), (True, [mh.HIBRIT_MODELLERI[0]])])
        durum = calistir(sahte.hazirlayici())
        self.assertEqual(sahte.baslatilan, ["ollama"])
        self.assertEqual(sahte.cekilen, [mh.HIBRIT_MODELLERI[1]])
        self.assertEqual(durum["asama"], mh.HAZIR)

    def test_ollama_yoksa_kurar_sonra_baslatir(self) -> None:
        sahte = SahteOllama([(False, []), (True, list(mh.HIBRIT_MODELLERI))], komut=None, kurulan="/k/ollama")
        durum = calistir(sahte.hazirlayici())
        self.assertTrue(sahte.kuruldu)
        self.assertEqual(sahte.baslatilan, ["/k/ollama"])
        self.assertEqual(durum["asama"], mh.HAZIR)

    def test_kurulum_kapaliysa_ollama_yok_der(self) -> None:
        sahte = SahteOllama([(False, [])], komut=None)
        durum = calistir(sahte.hazirlayici(ollama_kurulsun=False))
        self.assertFalse(sahte.kuruldu)
        self.assertEqual(durum["asama"], mh.OLLAMA_YOK)

    def test_model_indirme_kapaliysa_indirmez(self) -> None:
        sahte = SahteOllama([(True, [])])
        durum = calistir(sahte.hazirlayici(model_indirilsin=False))
        self.assertEqual(sahte.cekilen, [])
        self.assertEqual(durum["asama"], mh.HATA)

    def test_indirme_hatasi_uygulamayi_dusurmez_ve_tekrar_denenir(self) -> None:
        sahte = SahteOllama([(True, []), (True, [])])
        h = sahte.hazirlayici()
        h._cek = mock.Mock(side_effect=OSError("bağlantı koptu"))
        durum = calistir(h)
        self.assertEqual(durum["asama"], mh.HATA)
        self.assertIn("bağlantı koptu", durum["mesaj"])
        h._cek = sahte._cek
        self.assertEqual(calistir(h)["asama"], mh.HAZIR)

    def test_hazirsa_yeniden_baslamaz(self) -> None:
        sahte = SahteOllama([(True, list(mh.HIBRIT_MODELLERI))])
        h = sahte.hazirlayici()
        self.assertTrue(h.baslat())
        h.bekle(5)
        self.assertEqual(h.durum()["asama"], mh.HAZIR)
        self.assertFalse(h.baslat())

    def test_model_cek_katmanlari_toplar(self) -> None:
        satirlar = [
            {"status": "pulling manifest"},
            {"status": "pulling", "digest": "a", "total": 100, "completed": 40},
            {"status": "pulling", "digest": "b", "total": 50, "completed": 50},
            {"status": "pulling", "digest": "a", "total": 100, "completed": 100},
            {"status": "success"},
        ]
        govde = io.BytesIO(b"".join(json.dumps(s).encode() + b"\n" for s in satirlar))
        olcumler = []
        with mock.patch.object(mh.urllib.request, "urlopen", return_value=mock.MagicMock(__enter__=lambda s: govde)):
            mh.model_cek("m", lambda inen, toplam: olcumler.append((inen, toplam)))
        self.assertEqual(olcumler[-1], (150, 150))
        self.assertEqual(olcumler[0], (40, 100))

    def test_model_cek_hatayi_bildirir(self) -> None:
        govde = io.BytesIO(b'{"error": "model yok"}\n')
        with mock.patch.object(mh.urllib.request, "urlopen", return_value=mock.MagicMock(__enter__=lambda s: govde)):
            with self.assertRaisesRegex(RuntimeError, "model yok"):
                mh.model_cek("m", lambda *_: None)

    def test_linuxta_kurmaya_kalkmaz(self) -> None:
        self.assertIsNone(mh.ollama_kur(lambda *_: None, sistem="Linux"))


class HazirlikUcuTesti(unittest.TestCase):
    def test_durum_ve_tekrar_dene_ucu(self) -> None:
        import tempfile

        from fastapi.testclient import TestClient

        from uygulama.api.sunucu import uygulama_olustur

        sahte = SahteOllama([(True, [])])
        h = sahte.hazirlayici()
        with tempfile.TemporaryDirectory() as kok:
            for hazirlayici, beklenen in ((None, 409), (h, 200)):
                client = TestClient(uygulama_olustur(oturum_koku=Path(kok) / "o", model_hazirlayici=hazirlayici), base_url="http://127.0.0.1")
                with mock.patch("uygulama.api.sunucu.ollama_modellerini_listele", return_value=(True, [])):
                    durum = client.get("/api/elyazisi/durum").json()
                self.assertEqual(durum["hazirlik"] is None, hazirlayici is None)
                self.assertEqual(client.post("/api/elyazisi/hazirla").status_code, beklenen)
        h.bekle(5)
        self.assertEqual(h.durum()["asama"], mh.HAZIR)


if __name__ == "__main__":
    unittest.main()
