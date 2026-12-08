"""Yerel FastAPI web uygulaması uçtan uca testleri (#75)."""
from __future__ import annotations

import csv
import io
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from uygulama.api.oturum import DEPO_KOKU, varsayilan_oturum_koku
from uygulama.api.sunucu import uygulama_olustur, yerel_host_dogrula

ADAY_KLASOR = Path("docs") / "arastirma" / "pilot-ornekleri" / "aday-form"
ADAY_BOS_PDF = ADAY_KLASOR / "aday-form-bos.pdf"
ADAY_GEOMETRI = ADAY_KLASOR / "aday-form-geometri.json"
ADAY_ZOR_PDF = ADAY_KLASOR / "aday-form-zor.pdf"


class WebUygulamaTestleri(unittest.TestCase):
    def test_yalnizca_yerel_host_kabul_edilir(self):
        self.assertEqual(yerel_host_dogrula("127.0.0.1"), "127.0.0.1")
        self.assertEqual(yerel_host_dogrula("localhost"), "localhost")
        with self.assertRaises(ValueError):
            yerel_host_dogrula("0.0.0.0")

    def test_varsayilan_oturum_koku_depo_disinda(self):
        kok = varsayilan_oturum_koku().resolve()
        self.assertFalse(kok.is_relative_to(DEPO_KOKU.resolve()))

    def test_saglik_ve_yerlesik_sablonlar(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")

            saglik = client.get("/api/saglik")
            self.assertEqual(saglik.status_code, 200)
            veri = saglik.json()
            self.assertEqual(veri["durum"], "hazir")
            self.assertTrue(veri["cevrimdisi"])
            eklenti_idleri = {e["id"] for e in veri["eklentiler"]}
            self.assertEqual(eklenti_idleri, {"sablon-studyosu", "okuma-onizleme"})

            sablonlar = client.get("/api/sablonlar")
            self.assertEqual(sablonlar.status_code, 200)
            sablon_idleri = {s["id"] for s in sablonlar.json()["sablonlar"]}
            self.assertIn("aday-v1", sablon_idleri)
            self.assertIn("turler-ornek-v1", sablon_idleri)
            self.assertIn("aday-v2", sablon_idleri)

            # DNS rebinding koruması: yabancı Host başlığı reddedilmeli
            yabanci = client.get("/api/saglik", headers={"Host": "evil.example"})
            self.assertEqual(yabanci.status_code, 400)

    def test_varsayilan_sayfa_gruplamasi_gruplamasiz_ve_oturum_silme(self):
        with tempfile.TemporaryDirectory() as tmp:
            oturum_koku = Path(tmp) / "oturumlar"
            app = uygulama_olustur(oturum_koku=oturum_koku, web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")

            oku = client.post(
                "/api/oturumlar/oku",
                data={"form_id": "GRUPLAMASIZ-1", "yerlesik_sablon": "aday-v1"},
                files={"pdf": ("aday-form-zor.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf")},
            )
            self.assertEqual(oku.status_code, 200, oku.text)
            veri = oku.json()
            self.assertIsNone(veri["oturum"]["sayfa_gruplamasi"])
            self.assertEqual(veri["oturum"]["birlesik_form_sayisi"], 0)
            self.assertEqual(veri["oturum"]["inceleme_gerekcesi"], "belirsiz_eslesme")

            oturum_id = veri["oturum"]["oturum_id"]
            self.assertTrue((oturum_koku / oturum_id).is_dir())

            sil = client.delete(f"/api/oturumlar/{oturum_id}")
            self.assertEqual(sil.status_code, 200)
            self.assertEqual(sil.json(), {"silindi": oturum_id})
            self.assertFalse((oturum_koku / oturum_id).exists())
            self.assertEqual(client.get(f"/api/oturumlar/{oturum_id}/ozet").status_code, 404)

    def test_bozuk_pdf_ve_eksik_geometri_artik_dosya_birakmadan_400_doner(self):
        with tempfile.TemporaryDirectory() as tmp:
            oturum_koku = Path(tmp) / "oturumlar"
            app = uygulama_olustur(oturum_koku=oturum_koku, web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")

            bozuk_pdf = client.post(
                "/api/oturumlar/oku",
                data={"form_id": "BOZUK-PDF", "yerlesik_sablon": "aday-v1"},
                files={"pdf": ("bozuk.pdf", b"bozuk-pdf", "application/pdf")},
            )
            self.assertEqual(bozuk_pdf.status_code, 400)
            self.assertEqual(list(oturum_koku.iterdir()), [])

            eksik_geom = client.post(
                "/api/oturumlar/oku",
                data={"form_id": "EKSIK-GEOM"},
                files={
                    "pdf": ("aday-form-zor.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf"),
                    "geometri": ("geometri.json", b"{}", "application/json"),
                    "sablon_pdf": ("bos.pdf", ADAY_BOS_PDF.read_bytes(), "application/pdf"),
                },
            )
            self.assertEqual(eksik_geom.status_code, 400)
            self.assertEqual(list(oturum_koku.iterdir()), [])

    def test_tarama_yukle_incele_sonuc_ve_csv_indir_uctan_uca(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")

            with open(ADAY_ZOR_PDF, "rb") as f:
                oku = client.post(
                    "/api/oturumlar/oku",
                    data={
                        "form_id": "WEB-ZOR-1",
                        "sayfa_gruplamasi": "doğrulanmış",
                        "yerlesik_sablon": "aday-v1",
                    },
                    files={"pdf": ("aday-form-zor.pdf", f.read(), "application/pdf")},
                )
            self.assertEqual(oku.status_code, 200, oku.text)
            oku_veri = oku.json()
            oturum_id = oku_veri["oturum"]["oturum_id"]
            self.assertEqual(oku_veri["oturum"]["birlesik_form_sayisi"], 1)
            self.assertGreater(oku_veri["ozet"]["bekleyen"], 0)

            kuyruk_yanit = client.get(f"/api/oturumlar/{oturum_id}/kuyruk")
            self.assertEqual(kuyruk_yanit.status_code, 200)
            kuyruk = kuyruk_yanit.json()["kuyruk"]
            olcek_02 = next(k for k in kuyruk if k["alan_kodu"] == "OLCEK_02")
            self.assertEqual(olcek_02["soru_turu"], "olcek")
            self.assertTrue(olcek_02["soru_metni"])
            self.assertEqual(len(olcek_02["secenekler"]), 5)
            self.assertTrue(olcek_02["kirpim_url"])

            png = client.get(olcek_02["kirpim_url"])
            self.assertEqual(png.status_code, 200)
            self.assertEqual(png.headers["content-type"], "image/png")
            self.assertTrue(png.content.startswith(b"\x89PNG"))

            # Kırpım klasörü dışına çıkma (path traversal) engellenmeli
            kacak = client.get(f"/api/oturumlar/{oturum_id}/kirpim", params={"yol": "../../oturum.json"})
            self.assertEqual(kacak.status_code, 403)

            karar = client.post(
                f"/api/oturumlar/{oturum_id}/karar",
                json={
                    "form_id": "WEB-ZOR-1",
                    "alan_kodu": "OLCEK_02",
                    "islem": "duzelt",
                    "operator": "op_web",
                    "son_deger": "3",
                },
            )
            self.assertEqual(karar.status_code, 200, karar.text)
            self.assertEqual(karar.json()["satir"]["son_deger"], "3")

            # Geri alma: alan incelemeye döner, ikinci geri alma 409 verir (#103).
            geri = client.post(
                f"/api/oturumlar/{oturum_id}/karar/geri-al",
                json={"form_id": "WEB-ZOR-1", "alan_kodu": "OLCEK_02", "operator": "op_web"},
            )
            self.assertEqual(geri.status_code, 200, geri.text)
            self.assertEqual(geri.json()["satir"]["inceleme_karari"], "insan incelemesi gerekli")
            self.assertEqual(geri.json()["ozet"]["bekleyen"], oku_veri["ozet"]["bekleyen"])
            tekrar = client.post(
                f"/api/oturumlar/{oturum_id}/karar/geri-al",
                json={"form_id": "WEB-ZOR-1", "alan_kodu": "OLCEK_02", "operator": "op_web"},
            )
            self.assertEqual(tekrar.status_code, 409)

            karar = client.post(
                f"/api/oturumlar/{oturum_id}/karar",
                json={
                    "form_id": "WEB-ZOR-1",
                    "alan_kodu": "OLCEK_02",
                    "islem": "duzelt",
                    "operator": "op_web",
                    "son_deger": "3",
                    "acilis_utc": "2026-12-08T09:00:00Z",
                },
            )
            self.assertEqual(karar.status_code, 200, karar.text)

            sonuclar = client.get(f"/api/oturumlar/{oturum_id}/sonuclar")
            self.assertEqual(sonuclar.status_code, 200)
            s_veri = sonuclar.json()
            self.assertIn("OLCEK_26", s_veri["katman_b_sutunlari"])
            self.assertEqual(s_veri["katman_b_satirlari"][0]["OLCEK_02"], "3")

            csv_yanit = client.get(f"/api/oturumlar/{oturum_id}/indir/katman_b.csv")
            self.assertEqual(csv_yanit.status_code, 200)
            satir = next(csv.DictReader(io.StringIO(csv_yanit.content.decode("utf-8-sig"))))
            self.assertEqual(satir["form_id"], "WEB-ZOR-1")
            self.assertEqual(satir["OLCEK_02"], "3")

            yasak_dosya = client.get(f"/api/oturumlar/{oturum_id}/indir/oturum.json")
            self.assertEqual(yasak_dosya.status_code, 400)

    def test_ozel_geometri_ve_sablon_pdf_yukleme(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")

            oku = client.post(
                "/api/oturumlar/oku",
                data={"form_id": "OZEL-1", "sayfa_gruplamasi": "doğrulanmış"},
                files={
                    "pdf": ("aday-form-zor.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf"),
                    "geometri": ("geometri.json", ADAY_GEOMETRI.read_bytes(), "application/json"),
                    "sablon_pdf": ("bos.pdf", ADAY_BOS_PDF.read_bytes(), "application/pdf"),
                },
            )
            self.assertEqual(oku.status_code, 200, oku.text)
            veri = oku.json()
            self.assertEqual(veri["oturum"]["sablon_id"], "ozel")
            self.assertEqual(veri["oturum"]["birlesik_form_sayisi"], 1)

    def test_elyazisi_durum_ve_motor_secimi(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")

            saglik = client.get("/api/saglik").json()
            self.assertIn("prototip.elyazisi", saglik["moduller"])

            with mock.patch(
                "uygulama.api.sunucu.ollama_modellerini_listele",
                return_value=(True, ["qwen3.5:4b", "hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0"]),
            ):
                durum = client.get("/api/elyazisi/durum")
            self.assertEqual(durum.status_code, 200)
            durum_veri = durum.json()
            self.assertTrue(durum_veri["ollama_erisilebilir"])
            self.assertIn("hibrit", durum_veri["motorlar"])
            self.assertIn("qwen3.5:4b", durum_veri["kurulu_modeller"])

            gecersiz = client.post(
                "/api/oturumlar/oku",
                data={"form_id": "KOTU-M", "el_yazisi_motoru": "bulut_api"},
                files={"pdf": ("aday-form-zor.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf")},
            )
            self.assertEqual(gecersiz.status_code, 400)

            oku = client.post(
                "/api/oturumlar/oku",
                data={"form_id": "EL-KIRPMA", "el_yazisi_motoru": "kirpma"},
                files={"pdf": ("aday-form-zor.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf")},
            )
            self.assertEqual(oku.status_code, 200, oku.text)
            oturum = oku.json()["oturum"]
            self.assertEqual(oturum["el_yazisi_motoru"], "kirpma")
            self.assertEqual(oturum["motor"], "sozlesme+kirpma")

            yeniden = client.post(f"/api/oturumlar/{oturum['oturum_id']}/tek-kisi-olarak-oku")
            self.assertEqual(yeniden.status_code, 200, yeniden.text)
            yeni_oturum = yeniden.json()["oturum"]
            self.assertEqual(yeni_oturum["el_yazisi_motoru"], "kirpma")
            self.assertEqual(yeni_oturum["motor"], "sozlesme+kirpma")

    def test_arka_planda_okuma_ilerleme_ve_409(self):
        """#106: okuma arka planda sürerken durum ucu ilerlemeyi verir, sonuç uçları 409 döner."""
        import threading

        from prototip.elyazisi.motor import MotorSonucu

        class BekleyenMotor:
            """Test kapıyı açana kadar ilk el yazısı alanında bekleyen sahte motor."""

            ad = "sahte"

            def __init__(self):
                self.kapi = threading.Event()
                self.cagri = 0

            def oku_kirpim(self, goruntu, alan_kodu, bolum):
                self.cagri += 1
                self.kapi.wait(30)
                return MotorSonucu(metin="", guven=None, sure_sn=0.0, gerekce="motor_yapilandirilmadi")

        with tempfile.TemporaryDirectory() as tmp:
            oturum_koku = Path(tmp) / "oturumlar"
            app = uygulama_olustur(oturum_koku=oturum_koku, web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")
            yonetici = app.state.yonetici
            motor = BekleyenMotor()

            sonuc = yonetici.oturum_olustur_ve_oku(
                pdf_adi="aday-form-zor.pdf",
                pdf_bayt=ADAY_ZOR_PDF.read_bytes(),
                form_id="ARKA-1",
                sayfa_gruplamasi="doğrulanmış",
                el_yazisi_motoru="kirpma",
                motor_nesnesi=motor,
                arka_planda=True,
            )
            oturum_id = sonuc["oturum"]["oturum_id"]
            self.assertEqual(sonuc["oturum"]["okuma_durumu"], "okunuyor")
            self.assertIsNone(sonuc["ozet"])

            try:
                durum = client.get(f"/api/oturumlar/{oturum_id}/durum").json()
                self.assertEqual(durum["oturum"]["okuma_durumu"], "okunuyor")
                self.assertGreater(durum["oturum"]["ilerleme"]["el_yazisi_toplam"], 0)
                self.assertIsNone(durum["ozet"])
                for uc in ("kuyruk", "sonuclar", "ozet", "onizleme"):
                    yanit = client.get(f"/api/oturumlar/{oturum_id}/{uc}")
                    self.assertEqual(yanit.status_code, 409, (uc, yanit.text))
                self.assertEqual(client.delete(f"/api/oturumlar/{oturum_id}").status_code, 400)
                liste = client.get("/api/oturumlar").json()["oturumlar"]
                self.assertEqual([o["okuma_durumu"] for o in liste], ["okunuyor"])
            finally:
                motor.kapi.set()
                yonetici.okumayi_bekle(oturum_id, 60)

            durum = client.get(f"/api/oturumlar/{oturum_id}/durum").json()
            self.assertEqual(durum["oturum"]["okuma_durumu"], "tamam")
            self.assertNotIn("ilerleme", durum["oturum"])
            self.assertEqual(durum["oturum"]["birlesik_form_sayisi"], 1)
            self.assertEqual(durum["oturum"]["motor"], "sozlesme+sahte")
            self.assertGreater(durum["ozet"]["toplam"], 0)
            self.assertEqual(client.get(f"/api/oturumlar/{oturum_id}/kuyruk").status_code, 200)
            # Sayaç motorun kendi yöntemini geri bırakır
            self.assertNotIn("oku_kirpim", vars(motor))

            # Yeni bir yönetici (sunucu yeniden başladı) yarım kalmış okumayı tanır
            meta_yol = oturum_koku / oturum_id / "oturum.json"
            import json

            meta = json.loads(meta_yol.read_text(encoding="utf-8"))
            meta["okuma_durumu"] = "okunuyor"
            meta_yol.write_text(json.dumps(meta), encoding="utf-8")
            yeni = TestClient(uygulama_olustur(oturum_koku=oturum_koku, web_dist=Path(tmp) / "bos_dist"),
                              base_url="http://127.0.0.1")
            durum = yeni.get(f"/api/oturumlar/{oturum_id}/durum").json()
            self.assertEqual(durum["oturum"]["okuma_durumu"], "yarida_kaldi")
            self.assertEqual(yeni.get(f"/api/oturumlar/{oturum_id}/kuyruk").status_code, 409)
            self.assertEqual(yeni.delete(f"/api/oturumlar/{oturum_id}").status_code, 200)

    def test_okuma_biterken_sorgulanan_durum_yarida_kaldi_donmez(self):
        """#115: /durum eski kaydı okuduktan sonra iş biterse sonuç `tamam` olmalı, `yarida_kaldi` değil."""
        import json

        with tempfile.TemporaryDirectory() as tmp:
            oturum_koku = Path(tmp) / "oturumlar"
            app = uygulama_olustur(oturum_koku=oturum_koku, web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")
            oku = client.post(
                "/api/oturumlar/oku",
                data={"form_id": "YARIS-1", "yerlesik_sablon": "aday-v1"},
                files={"pdf": ("aday-form-zor.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf")},
            )
            self.assertEqual(oku.status_code, 200, oku.text)
            oturum_id = oku.json()["oturum"]["oturum_id"]
            yonetici = app.state.yonetici
            meta_yol = oturum_koku / oturum_id / "oturum.json"
            # Okuma sürerken alınmış kayıt; iş o arada bitip ilerlemeyi silmiş (ilerleme kaydı yok).
            eski = {**json.loads(meta_yol.read_text(encoding="utf-8")), "okuma_durumu": "okunuyor"}
            gercek_oku = yonetici._meta_oku
            cagrilar = []

            def ilk_cagri_eski(yol):
                cagrilar.append(yol)
                return dict(eski) if len(cagrilar) == 1 else gercek_oku(yol)

            with mock.patch.object(yonetici, "_meta_oku", side_effect=ilk_cagri_eski):
                durum = client.get(f"/api/oturumlar/{oturum_id}/durum").json()
            self.assertEqual(durum["oturum"]["okuma_durumu"], "tamam")
            self.assertIsNotNone(durum["ozet"])
            self.assertGreaterEqual(len(cagrilar), 2)

    def test_arka_planda_okuma_hatasi_oturumda_kalir(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")
            with mock.patch("uygulama.api.oturum.sozlesme_form_oku", side_effect=RuntimeError("deneme hatası")):
                oku = client.post(
                    "/api/oturumlar/oku",
                    data={"form_id": "HATA-1", "arka_planda": "true"},
                    files={"pdf": ("aday-form-zor.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf")},
                )
                self.assertEqual(oku.status_code, 200, oku.text)
                oturum_id = oku.json()["oturum"]["oturum_id"]
                app.state.yonetici.okumayi_bekle(oturum_id, 60)
            durum = client.get(f"/api/oturumlar/{oturum_id}/durum").json()
            self.assertEqual(durum["oturum"]["okuma_durumu"], "hata")
            self.assertIn("deneme hatası", durum["oturum"]["okuma_hatasi"])
            yanit = client.get(f"/api/oturumlar/{oturum_id}/sonuclar")
            self.assertEqual(yanit.status_code, 409)
            self.assertIn("deneme hatası", yanit.json()["detail"])


    def test_okuma_yanittan_once_biterse_ozet_doner(self):
        """#115: arka plan okuması yükleme yanıtından önce biterse yanıt özeti de taşır."""
        import threading

        asil_start = threading.Thread.start

        def baslat_ve_bekle(is_parcacigi):
            asil_start(is_parcacigi)
            if is_parcacigi.name.startswith("okuma-"):
                is_parcacigi.join(60)

        with tempfile.TemporaryDirectory() as tmp:
            app = uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")
            with mock.patch.object(threading.Thread, "start", baslat_ve_bekle):
                oku = client.post(
                    "/api/oturumlar/oku",
                    data={
                        "form_id": "ERKEN-BITIS",
                        "yerlesik_sablon": "aday-v1",
                        "sayfa_gruplamasi": "doğrulanmış",
                        "arka_planda": "true",
                    },
                    files={"pdf": ("aday-form-zor.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf")},
                )
            self.assertEqual(oku.status_code, 200, oku.text)
            govde = oku.json()
            self.assertEqual(govde["oturum"]["okuma_durumu"], "tamam")
            self.assertIsNotNone(govde["ozet"])
            durum = client.get(f"/api/oturumlar/{govde['oturum']['oturum_id']}/durum").json()
            self.assertGreater(durum["ozet"]["bekleyen"], 0)
            self.assertEqual(govde["ozet"]["bekleyen"], durum["ozet"]["bekleyen"])

if __name__ == "__main__":
    unittest.main()
