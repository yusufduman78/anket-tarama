"""El yazısı okuyucu (kırpıcı, motor arayüzü, #4 metin ölçütleri ve #15/#17/#19 kuralları) testleri."""
from __future__ import annotations

import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import unicodedata
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from prototip.elyazisi import (
    HibritMetinMotoru,
    MotorSonucu,
    OllamaMotoru,
    SadeceKirpmaMotoru,
    TesseractMotoru,
    cer,
    kirp,
    kirp_sozlesme,
    metin_normalize,
    motor_olustur,
    oku,
    oku_sozlesme,
    ollama_modellerini_listele,
    on_isle_el_yazisi,
    sozluk_eslestir,
    toplu_kirpim_oku,
    vlm_metin_temizle,
    wer,
)
from prototip.elyazisi.kirpici import ACIK_ALAN_KODLARI, UST_ALAN_KODLARI, AlanKirpimi, _bos_kontrol
from prototip.elyazisi.motor import kisa_alan_komutu
from prototip.elyazisi.olc import senaryo_degerlendir
from prototip.olcek import hizalama, sablon_hazirla
from prototip.olcek import okuyucu as olcek_okuyucu
from prototip.sozlesme import okuyucu as sozlesme_okuyucu

PILOT_KLASOR = os.path.join("docs", "arastirma", "pilot-ornekleri")
KOK = Path(__file__).resolve().parents[1]


class _SahteMotor:
    ad = "sahte"

    def __init__(self, harita: dict[str, str], guven: float | None = 0.95):
        self.harita = harita
        self.guven = guven
        self.cagrilanlar: list[str] = []

    def oku_kirpim(self, goruntu: np.ndarray, alan_kodu: str, bolum: str) -> MotorSonucu:
        self.cagrilanlar.append(alan_kodu)
        return MotorSonucu(metin=self.harita.get(alan_kodu, ""), guven=self.guven, sure_sn=0.01)


