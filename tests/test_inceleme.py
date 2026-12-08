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
from unittest.mock import patch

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

    def test_gunluk_yazma_hatasi_karari_yayinlamaz(self):
        with tempfile.TemporaryDirectory() as tmp:
            cikti_dir, kirpim_dir = self._ornek_uretim(Path(tmp))
            depo = IncelemeDeposu(cikti_dir, goruntu_kokleri=[kirpim_dir])
            onceki_kuyruk = depo.kuyruk()
            onceki_ozet = depo.ozet()
            dosyalar = {yol.name: yol.read_bytes() for yol in cikti_dir.iterdir() if yol.is_file()}

            with patch.object(depo, "_gunluge_yaz", side_effect=OSError("günlük yazılamadı")):
                with self.assertRaises(OSError):
                    depo.karar_kaydet("F-001", "OLCEK_02", "duzelt", operator="op_01", son_deger="2")

            self.assertEqual(depo.kuyruk(), onceki_kuyruk)
            self.assertEqual(depo.ozet(), onceki_ozet)
            self.assertEqual({yol.name: yol.read_bytes() for yol in cikti_dir.iterdir() if yol.is_file()}, dosyalar)
            self.assertEqual(depo.gunluk(), [])

            karar = depo.karar_kaydet("F-001", "OLCEK_02", "duzelt", operator="op_01", son_deger="2")
            self.assertEqual(karar["son_deger"], "2")
            self.assertEqual(len(depo.gunluk()), 1)
            depo.karar_geri_al("F-001", "OLCEK_02", operator="op_01")
            self.assertEqual(depo.kuyruk(), onceki_kuyruk)

    def test_gunluk_yazma_hatasi_geri_almayi_yayinlamaz(self):
        with tempfile.TemporaryDirectory() as tmp:
            cikti_dir, kirpim_dir = self._ornek_uretim(Path(tmp))
            depo = IncelemeDeposu(cikti_dir, goruntu_kokleri=[kirpim_dir])
            karar_oncesi_kuyruk = depo.kuyruk()
            depo.karar_kaydet("F-001", "OLCEK_02", "duzelt", operator="op_01", son_deger="2")
            kararli_kuyruk = depo.kuyruk()
            kararli_ozet = depo.ozet()
            dosyalar = {yol.name: yol.read_bytes() for yol in cikti_dir.iterdir() if yol.is_file()}

            with patch.object(depo, "_gunluge_yaz", side_effect=OSError("günlük yazılamadı")):
                with self.assertRaises(OSError):
                    depo.karar_geri_al("F-001", "OLCEK_02", operator="op_01")

            self.assertEqual(depo.kuyruk(), kararli_kuyruk)
            self.assertEqual(depo.ozet(), kararli_ozet)
            self.assertEqual({yol.name: yol.read_bytes() for yol in cikti_dir.iterdir() if yol.is_file()}, dosyalar)

            depo.karar_geri_al("F-001", "OLCEK_02", operator="op_01")
            self.assertEqual(depo.kuyruk(), karar_oncesi_kuyruk)
            self.assertEqual([kayit["tur"] for kayit in depo.gunluk()], ["karar", "geri_al"])

    def test_karar_suresi_gunluge_yazilir_ve_geri_alinir(self):
        from datetime import datetime, timedelta, timezone

        with tempfile.TemporaryDirectory() as tmp:
            cikti_dir, kirpim_dir = self._ornek_uretim(Path(tmp))
            depo = IncelemeDeposu(cikti_dir, goruntu_kokleri=[kirpim_dir])
            bekleyen = depo.ozet()["bekleyen"]
            onceki = next(s for s in depo.satirlar if s["form_id"] == "F-001" and s["alan_kodu"] == "OLCEK_02")
            onceki = dict(onceki)
            katman_a_once = (cikti_dir / "katman_a.csv").read_text(encoding="utf-8-sig").splitlines()[0]

            acilis = (datetime.now(timezone.utc) - timedelta(seconds=30)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            depo.karar_kaydet("F-001", "OLCEK_02", "duzelt", operator="op_01", son_deger="2", acilis_utc=acilis)
            depo.karar_kaydet("F-001", "OLCEK_02", "duzelt", operator="op_01", son_deger="4")
            depo.karar_kaydet("F-001", "UST_BOLUM", "onayla", operator="op_01", acilis_utc="saat-degil")

            gunluk = depo.gunluk()
            self.assertEqual([k["tur"] for k in gunluk], ["karar", "karar", "karar"])
            self.assertAlmostEqual(gunluk[0]["sure_sn"], 30, delta=5)
            self.assertTrue(gunluk[0]["acilis_utc"].endswith("Z"))
            self.assertIsNone(gunluk[1]["sure_sn"])  # açılış zamanı verilmedi
            self.assertIsNone(gunluk[2]["acilis_utc"])  # geçersiz açılış zamanı yok sayılır
            self.assertEqual(gunluk[0]["onceki"]["inceleme_karari"], "insan incelemesi gerekli")
            # Katman A sütunları değişmez; günlük ayrı dosyadadır.
            self.assertEqual(
                (cikti_dir / "katman_a.csv").read_text(encoding="utf-8-sig").splitlines()[0], katman_a_once
            )

            # Son karar geri alınır: ikinci düzeltme ("4") geri alınınca ilk düzeltme ("2") kalır.
            geri = depo.karar_geri_al("F-001", "OLCEK_02", operator="op_01")
            self.assertEqual(geri["son_deger"], "2")
            # İkinci geri alma alanı ilk hâline, incelemeye döndürür.
            geri = depo.karar_geri_al("F-001", "OLCEK_02", operator="op_01")
            for alan in ("inceleme_karari", "durum", "son_deger", "duzelten_kullanici", "duzeltme_zamani_utc"):
                self.assertEqual(geri[alan], onceki[alan], alan)
            self.assertEqual(depo.ozet()["bekleyen"], bekleyen - 1)  # UST_BOLUM hâlâ kararlı
            self.assertIn("OLCEK_02", {k["alan_kodu"] for k in depo.kuyruk() if k["form_id"] == "F-001"})
            with self.assertRaises(ValueError):
                depo.karar_geri_al("F-001", "OLCEK_02", operator="op_01")

            # Diskten yeniden açılan depo aynı hâli görür.
            yeniden = IncelemeDeposu(cikti_dir, goruntu_kokleri=[kirpim_dir])
            satir = next(s for s in yeniden.satirlar if s["form_id"] == "F-001" and s["alan_kodu"] == "OLCEK_02")
            self.assertEqual(satir["inceleme_karari"], "insan incelemesi gerekli")

    def test_geri_alma_araya_giren_degisiklikte_reddedilir(self):
        with tempfile.TemporaryDirectory() as tmp:
            cikti_dir, kirpim_dir = self._ornek_uretim(Path(tmp))
            depo = IncelemeDeposu(cikti_dir, goruntu_kokleri=[kirpim_dir])
            depo.karar_kaydet("F-001", "OLCEK_02", "duzelt", operator="op_01", son_deger="2")
            # Başka bir yoldan (ör. ikinci pencere ya da elle düzenleme) alan değişmiş olsun.
            hedef = next(s for s in depo.satirlar if s["form_id"] == "F-001" and s["alan_kodu"] == "OLCEK_02")
            hedef["son_deger"] = "5"
            with self.assertRaises(ValueError):
                depo.karar_geri_al("F-001", "OLCEK_02", operator="op_01")
            with self.assertRaises(KeyError):
                depo.karar_geri_al("F-001", "YOK_BOYLE", operator="op_01")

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

    def _cikti_baytlari(self, cikti_dir: Path) -> dict[str, bytes]:
        return {
            ad: (cikti_dir / ad).read_bytes()
            for ad in ("katman_a.jsonl", "katman_a.csv", "katman_b.csv", "inceleme_kuyrugu.csv")
        }

    def _http_karar_post(self, base: str, payload: dict) -> tuple[int, dict]:
        istek_govdesi = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{base}/api/karar",
            data=istek_govdesi,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_form_eslesme_siradan_islemlerle_kapatilamaz(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = Path(tmp)
            cikti_dir = kok / "cikti"
            sablon = olcek_okuyucu.sablon_yukle(str(PILOT_KLASOR / "temiz.pdf"))
            form = form_oku(
                str(PILOT_KLASOR / "belirsiz-eslesme.pdf"),
                sablon,
                form_id="F-BELIRSIZ",
            )
            disa_aktar([form], str(cikti_dir))

            depo = IncelemeDeposu(cikti_dir)
            ilk_baytlar = self._cikti_baytlari(cikti_dir)

            with open(cikti_dir / "katman_b.csv", encoding="utf-8-sig", newline="") as f:
                b_satir = next(csv.DictReader(f))
            self.assertEqual(b_satir["birlesik_form_sayisi"], "0")
            self.assertTrue(
                any(r["form_id"] == "F-BELIRSIZ" and r["alan_kodu"] == "FORM_ESLESME" for r in depo.kuyruk())
            )

            for islem, kwargs in (
                ("bos", {}),
                ("onayla", {"son_deger": "tamam"}),
                ("duzelt", {"son_deger": "1"}),
                ("okunaksiz", {}),
                ("goruntu_eksik", {}),
            ):
                with self.assertRaises(ValueError):
                    depo.karar_kaydet("F-BELIRSIZ", "FORM_ESLESME", islem, operator="op_01", **kwargs)

            sunucu = sunucu_olustur(depo, host="127.0.0.1", port=0)
            port = sunucu.server_address[1]
            t = threading.Thread(target=sunucu.serve_forever, daemon=True)
            t.start()
            try:
                durum, _ = self._http_karar_post(
                    f"http://127.0.0.1:{port}",
                    {
                        "form_id": "F-BELIRSIZ",
                        "alan_kodu": "FORM_ESLESME",
                        "islem": "bos",
                        "operator": "op_http",
                    },
                )
                self.assertEqual(durum, 400)
            finally:
                sunucu.shutdown()
                sunucu.server_close()

            self.assertEqual(self._cikti_baytlari(cikti_dir), ilk_baytlar)
            self.assertTrue(
                any(r["form_id"] == "F-BELIRSIZ" and r["alan_kodu"] == "FORM_ESLESME" for r in depo.kuyruk())
            )
            with open(cikti_dir / "katman_b.csv", encoding="utf-8-sig", newline="") as f:
                b_son = next(csv.DictReader(f))
            self.assertEqual(b_son["birlesik_form_sayisi"], "0")

    def test_olcek_gecersiz_deger_ve_islem_kurallari_dosyalari_korur(self):
        with tempfile.TemporaryDirectory() as tmp:
            cikti_dir, kirpim_dir = self._ornek_uretim(Path(tmp))
            depo = IncelemeDeposu(cikti_dir, goruntu_kokleri=[kirpim_dir])
            ilk_baytlar = self._cikti_baytlari(cikti_dir)

            gecersiz_cagrilar = [
                ("OLCEK_02", "duzelt", {"son_deger": "6"}),
                ("OLCEK_02", "duzelt", {"son_deger": "0"}),
                ("OLCEK_02", "duzelt", {"son_deger": "abc"}),
                ("OLCEK_02", "duzelt", {"son_deger": "1;2"}),
                ("OLCEK_02", "coklu", {"son_deger": "6"}),
                ("OLCEK_02", "coklu", {"son_deger": "2"}),
                ("OLCEK_02", "coklu", {"son_deger": "2;2"}),
                ("OLCEK_02", "bos", {"son_deger": "2"}),
                ("UST_BOLUM", "coklu", {"son_deger": "1;2"}),
            ]
            for alan_kodu, islem, kwargs in gecersiz_cagrilar:
                with self.assertRaises(ValueError):
                    depo.karar_kaydet("F-001", alan_kodu, islem, operator="op_01", **kwargs)

            sunucu = sunucu_olustur(depo, host="127.0.0.1", port=0)
            port = sunucu.server_address[1]
            t = threading.Thread(target=sunucu.serve_forever, daemon=True)
            t.start()
            try:
                durum, _ = self._http_karar_post(
                    f"http://127.0.0.1:{port}",
                    {
                        "form_id": "F-001",
                        "alan_kodu": "OLCEK_02",
                        "islem": "duzelt",
                        "operator": "op_http",
                        "son_deger": "6",
                    },
                )
                self.assertEqual(durum, 400)
            finally:
                sunucu.shutdown()
                sunucu.server_close()

            self.assertEqual(self._cikti_baytlari(cikti_dir), ilk_baytlar)
            self.assertTrue(
                any(r["form_id"] == "F-001" and r["alan_kodu"] == "OLCEK_02" for r in depo.kuyruk())
            )

            # Geçerli çoklu ve boş kararları çalışmalı
            coklu = depo.karar_kaydet("F-001", "OLCEK_02", "coklu", operator="op_01", son_deger="4;2")
            self.assertEqual(coklu["durum"], "çoklu")
            self.assertEqual(coklu["son_deger"], "2;4")

            bos = depo.karar_kaydet("F-002", "OLCEK_02", "bos", operator="op_01", son_deger=None)
            self.assertEqual(bos["durum"], "boş")
            self.assertIsNone(bos["son_deger"])

    def test_enter_onay_ve_duzeltme_ayrimi(self):
        with tempfile.TemporaryDirectory() as tmp:
            cikti_dir, kirpim_dir = self._ornek_uretim(Path(tmp))
            depo = IncelemeDeposu(cikti_dir, goruntu_kokleri=[kirpim_dir])
            sunucu = sunucu_olustur(depo, host="127.0.0.1", port=0)
            port = sunucu.server_address[1]
            t = threading.Thread(target=sunucu.serve_forever, daemon=True)
            t.start()
            try:
                base = f"http://127.0.0.1:{port}"

                # 1) Öneriyle aynı değerle onay -> incelemede onaylandi
                d1, y1 = self._http_karar_post(
                    base,
                    {
                        "form_id": "F-001",
                        "alan_kodu": "UST_BOLUM",
                        "islem": "onayla",
                        "operator": "op_http",
                        "son_deger": "Bilişim",
                    },
                )
                self.assertEqual(d1, 200)
                self.assertEqual(y1["kayit"]["son_deger"], "Bilişim")
                self.assertEqual(y1["kayit"]["inceleme_karari"], "incelemede onaylandi")

                # 2) onayla çağrısında değer değiştirilmişse sunucu incelemede duzeltildi kaydeder
                d2, y2 = self._http_karar_post(
                    base,
                    {
                        "form_id": "F-001",
                        "alan_kodu": "UST_PROGRAM",
                        "islem": "onayla",
                        "operator": "op_http",
                        "son_deger": "Matematik",
                    },
                )
                self.assertEqual(d2, 200)
                self.assertEqual(y2["kayit"]["son_deger"], "Matematik")
                self.assertEqual(y2["kayit"]["inceleme_karari"], "incelemede duzeltildi")

                # 3) Düzenleyicide değiştirip Enter'a basınca gönderilen duzelt çağrısı
                d3, y3 = self._http_karar_post(
                    base,
                    {
                        "form_id": "F-001",
                        "alan_kodu": "UST_UYRUK",
                        "islem": "duzelt",
                        "operator": "op_http",
                        "son_deger": "Diğer",
                    },
                )
                self.assertEqual(d3, 200)
                self.assertEqual(y3["kayit"]["son_deger"], "Diğer")
                self.assertEqual(y3["kayit"]["inceleme_karari"], "incelemede duzeltildi")

                # 4) onayla çağrısında durum değiştirilirse incelemede duzeltildi kaydeder
                d4, y4 = self._http_karar_post(
                    base,
                    {
                        "form_id": "F-001",
                        "alan_kodu": "UST_CINSIYET",
                        "islem": "onayla",
                        "operator": "op_http",
                        "son_deger": None,
                        "durum": "boş",
                    },
                )
                self.assertEqual(d4, 200)
                self.assertEqual(y4["kayit"]["durum"], "boş")
                self.assertIsNone(y4["kayit"]["son_deger"])
                self.assertEqual(y4["kayit"]["inceleme_karari"], "incelemede duzeltildi")
            finally:
                sunucu.shutdown()
                sunucu.server_close()


if __name__ == "__main__":
    unittest.main()
