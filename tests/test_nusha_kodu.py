"""aday-v2 nüsha numarası yerel okuma, CRC-5 hata denetimi ve sentetik testleri (#105)."""
from __future__ import annotations

import copy
from itertools import combinations
import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
import pymupdf

from prototip.birlesik import akisi
from prototip.inceleme import depo
from prototip.sozlesme import nusha_kodu as nk
from prototip.sozlesme import okuyucu as o
from prototip.sozlesme import olc

KLASOR = Path("docs") / "arastirma" / "pilot-ornekleri"
ADAY = KLASOR / "aday-form"


class NushaKoduTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.s_v1 = o.sozlesme_yukle(ADAY / "aday-form-geometri.json", ADAY / "aday-form-bos.pdf")
        cls.s_v2 = o.Sozlesme(
            nk.aday_v2_sentetik_sozlesme(cls.s_v1.geometri),
            cls.s_v1.sablonlar,
            kaynak=cls.s_v1.kaynak,
        )
        cls.nc = cls.s_v2.geometri["nusha_kodu"]
        with pymupdf.open(ADAY / "aday-form-sentetik.pdf") as d:
            cls.v1_sentetik = olc._sayfa_goruntuleri(d)
        cls.v2_37 = nk.nusha_kodlu_goruntuler(ADAY / "aday-form-sentetik.pdf", 37, cls.nc)
        ref = json.loads((KLASOR / "beklenen.json").read_text(encoding="utf-8"))["referans_formlar"]["PILOT-A"]
        cls.ref_olcek = {k: v for k, v in ref.items() if k.startswith("OLCEK_")}
        cls.tekil = sum(v["durum"] in ("tek seçim", "boş") for v in cls.ref_olcek.values())

    def test_bit_kodlama_cozme_ve_etiket_dongusu(self) -> None:
        self.assertEqual(nk.nusha_kodu_etiketi(37), "N-000037")
        for no in (1, 2, 37, 255, 256, 4095, 32768, nk.MAX_NUSHA_NO):
            bitler = nk.nusha_bitleri_uret(no, self.nc)
            self.assertEqual(len(bitler), 24)
            cozulen, hata = nk.nusha_bitlerini_coz(bitler, self.nc)
            self.assertEqual((cozulen, hata), (no, None))

        for gecersiz in (0, -1, nk.MAX_NUSHA_NO + 1, True, "37", 1.5):
            with self.assertRaises(ValueError):
                nk.nusha_bitleri_uret(gecersiz, self.nc)

    def test_crc5_tuketici_1_ve_2_bit_ve_patlama_hatalarini_yakalar(self) -> None:
        # 24 bitin herhangi 1 bitindeki tüm çevirmeler reddedilmeli
        for no in (1, 37, 1024, 65535):
            bitler = nk.nusha_bitleri_uret(no, self.nc)
            for idx in range(len(bitler)):
                bozuk = list(bitler)
                bozuk[idx] ^= 1
                cozulen, hata = nk.nusha_bitlerini_coz(bozuk, self.nc)
                self.assertIsNone(cozulen, f"1-bit hata kaçtı: no={no}, idx={idx}")
                self.assertIsNotNone(hata)

        # 21 bitlik (16 veri + 5 CRC) bloktaki tüm C(21, 2) = 210 iki-bit hataları reddedilmeli
        veri_bas = len(self.nc["baslangic_bitler"])
        veri_son = veri_bas + self.nc["nusha_bit_sayisi"] + self.nc["denetim_bit_sayisi"]
        for no in (1, 37, 65535):
            bitler = nk.nusha_bitleri_uret(no, self.nc)
            for i, j in combinations(range(veri_bas, veri_son), 2):
                bozuk = list(bitler)
                bozuk[i] ^= 1
                bozuk[j] ^= 1
                cozulen, _ = nk.nusha_bitlerini_coz(bozuk, self.nc)
                self.assertIsNone(cozulen, f"2-bit hata kaçtı: no={no}, idx=({i},{j})")

        # 5 bite kadar ardışık patlama (burst) hataları da %100 yakalanmalı
        ornek = nk.nusha_bitleri_uret(4321, self.nc)
        for genislik in (3, 4, 5):
            for bas in range(veri_bas, veri_son - genislik + 1):
                bozuk = list(ornek)
                for k in range(bas, bas + genislik):
                    bozuk[k] ^= 1
                cozulen, _ = nk.nusha_bitlerini_coz(bozuk, self.nc)
                self.assertIsNone(cozulen, f"{genislik}-bit patlama kaçtı: bas={bas}")

        # Çerçeve, tüm 0/1, uzunluk ve 0 değeri de reddedilmeli
        self.assertIsNone(nk.nusha_bitlerini_coz([0] * 24, self.nc)[0])
        self.assertIsNone(nk.nusha_bitlerini_coz([1] * 24, self.nc)[0])
        self.assertIsNone(nk.nusha_bitlerini_coz(ornek[:-1], self.nc)[0])
        sifir = [1, 1] + [0] * 16 + [0] * 5 + [0]
        self.assertIsNone(nk.nusha_bitlerini_coz(sifir, self.nc)[0])

        # İsteğe bağlı parite modu
        parite_nc = {**self.nc, "hata_denetimi": "parite", "denetim_bit_sayisi": 1}
        p_bitler = nk.nusha_bitleri_uret(37, parite_nc)
        self.assertEqual(len(p_bitler), 20)
        self.assertEqual(nk.nusha_bitlerini_coz(p_bitler, parite_nc), (37, None))

    def test_tarama_profilleri_ve_sinir_numaralar_dogru_okunur(self) -> None:
        # Sinir numaralari (sayfa_gruplamasi olmadan birlesmeli)
        for no in (1, 4096, 65535):
            sayfalar = nk.nusha_kodlu_goruntuler(ADAY / "aday-form-sentetik.pdf", no, self.nc)
            c = o.oku(olc.tarama_taklidi(sayfalar, "300 dpi"), self.s_v2)
            self.assertEqual(c["birlesik_form_sayisi"], 1, c.get("notlar"))
            self.assertEqual(c["nusha_no"], no)
            self.assertEqual(c["nusha_kodu"], nk.nusha_kodu_etiketi(no))

        # Tüm tarama koşulları + PILOT-A ölçek doğruluğu
        kosullar = {
            "düz": self.v2_37,
            "300 dpi": olc.tarama_taklidi(self.v2_37, "300 dpi"),
            "200 dpi": olc.tarama_taklidi(self.v2_37, "200 dpi"),
            "300 dpi + esneme": olc.tarama_taklidi([olc.dikey_esneme(g) for g in self.v2_37], "300 dpi"),
        }
        for ad, goruntuler in kosullar.items():
            c = o.oku(goruntuler, self.s_v2)
            k = olc.form_karsilastir(c, self.ref_olcek)
            self.assertEqual(c["nusha_no"], 37, ad)
            self.assertEqual(c["nusha_kodu"], "N-000037", ad)
            self.assertEqual([h["nusha_no"] for h in c["hizalama"]], [37, 37], ad)
            self.assertEqual(k["yanlis"], [], ad)
            self.assertEqual(k["otomatik"], self.tekil, ad)

    def test_ters_tarama_ve_gri_yarim_ton_baski_okunur(self) -> None:
        for profil in ("300 dpi", "200 dpi"):
            ters = [cv2.rotate(g, cv2.ROTATE_180) for g in olc.tarama_taklidi(self.v2_37, profil)]
            c = o.oku(ters, self.s_v2)
            self.assertEqual(c["ters_sayfalar"], [1, 2], profil)
            self.assertEqual(c["nusha_no"], 37, profil)
            self.assertEqual(olc.form_karsilastir(c, self.ref_olcek)["yanlis"], [], profil)

        for yarim_ton in (True, False):
            gri_sayfalar = [
                olc.kodu_gri_bas(olc.nusha_kodunu_gri_bas(g, self.s_v2, yarim_ton), self.s_v2, yarim_ton)
                for g in self.v2_37
            ]
            c = o.oku(gri_sayfalar, self.s_v2)
            self.assertEqual((c["birlesik_form_sayisi"], c["nusha_no"]), (1, 37))
            c_tarama = o.oku(olc.tarama_taklidi(gri_sayfalar, "300 dpi"), self.s_v2)
            self.assertEqual((c_tarama["birlesik_form_sayisi"], c_tarama["nusha_no"]), (1, 37))

    def _bit_kutusu_boz(self, goruntu: np.ndarray, bit_indeksi: int, deger: int) -> None:
        x0, y0, x1, y1 = self.s_v2.kutu_px(
            {
                "x_mm": self.nc["x0_mm"] + bit_indeksi * self.nc["adim_mm"],
                "y_mm": self.nc["y0_mm"],
                "w_mm": self.nc["boyut_mm"],
                "h_mm": self.nc["boyut_mm"],
            },
            pay_mm=-0.3,
        )
        goruntu[y0:y1, x0:x1] = deger

    def test_bozuk_eksik_ve_belirsiz_nusha_kodu_reddedilir(self) -> None:
        # Nüsha kodsuz boş aday-v1 sayfası aday-v2 sözleşmesiyle reddedilmeli
        c_kodsuz = o.oku([self.v1_sentetik[0]], self.s_v2)
        self.assertEqual((c_kodsuz["birlesik_form_sayisi"], c_kodsuz["inceleme_gerekcesi"]), (0, "nusha_kodu_okunamadi"))
        self.assertEqual(c_kodsuz["alanlar"], [])

        bitler = nk.nusha_bitleri_uret(37, self.nc)
        dolu_idx = next(i for i in range(2, 23) if bitler[i] == 1)
        bos_idx = next(i for i in range(2, 23) if bitler[i] == 0)

        # Tek bit beyazlatılmış veya karartılmış -> CRC yakalar
        for idx, renk in ((dolu_idx, 255), (bos_idx, 0), (23, 0)):
            bozuk = self.v2_37[0].copy()
            self._bit_kutusu_boz(bozuk, idx, renk)
            c = o.oku([bozuk], self.s_v2)
            self.assertEqual((c["birlesik_form_sayisi"], c["inceleme_gerekcesi"]), (0, "nusha_kodu_okunamadi"))

        # İki bit bozulmuş -> CRC yakalar
        bozuk2 = self.v2_37[0].copy()
        self._bit_kutusu_boz(bozuk2, dolu_idx, 255)
        self._bit_kutusu_boz(bozuk2, bos_idx, 0)
        c2 = o.oku([bozuk2], self.s_v2)
        self.assertEqual((c2["birlesik_form_sayisi"], c2["inceleme_gerekcesi"]), (0, "nusha_kodu_okunamadi"))

        # Yarı tonda eşik ortasında kalan belirsiz gri bit reddedilmeli
        belirsiz = self.v2_37[0].copy()
        self._bit_kutusu_boz(belirsiz, bos_idx, 128)
        cb = o.oku([belirsiz], self.s_v2)
        self.assertEqual((cb["birlesik_form_sayisi"], cb["inceleme_gerekcesi"]), (0, "nusha_kodu_okunamadi"))

    def test_farkli_nusha_kodlari_ve_fotokopi_tekrari_reddedilir(self) -> None:
        v2_38 = nk.nusha_kodlu_goruntuler(ADAY / "aday-form-sentetik.pdf", 38, self.nc)
        c_farkli = o.oku([self.v2_37[0], v2_38[1]], self.s_v2, "doğrulanmış")
        self.assertEqual((c_farkli["birlesik_form_sayisi"], c_farkli["inceleme_gerekcesi"]), (0, "farkli_nusha_kodlari"))

        # Fotokopi senaryosu: aynı nüsha kodu (N-000037) ile Sayfa 1 iki kez taranmış
        c_tekrar = o.oku([self.v2_37[0], self.v2_37[0]], self.s_v2)
        self.assertEqual((c_tekrar["birlesik_form_sayisi"], c_tekrar["inceleme_gerekcesi"]), (0, "tekrarlanan_sayfa"))

    def test_aday_v1_geriye_donuk_uyumu_korunur(self) -> None:
        c = o.oku(olc.tarama_taklidi(self.v1_sentetik, "300 dpi"), self.s_v1)
        self.assertEqual((c["birlesik_form_sayisi"], c["inceleme_gerekcesi"]), (0, "belirsiz_eslesme"))
        self.assertIsNone(c["hizalama"][0]["nusha_no"])
        self.assertIsNone(c["hizalama"][0]["nusha_kodu"])

    def test_nusha_kodu_gerekceleri_birinci_oncelikte_yer_alir(self) -> None:
        yeni = {"nusha_kodu_okunamadi", "farkli_nusha_kodlari"}
        self.assertTrue(yeni.issubset(depo.ONCELIK_1_GEREKCELERI))
        self.assertTrue(yeni.issubset(akisi.ONCELIK_1_GEREKCELERI))
        for g in yeni:
            self.assertEqual(depo._oncelik_hesapla({"bolum": "ust_bilgi", "inceleme_gerekcesi": g}), 1)

    def test_gecersiz_veya_eksik_nusha_kodu_sozlesmesi_reddedilir(self) -> None:
        v1_geo = self.s_v1.geometri
        v2_geo = self.s_v2.geometri
        bos_pdf = ADAY / "aday-form-bos.pdf"

        gecersizler: list[tuple[str, dict]] = [
            ("v2_bos_dict", {**copy.deepcopy(v2_geo), "nusha_kodu": {}}),
            ("v2_none", {**copy.deepcopy(v2_geo), "nusha_kodu": None}),
            ("v2_liste", {**copy.deepcopy(v2_geo), "nusha_kodu": []}),
            ("v2_eksik_anahtar", {k: v for k, v in copy.deepcopy(v2_geo).items() if k != "nusha_kodu"}),
            ("v2_hatali_bit_sayisi", {**copy.deepcopy(v2_geo), "nusha_kodu": {**copy.deepcopy(self.nc), "bit_sayisi": 16}}),
            ("v2_bilinmeyen_denetim", {**copy.deepcopy(v2_geo), "nusha_kodu": {**copy.deepcopy(self.nc), "hata_denetimi": "yok"}}),
            ("v2_crc_polinom_tasma", {**v2_geo, "nusha_kodu": {**self.nc, "crc_polinom": 0x20}}),
            ("v2_crc_polinom_sabit_terimsiz", {**v2_geo, "nusha_kodu": {**self.nc, "crc_polinom": 0x04}}),
            ("v2_crc_hatali_genislik", {
                **v2_geo,
                "nusha_kodu": {**self.nc, "denetim_bit_sayisi": 4, "bit_sayisi": 23},
            }),
            ("v2_sayfa_disi", {**copy.deepcopy(v2_geo), "nusha_kodu": {**copy.deepcopy(self.nc), "x0_mm": 190.0}}),
            ("v2_max_sifir", {**copy.deepcopy(v2_geo), "nusha_kodu": {**copy.deepcopy(self.nc), "max_nusha_no": 0}}),
            ("v1_bos_nusha_kodu", {**copy.deepcopy(v1_geo), "nusha_kodu": {}}),
            ("v1_none_nusha_kodu", {**copy.deepcopy(v1_geo), "nusha_kodu": None}),
        ]

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            for idx, (etiket, geo) in enumerate(gecersizler):
                with self.subTest(senaryo=etiket):
                    yol = td_p / f"gecersiz_{idx}.json"
                    yol.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        o.sozlesme_yukle(yol, bos_pdf)
                    with self.assertRaises(ValueError):
                        o.Sozlesme(geo, self.s_v1.sablonlar)

            v1_yol = td_p / "v1.json"
            v1_yol.write_text(json.dumps(v1_geo, ensure_ascii=False), encoding="utf-8")
            s_v1_yuklu = o.sozlesme_yukle(v1_yol, bos_pdf)
            self.assertEqual(o.oku(self.v1_sentetik, s_v1_yuklu, "doğrulanmış")["birlesik_form_sayisi"], 1)

        # Necmettin'in 37/38 regresyon senaryosu: doğrulama devre dışı bırakılamamalı
        v2_38 = nk.nusha_kodlu_goruntuler(ADAY / "aday-form-sentetik.pdf", 38, self.nc)
        c_gecerli = o.oku([self.v2_37[0], v2_38[1]], self.s_v2, "doğrulanmış")
        self.assertEqual((c_gecerli["birlesik_form_sayisi"], c_gecerli["inceleme_gerekcesi"]), (0, "farkli_nusha_kodlari"))
        self.assertEqual(c_gecerli["alanlar"], [])

        bozulmus_s = o.Sozlesme(copy.deepcopy(v2_geo), self.s_v1.sablonlar)
        bozulmus_s.geometri["nusha_kodu"] = {}
        with self.assertRaises(ValueError):
            o.oku([self.v2_37[0], v2_38[1]], bozulmus_s, "doğrulanmış")


if __name__ == "__main__":
    unittest.main()
