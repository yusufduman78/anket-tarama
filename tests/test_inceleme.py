"""Yerel insan incelemesi deposu, karar kaydı ve HTTP sunucusu testleri."""
from __future__ import annotations

import csv
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

from prototip.birlesik import disa_aktar, form_oku
from prototip.elyazisi import MotorSonucu
from prototip.inceleme import IncelemeDeposu, sunucu_olustur
from prototip.olcek import okuyucu as olcek_okuyucu

PILOT_KLASOR = Path("docs") / "arastirma" / "pilot-ornekleri"


class _SahteMotor:
    ad = "sahte"

    def __init__(self, harita: dict[str, str]):
        self.harita = harita

    def oku_kirpim(self, goruntu: np.ndarray, alan_kodu: str, bolum: str) -> MotorSonucu:
        # guven=None -> ham_deger korunur, incelemeye düşer
        return MotorSonucu(metin=self.harita.get(alan_kodu, ""), guven=None, sure_sn=0.01)


class IncelemeTestleri(unittest.TestCase):
    def _ornek_uretim(self, kok: Path) -> tuple[Path, Path]:
        cikti_dir = kok / "cikti"
        kirpim_dir = kok / "kirpimlar"
        sablon = olcek_okuyucu.sablon_yukle(str(PILOT_KLASOR / "temiz.pdf"))
        with open(PILOT_KLASOR / "beklenen.json", encoding="utf-8") as f:
            beklenen = json.load(f)
        harita = {
            k: v["deger"]
            for k, v in beklenen["referans_formlar"]["PILOT-A"].items()
            if k.startswith(("UST_", "ACIK_"))
        }
        motor = _SahteMotor(harita)

        formlar = [
            form_oku(
                str(PILOT_KLASOR / "temiz.pdf"),
                sablon,
                form_id="F-001",
                motor=motor,
                sayfa_gruplamasi="doğrulanmış",
                kirpim_klasoru=str(kirpim_dir),
            ),
            form_oku(
                str(PILOT_KLASOR / "eksik-sayfa.pdf"),
                sablon,
                form_id="F-002",
                motor=motor,
                sayfa_gruplamasi="doğrulanmış",
                kirpim_klasoru=str(kirpim_dir),
            ),
        ]
        disa_aktar(formlar, str(cikti_dir))
        return cikti_dir, kirpim_dir

    def test_karar_kaydet_ham_degeri_korur_ve_katman_b_yi_gunceller(self):
        with tempfile.TemporaryDirectory() as tmp:
            cikti_dir, kirpim_dir = self._ornek_uretim(Path(tmp))
            depo = IncelemeDeposu(cikti_dir, goruntu_kokleri=[kirpim_dir])
            baslangic_ozet = depo.ozet()
            self.assertGreater(baslangic_ozet["bekleyen"], 0)

            kuyruk = depo.kuyruk()
            oncelikler = [r["oncelik"] for r in kuyruk]
            self.assertEqual(oncelikler, sorted(oncelikler))

            # 1) Kısa alanı onayla: ham_deger değişmez, duzelten_kullanici + UTC zaman yazılır.
            onaylanan = depo.karar_kaydet("F-001", "UST_BOLUM", "onayla", operator="op_01")
            self.assertEqual(onaylanan["ham_deger"], "Bilişim")
            self.assertEqual(onaylanan["son_deger"], "Bilişim")
            self.assertEqual(onaylanan["inceleme_karari"], "incelemede onaylandi")
            self.assertEqual(onaylanan["duzelten_kullanici"], "op_01")
            self.assertTrue(onaylanan["duzeltme_zamani_utc"].endswith("Z"))

            # 2) Çoklu ölçek satırını (OLCEK_02) düzelt: ham_deger ("2;4") korunur, son_deger "2" olur.
            duzeltilen = depo.karar_kaydet(
                "F-001", "OLCEK_02", "duzelt", operator="op_02", son_deger="2"
            )
            self.assertEqual(duzeltilen["ham_deger"], "2;4")
            self.assertEqual(duzeltilen["son_deger"], "2")
            self.assertEqual(duzeltilen["durum"], "tek seçim")
            self.assertEqual(duzeltilen["inceleme_karari"], "incelemede duzeltildi")

            # Diskteki inceleme_kuyrugu.csv küçülmeli ve katman_b.csv UTF-8 BOM ile güncellenmeli.
            self.assertEqual(len(depo.kuyruk()), baslangic_ozet["bekleyen"] - 2)
            katman_b_yol = cikti_dir / "katman_b.csv"
            with open(katman_b_yol, "rb") as fb:
                self.assertEqual(fb.read(3), b"\xef\xbb\xbf")
            with open(katman_b_yol, encoding="utf-8-sig", newline="") as f:
                b_satirlar = {r["form_id"]: r for r in csv.DictReader(f)}
            self.assertEqual(b_satirlar["F-001"]["UST_BOLUM"], "Bilişim")
            self.assertEqual(b_satirlar["F-001"]["OLCEK_02"], "2")

    def test_yerel_sunucu_guvenlik_ve_canli_http_akisi(self):
        with tempfile.TemporaryDirectory() as tmp:
            cikti_dir, kirpim_dir = self._ornek_uretim(Path(tmp))
            depo = IncelemeDeposu(cikti_dir, goruntu_kokleri=[kirpim_dir])

            # Uzak/tüm arayüzlere bağlanma reddedilmeli (#19).
            with self.assertRaises(ValueError):
                sunucu_olustur(depo, host="0.0.0.0", port=0)

            sunucu = sunucu_olustur(depo, host="127.0.0.1", port=0)
            port = sunucu.server_address[1]
            t = threading.Thread(target=sunucu.serve_forever, daemon=True)
            t.start()
            try:
                base = f"http://127.0.0.1:{port}"
                # 1) GET / harici CDN icermemeli
                with urllib.request.urlopen(f"{base}/") as resp:
                    self.assertEqual(resp.status, 200)
                    html = resp.read().decode("utf-8")
                self.assertNotIn("https://", html)
                self.assertNotIn("http://", html)

                # 2) GET /api/ozet & /api/kuyruk
                with urllib.request.urlopen(f"{base}/api/ozet") as resp:
                    ozet = json.loads(resp.read().decode("utf-8"))
                with urllib.request.urlopen(f"{base}/api/kuyruk") as resp:
                    kuyruk = json.loads(resp.read().decode("utf-8"))["kuyruk"]
                self.assertEqual(ozet["bekleyen"], len(kuyruk))

                # 3) GET /api/goruntu geçerli PNG -> 200, traversal -> 403
                kirpim_kaydi = next(r for r in kuyruk if r.get("kirpim_referansi"))
                q = urllib.parse.quote(kirpim_kaydi["kirpim_referansi"])
                with urllib.request.urlopen(f"{base}/api/goruntu?yol={q}") as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertTrue(resp.read(8).startswith(b"\x89PNG"))

                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"{base}/api/goruntu?yol=../../README.md")
                self.assertEqual(ctx.exception.code, 403)

                # 4) POST /api/karar -> 200 ve kuyruk azalır
                istek_govdesi = json.dumps({
                    "form_id": "F-001",
                    "alan_kodu": "ACIK_01",
                    "islem": "onayla",
                    "operator": "op_http",
                }).encode("utf-8")
                req = urllib.request.Request(
                    f"{base}/api/karar",
                    data=istek_govdesi,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req) as resp:
                    self.assertEqual(resp.status, 200)
                    yanit = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(yanit["kayit"]["inceleme_karari"], "incelemede onaylandi")
                self.assertEqual(yanit["ozet"]["bekleyen"], ozet["bekleyen"] - 1)
            finally:
                sunucu.shutdown()
                sunucu.server_close()


if __name__ == "__main__":
    unittest.main()
