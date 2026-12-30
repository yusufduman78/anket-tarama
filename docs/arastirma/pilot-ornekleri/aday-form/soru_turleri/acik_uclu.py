"""Açık uçlu soru türü modülü (`acik_uclu`)."""

from __future__ import annotations

import pymupdf

from .ortak import (
    GUVENLI_Y_ALT_MM,
    GUVENLI_Y_UST_MM,
    ICERIK_X0_MM,
    ICERIK_X1_MM,
    KALEM_MAVI,
    MM,
    SayfaBaglami,
    rect_mm,
    sarilan_satir_sayisi,
)

TUR_ADI = "acik_uclu"

ACIK_SORU_X1_MM = 80.0
ACIK_KUTU_X0_MM = 83.0
ACIK_KUTU_GEN_MM = ICERIK_X1_MM - ACIK_KUTU_X0_MM  # 111.0 mm
MIN_ACIK_KUTU_YUK_MM = 17.2
ACIK_KUTU_BOSLUK_MM = 2.6
YANIT_SATIR_YUKSEKLIKLERI = {2: MIN_ACIK_KUTU_YUK_MM, 3: 25.0, 5: 35.0, 8: 50.0}
VARSAYILAN_BASLIK = "Açık Uçlu Sorular"
BASLIK_PUNTO = 9.5
GIZLILIK_NOTU_X_MM = 108.0


def yerlesim_sorunlari(soru: dict) -> list[tuple[str, str]]:
    sorunlar = []
    if "yanit_satir_sayisi" in soru:
        satir = soru["yanit_satir_sayisi"]
        if type(satir) is not int or satir not in YANIT_SATIR_YUKSEKLIKLERI:
            sorunlar.append(("yanit_satir_sayisi", "Yanıt için 2, 3, 5 veya 8 satır seçin."))
    if "yanit_tam_genislik" in soru and not isinstance(soru["yanit_tam_genislik"], bool):
        sorunlar.append(("yanit_tam_genislik", "Tam genişlik seçeneği açık veya kapalı olmalı."))
    return sorunlar


def dogrula(soru: dict) -> None:
    """Açık uçlu sorunun metnini ve yanıt yerleşimini doğrular."""
    metin = str(soru.get("metin") or "").strip()
    if not metin:
        raise ValueError(f"acik_uclu sorusunda metin boş olamaz: {soru.get('alan_kodu')}")
    sorunlar = yerlesim_sorunlari(soru)
    if sorunlar:
        raise ValueError(f"{sorunlar[0][1]} Alan: {soru.get('alan_kodu')}")


def _yerlesim(baglam: SayfaBaglami, soru: dict, sira: int) -> tuple[str, float, float, float]:
    dogrula(soru)
    metin = f"{sira}. {soru['metin']}"
    tam_genislik = soru.get("yanit_tam_genislik", False)
    metin_genislik = (ICERIK_X1_MM if tam_genislik else ACIK_SORU_X1_MM) - ICERIK_X0_MM
    satirlar = sarilan_satir_sayisi(baglam.reg_font, metin, metin_genislik, 7.9)
    metin_yuk = round(satirlar * 3.6 + 3.0, 2)
    kutu_yuk = YANIT_SATIR_YUKSEKLIKLERI[soru.get("yanit_satir_sayisi", 2)]
    if not tam_genislik:
        kutu_yuk = max(kutu_yuk, metin_yuk)
    return metin, metin_genislik, metin_yuk if tam_genislik else 0.0, kutu_yuk


def _soru_ciz(baglam: SayfaBaglami, soru: dict, y: float,
              yerlesim: tuple[str, float, float, float]) -> dict:
    metin, metin_genislik, metin_yuk, kutu_yuk = yerlesim
    kutu_x = ICERIK_X0_MM if metin_yuk else ACIK_KUTU_X0_MM
    kutu_genislik = ICERIK_X1_MM - ICERIK_X0_MM if metin_yuk else ACIK_KUTU_GEN_MM
    kutu_y = y + metin_yuk
    baglam.page.insert_textbox(
        rect_mm(ICERIK_X0_MM, y + 1.5, metin_genislik, (metin_yuk or kutu_yuk) - 2.0),
        metin, fontname="FReg", fontsize=7.9, color=(0.08, 0.08, 0.08),
        align=pymupdf.TEXT_ALIGN_LEFT,
    )
    baglam.page.draw_rect(
        rect_mm(kutu_x, kutu_y, kutu_genislik, kutu_yuk),
        color=(0.40, 0.40, 0.40), fill=(1, 1, 1), width=0.7,
    )
    return {
        "alan_kodu": soru["alan_kodu"], "soru_turu": TUR_ADI, "metin": soru["metin"],
        "secenekler": [], "sayfa": baglam.sayfa_no,
        "x_mm": kutu_x, "y_mm": round(kutu_y, 3), "w_mm": kutu_genislik, "h_mm": kutu_yuk,
    }


