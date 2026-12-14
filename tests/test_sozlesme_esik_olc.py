"""Sözleşme okuyucusu eşik duyarlılığı betiği testleri (#50)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

from prototip.sozlesme import okuyucu as o

ISARET_OLCUMU_DIR = Path(__file__).resolve().parents[1] / "docs" / "arastirma" / "pilot-ornekleri" / "isaret-olcumu"
if str(ISARET_OLCUMU_DIR) not in sys.path:
    sys.path.insert(0, str(ISARET_OLCUMU_DIR))

import sozlesme_esik_olc as seo  # noqa: E402


class SozlesmeEsikOlcTesti(unittest.TestCase):
    def test_esik_ayarla_degerleri_geri_yukler(self):
        onceki = (o.ISARET_ESIK, o.BELIRSIZ_ESIK, o.FARK_ESIK, o.KORIDOR_ALAN_ESIK_MM2)
        with self.assertRaises(RuntimeError):
            with seo._esik_ayarla({"ISARET_ESIK": 0.099, "KORIDOR_ALAN_ESIK_MM2": 99.0}):
                self.assertEqual(o.ISARET_ESIK, 0.099)
                self.assertEqual(o.KORIDOR_ALAN_ESIK_MM2, 99.0)
                raise RuntimeError("beklenen test hatası")
        self.assertEqual((o.ISARET_ESIK, o.BELIRSIZ_ESIK, o.FARK_ESIK, o.KORIDOR_ALAN_ESIK_MM2), onceki)

    def test_varsayilan_profil_sentetik_ve_fiziksel_olcum(self):
        onceki = (o.ISARET_ESIK, o.BELIRSIZ_ESIK, o.FARK_ESIK, o.KORIDOR_ALAN_ESIK_MM2)
        rapor = seo.olcum_calistir([seo.ESIK_PROFILLERI[0]])
        self.assertEqual((o.ISARET_ESIK, o.BELIRSIZ_ESIK, o.FARK_ESIK, o.KORIDOR_ALAN_ESIK_MM2), onceki)

        kayit = rapor["profiller"][0]
        for kosul in ("300dpi_duz", "200dpi_golge_leke"):
            m = kayit["sentetik"][kosul]
            self.assertEqual(m["satir_sayisi"], 26)
            self.assertEqual(m["yanlis_oto"], 0, f"{kosul}: {m['yanlis_detay']}")
            # 18. satır (kutuya girmeyen taşma) artık otomatik kabul; kalan 5 zor vaka incelemede.
            self.assertEqual(m["zor_vaka_yakalanan"], 5)
            self.assertEqual(m["hafif_kursun_dogru"], 3)
            self.assertEqual(m["bos_dogru"], 3)

        self.assertEqual(rapor["fiziksel_formlar"], ["form-01", "form-02", "form-03"])
        toplam_satir = sum(kayit["fiziksel"][ad]["satir_sayisi"] for ad in rapor["fiziksel_formlar"])
        self.assertEqual(toplam_satir, 78)


if __name__ == "__main__":
    unittest.main()
