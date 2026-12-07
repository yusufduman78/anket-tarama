"""Okuma Önizleme ve Şablon Stüdyosu API testleri (#76)."""
from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
import copy
import io
from pathlib import Path
import tempfile
import threading
import unittest

from fastapi.testclient import TestClient
import pymupdf

from prototip.elyazisi import MotorSonucu
from prototip.sablon import studyo
from uygulama.api.oturum import PDF_KILIDI, OturumYoneticisi
from uygulama.api.sunucu import uygulama_olustur

ADAY = Path("docs") / "arastirma" / "pilot-ornekleri" / "aday-form"
ZOR = ADAY / "aday-form-zor.pdf"


class WebGorselTesti(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        app = uygulama_olustur(oturum_koku=self.tmp / "oturumlar", web_dist=self.tmp / "yok")
        self.c = TestClient(app, base_url="http://127.0.0.1")
        self.aday = next(t for t in studyo.yerlesik_tanimlar() if t["sablon_surumu"] == "aday-v1")

    def oku(self, gruplama: str = "doğrulanmış", sablon: str = "aday-v1", pdf: bytes | None = None) -> str:
        y = self.c.post("/api/oturumlar/oku",
                        data={"form_id": "F1", "sayfa_gruplamasi": gruplama, "yerlesik_sablon": sablon},
                        files={"pdf": ("f.pdf", pdf or ZOR.read_bytes(), "application/pdf")})
        self.assertEqual(y.status_code, 200, y.text)
        return y.json()["oturum"]["oturum_id"]

    def alanlar(self, oturum: str) -> dict:
        veri = self.c.get(f"/api/oturumlar/{oturum}/onizleme").json()
        return {a["alan_kodu"]: a for s in veri["sayfalar"] for a in s["alanlar"]}

    def test_onizleme_kuyrukla_ayni_ve_goruntuler_acilir(self):
        o = self.oku()
        veri = self.c.get(f"/api/oturumlar/{o}/onizleme").json()
        kuyruk = {k["alan_kodu"] for k in self.c.get(f"/api/oturumlar/{o}/kuyruk").json()["kuyruk"]}
        self.assertEqual({k for k, a in self.alanlar(o).items() if a["sinif"] != "kabul"}, kuyruk)
        for s in veri["sayfalar"]:
            png = self.c.get(s["goruntu_url"])
            self.assertEqual((png.status_code, png.headers["content-type"]), (200, "image/png"))
            pix = pymupdf.Pixmap(png.content)
            self.assertEqual((pix.width, pix.height), (s["genislik"], s["yukseklik"]))

    def test_operator_karari_onizlemede_hemen_gorunur(self):
        o = self.oku()
        once = self.alanlar(o)["OLCEK_02"]
        self.assertEqual((once["sinif"], once["operator_karari"]), ("inceleme", False))
        self.c.post(f"/api/oturumlar/{o}/karar", json={"form_id": "F1", "alan_kodu": "OLCEK_02", "islem": "duzelt", "son_deger": "3"})
        sonra = self.alanlar(o)["OLCEK_02"]
        self.assertEqual((sonra["sinif"], sonra["operator_karari"], sonra["deger"]), ("kabul", True, "3"))
        self.assertEqual([k["secenek"] for k in sonra["kutular"] if k["secili"]], ["3"])
        self.assertEqual([k["doluluk"] for k in sonra["kutular"]], [k["doluluk"] for k in once["kutular"]])

    def test_birlestirilmeyen_formda_yesil_alan_yok(self):
        veri = self.c.get(f"/api/oturumlar/{self.oku('')}/onizleme").json()
        self.assertEqual((veri["form_okundu"], veri["inceleme_gerekcesi"], veri["ozet"]["kabul"]),
                         (False, "belirsiz_eslesme", 0))

    def test_onayla_yeniden_okuma_eski_oturumun_yerini_alir(self):
        eski = self.oku("")
        y = self.c.post(f"/api/oturumlar/{eski}/tek-kisi-olarak-oku")
        self.assertEqual(y.status_code, 200, y.text)
        yeni = y.json()["oturum"]
        self.assertEqual((yeni["birlesik_form_sayisi"], yeni["form_id"], yeni["sablon_id"]), (1, "F1", "aday-v1"))
        self.assertEqual([o["oturum_id"] for o in self.c.get("/api/oturumlar").json()["oturumlar"]], [yeni["oturum_id"]])
        self.assertEqual(len(self.alanlar(yeni["oturum_id"])), 35)

    def test_yeniden_okuma_yalniz_onay_eksikse(self):
        okunmus = self.oku()
        self.c.post(f"/api/oturumlar/{okunmus}/karar", json={"form_id": "F1", "alan_kodu": "OLCEK_02", "islem": "duzelt", "son_deger": "3"})
        self.assertEqual(self.c.post(f"/api/oturumlar/{okunmus}/tek-kisi-olarak-oku").status_code, 400)
        self.assertEqual(self.alanlar(okunmus)["OLCEK_02"]["deger"], "3")  # kararlar silinmedi
        self.assertEqual(self.c.post("/api/oturumlar/yok/tek-kisi-olarak-oku").status_code, 404)

    def test_farkli_kisilerin_destesi_onaylansa_da_okunmaz(self):
        with pymupdf.open(ZOR) as a, pymupdf.open(ADAY / "aday-form-sentetik.pdf") as b:
            a.insert_pdf(b)
            deste = a.tobytes()
        y = self.c.post(f"/api/oturumlar/{self.oku('', pdf=deste)}/tek-kisi-olarak-oku").json()["oturum"]
        self.assertEqual((y["birlesik_form_sayisi"], y["inceleme_gerekcesi"]), (0, "tekrarlanan_sayfa"))

    def test_ozel_sablonla_yeniden_okuma(self):
        y = self.c.post("/api/oturumlar/oku", data={"form_id": "OZEL"}, files={
            "pdf": ("f.pdf", ZOR.read_bytes(), "application/pdf"),
            "geometri": ("g.json", (ADAY / "aday-form-geometri.json").read_bytes(), "application/json"),
            "sablon_pdf": ("b.pdf", (ADAY / "aday-form-bos.pdf").read_bytes(), "application/pdf")}).json()["oturum"]
        yeni = self.c.post(f"/api/oturumlar/{y['oturum_id']}/tek-kisi-olarak-oku").json()["oturum"]
        self.assertEqual((yeni["sablon_id"], yeni["birlesik_form_sayisi"]), ("ozel", 1))

    def test_gecersiz_yollar_reddedilir(self):
        o = self.oku()
        for yol, kod in ((f"/api/oturumlar/{o}/onizleme/onizleme.json", 400), (f"/api/oturumlar/{o}/onizleme/sayfa-9.png", 404),
                         (f"/api/oturumlar/{o}/onizleme/..%5Coturum.json", 400), ("/api/oturumlar/yok/onizleme", 404),
                         ("/api/studyo/sablonlar/..%5Coturumlar/tanim.json", 400), ("/api/studyo/sablonlar/aday-v1/gizli.txt", 400),
                         ("/api/studyo/sablonlar/yok/tanim.json", 404)):
            self.assertEqual(self.c.get(yol).status_code, kod, yol)

    def test_studyoda_kaydedilen_form_yuklenip_okunur(self):
        bas = self.c.get("/api/studyo").json()
        self.assertEqual(len(bas["soru_turleri"]), 7)
        self.assertNotIn("klasor", bas["kayitli_sablonlar"][0])
        tanim = {**copy.deepcopy(self.aday), "sablon_surumu": "bahar-2027", "sablon_kodu": bas["bos_sablon_kodu"]}
        onizleme = self.c.post("/api/studyo/onizle", json=tanim).json()
        self.assertTrue(onizleme["kaydedilebilir"])
        self.assertTrue(base64.b64decode(onizleme["sayfalar"][0]["goruntu_url"].split(",")[1]).startswith(b"\x89PNG"))
        self.assertEqual(self.c.post("/api/studyo/kaydet", json=tanim).status_code, 201)
        self.assertEqual(self.c.get("/api/studyo").json()["bos_sablon_kodu"], bas["bos_sablon_kodu"] + 1)
        self.assertIn("bahar-2027", [s["id"] for s in self.c.get("/api/sablonlar").json()["sablonlar"]])

        pdf = self.c.get("/api/studyo/sablonlar/bahar-2027/sablon.pdf").content
        geometri = self.c.get("/api/studyo/sablonlar/bahar-2027/geometri.json").json()
        with pymupdf.open(stream=pdf, filetype="pdf") as doc:
            studyo.uretici.formu_sentetik_doldur(doc, geometri, {"OLCEK_07": {"durum": "tek seçim", "deger": "4"}})
            dolu = io.BytesIO()
            doc.save(dolu)
        a = self.alanlar(self.oku(sablon="bahar-2027", pdf=dolu.getvalue()))["OLCEK_07"]
        self.assertEqual((a["deger"], a["sinif"]), ("4", "kabul"))

    def test_hatali_tanim_sorun_listesiyle_doner(self):
        y = self.c.post("/api/studyo/kaydet", json={**self.aday, "baslik": ""})
        self.assertEqual((y.status_code, [s["yol"] for s in y.json()["sorunlar"]]), (422, ["baslik"]))
        for bozuk in (None, [], "metin", {"olcek_sorulari": 3}):
            y = self.c.post("/api/studyo/onizle", json=bozuk)
            if bozuk is not None:
                self.assertEqual(y.status_code, 200, y.text)
                self.assertFalse(y.json()["kaydedilebilir"])
        self.assertFalse(list((self.tmp / "sablonlar").glob("*")) if (self.tmp / "sablonlar").exists() else False)

    def test_ayni_anda_gelen_pdf_istekleri(self):
        o = self.oku()
        def istek(i):
            if i % 2:
                return self.c.post("/api/studyo/onizle", json=self.aday).json()["toplam_sayfa"]
            return len(self.c.get(f"/api/oturumlar/{o}/onizleme").json()["sayfalar"])
        with ThreadPoolExecutor(6) as havuz:
            self.assertEqual(set(havuz.map(istek, range(12))), {2})

    def test_onizleme_elyazisi_ham_ve_norm_deger_aktarir(self):
        class _SahteOnizlemeMotoru:
            ad = "sahte-onizleme"

            def oku_kirpim(self, goruntu, alan_kodu: str, bolum: str) -> MotorSonucu:
                if alan_kodu == "UST_BOLUM":
                    return MotorSonucu(metin="Mihendislik", oneri="Mühendislik", guven=None)
                return MotorSonucu(metin=f"Metin-{alan_kodu}", guven=None)

        yonetici = OturumYoneticisi(self.tmp / "oturumlar")
        sonuc = yonetici.oturum_olustur_ve_oku(
            pdf_adi="aday-form-sentetik.pdf",
            pdf_bayt=(ADAY / "aday-form-sentetik.pdf").read_bytes(),
            form_id="ONZ-EL-1",
            sayfa_gruplamasi="doğrulanmış",
            yerlesik_sablon="aday-v1",
            el_yazisi_motoru="kirpma",
            motor_nesnesi=_SahteOnizlemeMotoru(),
        )
        oturum_id = sonuc["oturum"]["oturum_id"]
        alan_map = self.alanlar(oturum_id)
        self.assertEqual(alan_map["UST_BOLUM"]["ham_deger"], "Mihendislik")
        self.assertEqual(alan_map["UST_BOLUM"]["norm_deger"], "Mühendislik")
        self.assertEqual(alan_map["UST_BOLUM"]["sinif"], "inceleme")

    def test_studyo_onizle_eksik_soru_varken_guncel_secenekleri_doner(self):
        turler = next(t for t in studyo.yerlesik_tanimlar() if t["sablon_surumu"] == "turler-ornek-v1")
        tanim = {**copy.deepcopy(turler), "sablon_surumu": "taslak-api", "sablon_kodu": 9}
        tanim["ek_sorular"][2]["secenekler"] = ["Bir", "İki", "Üç", "Dört"]
        tanim["ek_sorular"][6]["metin"] = ""

        yanit = self.c.post("/api/studyo/onizle", json=tanim)
        self.assertEqual(yanit.status_code, 200, yanit.text)
        veri = yanit.json()
        self.assertTrue(veri["uretildi"])
        self.assertFalse(veri["kaydedilebilir"])
        self.assertGreaterEqual(len(veri["sayfalar"]), 1)
        self.assertTrue(any(s.get("alan_kodu") == "SAYI_01" for s in veri["sorunlar"]))

    def test_kutucuklu_sayi_operator_karari_kutulari_isaretler(self):
        oturum_id = self.oku(
            sablon="turler-ornek-v1",
            pdf=(ADAY / "turler-ornek-bos.pdf").read_bytes(),
        )
        karar = self.c.post(
            f"/api/oturumlar/{oturum_id}/karar",
            json={
                "form_id": "F1",
                "alan_kodu": "SAYI_01",
                "islem": "duzelt",
                "son_deger": "06",
            },
        )
        self.assertEqual(karar.status_code, 200, karar.text)
        alan = self.alanlar(oturum_id)["SAYI_01"]
        self.assertEqual((alan["sinif"], alan["operator_karari"], alan["deger"]), ("kabul", True, "06"))
        self.assertEqual([k["secenek"] for k in alan["kutular"] if k["secili"]], ["h1_0", "h2_6"])

    def test_elyazisi_beklerken_pdf_kilidi_baska_istegi_engellemez(self):
        basladi = threading.Event()
        devam = threading.Event()
        hatalar: list[BaseException] = []

        class _BlokeOlanMotor:
            ad = "sahte-bloke"

            def oku_kirpim(self, goruntu, alan_kodu: str, bolum: str) -> MotorSonucu:
                if not basladi.is_set():
                    basladi.set()
                    devam.wait(timeout=5)
                return MotorSonucu(metin=f"Metin-{alan_kodu}", guven=None)

        yonetici = OturumYoneticisi(self.tmp / "oturumlar")

        def arka_plan_oku():
            try:
                yonetici.oturum_olustur_ve_oku(
                    pdf_adi="aday-form-sentetik.pdf",
                    pdf_bayt=(ADAY / "aday-form-sentetik.pdf").read_bytes(),
                    form_id="KILIT-1",
                    sayfa_gruplamasi="doğrulanmış",
                    yerlesik_sablon="aday-v1",
                    el_yazisi_motoru="kirpma",
                    motor_nesnesi=_BlokeOlanMotor(),
                )
            except BaseException as exc:  # pragma: no cover - hata durumunda test düşsün
                hatalar.append(exc)

        is_parcacigi = threading.Thread(target=arka_plan_oku, daemon=True)
        is_parcacigi.start()
        try:
            self.assertTrue(basladi.wait(timeout=5))
            alindi = PDF_KILIDI.acquire(blocking=False)
            try:
                self.assertTrue(alindi, "El yazısı okunurken PDF_KILIDI serbest kalmalı")
            finally:
                if alindi:
                    PDF_KILIDI.release()
            yanit = self.c.post("/api/studyo/onizle", json=self.aday)
            self.assertEqual(yanit.status_code, 200, yanit.text)
        finally:
            devam.set()
            is_parcacigi.join(timeout=10)

        self.assertFalse(is_parcacigi.is_alive())
        self.assertEqual(hatalar, [])


if __name__ == "__main__":
    unittest.main()
