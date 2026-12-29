"""Şablon Stüdyosu arka planı testleri (#76)."""
from __future__ import annotations

import copy
import json
import random
import tempfile
import unittest
from pathlib import Path

import pymupdf

from prototip.sablon import studyo as st
from prototip.sozlesme import okuyucu as o

from soru_turleri import DESTEKLENEN_TURLER  # üretici klasörünü yola studyo ekler


class StudyoTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tanimlar = {t["sablon_surumu"]: t for t in st.yerlesik_tanimlar()}
        cls.aday, cls.turler = tanimlar["aday-v1"], tanimlar["turler-ornek-v1"]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.kok = self.tmp / "kayıtlı şablonlar"

    def yeni(self, kaynak: dict, surum: str = "deneme", kod: int = 3, **degisiklik) -> dict:
        return {**copy.deepcopy(kaynak), "sablon_surumu": surum, "sablon_kodu": kod, **degisiklik}

    def sorun_yollari(self, tanim: dict) -> set[str]:
        return {s["yol"] for s in st.onizle(tanim, self.tmp / "o")["sorunlar"]}

    def test_yerlesik_formlar_sorunsuz_onizlenir(self):
        for tanim, alan_sayisi in ((self.aday, 35), (self.turler, 13)):
            sonuc = st.onizle(tanim, self.tmp / "önizleme")
            self.assertEqual(sonuc["sorunlar"], [])
            self.assertTrue(sonuc["kaydedilebilir"])
            self.assertEqual(sonuc["toplam_sayfa"], len(sonuc["sayfalar"]))
            self.assertEqual(sum(len(s["alanlar"]) for s in sonuc["sayfalar"]), alan_sayisi)
            for s in sonuc["sayfalar"]:
                pix = pymupdf.Pixmap(str(self.tmp / "önizleme" / s["goruntu"]))
                self.assertEqual((pix.width, pix.height), (s["genislik"], s["yukseklik"]))

    def test_onizleme_onceki_denemenin_dosyalarini_birakmaz(self):
        klasor = self.tmp / "o"
        st.onizle(self.aday, klasor)
        sonuc = st.onizle(self.yeni(self.aday, baslik=""), klasor)
        self.assertFalse(sonuc["uretildi"])
        self.assertEqual(list(klasor.iterdir()), [])

    def test_acik_uclu_baslik_ve_devam_sayfasi(self):
        tanim = self.yeni(self.aday)
        tanim["acik_uclu_sorular"] = [
            {"alan_kodu": f"ACIK_{i:02d}", "metin": f"Deneme sorusu {i}?"}
            for i in range(1, 22)
        ]
        eski_geometri = None
        for ad, baslik in (("eski", None), ("ozel", "Görüşleriniz"), ("bos", "")):
            with self.subTest(ad=ad):
                aday = tanim if baslik is None else {**tanim, "acik_uclu_basligi": baslik}
                pdf = self.tmp / f"{ad}.pdf"
                geometri = st.uretici.sablon_uret(aday, pdf, self.tmp / f"{ad}.json")
                sayfalar = sorted({alan["sayfa"] for alan in geometri["acik_uclu_alanlar"]})
                self.assertGreater(len(sayfalar), 1)
                with pymupdf.open(pdf) as doc:
                    metinler = [" ".join(doc[sayfa - 1].get_text().split()) for sayfa in sayfalar]
                if baslik is None:
                    self.assertIn("Açık Uçlu Sorular", metinler[0])
                    self.assertIn("Açık Uçlu Sorular (devam)", metinler[-1])
                    eski_geometri = geometri
                else:
                    self.assertEqual(eski_geometri["acik_uclu_alanlar"], geometri["acik_uclu_alanlar"])
                    self.assertNotEqual(eski_geometri["tanim_ozeti"], geometri["tanim_ozeti"])
                    self.assertNotIn("Açık Uçlu Sorular", "\n".join(metinler))
                    if baslik:
                        self.assertIn(baslik, metinler[0])
                        self.assertIn(f"{baslik} (devam)", metinler[-1])
                    else:
                        self.assertNotIn("(devam)", "\n".join(metinler))
                self.assertIn(tanim["acik_uclu_gizlilik_notu"], metinler[-1])

    def test_acik_uclu_baslik_tasmasi_kaydetmeyi_engeller(self):
        tanim = self.yeni(self.aday, acik_uclu_basligi="Görüş ve öneriler " * 7)
        sonuc = st.onizle(tanim, self.tmp / "o")
        self.assertFalse(sonuc["kaydedilebilir"])
        self.assertIn("acik_uclu_basligi", {s["yol"] for s in sonuc["sorunlar"]})
        with self.assertRaises(st.SablonHatasi):
            st.kaydet(tanim, self.kok)

    def test_acik_uclu_yanit_yerlesimi_onizleme_ve_kayitta(self):
        tanim = self.yeni(self.aday)
        temel = st.onizle(tanim, self.tmp / "temel")
        for soru in tanim["acik_uclu_sorular"]:
            soru["yanit_satir_sayisi"] = 8
            soru["yanit_tam_genislik"] = True
        onizleme = st.onizle(tanim, self.tmp / "genis")
        self.assertTrue(onizleme["kaydedilebilir"], onizleme["sorunlar"])
        self.assertGreater(onizleme["toplam_sayfa"], temel["toplam_sayfa"])
        st.kaydet(tanim, self.kok)
        dosyalar = self.kok / tanim["sablon_surumu"]
        kayit = json.loads((dosyalar / "tanim.json").read_text(encoding="utf-8"))
        self.assertEqual(kayit, tanim)
        geo = json.loads((dosyalar / "geometri.json").read_text(encoding="utf-8"))
        for alan in geo["acik_uclu_alanlar"]:
            self.assertEqual((alan["x_mm"], alan["w_mm"], alan["h_mm"]), (16.0, 178.0, 50.0))
        with pymupdf.open(dosyalar / "sablon.pdf") as doc:
            ilk = geo["acik_uclu_alanlar"][0]
            metin = doc[ilk["sayfa"] - 1].search_for(ilk["metin"])
            self.assertTrue(metin)
            self.assertLess(max(r.y1 for r in metin), ilk["y_mm"] * st.MM)

    def test_yanit_yerlesimi_hatalari_alanla_bildirilir(self):
        tanim = self.yeni(self.aday)
        tanim["acik_uclu_sorular"][0].update(yanit_satir_sayisi=True, yanit_tam_genislik="evet")
        sonuc = st.onizle(tanim, self.tmp / "taslak", taslak_onizleme=True)
        self.assertTrue(sonuc["uretildi"])
        self.assertFalse(sonuc["kaydedilebilir"])
        self.assertEqual({s["yol"] for s in sonuc["sorunlar"]}, {
            "acik_uclu_sorular/0/yanit_satir_sayisi",
            "acik_uclu_sorular/0/yanit_tam_genislik",
        })
        with self.assertRaises(st.SablonHatasi):
            st.kaydet(tanim, self.kok)

    def test_tam_genislikte_sayfaya_sigmayan_soru_bildirilir(self):
        tanim = self.yeni(self.aday)
        tanim["acik_uclu_sorular"][0].update(
            metin="Uzun soru " * 1200, yanit_satir_sayisi=8, yanit_tam_genislik=True,
        )
        sonuc = st.onizle(tanim, self.tmp / "uzun")
        self.assertFalse(sonuc["kaydedilebilir"])
        self.assertEqual([s["alan_kodu"] for s in sonuc["sorunlar"]], ["ACIK_01"])

    def test_tanimdaki_butun_hatalar_birlikte_listelenir(self):
        tanim = self.yeni(self.turler, surum="../kacis")
        del tanim["sablon_kodu"]
        tanim["olcek_sorulari"][0]["metin"] = " "
        tanim["olcek_sorulari"][1]["alan_kodu"] = "olcek 2"
        tanim["ek_sorular"][1]["secenekler"] = ["Evet", "Hayır", "Belki"]
        tanim["ek_sorular"][2]["secenekler"][1] = tanim["ek_sorular"][2]["secenekler"][0]
        tanim["ek_sorular"][3]["soru_turu"] = "sürgü"
        tanim["ek_sorular"][4]["alan_kodu"] = "EH_01"
        self.assertEqual({s["yol"] for s in st.tanimi_denetle(tanim)}, {
            "sablon_surumu", "sablon_kodu", "olcek_sorulari/0/metin", "olcek_sorulari/1/alan_kodu", "ek_sorular/1",
            "ek_sorular/2/secenekler/1", "ek_sorular/3/soru_turu", "ek_sorular/4/alan_kodu"})

    def test_bos_secenek_bir_kez_bildirilir(self):
        tanim = self.yeni(self.turler)
        tanim["ek_sorular"][2]["secenekler"][1] = ""
        self.assertEqual([s["yol"] for s in st.tanimi_denetle(tanim)], ["ek_sorular/2/secenekler/1"])

    def test_basilmayan_tasan_ve_binen_yazilar_bulunur(self):
        tanim = self.yeni(self.aday)
        tanim["olcek_secenekleri"][0] = "Tamamen ve kesinlikle her koşulda katılıyorum"
        self.assertEqual(self.sorun_yollari(tanim), {"olcek_secenekleri/0"})
        self.assertEqual(self.sorun_yollari(self.yeni(self.aday, acik_uclu_gizlilik_notu="Lütfen yazmayınız " * 12)),
                         {"acik_uclu_gizlilik_notu"})
        tanim = self.yeni(self.aday)
        tanim["ust_alanlar"][0]["etiket"] = "Kayıtlı olduğunuz enstitü ve anabilim dalının tam adı ile varsa ikinci programınız nedir"
        self.assertEqual(self.sorun_yollari(tanim), {"ust_alanlar/0/etiket"})
        tanim = self.yeni(self.turler)
        tanim["ek_sorular"][6]["hane_etiketleri"][0] = "Onlar basamağındaki rakam"
        self.assertEqual(self.sorun_yollari(tanim), {"ek_sorular/6/hane_etiketleri/0"})
        self.assertEqual(self.sorun_yollari(self.yeni(self.aday, baslik="Anket 😀")), {"baslik"})

    def test_sayfaya_sigmayan_soru_alaniyla_bildirilir(self):
        tanim = self.yeni(self.aday)
        tanim["olcek_sorulari"][4]["metin"] = "Uzun soru " * 1200
        sonuc = st.onizle(tanim, self.tmp / "o")
        self.assertFalse(sonuc["uretildi"])
        self.assertEqual([s["alan_kodu"] for s in sonuc["sorunlar"]], ["OLCEK_05"])

    def test_farkli_form_ayni_kodu_ya_da_adi_kullanamaz(self):
        degisik = copy.deepcopy(self.aday)
        degisik["olcek_sorulari"][0]["metin"] = "Değiştirilmiş soru"
        self.assertEqual(self.sorun_yollari(degisik), {"sablon_kodu", "sablon_surumu"})
        st.kaydet(self.yeni(self.aday, "bahar-2027", 3), self.kok)
        for surum, kod, yol in (("guz-2027", 3, "sablon_kodu"), ("BAHAR-2027", 4, "sablon_surumu")):
            with self.assertRaises(st.SablonHatasi) as hata:
                st.kaydet(self.yeni(self.turler, surum, kod), self.kok)
            self.assertEqual([s["yol"] for s in hata.exception.sorunlar], [yol])
        self.assertEqual([p.name for p in self.kok.iterdir()], ["bahar-2027"])  # geçici klasör de kalmaz

    def test_kaydedilen_form_kendi_sozlesmesiyle_okunur_ve_degistirilemez(self):
        self.assertEqual(st.bos_sablon_kodu(self.kok), 3)
        tanim = self.yeni(self.aday, "dort-secenekli", st.bos_sablon_kodu(self.kok),
                          olcek_secenekleri=["Hiç", "Az", "Çok", "Tamamen"])
        kayit = st.kaydet(tanim, self.kok)
        self.assertEqual({p.name for p in Path(kayit["klasor"]).iterdir()}, {"tanim.json", "sablon.pdf", "geometri.json"})
        self.assertEqual(json.loads((Path(kayit["klasor"]) / "tanim.json").read_text(encoding="utf-8")), tanim)
        c = o.oku(kayit["sablon_pdf"], o.sozlesme_yukle(kayit["geometri"], kayit["sablon_pdf"]), "doğrulanmış")
        self.assertEqual({(a["durum"], a["inceleme_karari"]) for a in c["alanlar"]}, {("boş", o.KABUL)})
        self.assertEqual(st.bos_sablon_kodu(self.kok), 4)
        with self.assertRaises(st.SablonHatasi):
            st.kaydet(tanim, self.kok)

    def test_cok_turlu_form_kayit_dogrulamasindan_gecer(self):
        kayit = st.kaydet(self.yeni(self.turler, "turler-deneme", st.bos_sablon_kodu(self.kok)), self.kok)
        self.assertTrue((Path(kayit["klasor"]) / "sablon.pdf").is_file())

    def test_okuyucunun_okuyamadigi_form_kaydedilmez(self):
        esik = o.ISARET_ESIK
        self.addCleanup(setattr, o, "ISARET_ESIK", esik)
        o.ISARET_ESIK = 2.0  # hiçbir işaret sayılmasın
        with self.assertRaises(st.SablonHatasi) as hata:
            st.kaydet(self.yeni(self.aday), self.kok)
        self.assertEqual(len(hata.exception.sorunlar), 26)
        self.assertEqual(list(self.kok.iterdir()), [])

    def test_bozuk_tanim_istisna_degil_sorun_verir(self):
        """Ekrandan ya da dosyadan gelen her değer bozuk olabilir; denetim çökmemeli."""
        rng = random.Random(76)
        bozuk = [None, 0, -1, True, 3.5, "", " ", [], {}, ["a"], {"a": 1}, "x" * 300, [None], [{}]]

        def boz(dugum):
            anahtarlar = list(dugum) if isinstance(dugum, dict) else list(range(len(dugum)))
            if not anahtarlar:
                return
            k = rng.choice(anahtarlar)
            if isinstance(dugum[k], (dict, list)) and dugum[k] and rng.random() < 0.75:
                boz(dugum[k])
            elif isinstance(dugum, dict) and rng.random() < 0.3:
                del dugum[k]
            else:
                dugum[k] = copy.deepcopy(rng.choice(bozuk))

        for _ in range(1500):
            tanim = self.yeni(self.turler)
            for _ in range(rng.randint(1, 3)):
                boz(tanim)
            json.dumps(st.tanimi_denetle(tanim), ensure_ascii=False)
        for tanim in bozuk:
            self.assertTrue(st.tanimi_denetle(tanim))

    def test_denetimi_gecen_bozuk_tanim_uretimde_cokmez(self):
        rng = random.Random(7)
        degerler = ["", None, [], ["a", "b"], 0, "Kısa", {"kod": "1", "etiket": "X"}]
        for _ in range(40):
            tanim = self.yeni(self.turler)
            soru = rng.choice(tanim["ek_sorular"] + tanim["ust_alanlar"] + tanim["acik_uclu_sorular"])
            soru[rng.choice(["secenekler", "hane_etiketleri", "hane_sayisi", "etiket", "metin", "soru_turu"])] = rng.choice(degerler)
            st.onizle(tanim, self.tmp / "o")

    def test_ust_bilgiye_kutucuklu_alan_eklenir(self):
        # Ekran yeni alanda düz metin, hazır örnekte {kod, etiket} seçenekleri gönderir (#176).
        for no, secenekler in enumerate((["Kadın", "Erkek", "Belirtmek istemiyorum"],
                                         [{"kod": "1", "etiket": "Kadın"}, {"kod": "2", "etiket": "Erkek"},
                                          {"kod": "3", "etiket": "Diğer"}])):
            with self.subTest(secenekler=secenekler):
                tanim = self.yeni(self.aday, f"kutucuk-{no}", 10 + no)
                tanim["ust_alanlar"] = tanim["ust_alanlar"][:3] + [
                    {"alan_kodu": "TEK_01", "etiket": "Cinsiyet", "soru_turu": "tek_secim", "secenekler": secenekler}]
                kayit = st.kaydet(tanim, self.kok)  # boş ve işaretli formu okuyucuyla sınar
                self.assertEqual(kayit["toplam_sayfa"], 2)
                geometri = json.loads((self.kok / f"kutucuk-{no}" / "geometri.json").read_text(encoding="utf-8"))
                alan = next(a for a in geometri["alanlar"] if a["alan_kodu"] == "TEK_01")
                self.assertEqual([k["secenek"] for k in alan["kutular"]], [1, 2, 3])

    def test_ust_bilgi_secenek_sorunlari_yerinde_gosterilir(self):
        def yollar(secenekler, tur="tek_secim"):
            tanim = self.yeni(self.aday)
            tanim["ust_alanlar"][3] = {"alan_kodu": "TEK_01", "etiket": "Cinsiyet", "soru_turu": tur, "secenekler": secenekler}
            return [s["yol"] for s in st.tanimi_denetle(tanim)]

        self.assertEqual(yollar(["Kadın", ""]), ["ust_alanlar/3/secenekler/1"])
        self.assertEqual(yollar(["Kadın", "kadın"]), ["ust_alanlar/3/secenekler/1"])
        self.assertEqual(yollar(["Kadın"]), ["ust_alanlar/3"])
        self.assertEqual(yollar(["1", "2", "3", "4", "5"]), ["ust_alanlar/3"])
        self.assertEqual(yollar(["Belirtmek istemiyorum"] + [f"Uzun bir seçenek adı {i}" for i in range(3)]), ["ust_alanlar/3"])
        self.assertEqual(yollar(["A", "B"], "coklu_secim"), ["ust_alanlar/3/soru_turu"])

    def test_ust_bilgi_sigma_denetimi_cizimle_ayni(self):
        for uzunluk in range(1, 34):
            tanim = self.yeni(self.aday)
            tanim["ust_alanlar"][3] = {"alan_kodu": "TEK_01", "etiket": "Seçim", "soru_turu": "tek_secim",
                                       "secenekler": ["n" * uzunluk, "o" * uzunluk]}
            denetim = not st.tanimi_denetle(tanim)
            try:
                st.uretici.sablon_uret(tanim, self.tmp / "s.pdf", self.tmp / "s.json")
                cizim = True
            except ValueError:
                cizim = False
            self.assertEqual(denetim, cizim, uzunluk)

    def test_taslakta_bos_kutucuklu_alan_cizilir(self):
        tanim = self.yeni(self.aday)
        tanim["ust_alanlar"].append({"alan_kodu": "TEK_01", "etiket": "", "soru_turu": "tek_secim", "secenekler": ["", ""]})
        sonuc = st.onizle(tanim, self.tmp / "t", taslak_onizleme=True)
        self.assertTrue(sonuc["uretildi"])
        self.assertFalse(sonuc["kaydedilebilir"])
        self.assertIn("TEK_01", {a["alan_kodu"] for s in sonuc["sayfalar"] for a in s["alanlar"]})

    def test_soru_turleri_listesi_okuyucuyla_uyumlu(self):
        turler = {t["tur"]: t for t in st.soru_turleri()}
        self.assertEqual(set(turler), set(DESTEKLENEN_TURLER))
        self.assertEqual({k for k, t in turler.items() if t["otomatik_okunur"]}, set(o.TUR_OKUYUCULARI))

    def test_komut_satiri(self):
        yol = self.tmp / "tanim.json"
        yol.write_text(json.dumps(self.yeni(self.aday), ensure_ascii=False), encoding="utf-8")
        self.assertEqual(st.main(["--tanim", str(yol), "--kaydet", str(self.kok)]), 0)
        self.assertEqual(st.main(["--tanim", str(yol), "--kaydet", str(self.kok)]), 1)

    def test_taslak_onizleme_eksik_soru_varken_diger_degisiklikleri_cizer(self):
        tanim = self.yeni(self.turler, "taslak-4sec", 7)
        tanim["ek_sorular"][2]["secenekler"] = ["Bir", "İki", "Üç", "Dört"]
        tanim["ek_sorular"][6]["metin"] = ""  # sonraki sorunun başlığı henüz boş

        klasor = self.tmp / "taslak"
        sonuc = st.onizle(tanim, klasor, taslak_onizleme=True)
        self.assertTrue(sonuc["uretildi"])
        self.assertFalse(sonuc["kaydedilebilir"])
        self.assertGreaterEqual(len(sonuc["sayfalar"]), 1)
        self.assertTrue(any(s.get("alan_kodu") == "SAYI_01" for s in sonuc["sorunlar"]))

        with pymupdf.open(klasor / "sablon.pdf") as doc:
            tum_metin = "\n".join(s.get_text("text") for s in doc).replace("\xa0", " ")
        for secenek in ("(1) Bir", "(2) İki", "(3) Üç", "(4) Dört"):
            self.assertIn(secenek, tum_metin)

        with self.assertRaises(st.SablonHatasi):
            st.kaydet(tanim, self.kok)


if __name__ == "__main__":
    unittest.main()
