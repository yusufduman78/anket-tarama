"""Derlenmiş uygulamanın girişi: port seçimi, tek kopya ve sunucunun açılıp kapanması (#163)."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest

from uygulama import masaustu as m
from uygulama.uygulama_derle import cikti_adi


def _sahte_sunucu(govde: dict) -> HTTPServer:
    class Isleyici(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            veri = json.dumps(govde).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(veri)))
            self.end_headers()
            self.wfile.write(veri)

        def log_message(self, *_args):
            pass

    sunucu = HTTPServer((m.ANA_MAKINE, 0), Isleyici)
    threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    return sunucu


class MasaustuTesti(unittest.TestCase):
    def _ac(self, govde: dict) -> int:
        sunucu = _sahte_sunucu(govde)
        self.addCleanup(sunucu.server_close)
        self.addCleanup(sunucu.shutdown)
        return sunucu.server_address[1]

    def test_acik_uygulama_ikinci_kez_baslatilmaz(self):
        port = self._ac({"moduller": ["prototip.sozlesme"], "web_arayuz_hazir": True})
        self.assertEqual(m.port_sec(port), (port, True))
        secilen, acik = m.port_sec(port, acik_olani_kullan=False)
        self.assertGreater(secilen, port)
        self.assertFalse(acik)

    def test_one_gecen_port_bosalsa_da_acik_uygulama_bulunur(self):
        # Uygulama açılırken öndeki port doluydu, sonra boşaldı; açık kopya daha ileride çalışıyor.
        port = self._ac({"moduller": ["prototip.sozlesme"], "web_arayuz_hazir": True})
        ilk = port - 3
        with socket.socket() as s:
            try:
                s.bind((m.ANA_MAKINE, ilk))
            except OSError:
                self.skipTest("öndeki port başka süreçte")
        self.assertEqual(m.port_sec(ilk), (port, True))
        self.assertEqual(m.port_sec(ilk, acik_olani_kullan=False), (ilk, False))

    def test_ayni_porttaki_ikinci_sunucu_hata_bildirir(self):
        port = self._ac({"moduller": ["prototip.sozlesme"], "web_arayuz_hazir": True})
        with tempfile.TemporaryDirectory() as gecici:
            sunucu = m.Sunucu(port, str(Path(gecici) / "oturumlar"), otomatik_kurulum=False)
            sunucu.baslat()
            sunucu._is.join(30)
            self.assertIsNotNone(sunucu.hata)
            self.assertFalse(sunucu.hazir_mi())
            self.assertTrue(m.anket_tarama_mi(sunucu.url))

    def test_baska_program_portu_kullaniyorsa_siradaki_secilir(self):
        port = self._ac({"baska": "program"})
        secilen, acik = m.port_sec(port)
        self.assertGreater(secilen, port)
        self.assertFalse(acik)

    def test_sunucu_acilir_ve_kapanir(self):
        with socket.socket() as s:
            s.bind((m.ANA_MAKINE, 0))
            port = s.getsockname()[1]
        with tempfile.TemporaryDirectory() as gecici:
            sunucu = m.Sunucu(port, str(Path(gecici) / "oturumlar"), otomatik_kurulum=False)
            sunucu.baslat()
            son = time.monotonic() + 30
            while not sunucu.hazir_mi() and sunucu.hata is None and time.monotonic() < son:
                time.sleep(0.05)
            self.assertIsNone(sunucu.hata)
            self.assertTrue(sunucu.hazir_mi())
            self.assertFalse(sunucu.okuma_suruyor_mu())
            sunucu.durdur()
            self.assertFalse(m.anket_tarama_mi(sunucu.url, 0.5))

    def test_cikti_adlari(self):
        self.assertEqual(cikti_adi("v0.2", "Darwin", "arm64"), "Anket-Tarama-v0.2-Mac-AppleSilicon")
        self.assertEqual(cikti_adi("v0.2", "Darwin", "x86_64"), "Anket-Tarama-v0.2-Mac-Intel")
        self.assertEqual(cikti_adi("v0.2", "Windows", "AMD64"), "Anket-Tarama-v0.2-Windows-Kurulum")


if __name__ == "__main__":
    unittest.main()
