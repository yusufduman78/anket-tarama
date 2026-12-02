"""Aday şablon üreticisinin modüler soru türü kayıt defteri (Karar 0003 / #67)."""

from __future__ import annotations

import pymupdf

from . import acik_uclu, kisa_yazi, kutucuklu_sayi, olcek, secim
from .ortak import GUVENLI_Y_ALT_MM, GUVENLI_Y_UST_MM, ICERIK_X0_MM, MM, SayfaBaglami

DESTEKLENEN_TURLER = (
    "kisa_yazi",
    "olcek",
    "acik_uclu",
    "evet_hayir",
    "tek_secim",
    "coklu_secim",
    "kutucuklu_sayi",
)

EK_SORU_DOGRULAYICILAR = {
    "kisa_yazi": kisa_yazi.dogrula,
    "acik_uclu": acik_uclu.dogrula,
    "evet_hayir": secim.dogrula,
    "tek_secim": secim.dogrula,
    "coklu_secim": secim.dogrula,
    "kutucuklu_sayi": kutucuklu_sayi.dogrula,
}

EK_SORU_CIZICILER = {
    "kisa_yazi": kisa_yazi.tek_ciz,
    "acik_uclu": acik_uclu.tek_ciz,
    "evet_hayir": secim.ciz,
    "tek_secim": secim.ciz,
    "coklu_secim": secim.ciz,
    "kutucuklu_sayi": kutucuklu_sayi.ciz,
}

SENTETIK_DOLDURUCULAR = {
    "kisa_yazi": kisa_yazi.sentetik_doldur,
    "olcek": olcek.sentetik_doldur,
    "acik_uclu": acik_uclu.sentetik_doldur,
    "evet_hayir": secim.sentetik_doldur,
    "tek_secim": secim.sentetik_doldur,
    "coklu_secim": secim.sentetik_doldur,
    "kutucuklu_sayi": kutucuklu_sayi.sentetik_doldur,
}


def ek_sorulari_ciz(
    baglam: SayfaBaglami,
    ek_sorular: list[dict],
    bolum_basligi: str = "Ek Sorular",
) -> list[dict]:
    """Tanım JSON içindeki `ek_sorular` listesini ilgili soru türü modülleriyle çizer."""
    if not ek_sorular:
        return []

    baslik_yuk = 6.8
    tahmini_ilk_yuk = 12.0
    y_baslik = baglam.y_cur + 4.4
    if y_baslik + baslik_yuk + tahmini_ilk_yuk > GUVENLI_Y_ALT_MM:
        baglam.yeni_sayfa()
        y_baslik = GUVENLI_Y_UST_MM

    baglam.page.insert_text(
        pymupdf.Point(ICERIK_X0_MM * MM, (y_baslik + 4.0) * MM),
        bolum_basligi,
        fontname="FBold",
        fontsize=9.5,
        color=(0.08, 0.08, 0.08),
    )
    baglam.y_cur = y_baslik + baslik_yuk

    alanlar: list[dict] = []
    for sira_no, soru in enumerate(ek_sorular, start=1):
        tur = str(soru.get("soru_turu") or "")
        cizici = EK_SORU_CIZICILER.get(tur)
        if cizici is None:
            raise ValueError(f"Desteklenmeyen ek soru türü: {tur!r} ({soru.get('alan_kodu')})")
        alanlar.append(cizici(baglam, soru, sira_no))
    return alanlar
