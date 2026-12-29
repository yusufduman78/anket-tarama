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
VARSAYILAN_BASLIK = "Açık Uçlu Sorular"
BASLIK_PUNTO = 9.5
GIZLILIK_NOTU_X_MM = 108.0


def dogrula(soru: dict) -> None:
    """Açık uçlu sorunun metin alanının dolu olduğunu doğrular."""
    metin = str(soru.get("metin") or "").strip()
    if not metin:
        raise ValueError(f"acik_uclu sorusunda metin boş olamaz: {soru.get('alan_kodu')}")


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
    ilk_acik = acik_uclu_sorular[0]
    ilk_a_lines = sarilan_satir_sayisi(
        baglam.reg_font, f"1. {ilk_acik['metin']}", ACIK_SORU_X1_MM - ICERIK_X0_MM, 7.9
    )
    ilk_a_yuk = max(MIN_ACIK_KUTU_YUK_MM, round(ilk_a_lines * 3.6 + 3.0, 2))
    if ilk_a_yuk > max_tek_acik_yuk:
        raise ValueError(
            f"Tek açık uçlu soru bir sayfaya sığmıyor ({ilk_a_yuk} mm): {ilk_acik['alan_kodu']}"
        )

    y_acik_baslik = baglam.y_cur + 4.4

    # Yetim başlık bırakmamak için başlık + ilk kutunun birlikte sığmasını kontrol et
    if y_acik_baslik + baslik_yuk_acik + ilk_a_yuk > GUVENLI_Y_ALT_MM:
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
    for idx, soru in enumerate(acik_uclu_sorular, start=1):
        tam_metin = f"{idx}. {soru['metin']}"
        a_lines = sarilan_satir_sayisi(
            baglam.reg_font, tam_metin, ACIK_SORU_X1_MM - ICERIK_X0_MM, 7.9
        )
        kutu_yuk = max(MIN_ACIK_KUTU_YUK_MM, round(a_lines * 3.6 + 3.0, 2))
        if kutu_yuk > max_tek_acik_yuk:
            raise ValueError(
                f"Tek açık uçlu soru bir sayfaya sığmıyor ({kutu_yuk} mm): {soru['alan_kodu']}"
            )

        if qy + kutu_yuk > GUVENLI_Y_ALT_MM:
            baglam.yeni_sayfa()
            qy = _ciz_acik_baslik(baglam.page, GUVENLI_Y_UST_MM, devam=True)

        baglam.page.insert_textbox(
            rect_mm(ICERIK_X0_MM, qy + 1.5, ACIK_SORU_X1_MM - ICERIK_X0_MM, kutu_yuk - 2.0),
            tam_metin,
            fontname="FReg",
            fontsize=7.9,
            color=(0.08, 0.08, 0.08),
            align=pymupdf.TEXT_ALIGN_LEFT,
        )
        baglam.page.draw_rect(
            rect_mm(ACIK_KUTU_X0_MM, qy, ACIK_KUTU_GEN_MM, kutu_yuk),
            color=(0.40, 0.40, 0.40),
            fill=(1, 1, 1),
            width=0.7,
        )
        acik_kutular.append({
            "alan_kodu": soru["alan_kodu"],
            "soru_turu": TUR_ADI,
            "metin": soru["metin"],
            "secenekler": [],
            "sayfa": baglam.sayfa_no,
            "x_mm": ACIK_KUTU_X0_MM,
            "y_mm": round(qy, 3),
            "w_mm": ACIK_KUTU_GEN_MM,
            "h_mm": kutu_yuk,
        })
        qy += kutu_yuk + ACIK_KUTU_BOSLUK_MM

    baglam.y_cur = qy - ACIK_KUTU_BOSLUK_MM
    return acik_kutular


def tek_ciz(baglam: SayfaBaglami, soru: dict, sira_no: int) -> dict:
    """`ek_sorular` içinde gelen tekil `acik_uclu` sorusunu çizer."""
    dogrula(soru)
    tam_metin = f"{sira_no}. {soru['metin']}"
    a_lines = sarilan_satir_sayisi(baglam.reg_font, tam_metin, ACIK_SORU_X1_MM - ICERIK_X0_MM, 7.9)
    kutu_yuk = max(MIN_ACIK_KUTU_YUK_MM, round(a_lines * 3.6 + 3.0, 2))
    max_tek_acik_yuk = GUVENLI_Y_ALT_MM - GUVENLI_Y_UST_MM
    if kutu_yuk > max_tek_acik_yuk:
        raise ValueError(
            f"Tek açık uçlu soru bir sayfaya sığmıyor ({kutu_yuk} mm): {soru['alan_kodu']}"
        )

    if baglam.y_cur + kutu_yuk > GUVENLI_Y_ALT_MM:
        baglam.yeni_sayfa()

    qy = baglam.y_cur
    baglam.page.insert_textbox(
        rect_mm(ICERIK_X0_MM, qy + 1.5, ACIK_SORU_X1_MM - ICERIK_X0_MM, kutu_yuk - 2.0),
        tam_metin,
        fontname="FReg",
        fontsize=7.9,
        color=(0.08, 0.08, 0.08),
        align=pymupdf.TEXT_ALIGN_LEFT,
    )
    baglam.page.draw_rect(
        rect_mm(ACIK_KUTU_X0_MM, qy, ACIK_KUTU_GEN_MM, kutu_yuk),
        color=(0.40, 0.40, 0.40),
        fill=(1, 1, 1),
        width=0.7,
    )
    baglam.y_cur = qy + kutu_yuk + 3.0
    return {
        "alan_kodu": soru["alan_kodu"],
        "soru_turu": TUR_ADI,
        "metin": soru["metin"],
        "secenekler": [],
        "sayfa": baglam.sayfa_no,
        "x_mm": ACIK_KUTU_X0_MM,
        "y_mm": round(qy, 3),
        "w_mm": ACIK_KUTU_GEN_MM,
        "h_mm": kutu_yuk,
    }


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
