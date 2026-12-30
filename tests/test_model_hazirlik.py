"""Arka planda Ollama kurulumu ve model indirmesi (#163)."""
from __future__ import annotations

import io
import json
import os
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
        with mock.patch.object(mh, "yerel_ac", return_value=mock.MagicMock(__enter__=lambda s: govde)):
            mh.model_cek("m", lambda inen, toplam: olcumler.append((inen, toplam)))
        self.assertEqual(olcumler[-1], (150, 150))
        self.assertEqual(olcumler[0], (40, 100))

    def test_model_cek_hatayi_bildirir(self) -> None:
        govde = io.BytesIO(b'{"error": "model yok"}\n')
        with mock.patch.object(mh, "yerel_ac", return_value=mock.MagicMock(__enter__=lambda s: govde)):
            with self.assertRaisesRegex(RuntimeError, "model yok"):
                mh.model_cek("m", lambda *_: None)

    def test_windows_imzasi_yayinciyi_denetler(self) -> None:
        import subprocess

        dosya = Path("Ollama Kurulum") / "k.exe"

        def yanit(cikti, kod=0):
            def calistir(komut, *, env, **_):
                self.assertEqual(env["ANKET_OLLAMA_IMZA_DOSYASI"], str(dosya))
                self.assertNotIn("PSModulePath", env)
                self.assertEqual(komut[-2], "-Command")
                return subprocess.CompletedProcess(komut, kod, stdout=cikti, stderr="")
            return calistir

        mh.windows_imzasini_dogrula(dosya, yanit("Valid\nOllama Inc.\n"))
        for cikti in ("NotSigned\n", "HashMismatch\nOllama Inc.\n", "Valid\nBaşka Yayıncı\n", ""):
            with self.assertRaises(mh.ImzaHatasi):
                mh.windows_imzasini_dogrula(dosya, yanit(cikti))

    def test_mac_imzasi_ekibi_denetler(self) -> None:
        import subprocess

        def calistir(komut, **_):
            if "--verify" in komut:
                return subprocess.CompletedProcess(komut, 0, "", "")
            return subprocess.CompletedProcess(komut, 0, "", "TeamIdentifier=BASKA12345\n")

        with self.assertRaisesRegex(mh.ImzaHatasi, "geliştiricinin"):
            mh.mac_imzasini_dogrula(Path("O.app"), calistir)

    def test_imza_tutmazsa_windows_kurulumu_calistirilmaz(self) -> None:
        import subprocess

        cagrilar = []

        def calistir(komut, **_):
            cagrilar.append(komut)
            return subprocess.CompletedProcess(komut, 0, stdout="NotSigned\n", stderr="")

        with mock.patch.object(mh, "dosya_indir"), self.assertRaises(mh.ImzaHatasi):
            mh.ollama_kur(lambda *_: None, sistem="Windows", calistir=calistir)
        self.assertEqual(len(cagrilar), 1)  # yalnız imza sorgusu; kurulum dosyası çalışmadı
        self.assertTrue(cagrilar[0][0].endswith(r"\System32\WindowsPowerShell\v1.0\powershell.exe"))

    @unittest.skipUnless(os.name == "nt", "gerçek Authenticode sorgusu yalnız Windows'ta")
    def test_gercek_powershell_baska_yayinciyi_reddeder(self) -> None:
        with self.assertRaisesRegex(mh.ImzaHatasi, "beklenen yayıncının"):
            mh.windows_imzasini_dogrula(Path(mh._powershell_yolu()))

    def test_indirme_sistem_kok_sertifikasi_olmadan_da_dogrular(self) -> None:
        with mock.patch.dict(os.environ, {"SSL_CERT_FILE": "/yok/cert.pem", "SSL_CERT_DIR": "/yok"}):
            baglam = mh._tls_baglami()
        self.assertGreater(baglam.cert_store_stats()["x509_ca"], 0)
        self.assertEqual(baglam.verify_mode, mh.ssl.CERT_REQUIRED)
        self.assertTrue(baglam.check_hostname)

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

    def test_hazirlik_surerken_durum_sorgusu_ikinci_ollama_acmaz(self) -> None:
        import tempfile

        from fastapi.testclient import TestClient

        from uygulama.api import ollama_baslatici as ob
        from uygulama.api.sunucu import uygulama_olustur

        h = SahteOllama([]).hazirlayici()
        with tempfile.TemporaryDirectory() as kok:
            app = uygulama_olustur(oturum_koku=Path(kok) / "o", ollama_otomatik_baslat=True, model_hazirlayici=h)
            client = TestClient(app, base_url="http://127.0.0.1")
            with mock.patch("uygulama.api.sunucu.ollama_modellerini_listele", return_value=(False, [])), \
                    mock.patch.object(ob, "ollama_komutu_bul", return_value="/x/ollama"), \
                    mock.patch.object(ob, "ollama_sunucusunu_baslat", return_value=True) as serve:
                for asama in (mh.OLLAMA_BASLATILIYOR, mh.OLLAMA_KURULUYOR, mh.INDIRILIYOR):
                    h._guncelle(asama=asama)
                    durum = client.get("/api/elyazisi/durum").json()
                    self.assertEqual(durum["ollama_baslatiliyor"], asama == mh.OLLAMA_BASLATILIYOR)
                serve.assert_not_called()
                # Hazırlık bitip Ollama sonradan kapanırsa eski otomatik başlatma yine çalışır.
                h._guncelle(asama=mh.HAZIR)
                client.get("/api/elyazisi/durum")
                serve.assert_called_once_with("/x/ollama")

    @unittest.skipUnless(os.name == "nt", "konsol penceresi yalnız Windows'ta")
    def test_ollamanin_alt_surecleri_pencere_acmaz(self) -> None:
        import subprocess
        import sys
        import tempfile

        from uygulama.api import ollama_baslatici as ob

        with mock.patch.object(ob.subprocess, "Popen") as ac:
            self.assertTrue(ob.ollama_sunucusunu_baslat("ollama"))
        secenek = ac.call_args.kwargs
        # Ollama yerine aynı ayarla bir süreç aç; onun alt süreci (model süreci gibi) penceresini yazsın.
        alt = ("import ctypes, sys; k = ctypes.windll.kernel32; k.GetConsoleWindow.restype = ctypes.c_void_p; "
               "open(sys.argv[1], 'w').write(str(bool(k.GetConsoleWindow())))")
        with tempfile.TemporaryDirectory() as gecici:
            cikti = Path(gecici) / "pencere.txt"
            ust = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {alt!r}, sys.argv[1]])"
            self.assertEqual(subprocess.Popen([sys.executable, "-c", ust, str(cikti)], **secenek).wait(30), 0)
            self.assertEqual(cikti.read_text(), "False")


if __name__ == "__main__":
    unittest.main()
