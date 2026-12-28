"""Kurum vekili (proxy) tanımlıyken bu bilgisayardaki servislere giden istekler vekile uğramaz."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import threading
import unittest
from unittest import mock

from prototip.elyazisi import kiyasla
from prototip.elyazisi.motor import OllamaMotoru, ollama_modellerini_listele
from uygulama import baslat, masaustu
from uygulama.api import model_hazirlik

YANITLAR = {
    "/api/tags": {"models": [{"name": "deneme:1b"}]},
    "/api/generate": {"response": "Türkiye"},
    "/api/pull": {"status": "success"},
    "/api/saglik": {"moduller": ["prototip.sozlesme"], "web_arayuz_hazir": True},
}


class YerelAgTestleri(unittest.TestCase):
    def _sunucu(self, durum: int) -> tuple[str, list[str]]:
        gelen: list[str] = []

        class Isleyici(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                gelen.append(self.path)
                self.send_response(durum)
                self.end_headers()
                self.wfile.write(json.dumps(YANITLAR.get(self.path, {})).encode())

            do_POST = do_GET

            def log_message(self, *args) -> None:
                pass

        sunucu = ThreadingHTTPServer(("127.0.0.1", 0), Isleyici)
        threading.Thread(target=sunucu.serve_forever, daemon=True).start()
        self.addCleanup(sunucu.server_close)
        self.addCleanup(sunucu.shutdown)
        return f"http://127.0.0.1:{sunucu.server_port}", gelen

    def setUp(self) -> None:
        self.yerel, self.yerele_gelen = self._sunucu(200)
        vekil, self.vekile_gelen = self._sunucu(403)
        ortam = {k: v for k, v in os.environ.items() if k.lower() not in ("http_proxy", "no_proxy")}
        yama = mock.patch.dict(os.environ, {**ortam, "http_proxy": vekil}, clear=True)
        yama.start()
        self.addCleanup(yama.stop)

    def _tarayici_acildi(self) -> bool:
        with mock.patch.object(baslat.webbrowser, "open") as ac:
            baslat._tarayiciyi_hazir_olunca_ac(self.yerel, zaman_asimi_sn=2.0).join(5)
        return ac.called

    def test_yerel_istekler_vekile_gitmez(self) -> None:
        motor = OllamaMotoru(model="deneme:1b", url=self.yerel)
        istekler = {
            "model listesi": (lambda: ollama_modellerini_listele(self.yerel), (True, ["deneme:1b"])),
            "el yazısı okuma": (lambda: motor._istek_gonder({"images": ["goruntu"]}), YANITLAR["/api/generate"]),
            "model indirme isteği": (lambda: model_hazirlik.model_cek("deneme:1b", mock.Mock(), self.yerel), None),
            "açık uygulamayı bulma": (lambda: masaustu.anket_tarama_mi(self.yerel), True),
            "tarayıcıyı açma": (self._tarayici_acildi, True),
            "ölçüm ortamı": (lambda: kiyasla._ollama_json(self.yerel, "/api/tags"), YANITLAR["/api/tags"]),
        }
        for ad, (cagir, beklenen) in istekler.items():
            with self.subTest(ad):
                self.yerele_gelen.clear()
                self.vekile_gelen.clear()
                try:
                    self.assertEqual(cagir(), beklenen)
                finally:
                    self.assertEqual(self.vekile_gelen, [])
                self.assertEqual(len(self.yerele_gelen), 1)


if __name__ == "__main__":
    unittest.main()
