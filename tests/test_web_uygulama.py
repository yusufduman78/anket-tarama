"""Yerel FastAPI web uygulaması uçtan uca testleri (#75)."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import io
import mimetypes
import os
import zipfile
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from prototip.elyazisi import MotorSonucu
from uygulama.api.oturum import DEPO_KOKU, varsayilan_oturum_koku
from uygulama.api.sunucu import uygulama_olustur, yerel_host_dogrula

ADAY_KLASOR = Path("docs") / "arastirma" / "pilot-ornekleri" / "aday-form"
ADAY_BOS_PDF = ADAY_KLASOR / "aday-form-bos.pdf"
ADAY_GEOMETRI = ADAY_KLASOR / "aday-form-geometri.json"
ADAY_ZOR_PDF = ADAY_KLASOR / "aday-form-zor.pdf"


class WebUygulamaTestleri(unittest.TestCase):
    def test_toplu_el_yazisi_metni_onaylar_duzeltir_ve_geri_alir(self):
        class KurguMotor:
            ad = "kurgu"

            def oku_kirpim(self, goruntu, alan_kodu, bolum):
                return MotorSonucu(metin={"UST_BOLUM": "Deneme Bölümü", "ACIK_01": "Kurgu yanıt"}.get(alan_kodu, ""))

        with tempfile.TemporaryDirectory() as tmp:
            kok = Path(tmp) / "oturumlar"
            app = uygulama_olustur(oturum_koku=kok)
            client = TestClient(app, base_url="http://127.0.0.1")
            with mock.patch("uygulama.api.oturum.motor_olustur", return_value=KurguMotor()), mock.patch(
                "uygulama.api.oturum.ollama_modellerini_listele", return_value=(True, ["qwen3.5:4b"]),
            ):
                yukleme = client.post(
                    "/api/oturumlar/oku",
                    data={"form_id": "KURGU", "sayfa_gruplamasi": "doğrulanmış",
                          "yerlesik_sablon": "aday-v1", "el_yazisi_motoru": "ollama"},
                    files={"pdf": ("kurgu.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf")},
                )
            self.assertEqual(yukleme.status_code, 200, yukleme.text)
            oturum_id = yukleme.json()["oturum"]["oturum_id"]
            temel = f"/api/oturumlar/{oturum_id}"
            kuyruk = client.get(temel + "/kuyruk").json()["kuyruk"]
            kartlar = {k["alan_kodu"]: k for k in kuyruk}
            for kod in ("UST_BOLUM", "ACIK_01"):
                self.assertEqual(client.get(kartlar[kod]["kirpim_url"]).status_code, 200)
            form_id = kartlar["UST_BOLUM"]["form_id"]
            bekleyen = {k["alan_kodu"] for k in kuyruk}
            self.assertIn("OLCEK_02", bekleyen)
            self.assertTrue(any(k["durum"] == "okunaksız" for k in kuyruk))
            yanitlar = [
                {"alan_kodu": "UST_BOLUM", "beklenen_oneri": "Deneme Bölümü", "son_deger": "Deneme Bölümü"},
                {"alan_kodu": "ACIK_01", "beklenen_oneri": "Kurgu yanıt", "son_deger": "Düzeltilmiş kurgu yanıt"},
            ]
            veri = {"form_id": form_id, "yanitlar": yanitlar, "operator": "kurgu kişi"}
            depo = app.state.yonetici.depo_getir(oturum_id)
            dosyalar = {p.name: p.read_bytes() for p in depo.cikti_klasoru.iterdir() if p.is_file()}
            for hatali in (
                {**yanitlar[1], "beklenen_oneri": "Eski öneri"},
                {"alan_kodu": "OLCEK_02", "beklenen_oneri": "2;4", "son_deger": "2"},
                yanitlar[0],
            ):
                y = client.post(temel + "/karar/toplu-el-yazisi", json={**veri, "yanitlar": [yanitlar[0], hatali]})
                self.assertEqual(y.status_code, 409, y.text)
                self.assertEqual(depo.gunluk(), [])
                self.assertEqual({k["alan_kodu"] for k in depo.kuyruk()}, bekleyen)

            replace = Path.replace
            sayac = 0
            def bir_dosya_kilitli(kaynak, hedef):
                nonlocal sayac
                if kaynak.parent.parent == depo.cikti_klasoru:
                    sayac += 1
                    if sayac == 2:
                        raise PermissionError("kurgu: çıktı kilitli")
                return replace(kaynak, hedef)

            with mock.patch.object(Path, "replace", bir_dosya_kilitli):
                hata = client.post(temel + "/karar/toplu-el-yazisi", json=veri)
            self.assertEqual(hata.status_code, 503, hata.text)
            self.assertEqual(sayac, 2)
            self.assertEqual(depo.gunluk(), [])
            self.assertEqual({k["alan_kodu"] for k in depo.kuyruk()}, bekleyen)
            self.assertEqual({p.name: p.read_bytes() for p in depo.cikti_klasoru.iterdir() if p.is_file()}, dosyalar)

            unlink = os.unlink

            def yedek_kilitli(yol, *args, **kwargs):
                if Path(yol).name == "katman_a.csv":
                    raise PermissionError("kurgu: geçici yedek kilitli")
                return unlink(yol, *args, **kwargs)

            kapanis = datetime(2026, 12, 30, 10, 0, 30, tzinfo=timezone.utc)
            with mock.patch.object(os, "unlink", yedek_kilitli), mock.patch(
                "prototip.inceleme.depo._utc_simdi", return_value=kapanis,
            ):
                y = client.post(temel + "/karar/toplu-el-yazisi", json={**veri, "acilis_utc": "2026-12-30T10:00:00Z"})
            self.assertEqual(y.status_code, 200, y.text)
            self.assertTrue(list(depo.cikti_klasoru.glob("*/onceki/katman_a.csv")))
            self.assertEqual(y.json()["adet"], 2)
            self.assertEqual({k["alan_kodu"] for k in depo.kuyruk()}, bekleyen - {"UST_BOLUM", "ACIK_01"})
            gunluk = depo.gunluk()
            self.assertEqual([r["islem"] for r in gunluk], ["onayla", "duzelt"])
            self.assertEqual([r["sure_sn"] for r in gunluk], [30.0, None])
            self.assertTrue(gunluk[0]["toplu_islem_id"])
            self.assertEqual(gunluk[0]["toplu_islem_id"], gunluk[1]["toplu_islem_id"])
            self.assertEqual(next(r for r in depo.satirlar if r["alan_kodu"] == "ACIK_01")["ham_deger"], "Kurgu yanıt")
            self.assertEqual(client.post(temel + "/karar/toplu-el-yazisi", json=veri).status_code, 409)
            self.assertEqual(len(depo.gunluk()), 2)
            with zipfile.ZipFile(io.BytesIO(client.get(temel + "/excel").content)) as dosya:
                self.assertIn("Düzeltilmiş kurgu yanıt", dosya.read("xl/worksheets/sheet1.xml").decode())
            yeniden = uygulama_olustur(oturum_koku=kok).state.yonetici.depo_getir(oturum_id)
            self.assertEqual(yeniden.kuyruk(), depo.kuyruk())
            self.assertEqual(yeniden.gunluk(), depo.gunluk())
            geri = client.post(temel + "/karar/geri-al", json={"form_id": form_id, "alan_kodu": "ACIK_01"})
            self.assertEqual(geri.status_code, 200, geri.text)
            self.assertIn("ACIK_01", {k["alan_kodu"] for k in depo.kuyruk()})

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

            # Oturum klasörü taşınınca kayıttaki eski tam yol yine aynı kırpımı bulmalı.
            kirpim_adi = olcek_02["kirpim_referansi"].replace("\\", "/").split("/")[-1]
            for eski_yol in (
                f"/baska/bilgisayar/oturumlar/{oturum_id}/kirpimlar/{kirpim_adi}",
                f"C:\\Users\\biri\\AppData\\oturumlar\\{oturum_id}\\kirpimlar\\{kirpim_adi}",
            ):
                tasinmis = client.get(f"/api/oturumlar/{oturum_id}/kirpim", params={"yol": eski_yol})
                self.assertEqual(tasinmis.status_code, 200, eski_yol)
            olmayan = client.get(f"/api/oturumlar/{oturum_id}/kirpim", params={"yol": "/etc/passwd"})
            self.assertEqual(olmayan.status_code, 403)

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

            # Ekran tablosu soru adlı; teknik sütunlar yok (#103).
            ad = {s["kod"]: s["ad"] for s in s_veri["tablo_sutunlari"]}
            self.assertEqual(ad["OLCEK_02"], "Soru 2")
            self.assertNotIn("kaynak_girdi", ad)
            self.assertEqual(s_veri["tablo_satirlari"][0]["OLCEK_02"], "3")
            # Kesinleşen alan bekleyenlerde yok; bekleyenler form başına listelenir.
            bekleyenler = s_veri["bekleyen_alanlar"]
            self.assertNotIn("OLCEK_02", bekleyenler.get(s_veri["tablo_satirlari"][0]["form_id"], []))
            self.assertEqual(sum(len(v) for v in bekleyenler.values()), s_veri["ozet"]["bekleyen"])

            excel = client.get(f"/api/oturumlar/{oturum_id}/excel")
            self.assertEqual(excel.status_code, 200, excel.text)
            self.assertIn(".xlsx", excel.headers["content-disposition"])
            with zipfile.ZipFile(io.BytesIO(excel.content)) as z:
                yanitlar = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
                self.assertIn("Soru 2", yanitlar)
                self.assertIn("WEB-ZOR-1", yanitlar)
                self.assertIn('name="Sorular"', z.read("xl/workbook.xml").decode("utf-8"))
            self.assertEqual(client.get("/api/oturumlar/yok-boyle-oturum/excel").status_code // 100, 4)

            csv_yanit = client.get(f"/api/oturumlar/{oturum_id}/indir/katman_b.csv")
            self.assertEqual(csv_yanit.status_code, 200)
            satir = next(csv.DictReader(io.StringIO(csv_yanit.content.decode("utf-8-sig"))))
            self.assertEqual(satir["form_id"], "WEB-ZOR-1")
            self.assertEqual(satir["OLCEK_02"], "3")

            # Kararı verenin bilgisayar hesabı denetim kaydında kalır, indirilen dosyada olmaz (#137).
            for ad in ("katman_a.csv", "katman_a.jsonl", "inceleme_kuyrugu.csv"):
                yanit = client.get(f"/api/oturumlar/{oturum_id}/indir/{ad}")
                if yanit.status_code == 404:
                    continue
                self.assertEqual(yanit.status_code, 200, ad)
                self.assertIn("attachment", yanit.headers["content-disposition"])
                self.assertNotIn("duzelten_kullanici", yanit.content.decode("utf-8-sig"), ad)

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


    def test_cok_pdf_tek_oturumda_ayri_formlar(self):
        """#106 2. adım: her PDF ayrı form; önizleme, kararlar ve sonuçlar form bazlı ayrışır."""
        bayt = ADAY_ZOR_PDF.read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            app = uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")
            oku = client.post(
                "/api/oturumlar/oku",
                data={"form_id": "YOK-SAYILIR", "sayfa_gruplamasi": "doğrulanmış", "yerlesik_sablon": "aday-v1"},
                files=[
                    ("pdf", ("kisi-a.pdf", bayt, "application/pdf")),
                    ("pdf", ("kisi-b.pdf", bayt, "application/pdf")),
                    ("pdf", ("kisi-a.pdf", bayt, "application/pdf")),
                ],
            )
            self.assertEqual(oku.status_code, 200, oku.text)
            oturum = oku.json()["oturum"]
            oturum_id = oturum["oturum_id"]
            idler = [f["form_id"] for f in oturum["formlar"]]
            self.assertEqual(idler, ["kisi-a", "kisi-b", "kisi-a-2"])
            self.assertEqual(oturum["form_sayisi"], 3)
            self.assertEqual(oturum["birlesik_form_sayisi"], 3)
            self.assertIsNone(oturum["inceleme_gerekcesi"])
            self.assertTrue(all(f["okuma_durumu"] == "tamam" for f in oturum["formlar"]))
            self.assertEqual(len(list((Path(tmp) / "oturumlar" / oturum_id / "girdi").iterdir())), 3)

            kuyruk = client.get(f"/api/oturumlar/{oturum_id}/kuyruk").json()["kuyruk"]
            self.assertEqual({k["form_id"] for k in kuyruk}, set(idler))
            for k in kuyruk:
                if k["kirpim_url"]:
                    self.assertEqual(client.get(k["kirpim_url"]).status_code, 200)

            # Yalnız kisi-b'nin OLCEK_02 alanına karar ver
            karar = client.post(
                f"/api/oturumlar/{oturum_id}/karar",
                json={"form_id": "kisi-b", "alan_kodu": "OLCEK_02", "islem": "duzelt", "son_deger": "2"},
            )
            self.assertEqual(karar.status_code, 200, karar.text)

            def onizleme_alani(form_id):
                v = client.get(f"/api/oturumlar/{oturum_id}/onizleme", params={"form_id": form_id})
                self.assertEqual(v.status_code, 200, v.text)
                veri = v.json()
                self.assertEqual(veri["form_id"], form_id)
                self.assertEqual(veri["formlar"], idler)
                alan = next(a for s in veri["sayfalar"] for a in s["alanlar"] if a["alan_kodu"] == "OLCEK_02")
                return veri, alan

            veri_b, alan_b = onizleme_alani("kisi-b")
            self.assertTrue(alan_b["operator_karari"])
            _, alan_a = onizleme_alani("kisi-a")
            self.assertFalse(alan_a["operator_karari"])
            goruntu = client.get(veri_b["sayfalar"][0]["goruntu_url"])
            self.assertEqual(goruntu.status_code, 200)
            self.assertIn("form=1", veri_b["sayfalar"][0]["goruntu_url"])
            self.assertTrue((Path(tmp) / "oturumlar" / oturum_id / "onizleme-1" / "onizleme.json").is_file())
            self.assertEqual(
                client.get(f"/api/oturumlar/{oturum_id}/onizleme", params={"form_id": "yok"}).status_code, 404
            )
            self.assertEqual(client.get(f"/api/oturumlar/{oturum_id}/onizleme/sayfa-1.png?form=9").status_code, 404)

            sonuc = client.get(f"/api/oturumlar/{oturum_id}/sonuclar").json()
            self.assertEqual([f["form_id"] for f in sonuc["form_ozetleri"]], idler)
            ozet_b = next(f for f in sonuc["form_ozetleri"] if f["form_id"] == "kisi-b")
            ozet_a = next(f for f in sonuc["form_ozetleri"] if f["form_id"] == "kisi-a")
            self.assertEqual(ozet_b["kabul"], ozet_a["kabul"] + 1)
            self.assertEqual(len(sonuc["katman_b_satirlari"]), 3)

            tek_kisi = client.post(f"/api/oturumlar/{oturum_id}/tek-kisi-olarak-oku")
            self.assertEqual(tek_kisi.status_code, 400)

    def test_buyuk_kucuk_harf_farkli_ayni_adli_dosyalar_ayri_kalir(self):
        """#118: Windows/macOS'ta anket.pdf ile ANKET.pdf aynı dosyadır; biri ötekini ezmemeli."""
        from uygulama.api.oturum import _benzersiz

        kullanilan: set[str] = set()
        self.assertEqual(
            [_benzersiz(a, kullanilan) for a in ("anket.pdf", "ANKET.pdf", "Anket.PDF", "anket-2.pdf")],
            ["anket.pdf", "ANKET-2.pdf", "Anket-3.PDF", "anket-2-2.pdf"],
        )
        bayt_a = ADAY_ZOR_PDF.read_bytes()
        bayt_b = (ADAY_ZOR_PDF.parent / "aday-form-sentetik.pdf").read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist"),
                                base_url="http://127.0.0.1")
            oku = client.post(
                "/api/oturumlar/oku",
                data={"sayfa_gruplamasi": "doğrulanmış", "yerlesik_sablon": "aday-v1"},
                files=[
                    ("pdf", ("anket.pdf", bayt_a, "application/pdf")),
                    ("pdf", ("ANKET.pdf", bayt_b, "application/pdf")),
                ],
            )
            self.assertEqual(oku.status_code, 200, oku.text)
            formlar = oku.json()["oturum"]["formlar"]
            self.assertEqual([f["form_id"] for f in formlar], ["anket", "ANKET-2"])
            girdi = Path(tmp) / "oturumlar" / oku.json()["oturum"]["oturum_id"] / "girdi"
            self.assertEqual((girdi / formlar[0]["girdi_dosyasi"]).read_bytes(), bayt_a)
            self.assertEqual((girdi / formlar[1]["girdi_dosyasi"]).read_bytes(), bayt_b)
            self.assertEqual(len(list(girdi.iterdir())), 2)

    def test_cok_formda_bir_formun_hatasi_digerlerini_dusurmez(self):
        """#118: hatalı form işaretlenir; diğer formlar okunur, kuyruğa ve dışa aktarıma girer."""
        from uygulama.api import oturum as oturum_modulu

        gercek = oturum_modulu.sozlesme_form_oku

        def bazen_hata(*args, **kwargs):
            if kwargs.get("form_id") == "kisi-b":
                raise RuntimeError("deneme zaman aşımı")
            return gercek(*args, **kwargs)

        bayt = ADAY_ZOR_PDF.read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            app = uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")
            dosyalar = [("pdf", (f"kisi-{h}.pdf", bayt, "application/pdf")) for h in "abc"]
            with mock.patch("uygulama.api.oturum.sozlesme_form_oku", side_effect=bazen_hata):
                oku = client.post(
                    "/api/oturumlar/oku",
                    data={"sayfa_gruplamasi": "doğrulanmış", "yerlesik_sablon": "aday-v1", "arka_planda": "true"},
                    files=dosyalar,
                )
                self.assertEqual(oku.status_code, 200, oku.text)
                oturum_id = oku.json()["oturum"]["oturum_id"]
                app.state.yonetici.okumayi_bekle(oturum_id, 120)
            oturum = client.get(f"/api/oturumlar/{oturum_id}/durum").json()["oturum"]
            self.assertEqual(oturum["okuma_durumu"], "tamam")
            self.assertEqual(oturum["hatali_form_sayisi"], 1)
            durumlar = {f["form_id"]: f["okuma_durumu"] for f in oturum["formlar"]}
            self.assertEqual(durumlar, {"kisi-a": "tamam", "kisi-b": "hata", "kisi-c": "tamam"})
            self.assertIn("deneme zaman aşımı", oturum["formlar"][1]["okuma_hatasi"])

            kuyruk = client.get(f"/api/oturumlar/{oturum_id}/kuyruk").json()["kuyruk"]
            self.assertEqual({k["form_id"] for k in kuyruk}, {"kisi-a", "kisi-c"})
            sonuc = client.get(f"/api/oturumlar/{oturum_id}/sonuclar").json()
            self.assertEqual(len(sonuc["katman_b_satirlari"]), 2)
            ozet_b = next(f for f in sonuc["form_ozetleri"] if f["form_id"] == "kisi-b")
            self.assertEqual((ozet_b["okuma_durumu"], ozet_b["toplam"]), ("hata", 0))

            onizleme = client.get(f"/api/oturumlar/{oturum_id}/onizleme").json()
            self.assertEqual(onizleme["formlar"], ["kisi-a", "kisi-c"])
            hatali = client.get(f"/api/oturumlar/{oturum_id}/onizleme", params={"form_id": "kisi-b"})
            self.assertEqual(hatali.status_code, 400)
            self.assertEqual(client.get(f"/api/oturumlar/{oturum_id}/onizleme/sayfa-1.png?form=1").status_code, 400)

            # Hiçbir form okunamazsa oturum hata durumunda kalır.
            with mock.patch("uygulama.api.oturum.sozlesme_form_oku", side_effect=RuntimeError("hep hata")):
                oku = client.post(
                    "/api/oturumlar/oku",
                    data={"yerlesik_sablon": "aday-v1", "arka_planda": "true"},
                    files=dosyalar[:2],
                )
                hepsi_id = oku.json()["oturum"]["oturum_id"]
                app.state.yonetici.okumayi_bekle(hepsi_id, 60)
            hepsi = client.get(f"/api/oturumlar/{hepsi_id}/durum").json()["oturum"]
            self.assertEqual(hepsi["okuma_durumu"], "hata")
            self.assertIn("Hiçbir form okunamadı", hepsi["okuma_hatasi"])

    def test_cok_pdf_bozuk_dosya_tum_yuklemeyi_reddeder(self):
        with tempfile.TemporaryDirectory() as tmp:
            oturum_koku = Path(tmp) / "oturumlar"
            client = TestClient(uygulama_olustur(oturum_koku=oturum_koku, web_dist=Path(tmp) / "bos_dist"),
                                base_url="http://127.0.0.1")
            yanit = client.post(
                "/api/oturumlar/oku",
                data={"yerlesik_sablon": "aday-v1"},
                files=[
                    ("pdf", ("iyi.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf")),
                    ("pdf", ("bozuk.pdf", b"bozuk", "application/pdf")),
                ],
            )
            self.assertEqual(yanit.status_code, 400)
            self.assertIn("bozuk.pdf", yanit.json()["detail"])
            self.assertEqual(list(oturum_koku.iterdir()), [])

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

    def _v2_sablonu_ve_taramalar(self, tmp: Path):
        """Sentetik aday-v2 sözleşmesi ve nüsha kodu basılmış iki karışık tarama dosyası üretir."""
        import json

        import cv2
        import pymupdf

        from prototip.sozlesme import nusha_kodu as nk

        v1_geo = json.loads(ADAY_GEOMETRI.read_text(encoding="utf-8"))
        v2_geo = nk.aday_v2_sentetik_sozlesme(v1_geo)
        nc = v2_geo["nusha_kodu"]
        n37 = nk.nusha_kodlu_goruntuler(ADAY_KLASOR / "aday-form-sentetik.pdf", 37, nc)
        n38 = nk.nusha_kodlu_goruntuler(ADAY_KLASOR / "aday-form-sentetik.pdf", 38, nc)
        with pymupdf.open(ADAY_KLASOR / "aday-form-sentetik.pdf") as d:
            pix = d[0].get_pixmap(dpi=300, colorspace=pymupdf.csGRAY, alpha=False)
            import numpy as np

            kodsuz = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()

        def pdf(goruntuler):
            with pymupdf.open() as dst:
                for g in goruntuler:
                    h, w = g.shape
                    ok, buf = cv2.imencode(".png", g)
                    self.assertTrue(ok)
                    dst.new_page(width=w * 72 / 300, height=h * 72 / 300).insert_image(
                        pymupdf.Rect(0, 0, w * 72 / 300, h * 72 / 300), stream=buf.tobytes()
                    )
                return dst.tobytes()

        # Karışık deste: 1. dosyada 37'nin 2. ve 38'in 1. sayfası, 2. dosyada kalanlar ve kodsuz bir sayfa
        return (
            json.dumps(v2_geo).encode("utf-8"),
            pdf([n37[1], n38[0]]),
            pdf([n37[0], n38[1], kodsuz]),
        )

    def test_nusha_modunda_bir_nushanin_hatasi_digerlerini_dusurmez(self):
        """#118 bulgusu nüsha modunda da geçerli: hatalı nüsha işaretlenir, diğerleri okunur."""
        from uygulama.api import oturum as oturum_modulu

        gercek = oturum_modulu.sozlesme_form_oku

        def bazen_hata(*args, **kwargs):
            if kwargs.get("form_id") == "N-000038":
                raise RuntimeError("deneme zaman aşımı")
            return gercek(*args, **kwargs)

        with tempfile.TemporaryDirectory() as tmp:
            geo, d1, d2 = self._v2_sablonu_ve_taramalar(Path(tmp))
            client = TestClient(uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist"),
                                base_url="http://127.0.0.1")
            with mock.patch("uygulama.api.oturum.sozlesme_form_oku", side_effect=bazen_hata):
                oku = client.post(
                    "/api/oturumlar/oku",
                    files=[("pdf", ("deste-1.pdf", d1, "application/pdf")),
                           ("pdf", ("deste-2.pdf", d2, "application/pdf")),
                           ("geometri", ("geometri.json", geo, "application/json")),
                           ("sablon_pdf", ("bos.pdf", ADAY_BOS_PDF.read_bytes(), "application/pdf"))],
                )
            self.assertEqual(oku.status_code, 200, oku.text)
            oturum = oku.json()["oturum"]
            durumlar = {f["form_id"]: f["okuma_durumu"] for f in oturum["formlar"]}
            self.assertEqual(durumlar, {"N-000037": "tamam", "N-000038": "hata", "ESLESMEYEN-005": "tamam"})
            self.assertEqual(oturum["hatali_form_sayisi"], 1)
            kuyruk = client.get(f"/api/oturumlar/{oturum['oturum_id']}/kuyruk").json()["kuyruk"]
            self.assertNotIn("N-000038", {k["form_id"] for k in kuyruk})

    def test_nusha_kodlu_taramayi_formlara_boler(self):
        """#106 3. adım: aday-v2 taramaları dosyaya değil nüsha numarasına göre formlara ayrılır."""
        with tempfile.TemporaryDirectory() as tmp:
            geo, d1, d2 = self._v2_sablonu_ve_taramalar(Path(tmp))
            oturum_koku = Path(tmp) / "oturumlar"
            client = TestClient(uygulama_olustur(oturum_koku=oturum_koku, web_dist=Path(tmp) / "bos_dist"),
                                base_url="http://127.0.0.1")
            sablon = {
                "geometri": ("geometri.json", geo, "application/json"),
                "sablon_pdf": ("bos.pdf", ADAY_BOS_PDF.read_bytes(), "application/pdf"),
            }
            with mock.patch(
                "uygulama.api.oturum.sozlesme_okuyucu.girdi_goruntuleri",
                side_effect=AssertionError("Nüsha modunda bütün sayfalar belleğe alınmamalı"),
            ):
                oku = client.post(
                    "/api/oturumlar/oku",
                    data={"beklenen_nusha_araligi": "37-39"},
                    files=[("pdf", ("deste-1.pdf", d1, "application/pdf")),
                           ("pdf", ("deste-2.pdf", d2, "application/pdf")),
                           *sablon.items()],
                )
            self.assertEqual(oku.status_code, 200, oku.text)
            oturum = oku.json()["oturum"]
            oturum_id = oturum["oturum_id"]
            self.assertTrue(oturum["nusha_modu"])
            self.assertEqual(oturum["girdi_dosyalari"], ["deste-1.pdf", "deste-2.pdf"])
            idler = [f["form_id"] for f in oturum["formlar"]]
            self.assertEqual(idler, ["N-000037", "N-000038", "ESLESMEYEN-005"])
            self.assertEqual(oturum["form_id"], "N-000037")
            n37, n38, eslesmeyen = oturum["formlar"]
            self.assertEqual((n37["birlesik_form_sayisi"], n37["kaynak_sayfalar"]), (1, [3, 1]))
            self.assertEqual(n38["kaynak_sayfalar"], [2, 4])
            self.assertEqual(eslesmeyen["tur"], "eslesmeyen_sayfa")
            self.assertEqual(eslesmeyen["birlesik_form_sayisi"], 0)
            self.assertEqual(eslesmeyen["inceleme_gerekcesi"], "nusha_kodu_okunamadi")
            nusha = oturum["nusha_ozeti"]
            self.assertEqual(nusha["eksik_nushalar"], [39])
            self.assertEqual(nusha["aralik_disi"], [])
            self.assertEqual(
                nusha["eslesmeyen_sayfalar"],
                [{"kaynak_sayfa": 5, "dosya": "deste-2.pdf", "dosya_sayfasi": 3, "gerekce": "nusha_kodu_okunamadi"}],
            )

            # Formun sayfaları ayrı PDF'e kopyalandı; önizleme iki sayfayı tek form okur
            with __import__("pymupdf").open(oturum_koku / oturum_id / "girdi" / n37["girdi_dosyasi"]) as d:
                self.assertEqual(len(d), 2)
            v = client.get(f"/api/oturumlar/{oturum_id}/onizleme", params={"form_id": "N-000038"}).json()
            self.assertTrue(v["form_okundu"])
            self.assertEqual([s["sayfa_no"] for s in v["sayfalar"]], [1, 2])

            kuyruk = client.get(f"/api/oturumlar/{oturum_id}/kuyruk").json()["kuyruk"]
            es = [k for k in kuyruk if k["form_id"] == "ESLESMEYEN-005"]
            self.assertEqual([(k["alan_kodu"], k["oncelik"]) for k in es], [("FORM_ESLESME", 1)])
            self.assertEqual({k["form_id"] for k in kuyruk} - {"ESLESMEYEN-005"}, {"N-000037", "N-000038"})

            sonuc = client.get(f"/api/oturumlar/{oturum_id}/sonuclar").json()
            self.assertEqual([(f["form_id"], f["tur"], f["nusha_no"]) for f in sonuc["form_ozetleri"]],
                             [("N-000037", "nusha", 37), ("N-000038", "nusha", 38),
                              ("ESLESMEYEN-005", "eslesmeyen_sayfa", None)])

    def test_nusha_araligi_dogrulanir(self):
        with tempfile.TemporaryDirectory() as tmp:
            oturum_koku = Path(tmp) / "oturumlar"
            client = TestClient(uygulama_olustur(oturum_koku=oturum_koku, web_dist=Path(tmp) / "bos_dist"),
                                base_url="http://127.0.0.1")
            for aralik in ("1-", "5-2", "a-b", "0-3"):
                with self.subTest(aralik=aralik):
                    y = client.post("/api/oturumlar/oku", data={"beklenen_nusha_araligi": aralik},
                                    files={"pdf": ("a.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf")})
                    self.assertEqual(y.status_code, 400)
            # Nüsha kodsuz (aday-v1) şablonda aralık anlamsızdır
            y = client.post("/api/oturumlar/oku", data={"beklenen_nusha_araligi": "1-10"},
                            files={"pdf": ("a.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf")})
            self.assertEqual(y.status_code, 400)
            self.assertIn("aday-v2", y.json()["detail"])
            self.assertEqual(list(oturum_koku.iterdir()), [])

        from uygulama.api.oturum import nusha_araligi_coz

        self.assertEqual(nusha_araligi_coz("1-3, 7;9 9"), [1, 2, 3, 7, 9])
        self.assertIsNone(nusha_araligi_coz("  "))


    def test_sablon_taramadaki_koddan_taninir(self):
        """#103: şablon sorulmaz; gerçek aday-v2 taraması ve aday-v1 PDF'i kendi koduyla tanınır."""
        gercek_tarama = Path("docs") / "arastirma" / "pilot-ornekleri" / "tarama-2026-12-09" / "nusha-06.pdf"
        with tempfile.TemporaryDirectory() as tmp:
            oturum_koku = Path(tmp) / "oturumlar"
            client = TestClient(uygulama_olustur(oturum_koku=oturum_koku, web_dist=Path(tmp) / "bos_dist"),
                                base_url="http://127.0.0.1")
            for dosya, beklenen in ((gercek_tarama, "aday-v2"), (ADAY_ZOR_PDF, "aday-v1")):
                with self.subTest(dosya=dosya.name):
                    y = client.post("/api/oturumlar/oku",
                                    files={"pdf": (dosya.name, dosya.read_bytes(), "application/pdf")})
                    self.assertEqual(y.status_code, 200, y.text)
                    self.assertEqual(y.json()["oturum"]["sablon_id"], beklenen)

            # Kodu olmayan sayfa: oturum bırakmadan anlaşılır hata
            import pymupdf

            with pymupdf.open() as bos:
                bos.new_page()
                bos_pdf = bos.tobytes()
            once = set(oturum_koku.iterdir())
            y = client.post("/api/oturumlar/oku", files={"pdf": ("bos.pdf", bos_pdf, "application/pdf")})
            self.assertEqual(y.status_code, 400)
            self.assertIn("tanınmadı", y.json()["detail"])
            self.assertEqual(set(oturum_koku.iterdir()), once)

    def test_eksik_nushalar_baski_kaydindan_hesaplanir(self):
        """#103: aralık sorulmaz; taranan nüshanın basıldığı baskıdaki gelmeyen kâğıtlar raporlanır."""
        gercek_tarama = Path("docs") / "arastirma" / "pilot-ornekleri" / "tarama-2026-12-09" / "nusha-06.pdf"
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist"),
                                base_url="http://127.0.0.1")
            b = client.post("/api/baskilar", json={"sablon_id": "aday-v2", "adet": 10})
            self.assertEqual(b.status_code, 201, b.text)
            y = client.post("/api/oturumlar/oku",
                            files={"pdf": ("nusha-06.pdf", gercek_tarama.read_bytes(), "application/pdf")})
            self.assertEqual(y.status_code, 200, y.text)
            nusha = y.json()["oturum"]["nusha_ozeti"]
            self.assertEqual(nusha["beklenen_aralik"], "1-10")
            self.assertEqual(nusha["aralik_kaynagi"], "baski_kaydi")
            self.assertEqual(nusha["eksik_nushalar"], [1, 2, 3, 4, 5, 7, 8, 9, 10])

    def test_baskidan_eksik_nushalar_yalniz_ilgili_baskilar(self):
        from uygulama.api.oturum import OturumYoneticisi

        class SahteDefter:
            def listele(self):
                return [
                    {"sablon_id": "aday-v2", "ilk_no": 1, "son_no": 5},
                    {"sablon_id": "aday-v2", "ilk_no": 6, "son_no": 8},
                    {"sablon_id": "aday-v2", "ilk_no": 9, "son_no": 12},
                    {"sablon_id": "baska", "ilk_no": 13, "son_no": 20},
                ]

        with tempfile.TemporaryDirectory() as tmp:
            y = OturumYoneticisi(Path(tmp) / "oturumlar")
            self.assertEqual(y._baskidan_eksik_nushalar("aday-v2", {2}), (None, []))  # defter bağlı değil
            y.baski_defteri = SahteDefter()
            self.assertEqual(y._baskidan_eksik_nushalar("aday-v2", {2, 10}), ("1-5, 9-12", [1, 3, 4, 5, 9, 11, 12]))
            self.assertEqual(y._baskidan_eksik_nushalar("aday-v2", {99}), (None, []))
            self.assertEqual(y._baskidan_eksik_nushalar("aday-v2", set()), (None, []))

    def test_hibrit_varsayilan_ve_ollama_kapaliyken_kirpmaya_duser(self):
        """Varsayılan motor hibrit; Ollama'ya ulaşılamazsa okuma düşmez, el yazısı kırpılıp incelemeye gider."""
        with tempfile.TemporaryDirectory() as tmp:
            app = uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist")
            client = TestClient(app, base_url="http://127.0.0.1")
            with mock.patch("uygulama.api.sunucu.ollama_modellerini_listele", return_value=(False, [])):
                durum = client.get("/api/elyazisi/durum").json()
            self.assertEqual(durum["varsayilan_motor"], "hibrit")
            with mock.patch("uygulama.api.oturum.ollama_modellerini_listele", return_value=(False, [])), \
                    mock.patch("uygulama.api.oturum.time.sleep"), \
                    mock.patch("uygulama.api.oturum.motor_olustur", wraps=__import__(
                        "uygulama.api.oturum", fromlist=["motor_olustur"]).motor_olustur) as olustur:
                oku = client.post(
                    "/api/oturumlar/oku",
                    data={"form_id": "HIBRIT-KAPALI", "sayfa_gruplamasi": "doğrulanmış", "el_yazisi_motoru": "hibrit"},
                    files={"pdf": ("aday-form-zor.pdf", ADAY_ZOR_PDF.read_bytes(), "application/pdf")},
                )
            self.assertEqual(oku.status_code, 200, oku.text)
            oturum = oku.json()["oturum"]
            self.assertEqual(olustur.call_args.args[0], "kirpma")
            self.assertEqual(oturum["el_yazisi_motoru"], "kirpma")
            self.assertIn("Ollama kapalı", oturum["el_yazisi_motor_notu"])

    def test_ayarlar_kaydedilir_ve_dogrulanir(self):
        """Ayarlar oturumların yanındaki dosyada kalır; geçersiz değer reddedilir (#103)."""
        with tempfile.TemporaryDirectory() as tmp:
            oturum_koku = Path(tmp) / "oturumlar"
            client = TestClient(uygulama_olustur(oturum_koku=oturum_koku, web_dist=Path(tmp) / "bos_dist"),
                                base_url="http://127.0.0.1")
            ilk = client.get("/api/ayarlar").json()["ayarlar"]
            self.assertEqual(ilk["el_yazisi_motoru"], "hibrit")
            self.assertFalse(ilk["turkce_duzeltme"])

            yanit = client.put("/api/ayarlar", json={"el_yazisi_motoru": "ollama", "kisa_model": " benim:7b ",
                                                     "turkce_duzeltme": True})
            self.assertEqual(yanit.status_code, 200, yanit.text)
            self.assertEqual(yanit.json()["ayarlar"]["kisa_model"], "benim:7b")
            self.assertEqual(yanit.json()["ayarlar"]["acik_model"], ilk["acik_model"])

            for kotu in ({"el_yazisi_motoru": "bulut"}, {"bilinmeyen": 1}, {"kisa_model": "iki kelime"},
                         {"turkce_duzeltme": "evet"}):
                self.assertEqual(client.put("/api/ayarlar", json=kotu).status_code, 422, kotu)

            # Boş model adı varsayılana döner; ayar yeniden başlatmada korunur.
            client.put("/api/ayarlar", json={"kisa_model": ""})
            yeni = TestClient(uygulama_olustur(oturum_koku=oturum_koku, web_dist=Path(tmp) / "bos_dist"),
                              base_url="http://127.0.0.1")
            kalici = yeni.get("/api/ayarlar").json()["ayarlar"]
            self.assertEqual(kalici["el_yazisi_motoru"], "ollama")
            self.assertTrue(kalici["turkce_duzeltme"])
            self.assertEqual(kalici["kisa_model"], ilk["kisa_model"])
            self.assertTrue((Path(tmp) / "ayarlar.json").is_file())

            # Bozuk dosya uygulamayı düşürmez, varsayılanlar kullanılır.
            (Path(tmp) / "ayarlar.json").write_text("{bozuk", encoding="utf-8")
            self.assertEqual(yeni.get("/api/ayarlar").json()["ayarlar"]["el_yazisi_motoru"], "hibrit")

    def test_tara_okumasi_ayarlari_kullanir(self):
        """Tara ekranı motor göndermez; `ayarlari_kullan` ile Ayarlar'daki tercihler uygulanır (#103)."""
        from uygulama.api.oturum import OturumYoneticisi

        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist"),
                                base_url="http://127.0.0.1")
            client.put("/api/ayarlar", json={"el_yazisi_motoru": "hibrit", "kisa_model": "kisa:1b",
                                             "acik_model": "acik:2b", "turkce_duzeltme": True})
            dosya = {"pdf": ("a.pdf", b"%PDF-1.4", "application/pdf")}
            with mock.patch.object(OturumYoneticisi, "oturum_olustur_ve_oku", return_value={}) as oku:
                client.post("/api/oturumlar/oku", data={"ayarlari_kullan": "true"}, files=dosya)
                ayarli = oku.call_args.kwargs
                client.post("/api/oturumlar/oku", data={}, files=dosya)
                ayarsiz = oku.call_args.kwargs
                client.post("/api/oturumlar/oku", data={"ayarlari_kullan": "true", "el_yazisi_motoru": "kirpma"},
                            files=dosya)
                acik_secim = oku.call_args.kwargs
            self.assertEqual((ayarli["el_yazisi_motoru"], ayarli["el_yazisi_model"], ayarli["el_yazisi_acik_model"],
                              ayarli["el_yazisi_son_duzeltme"]), ("hibrit", "kisa:1b", "acik:2b", True))
            # Bayraksız API çağrısı eskisi gibi: motor yok, düzeltme kapalı.
            self.assertIsNone(ayarsiz["el_yazisi_motoru"])
            self.assertFalse(ayarsiz["el_yazisi_son_duzeltme"])
            # İstekte açıkça verilen motor ayarı ezer; motorsuz okumaya model yazılmaz.
            self.assertEqual(acik_secim["el_yazisi_motoru"], "kirpma")
            self.assertIsNone(acik_secim["el_yazisi_model"])
            self.assertFalse(acik_secim["el_yazisi_son_duzeltme"])

            # Ayar ekranı durumu da Tara uyarısı için ayarları döner.
            with mock.patch("uygulama.api.sunucu.ollama_modellerini_listele", return_value=(True, ["kisa:1b"])):
                durum = client.get("/api/elyazisi/durum").json()
            self.assertEqual(durum["ayarlar"]["acik_model"], "acik:2b")

    def test_kapali_ollama_uygulamaca_baslatilir(self):
        """Ollama kapalıysa durum sorgusu onu başlatır; testte varsayılan kapalı, sık deneme yapılmaz (#103)."""
        from uygulama.api import ollama_baslatici as ob

        with mock.patch.object(ob, "ollama_komutu_bul", return_value="/x/ollama"), \
                mock.patch.object(ob.subprocess, "Popen") as popen:
            self.assertFalse(ob.OllamaBaslatici(etkin=False).baslat())
            popen.assert_not_called()
            b = ob.OllamaBaslatici()
            self.assertTrue(b.baslat())
            self.assertTrue(b.baslat())  # pencere içinde ikinci kez süreç açılmaz
            popen.assert_called_once()
            self.assertEqual(popen.call_args.args[0], ["/x/ollama", "serve"])
        with mock.patch.object(ob, "ollama_komutu_bul", return_value=None):
            self.assertFalse(ob.OllamaBaslatici().baslat())

        with tempfile.TemporaryDirectory() as tmp:
            app = uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=Path(tmp) / "bos_dist",
                                   ollama_otomatik_baslat=True)
            client = TestClient(app, base_url="http://127.0.0.1")
            with mock.patch("uygulama.api.sunucu.ollama_modellerini_listele", return_value=(False, [])), \
                    mock.patch.object(ob, "ollama_komutu_bul", return_value="/x/ollama"), \
                    mock.patch.object(ob.subprocess, "Popen") as popen:
                durum = client.get("/api/elyazisi/durum").json()
            self.assertTrue(durum["ollama_baslatiliyor"])
            self.assertTrue(durum["ollama_kurulu"])
            popen.assert_called_once()
            with mock.patch("uygulama.api.sunucu.ollama_modellerini_listele", return_value=(True, ["m"])), \
                    mock.patch.object(ob.subprocess, "Popen") as popen:
                durum = client.get("/api/elyazisi/durum").json()
            self.assertFalse(durum["ollama_baslatiliyor"])
            popen.assert_not_called()

    def test_karar_veren_bilgisayar_kullanicisindan_gelir(self):
        """Operatör ekranda sorulmaz; istek göndermezse bilgisayarın kullanıcı adı yazılır (#103)."""
        from uygulama.api import sunucu

        with mock.patch.object(sunucu, "_hesap_adi", return_value=""), \
                mock.patch.object(sunucu.getpass, "getuser", return_value="ayse"):
            self.assertEqual(sunucu.KararIstegi(form_id="F", alan_kodu="A", islem="kabul").operator, "ayse")
            self.assertEqual(sunucu.GeriAlIstegi(form_id="F", alan_kodu="A").operator, "ayse")
            self.assertEqual(sunucu.KararIstegi(form_id="F", alan_kodu="A", islem="kabul", operator="o").operator, "o")
        with mock.patch.object(sunucu, "_hesap_adi", return_value=""), \
                mock.patch.object(sunucu.getpass, "getuser", side_effect=OSError):
            self.assertEqual(sunucu.bilgisayar_kullanicisi(), "yerel_operator")

    def test_ollama_gec_yanit_verince_hibrit_korunur(self):
        """Tek bir geç/başarısız Ollama yanıtı hibriti kırpıma düşürmemeli; birkaç kez denenir."""
        from uygulama.api import oturum as ot

        with mock.patch.object(ot, "ollama_modellerini_listele", side_effect=[(False, []), (True, ["m"])]) as liste, \
                mock.patch.object(ot.time, "sleep") as uyku:
            self.assertTrue(ot._ollama_erisilebilir())
        self.assertEqual(liste.call_count, 2)
        self.assertEqual(liste.call_args.kwargs["zaman_asimi"], 5.0)
        uyku.assert_called_once()
        with mock.patch.object(ot, "ollama_modellerini_listele", return_value=(False, [])) as liste, \
                mock.patch.object(ot.time, "sleep"):
            self.assertFalse(ot._ollama_erisilebilir())
        self.assertEqual(liste.call_count, 3)

    def test_bozuk_windows_dosya_turu_kaydi_arayuzu_bozmaz(self):
        """Kayıt defterinde .css/.js türü yanlışsa da arayüz dosyaları doğru türle sunulur."""
        self.addCleanup(mimetypes.init)
        for uzanti in (".css", ".js", ".svg"):
            mimetypes.add_type("text/plain", uzanti)
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            (dist / "assets").mkdir(parents=True)
            (dist / "index.html").write_text("<!doctype html>", encoding="utf-8")
            (dist / "logo.svg").write_text("<svg/>", encoding="utf-8")
            (dist / "assets" / "a.css").write_text("body{}", encoding="utf-8")
            (dist / "assets" / "a.js").write_text("1", encoding="utf-8")
            app = uygulama_olustur(oturum_koku=Path(tmp) / "oturumlar", web_dist=dist)
            client = TestClient(app, base_url="http://127.0.0.1")
            for yol, tur in (("/assets/a.css", "text/css"), ("/assets/a.js", "text/javascript"),
                             ("/logo.svg", "image/svg+xml"), ("/", "text/html")):
                with self.subTest(yol=yol):
                    yanit = client.get(yol)
                    self.assertEqual(yanit.status_code, 200)
                    self.assertEqual(yanit.headers["content-type"].split(";")[0], tur)


if __name__ == "__main__":
    unittest.main()