def acik_uclu_bolumu_ciz(
    baglam: SayfaBaglami,
    acik_uclu_sorular: list[dict],
    gizlilik_notu: str = "",
    bolum_basligi: str = VARSAYILAN_BASLIK,
) -> list[dict]:
    """Açık uçlu soruları bölüm başlığıyla çizer ve v2 geometri kayıtlarını döndürür."""
    acik_kutular: list[dict] = []
    if not acik_uclu_sorular:
        return acik_kutular

    baslik_yuk_acik = 7.0
    max_tek_acik_yuk = GUVENLI_Y_ALT_MM - GUVENLI_Y_UST_MM - baslik_yuk_acik
    yerlesimler = [_yerlesim(baglam, soru, i) for i, soru in enumerate(acik_uclu_sorular, 1)]
    ilk_yuk = sum(yerlesimler[0][2:])

    y_acik_baslik = baglam.y_cur + 4.4

    # Yetim başlık bırakmamak için başlık + ilk kutunun birlikte sığmasını kontrol et
    if y_acik_baslik + baslik_yuk_acik + ilk_yuk > GUVENLI_Y_ALT_MM:
        baglam.yeni_sayfa()
        y_acik_baslik = GUVENLI_Y_UST_MM

    def _ciz_acik_baslik(p: pymupdf.Page, yb: float, devam: bool = False) -> float:
        if bolum_basligi:
            bas = f"{bolum_basligi} (devam)" if devam else bolum_basligi
            p.insert_text(
                pymupdf.Point(ICERIK_X0_MM * MM, (yb + 4.0) * MM),
                bas,
                fontname="FBold",
                fontsize=BASLIK_PUNTO,
                color=(0.08, 0.08, 0.08),
            )
        if gizlilik_notu:
            p.insert_text(
                pymupdf.Point(GIZLILIK_NOTU_X_MM * MM, (yb + 4.0) * MM),
                gizlilik_notu,
                fontname="FReg",
                fontsize=7.3,
                color=(0.40, 0.40, 0.40),
            )
        return yb + baslik_yuk_acik

    qy = _ciz_acik_baslik(baglam.page, y_acik_baslik, devam=False)
    for soru, yerlesim in zip(acik_uclu_sorular, yerlesimler):
        toplam_yuk = sum(yerlesim[2:])
        if toplam_yuk > max_tek_acik_yuk:
            raise ValueError(
                f"Açık uçlu soru ve yanıt kutusu bir sayfaya sığmıyor: {soru['alan_kodu']}"
            )

        if qy + toplam_yuk > GUVENLI_Y_ALT_MM:
            baglam.yeni_sayfa()
            qy = _ciz_acik_baslik(baglam.page, GUVENLI_Y_UST_MM, devam=True)

        acik_kutular.append(_soru_ciz(baglam, soru, qy, yerlesim))
        qy += toplam_yuk + ACIK_KUTU_BOSLUK_MM

    baglam.y_cur = qy - ACIK_KUTU_BOSLUK_MM
    return acik_kutular


def tek_ciz(baglam: SayfaBaglami, soru: dict, sira_no: int) -> dict:
    """`ek_sorular` içinde gelen tekil `acik_uclu` sorusunu çizer."""
    yerlesim = _yerlesim(baglam, soru, sira_no)
    toplam_yuk = sum(yerlesim[2:])
    max_tek_acik_yuk = GUVENLI_Y_ALT_MM - GUVENLI_Y_UST_MM
    if toplam_yuk > max_tek_acik_yuk:
        raise ValueError(
            f"Açık uçlu soru ve yanıt kutusu bir sayfaya sığmıyor: {soru['alan_kodu']}"
        )

    if baglam.y_cur + toplam_yuk > GUVENLI_Y_ALT_MM:
        baglam.yeni_sayfa()

    alan = _soru_ciz(baglam, soru, baglam.y_cur, yerlesim)
    baglam.y_cur += toplam_yuk + 3.0
    return alan


def sentetik_doldur(doc: pymupdf.Document, alan: dict, kayit: dict) -> None:
    """Sentetik açık uçlu yanıtı çok satırlı metin olarak kutu içine basar."""
    if not kayit or not kayit.get("deger"):
        return
    doc[alan["sayfa"] - 1].insert_textbox(
        rect_mm(alan["x_mm"] + 2.5, alan["y_mm"] + 3.0, alan["w_mm"] - 5.0, alan["h_mm"] - 4.0),
        str(kayit["deger"]),
        fontname="FPen",
        fontsize=8.8,
        color=KALEM_MAVI,
        align=pymupdf.TEXT_ALIGN_LEFT,
    )
