"""Tek komut / çift tık demo başlatıcı (`uygulama/baslat.py`) testleri (#98)."""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from uygulama.baslat import bos_port_bul, web_derlemesi_gerekli_mi

KOK = Path(__file__).resolve().parents[1]


class WebBaslatTesti(unittest.TestCase):
    def test_bos_port_bul_dolu_portu_atlar(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as dolu:
            dolu.bind(("127.0.0.1", 0))
            dolu.listen(1)
            dolu_port = dolu.getsockname()[1]
            secilen = bos_port_bul("127.0.0.1", baslangic_port=dolu_port, deneme_sayisi=11)
            self.assertNotEqual(secilen, dolu_port)
            self.assertGreater(secilen, dolu_port)

    def test_bos_port_bul_dis_hostu_reddeder(self) -> None:
        with self.assertRaises(ValueError):
            bos_port_bul("0.0.0.0", 8000)

    def test_web_derlemesi_gerekli_mi_zaman_damgasi(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            web_dir = Path(td)
            src_dir = web_dir / "src"
            dist_dir = web_dir / "dist"
            src_dir.mkdir()
            dist_dir.mkdir()
            app_tsx = src_dir / "App.tsx"
            index_html = dist_dir / "index.html"

            app_tsx.write_text("export default function App() { return null; }\n", encoding="utf-8")
            self.assertTrue(web_derlemesi_gerekli_mi(web_dir, dist_dir))

            t_kaynak = app_tsx.stat().st_mtime
            index_html.write_text("<html></html>", encoding="utf-8")
            os.utime(index_html, (t_kaynak + 5.0, t_kaynak + 5.0))
            self.assertFalse(web_derlemesi_gerekli_mi(web_dir, dist_dir))

            t_yeni = time.time() + 10.0
            os.utime(app_tsx, (t_yeni, t_yeni))
            self.assertTrue(web_derlemesi_gerekli_mi(web_dir, dist_dir))

    def test_cli_help_cp1252_guvenli(self) -> None:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252"
        proc = subprocess.run(
            [sys.executable, "-m", "uygulama.baslat", "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            cwd=str(KOK),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)



class KurulumVeOllamaTesti(unittest.TestCase):
    """Çift tık başlatıcısının ilk açılış kurulumu ve Ollama hazırlığı."""

    def test_kurulum_gerekli_damga_ile_karar_verir(self) -> None:
        from uygulama import kurulum

        with tempfile.TemporaryDirectory() as td:
            venv_dir, gereksinim = Path(td) / ".venv", Path(td) / "requirements.txt"
            gereksinim.write_text("numpy\n", encoding="utf-8")
            self.assertTrue(kurulum.kurulum_gerekli(venv_dir, gereksinim))  # ortam yok
            py = kurulum.venv_python(venv_dir)
            py.parent.mkdir(parents=True)
            py.write_text("", encoding="utf-8")
            self.assertTrue(kurulum.kurulum_gerekli(venv_dir, gereksinim))  # damga yok
            (venv_dir / ".gereksinim-ozeti").write_text(kurulum.gereksinim_ozeti(gereksinim), encoding="utf-8")
            self.assertFalse(kurulum.kurulum_gerekli(venv_dir, gereksinim))
            gereksinim.write_text("numpy\nfastapi\n", encoding="utf-8")
            self.assertTrue(kurulum.kurulum_gerekli(venv_dir, gereksinim))  # gereksinim değişti

    def test_eksik_modeller(self) -> None:
        from uygulama.baslat import eksik_modeller

        self.assertEqual(eksik_modeller(["a:4b", "b:latest"], ("a:4b", "b", "c:1")), ["c:1"])
        self.assertEqual(eksik_modeller([], ("a", "a")), ["a"])

    def test_ollama_kapaliysa_baslatir_ve_eksik_modeli_indirir(self) -> None:
        from unittest import mock

        from uygulama import baslat

        yanitlar = iter([(False, []), (True, ["qwen3.5:4b"]), (True, ["qwen3.5:4b", "mogan"])])
        with mock.patch.object(baslat, "ollama_modellerini_listele", side_effect=lambda: next(yanitlar)), \
                mock.patch.object(baslat, "ollama_komutu_bul", return_value="ollama"), \
                mock.patch.object(baslat, "HIBRIT_MODELLERI", ("qwen3.5:4b", "mogan")), \
                mock.patch.object(baslat.subprocess, "Popen") as popen, \
                mock.patch.object(baslat.subprocess, "call", return_value=0) as call, \
                mock.patch.object(baslat.time, "sleep"), \
                mock.patch("builtins.print"):
            ok, modeller = baslat.ollama_hazirla(model_indir=True)
        self.assertTrue(ok)
        self.assertEqual(popen.call_args.args[0], ["ollama", "serve"])
        call.assert_called_once_with(["ollama", "pull", "mogan"])
        self.assertIn("mogan", modeller)

    def test_ollama_kurulu_degilse_uygulama_yine_acilir(self) -> None:
        from unittest import mock

        from uygulama import baslat

        with mock.patch.object(baslat, "ollama_modellerini_listele", return_value=(False, [])), \
                mock.patch.object(baslat, "ollama_komutu_bul", return_value=None), \
                mock.patch.object(baslat.subprocess, "Popen") as popen, \
                mock.patch.object(baslat.subprocess, "call") as call:
            self.assertEqual(baslat.ollama_hazirla(), (False, []))
        popen.assert_not_called()
        call.assert_not_called()

    def test_model_indirme_kapaliyken_indirmez(self) -> None:
        from unittest import mock

        from uygulama import baslat

        with mock.patch.object(baslat, "ollama_modellerini_listele", return_value=(True, [])), \
                mock.patch.object(baslat, "ollama_komutu_bul", return_value="ollama"), \
                mock.patch.object(baslat.subprocess, "call") as call, \
                mock.patch("builtins.print"):
            baslat.ollama_hazirla(model_indir=False)
        call.assert_not_called()

if __name__ == "__main__":
    unittest.main()