class ElYazisiTestleri(unittest.TestCase):
    def test_metin_normalize_turkce_ve_nfc(self):
        # Unicode NFD -> NFC, büyük-küçük harf ve Türkçe karakter korunur (#4).
        nfd = unicodedata.normalize("NFD", "  Bilişim\n  Enstitüsü\tİleri  Işık  ")
        sonuc = metin_normalize(nfd)
        self.assertEqual(sonuc, unicodedata.normalize("NFC", "Bilişim Enstitüsü İleri Işık"))
        self.assertIn("İ", sonuc)
        self.assertIn("I", sonuc)
        self.assertIn("ş", sonuc)

    def test_cer_ve_wer_olcutleri(self):
        self.assertEqual(cer("Veri Görselleştirme", "Veri Görselleştirme"), 0.0)
        self.assertEqual(wer("Daha fazla proje desteği", "Daha fazla proje desteği"), 0.0)
        self.assertAlmostEqual(cer("Bilişin", "Bilişim"), 1 / 7)
        self.assertAlmostEqual(wer("Uygulamalı Veri Bilim", "Uygulamalı Veri Bilimi"), 1 / 3)
        self.assertEqual(cer("", ""), 0.0)
        self.assertEqual(cer("Metin", ""), 1.0)
        self.assertEqual(cer("a", "a👩‍🔬"), 0.5)

    def test_satir_sonu_bosluk_gibi_sayilir(self):
        # Cevap anahtarında satır sonu olabilir (tarama-2026-12-01 ADAY-03 ACIK_03); model aynı yere
        # boşluk yazarsa hata sayılmamalı. Sözcükler bitişik yazılırsa 1 grafem hata sayılır.
        anahtar = "ne sevmiyom\nbilmiyom, söylemem."
        self.assertEqual(cer("ne sevmiyom bilmiyom, söylemem.", anahtar), 0.0)
        self.assertEqual(wer("ne sevmiyom bilmiyom, söylemem.", anahtar), 0.0)
        self.assertAlmostEqual(cer("ne sevmiyombilmiyom, söylemem.", anahtar), 1 / 31)

    def test_olcum_ham_metni_ve_toplu_referans_uzunlugunu_kullanir(self):
        uzun = "b c d e f g h i 👩‍🔬"
        referans = {
            "UST_BOLUM": {"durum": "okunabilir", "deger": "Bilişim"},
            "ACIK_01": {"durum": "okunabilir", "deger": "a"},
            "ACIK_02": {"durum": "okunabilir", "deger": uzun},
        }
        motor = _SahteMotor({"UST_BOLUM": "Bilişim", "ACIK_02": uzun}, guven=None)
        cikti = oku(os.path.join(PILOT_KLASOR, "temiz.pdf"), motor=motor,
                    sayfa_gruplamasi="doğrulanmış")
        sonuc = senaryo_degerlendir({"beklenen": {}}, cikti, referans, motor_aktif=True)
        self.assertEqual(sonuc["otomatik_kabul"], 0)
        self.assertEqual(sonuc["kisa_tam_eslesme"], "1/1")
        self.assertEqual(sonuc["acik_cer"], "0.056")
        self.assertEqual(sonuc["acik_wer"], "0.100")

    def test_guven_puani_olmayan_metin_onaylanmaz_ve_ham_saklanir(self):
        ham = "Bilişim\n  Enstitüsü"
        motor = _SahteMotor({"ACIK_01": ham}, guven=None)
        sonuc = oku(os.path.join(PILOT_KLASOR, "temiz.pdf"), motor=motor,
                    sayfa_gruplamasi="doğrulanmış")
        alan = next(a for a in sonuc["alanlar"] if a["alan_kodu"] == "ACIK_01")
        self.assertEqual(alan["inceleme_karari"], "insan incelemesi gerekli")
        self.assertEqual(alan["inceleme_gerekcesi"], "guven_puani_yok")
        self.assertEqual(alan["ham_deger"], ham)
        self.assertIsNone(alan["deger"])

    def test_bos_kutu_on_filtresi(self):
        beyaz = np.full((60, 400), 255, dtype=np.uint8)
        koyu, oran, bos_mu = _bos_kontrol(beyaz)
        self.assertEqual(koyu, 0)
        self.assertEqual(oran, 0.0)
        self.assertTrue(bos_mu)

        # Küçük tarama tozu (5 piksel) hâlâ boş sayılmalı.
        tozlu = beyaz.copy()
        tozlu[10:15, 20] = 0
        _, _, bos_mu_toz = _bos_kontrol(tozlu)
        self.assertTrue(bos_mu_toz)

        # Kısa yazı öbeği boş sayılmamalı.
        yazili = beyaz.copy()
        yazili[20:32, 30:40] = 60  # 120 koyu piksel
        _, _, bos_mu_yazi = _bos_kontrol(yazili)
        self.assertFalse(bos_mu_yazi)

    def test_bos_kutu_motoru_cagirmadan_otomatik_bos_kabul_edilir(self):
        # Ön filtre doğrulaması: boş kutuda motor hiç çağrılmamalı (sıfır halüsinasyon).
        bos_kirpim = AlanKirpimi(
            alan_kodu="ACIK_01", bolum="acik_uclu", sayfa_tipi=2, sayfa_indeksi=0,
            kutu=(0, 0, 200, 60), goruntu=np.full((60, 200), 255, dtype=np.uint8),
            koyu_piksel=0, doluluk_orani=0.0, bos_mu=True,
        )
        sahte_kirpma = {
            "girdi": "sentetik.pdf",
            "sayfa_sayisi": 1,
            "sayfalar": [{"indeks": 0, "tip": 2, "kirpimlar": [bos_kirpim], "notlar": []}],
        }
        motor = _SahteMotor({"ACIK_01": "Uydurma metin"})
        with mock.patch("prototip.elyazisi.okuyucu.kirp", return_value=sahte_kirpma):
            sonuc = oku("sentetik.pdf", motor=motor, sayfa_gruplamasi="doğrulanmış")
        alanlar = {a["alan_kodu"]: a for a in sonuc["alanlar"]}
        self.assertEqual(motor.cagrilanlar, [])
        self.assertEqual(alanlar["ACIK_01"]["durum"], "boş")
        self.assertIsNone(alanlar["ACIK_01"]["deger"])
        self.assertEqual(alanlar["ACIK_01"]["inceleme_karari"], "otomatik kabul")

    def test_kirpma_temiz_ve_bolunen_satir(self):
        for ad in ("temiz.pdf", "bolunen-satir.pdf", "soluk-cizgi.pdf"):
            sonuc = kirp(os.path.join(PILOT_KLASOR, ad))
            self.assertEqual(sonuc["sayfa_sayisi"], 2)
            sayfa1 = next(s for s in sonuc["sayfalar"] if s["tip"] == 1)
            sayfa2 = next(s for s in sonuc["sayfalar"] if s["tip"] == 2)
            self.assertEqual([k.alan_kodu for k in sayfa1["kirpimlar"]], list(UST_ALAN_KODLARI))
            self.assertEqual([k.alan_kodu for k in sayfa2["kirpimlar"]], list(ACIK_ALAN_KODLARI))
            self.assertTrue(all(not k.bos_mu for k in sayfa1["kirpimlar"]))
            self.assertTrue(all(not k.bos_mu for k in sayfa2["kirpimlar"]))

    def test_guvenli_sayfa_gruplamasi_ve_eksik_sayfa(self):
        # Gruplama bilgisi olmadan çok sayfalı PDF birleştirilmez (#15).
        sonuc = oku(os.path.join(PILOT_KLASOR, "belirsiz-eslesme.pdf"))
        self.assertEqual(sonuc["birlesik_form_sayisi"], 0)
        self.assertEqual(sonuc["inceleme_karari"], "insan incelemesi gerekli")
        self.assertEqual(sonuc["inceleme_gerekcesi"], "belirsiz_eslesme")
        self.assertEqual(sonuc["alanlar"], [])

        # Eksik 2. sayfada açık uçlu alanlar `görüntü eksik` olmalı.
        eksik = oku(os.path.join(PILOT_KLASOR, "eksik-sayfa.pdf"), sayfa_gruplamasi="doğrulanmış")
        alanlar = {a["alan_kodu"]: a for a in eksik["alanlar"]}
        self.assertEqual(len(alanlar), 9)
        for kod in ACIK_ALAN_KODLARI:
            self.assertEqual(alanlar[kod]["durum"], "görüntü eksik")
            self.assertEqual(alanlar[kod]["inceleme_gerekcesi"], "eksik_sayfa")
        for kod in UST_ALAN_KODLARI:
            self.assertEqual(alanlar[kod]["inceleme_gerekcesi"], "motor_yapilandirilmadi")

    def test_sahte_motor_kirpim_kaydi_ve_sozluk_eslestirme(self):
        harita = {
            "UST_BOLUM": "Bilişim",
            "UST_PROGRAM": "Yüksek Lisans",
            "UST_UYRUK": "Türkiye",
            "UST_CINSIYET": "Belirtmek istemiyorum",
            "ACIK_01": "Veri Görselleştirme",
            "ACIK_02": "Uygulamalı Veri Bilimi",
            "ACIK_03": "Ders çeşitliliği",
            "ACIK_04": "Ders saatlerinin çakışması",
            "ACIK_05": "Daha fazla proje desteği",
        }
        motor = _SahteMotor(harita, guven=0.95)
        with tempfile.TemporaryDirectory() as tmpdir:
            sonuc = oku(
                os.path.join(PILOT_KLASOR, "ters-sira.pdf"),
                motor=motor,
                sayfa_gruplamasi="doğrulanmış",
                sozlukler={"UST_BOLUM": ["Bilişim", "Bilgisayar Mühendisliği"]},
                kirpim_klasoru=tmpdir,
            )
            alanlar = {a["alan_kodu"]: a for a in sonuc["alanlar"]}
            self.assertTrue(os.path.isfile(alanlar["UST_BOLUM"]["kirpim_referansi"]))
            self.assertTrue(os.path.isfile(alanlar["ACIK_05"]["kirpim_referansi"]))

        self.assertTrue(sonuc["sayfa_sira_hatasi"])
        self.assertEqual(len(motor.cagrilanlar), 9)
        self.assertEqual(alanlar["UST_BOLUM"]["deger"], "Bilişim")
        self.assertEqual(alanlar["UST_BOLUM"]["norm_deger"], "Bilişim")
        self.assertEqual(alanlar["UST_BOLUM"]["inceleme_karari"], "otomatik kabul")

    def test_ollama_yerel_sunucu_guvenlik_kurali(self):
        # #19 gizlilik kuralı: localhost dışındaki adres reddedilmeli.
        with self.assertRaises(ValueError):
            OllamaMotoru(url="https://api.ornek-bulut.com")
        yerel = OllamaMotoru(model="qwen2.5vl:3b", url="http://127.0.0.1:11434")
        self.assertEqual(yerel.ad, "ollama:qwen2.5vl:3b")
        self.assertEqual(SadeceKirpmaMotoru().ad, "kirpma")

    def test_sozlesme_kirpma_ve_oku_sozlesme_aday_v1(self):
        aday_dir = KOK / "docs" / "arastirma" / "pilot-ornekleri" / "aday-form"
        sozlesme = sozlesme_okuyucu.sozlesme_yukle(
            aday_dir / "aday-form-geometri.json",
            aday_dir / "aday-form-bos.pdf",
        )
        bos_kirp = kirp_sozlesme(aday_dir / "aday-form-bos.pdf", sozlesme)
        bos_alanlar = [k for s in bos_kirp["sayfalar"] for k in (s["kirpimlar"] or [])]
        self.assertEqual(len(bos_alanlar), 9)
        self.assertTrue(all(k.bos_mu for k in bos_alanlar))

        motor_bos = _SahteMotor({"UST_BOLUM": "Uydurma"})
        cikti_bos = oku_sozlesme(
            aday_dir / "aday-form-bos.pdf",
            sozlesme,
            motor=motor_bos,
            sayfa_gruplamasi="doğrulanmış",
        )
        self.assertEqual(motor_bos.cagrilanlar, [])
        self.assertTrue(all(a["durum"] == "boş" and a["inceleme_karari"] == "otomatik kabul" for a in cikti_bos["alanlar"]))

        harita = {"UST_BOLUM": "Bilişim", "ACIK_01": "Veri Görselleştirme"}
        motor_sen = _SahteMotor(harita, guven=0.95)
        cikti_sen = oku_sozlesme(
            aday_dir / "aday-form-sentetik.pdf",
            sozlesme,
            motor=motor_sen,
            sayfa_gruplamasi="doğrulanmış",
        )
        alanlar = {a["alan_kodu"]: a for a in cikti_sen["alanlar"]}
        self.assertEqual(len(alanlar), 9)
        self.assertEqual(alanlar["UST_BOLUM"]["deger"], "Bilişim")
        self.assertEqual(alanlar["ACIK_01"]["deger"], "Veri Görselleştirme")
        self.assertEqual(len(motor_sen.cagrilanlar), 9)

    def test_gercek_tarama_hizali_kirpma_form01_ve_form02(self):
        tdir = KOK / "docs" / "arastirma" / "pilot-ornekleri" / "tarama-2026-11-30"
        duz, _, _ = sablon_hazirla.sablon_hazirla(olcek_okuyucu.pdf_sayfalari(str(tdir / "bos-form.pdf")))
        with tempfile.TemporaryDirectory() as td:
            sab_yollar = []
            for idx, gri in enumerate(duz, start=1):
                p = Path(td) / f"sablon_{idx}.png"
                ok, buf = cv2.imencode(".png", gri)
                self.assertTrue(ok)
                p.write_bytes(buf.tobytes())
                sab_yollar.append(str(p))
            sab = olcek_okuyucu.sablon_yukle(sab_yollar)
            hiz = hizalama.Hizalayici(sab)

            c1 = oku(str(tdir / "form-01.pdf"), sayfa_gruplamasi="doğrulanmış", sablon=sab, hizalayici=hiz)
            self.assertEqual(c1["birlesik_form_sayisi"], 1)
            f1 = {a["alan_kodu"]: a for a in c1["alanlar"]}
            self.assertEqual(len(f1), 9)
            for kod in UST_ALAN_KODLARI:
                self.assertEqual(f1[kod]["durum"], "boş")

            c2 = oku(str(tdir / "form-02.pdf"), sayfa_gruplamasi="doğrulanmış", sablon=sab, hizalayici=hiz)
            self.assertEqual(c2["birlesik_form_sayisi"], 1)
            f2 = {a["alan_kodu"]: a for a in c2["alanlar"]}
            self.assertEqual(len(f2), 9)
            self.assertTrue(all(f2[k]["inceleme_gerekcesi"] == "motor_yapilandirilmadi" for k in f2))

    def test_vlm_metin_temizle_ve_ollama_think_false(self):
        self.assertEqual(vlm_metin_temizle("Metin: Bilişim"), "Bilişim")
        self.assertEqual(vlm_metin_temizle("```\n\"Yanıt: Mühendislik\"\n```"), "Mühendislik")
        self.assertEqual(vlm_metin_temizle("[boş]"), "")
        self.assertEqual(vlm_metin_temizle("Görselde metin yok."), "")
        # Gerçek katılımcı yanıtı olan 'Yok.' boş sayılmamalı
        self.assertEqual(vlm_metin_temizle("Yok."), "Yok.")
        self.assertEqual(vlm_metin_temizle("Yok"), "Yok")

        gonderilen: list[dict] = []

        class _SahteYanit:
            def __init__(self, veri: dict):
                self._veri = json.dumps(veri).encode("utf-8")

            def read(self):
                return self._veri

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def _sahte_urlopen(req, timeout=0):
            payload = json.loads(req.data.decode("utf-8"))
            gonderilen.append(payload)
            if len(gonderilen) == 1:
                raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, io.BytesIO(b""))
            return _SahteYanit({"response": "Yanıt: Bilişim"})

        motor = OllamaMotoru(model="qwen3.5:4b", think=False)
        kutu = np.full((40, 120), 255, dtype=np.uint8)
        with mock.patch("prototip.elyazisi.motor.yerel_ac", side_effect=_sahte_urlopen):
            sonuc = motor.oku_kirpim(kutu, "UST_BOLUM", "ust_bilgi")

        self.assertIs(gonderilen[0]["think"], False)
        self.assertNotIn("think", gonderilen[1])
        self.assertEqual(sonuc.metin, "Bilişim")

    def test_mogan_kelime_vurgusu_ayni_okumadan_gelir(self):
        kutu = np.full((40, 120), 255, dtype=np.uint8)
        motor = OllamaMotoru(model="MoganOCR-TR-1.5", kelime_vurgusu=True)
        ham = "  İlk\nışık güzel.  "
        # Türkçe karakter birden fazla belirtece bölünse de konum korunur.
        baytlar = ham.encode("utf-8")
        isaret = baytlar.index("ışık".encode("utf-8")) + 1
        puanlar = [
            {"bytes": [bayt], "logprob": -1.2 if i == isaret else -0.02}
            for i, bayt in enumerate(baytlar)
        ]
        with mock.patch.object(motor, "_istek_gonder", return_value={
            "response": ham, "done_reason": "stop", "logprobs": puanlar,
        }) as istek:
            sonuc = motor.oku_kirpim(kutu, "ACIK_01", "acik_uclu")
        istek.assert_called_once()
        self.assertTrue(istek.call_args.args[0]["logprobs"])
        self.assertEqual(sonuc.metin, "İlk\nışık güzel.")
        self.assertEqual(sonuc.supheli_kelimeler, [1])
        self.assertIsNone(sonuc.guven)

        for degisen in (
            {"logprobs": puanlar[:-1]}, {"done_reason": "length"}, {"response": "Yanıt: " + ham},
        ):
            with self.subTest(alanlar=list(degisen)), mock.patch.object(
                motor, "_istek_gonder",
                return_value={**{"response": ham, "done_reason": "stop", "logprobs": puanlar}, **degisen},
            ):
                self.assertEqual(motor.oku_kirpim(kutu, "ACIK_01", "acik_uclu").supheli_kelimeler, [])

        # Puan gelmezse (eski Ollama 400 sonrası puansız yeniden deneme) vurgu yok, not düşülür.
        with mock.patch.object(motor, "_istek_gonder", return_value={"response": ham, "done_reason": "stop"}):
            puansiz = motor.oku_kirpim(kutu, "ACIK_01", "acik_uclu")
        self.assertEqual(puansiz.supheli_kelimeler, [])
        self.assertTrue(any("belirteç puanı alınamadı" in n for n in puansiz.notlar))
        with mock.patch.object(motor, "_istek_gonder", return_value={
            "response": ham, "done_reason": "stop", "logprobs": puanlar,
        }):
            self.assertEqual(motor.oku_kirpim(kutu, "ACIK_01", "acik_uclu").notlar, [])

        for diger_motor, bolum in (
            (motor, "ust_bilgi"),
            (OllamaMotoru(model="MoganOCR-TR-1.5"), "acik_uclu"),
            (OllamaMotoru(model="qwen3.5:2b", kelime_vurgusu=True), "acik_uclu"),
        ):
            with self.subTest(model=diger_motor.model, bolum=bolum), mock.patch.object(
                diger_motor, "_istek_gonder", return_value={"response": "Okundu"},
            ) as istek:
                diger_motor.oku_kirpim(kutu, "ACIK_01", bolum)
                self.assertNotIn("logprobs", istek.call_args.args[0])

    def test_turkce_sozluk_eslestirme_ve_kisaltmalar(self):
        adaylar = ["Bilişim", "Bilgisayar Mühendisliği", "Yüksek Lisans", "Türkiye"]

        norm, oran, gerekce = sozluk_eslestir("BİLİŞİM", adaylar)
        self.assertEqual(norm, "Bilişim")
        self.assertEqual(oran, 1.0)
        self.assertIsNone(gerekce)

        norm_k, _, gerekce_k = sozluk_eslestir("Bilg. Müh.", adaylar)
        self.assertEqual(norm_k, "Bilgisayar Mühendisliği")
        self.assertEqual(gerekce_k, "kisaltma_eslestirme")

        norm_yl, _, gerekce_yl = sozluk_eslestir("YL", adaylar)
        self.assertEqual(norm_yl, "Yüksek Lisans")
        self.assertEqual(gerekce_yl, "kisaltma_eslestirme")

    def test_cli_cp1252_kiyasla_ve_olc(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252"
        for modul in ("prototip.elyazisi.olc", "prototip.elyazisi.kiyasla"):
            with self.subTest(modul=modul):
                proc = subprocess.run(
                    [sys.executable, "-m", modul, "--help"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=env,
                    cwd=str(KOK),
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_kiyasla_kor_test_hedefi_motorsuz(self):
        # Karar 0004 kör test hedefi (#91, #102): 3 form x 9 el yazısı kutusu eksiksiz kırpılmalı,
        # dolu kutular boş sayılmamalı ve form adları cevap anahtarıyla eşleşmeli.
        from prototip.elyazisi import kiyasla as kiyasla_modulu

        sonuc = kiyasla_modulu.kiyasla(KOK / PILOT_KLASOR, "tarama-2026-12-01", ["kirpma"])
        self.assertEqual(len(sonuc), 1)
        self.assertEqual(sonuc[0]["hedef"], "tarama-2026-12-01")
        ozet = sonuc[0]["ozet"]
        self.assertEqual(ozet["beklenen_kutu"], 27)
        self.assertEqual(ozet["kirpilan"], 27)
        self.assertEqual(ozet["dolu_ref"], 27)
        self.assertEqual(ozet["kisa_ref"], 12)
        self.assertEqual(ozet["yanlis_bos"], 0)
        self.assertEqual(ozet["bos_halusinasyon"], 0)
        self.assertEqual([f["form"] for f in sonuc[0]["formlar"]], ["ADAY-01", "ADAY-02", "ADAY-03"])

        # Her alanın çıktısı, hata olmasa da saklanır (sonradan model çalıştırmadan inceleme için).
        for form in sonuc[0]["formlar"]:
            self.assertEqual(len(form["alan_ciktilari"]), 9)
        acik_03 = next(a for a in sonuc[0]["formlar"][2]["alan_ciktilari"] if a["alan_kodu"] == "ACIK_03")
        self.assertIn("\n", acik_03["beklenen"])

        ortam = kiyasla_modulu.ortam_bilgisi(["kirpma"])
        self.assertIsNone(ortam["ollama_surumu"])  # Ollama motoru yoksa yerel sunucuya hiç gidilmez
        self.assertEqual(ortam["motorlar"], ["kirpma"])
        with tempfile.TemporaryDirectory() as td:
            yol = kiyasla_modulu.cikti_kaydet(sonuc, ortam, "tarama-2026-12-01", Path(td))
            self.assertTrue(yol.name.endswith("-tarama-2026-12-01.json"))
            kayit = json.loads(yol.read_text(encoding="utf-8"))
            self.assertEqual(set(kayit), {"ortam", "sonuclar"})
            self.assertEqual(kayit["sonuclar"][0]["ozet"]["kirpilan"], 27)

    def test_on_isle_el_yazisi_siki_kirpma_ve_buyutme(self):
        # 40x900 ince kutuda yazı sadece solda [20..180]; sağdaki boşluk kırpılmalı ve yükseklik büyütülmeli.
        serit = np.full((40, 900), 245, dtype=np.uint8)
        cv2.putText(serit, "Turkiye", (24, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.75, 40, 2)
        hazir = on_isle_el_yazisi(serit, ust_bilgi=True)
        self.assertGreaterEqual(hazir.shape[0], 112)
        self.assertLess(hazir.shape[1], 720)

    def test_kiyas_kisa_kenari_yalniz_kisa_goruntuye_uygular(self):
        from prototip.elyazisi.kiyasla import motor_olustur as kiyas_motoru

        motor = kiyas_motoru("ollama:deneme", on_isle=False, kisa_kenar_px=20)
        goruntu = np.zeros((40, 80), dtype=np.uint8)
        with mock.patch.object(motor, "_istek_gonder", return_value={"response": "Deneme"}) as gonder:
            motor.oku_kirpim(goruntu, "UST_BOLUM", "ust_bilgi")
            motor.oku_kirpim(goruntu, "ACIK_01", "acik_uclu")
        kodlu = [c.args[0]["images"][0] for c in gonder.call_args_list]
        kisa, acik = [cv2.imdecode(np.frombuffer(base64.b64decode(s), np.uint8), cv2.IMREAD_GRAYSCALE)
                      for s in kodlu]
        self.assertEqual(kisa.shape, (80, 120))
        self.assertTrue(np.all(kisa[:20] == 255))
        np.testing.assert_array_equal(kisa[20:-20, 20:-20], goruntu)
        np.testing.assert_array_equal(acik, goruntu)

    def test_vlm_metin_temizle_figure_ve_yanki_korur(self):
        self.assertEqual(vlm_metin_temizle("<figure/>"), "")
        self.assertEqual(vlm_metin_temizle("<header></header>"), "")
        self.assertEqual(vlm_metin_temizle("<header>Adli Bilişim</header>"), "Adli Bilişim")
        for kod in ("UST_BOLUM", "UST_PROGRAM", "UST_UYRUK"):
            self.assertEqual(vlm_metin_temizle(kisa_alan_komutu(kod)), "")
        self.assertEqual(vlm_metin_temizle(kisa_alan_komutu("UST_KURUM", "Çalıştığınız kurum")), "")
        self.assertEqual(
            vlm_metin_temizle(
                "Bu görselde bir anket formunun açık uçlu yanıt kutusuna yazılmış Türkçe el yazısı var. "
                "Basılı kutu çerçevesini yok say. Kutuda hiç yazı yoksa tamamen boş döndür."
            ),
            "",
        )
        self.assertEqual(vlm_metin_temizle("Yok."), "Yok.")

    def test_done_reason_length_ve_kisa_alan_son_duzeltme(self):
        class _SahteYanit:
            def __init__(self, veri: dict):
                self._veri = json.dumps(veri).encode("utf-8")

            def read(self):
                return self._veri

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        # 1) done_reason='length' yanıtı kesildi olarak işaretlenmeli, ham metin saklanmalı.
        motor = OllamaMotoru(model="qwen3.5:4b", on_isle=False)
        kutu = np.full((40, 120), 255, dtype=np.uint8)
        cv2.putText(kutu, "Uzun metin", (5, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, 0, 2)
        kirpim = AlanKirpimi(
            alan_kodu="ACIK_01", bolum="acik_uclu", sayfa_tipi=2, sayfa_indeksi=0,
            kutu=(0, 0, 120, 40), goruntu=kutu, koyu_piksel=100, doluluk_orani=0.02, bos_mu=False,
        )
        sahte_kirpma = {
            "girdi": "sentetik.pdf", "sayfa_sayisi": 1,
            "sayfalar": [{"indeks": 0, "tip": 2, "kirpimlar": [kirpim], "notlar": []}],
        }
        with mock.patch(
            "prototip.elyazisi.motor.yerel_ac",
            return_value=_SahteYanit({"response": "Yarım kalan", "done_reason": "length"}),
        ):
            with mock.patch("prototip.elyazisi.okuyucu.kirp", return_value=sahte_kirpma):
                sonuc = oku("sentetik.pdf", motor=motor, sayfa_gruplamasi="doğrulanmış")
        kayit = {a["alan_kodu"]: a for a in sonuc["alanlar"]}["ACIK_01"]
        self.assertEqual(kayit["durum"], "kısmen okunabilir")
        self.assertEqual(kayit["inceleme_karari"], "insan incelemesi gerekli")
        self.assertEqual(kayit["inceleme_gerekcesi"], "yanit_kesildi")
        self.assertEqual(kayit["ham_deger"], "Yarım kalan")

        # 2) son_duzeltme=True kısa alanda ham_deger'i koruyup norm_deger önerisi üretmeli.
        yanitlar = iter([
            _SahteYanit({"response": "Nigeriya", "done_reason": "stop"}),
            _SahteYanit({"response": "Nijerya", "done_reason": "stop"}),
        ])
        motor_duz = OllamaMotoru(model="qwen3.5:4b", on_isle=False, son_duzeltme=True)
        k_ust = AlanKirpimi(
            alan_kodu="UST_UYRUK", bolum="ust_bilgi", sayfa_tipi=1, sayfa_indeksi=0,
            kutu=(0, 0, 120, 40), goruntu=kutu, koyu_piksel=100, doluluk_orani=0.02, bos_mu=False,
        )
        sahte_ust = {
            "girdi": "sentetik.pdf", "sayfa_sayisi": 1,
            "sayfalar": [{"indeks": 0, "tip": 1, "kirpimlar": [k_ust], "notlar": []}],
        }
        with mock.patch("prototip.elyazisi.motor.yerel_ac", side_effect=lambda *a, **kw: next(yanitlar)):
            with mock.patch("prototip.elyazisi.okuyucu.kirp", return_value=sahte_ust):
                s_duz = oku("sentetik.pdf", motor=motor_duz, sayfa_gruplamasi="doğrulanmış")
        k_kayit = {a["alan_kodu"]: a for a in s_duz["alanlar"]}["UST_UYRUK"]
        self.assertEqual(k_kayit["ham_deger"], "Nigeriya")
        self.assertEqual(k_kayit["norm_deger"], "Nijerya")
        self.assertEqual(k_kayit["inceleme_karari"], "insan incelemesi gerekli")

    def test_supheli_zayif_iz_incelemeye_gider(self):
        # 300 dpi boş kutuda ~50 piksellik zayıf '-' izi otomatik 'boş' olmamalı (#81 / PR #79 notu).
        kutu = np.full((80, 600), 255, dtype=np.uint8)
        kutu[38:42, 40:54] = 40  # 56 koyu piksel (32 <= 56 < 100)
        zayif_kirpim = AlanKirpimi(
            alan_kodu="UST_BOLUM", bolum="ust_bilgi", sayfa_tipi=1, sayfa_indeksi=0,
            kutu=(0, 0, 600, 80), goruntu=kutu, koyu_piksel=56, doluluk_orani=0.00117,
            bos_mu=True, supheli_iz=True,
        )
        sahte_kirpma = {
            "girdi": "sentetik.pdf", "sayfa_sayisi": 1,
            "sayfalar": [{"indeks": 0, "tip": 1, "kirpimlar": [zayif_kirpim], "notlar": []}],
        }
        motor = _SahteMotor({"UST_BOLUM": "Yanlış"})
        with mock.patch("prototip.elyazisi.okuyucu.kirp", return_value=sahte_kirpma):
            sonuc = oku("sentetik.pdf", motor=motor, sayfa_gruplamasi="doğrulanmış")
        alan = {a["alan_kodu"]: a for a in sonuc["alanlar"]}["UST_BOLUM"]
        self.assertEqual(motor.cagrilanlar, [])
        self.assertEqual(alan["durum"], "belirsiz")
        self.assertEqual(alan["inceleme_karari"], "insan incelemesi gerekli")
        self.assertEqual(alan["inceleme_gerekcesi"], "supheli_zayif_iz")

    def test_hibrit_metin_motoru_yonlendirme(self):
        kisa = _SahteMotor({"UST_BOLUM": "Bilgisayar Mühendisliği", "ACIK_01": "YalnizKisa"}, guven=None)
        acik = _SahteMotor({"UST_BOLUM": "YalnizAcik", "ACIK_01": "Cool lime enstitüsü"}, guven=None)
        hibrit = HibritMetinMotoru(kisa, acik)
        sonuc = oku(os.path.join(PILOT_KLASOR, "temiz.pdf"), motor=hibrit, sayfa_gruplamasi="doğrulanmış")
        alanlar = {a["alan_kodu"]: a for a in sonuc["alanlar"]}
        self.assertEqual(alanlar["UST_BOLUM"]["ham_deger"], "Bilgisayar Mühendisliği")
        self.assertEqual(alanlar["ACIK_01"]["ham_deger"], "Cool lime enstitüsü")
        self.assertEqual(len(kisa.cagrilanlar), 4)
        self.assertEqual(len(acik.cagrilanlar), 5)

    def test_on_isle_el_yazisi_uc_kanalli_bgr(self):
        serit_bgr = np.full((40, 600, 3), 245, dtype=np.uint8)
        cv2.putText(serit_bgr, "Turkiye", (24, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (20, 20, 20), 2)
        hazir = on_isle_el_yazisi(serit_bgr, ust_bilgi=True)
        self.assertEqual(hazir.ndim, 2)
        self.assertGreaterEqual(hazir.shape[0], 112)

    def test_toplu_kirpim_oku_hibrit_iki_gecis_sirayi_korur(self):
        cagri_sirasi: list[tuple[str, str]] = []

        class _KayitMotoru:
            def __init__(self, ad: str):
                self.ad = ad

            def oku_kirpim(self, goruntu: np.ndarray, alan_kodu: str, bolum: str) -> MotorSonucu:
                cagri_sirasi.append((self.ad, alan_kodu))
                return MotorSonucu(metin=f"{self.ad}:{alan_kodu}", guven=None)

        hibrit = HibritMetinMotoru(_KayitMotoru("kisa"), _KayitMotoru("acik"))
        img = np.full((20, 40), 255, dtype=np.uint8)
        isler = [
            (img, "ACIK_01", "acik_uclu"),
            (img, "UST_BOLUM", "ust_bilgi"),
            (img, "ACIK_02", "acik_uclu"),
            (img, "UST_UYRUK", "ust_bilgi"),
        ]
        sonuclar = toplu_kirpim_oku(isler, hibrit)
        self.assertEqual(
            cagri_sirasi,
            [("kisa", "UST_BOLUM"), ("kisa", "UST_UYRUK"), ("acik", "ACIK_01"), ("acik", "ACIK_02")],
        )
        self.assertEqual(
            [s.metin for s in sonuclar],
            ["acik:ACIK_01", "kisa:UST_BOLUM", "acik:ACIK_02", "kisa:UST_UYRUK"],
        )

    def test_motor_olustur_ve_ollama_modellerini_listele(self):
        self.assertIsInstance(motor_olustur("kirpma"), SadeceKirpmaMotoru)
        self.assertIsInstance(motor_olustur("tesseract"), TesseractMotoru)
        oll = motor_olustur("ollama", son_duzeltme=True)
        self.assertIsInstance(oll, OllamaMotoru)
        self.assertTrue(oll.son_duzeltme)
        hib = motor_olustur("hibrit", son_duzeltme=True)
        self.assertIsInstance(hib, HibritMetinMotoru)
        self.assertTrue(hib.kisa_motor.son_duzeltme)
        self.assertFalse(hib.acik_motor.son_duzeltme)
        with self.assertRaises(ValueError):
            motor_olustur("bilinmeyen")
        with self.assertRaises(ValueError):
            ollama_modellerini_listele("http://192.168.1.10:11434")

        class _SahteTags:
            def read(self):
                return json.dumps({"models": [{"name": "qwen3.5:4b"}, {"name": "b:1"}]}).encode("utf-8")

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with mock.patch("prototip.elyazisi.motor.yerel_ac", return_value=_SahteTags()):
            ok, modeller = ollama_modellerini_listele()
        self.assertTrue(ok)
        self.assertEqual(modeller, ["b:1", "qwen3.5:4b"])

        with mock.patch(
            "prototip.elyazisi.motor.yerel_ac",
            side_effect=urllib.error.URLError("kapalı"),
        ):
            ok_hata, modeller_hata = ollama_modellerini_listele()
        self.assertFalse(ok_hata)
        self.assertEqual(modeller_hata, [])


if __name__ == "__main__":
    unittest.main()
