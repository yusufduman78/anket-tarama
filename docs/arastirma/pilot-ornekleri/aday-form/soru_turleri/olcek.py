"""Ölçek (Likert) tablosu soru türü modülü (`olcek`)."""

from __future__ import annotations

import pymupdf

from .ortak import (
    GUVENLI_Y_ALT_MM,
    GUVENLI_Y_UST_MM,
    ICERIK_GEN_MM,
    ICERIK_X0_MM,
    ICERIK_X1_MM,
    KUTU_BOYUT_MM,
    MM,
    SayfaBaglami,
    ciz_carpi_mm,
    rect_mm,
    sarilan_satir_sayisi,
    secenek_listesi_normla,
)

TUR_ADI = "olcek"

SORU_SUTUN_GEN_MM = 88.0
SECENEK_BAND_GEN_MM = ICERIK_GEN_MM - SORU_SUTUN_GEN_MM  # 90.0 mm
SECENEK_X0_MM = ICERIK_X0_MM + SORU_SUTUN_GEN_MM        # 104.0 mm
SORU_METIN_GEN_MM = SORU_SUTUN_GEN_MM - 9.2             # 78.8 mm
BASLIK_YUK_MM = 17.0
MIN_SATIR_YUK_MM = 11.6


def ciz_olcek_basligi(
    page: pymupdf.Page,
    y0_mm: float,
    olcek_basligi: str,
    secenekler: list[str],
) -> float:
    """Ölçek başlık bandını çizer ve satırların başlayacağı y konumunu döndürür."""
    sec_sayisi = len(secenekler)
    sutun_gen = SECENEK_BAND_GEN_MM / sec_sayisi
    page.draw_rect(
        rect_mm(ICERIK_X0_MM, y0_mm, ICERIK_GEN_MM, BASLIK_YUK_MM),
        color=None,
        fill=(0.95, 0.96, 0.97),
    )
    page.draw_line(
        pymupdf.Point(SECENEK_X0_MM * MM, (y0_mm + 5.5) * MM),
        pymupdf.Point(ICERIK_X1_MM * MM, (y0_mm + 5.5) * MM),
        color=(0.55, 0.55, 0.55),
        width=0.5,
    )
    page.draw_line(
        pymupdf.Point(ICERIK_X0_MM * MM, (y0_mm + BASLIK_YUK_MM) * MM),
        pymupdf.Point(ICERIK_X1_MM * MM, (y0_mm + BASLIK_YUK_MM) * MM),
        color=(0.45, 0.45, 0.45),
        width=0.7,
    )
    page.insert_textbox(
        rect_mm(ICERIK_X0_MM + 2.0, y0_mm + 6.5, SORU_SUTUN_GEN_MM - 4.0, 9.0),
        "Soru",
        fontname="FBold",
        fontsize=8.5,
        color=(0.1, 0.1, 0.1),
        align=pymupdf.TEXT_ALIGN_LEFT,
    )
    page.insert_textbox(
        rect_mm(SECENEK_X0_MM, y0_mm + 1.0, SECENEK_BAND_GEN_MM, 4.2),
        olcek_basligi,
        fontname="FBold",
        fontsize=8.3,
        color=(0.1, 0.1, 0.1),
        align=pymupdf.TEXT_ALIGN_CENTER,
    )
    etiket_fs = 6.5 if sec_sayisi <= 5 else (5.5 if sec_sayisi <= 7 else 4.8)
    for col, etiket in enumerate(secenekler):
        cx0 = SECENEK_X0_MM + col * sutun_gen
        etiket_goster = etiket.replace(" ", "\n", 1) if (sec_sayisi <= 5 and len(etiket) > 12) else etiket
        page.insert_textbox(
            rect_mm(cx0 + 0.4, y0_mm + 6.2, sutun_gen - 0.8, 10.5),
            f"({col + 1})\n{etiket_goster}",
            fontname="FBold",
            fontsize=etiket_fs,
            color=(0.1, 0.1, 0.1),
            align=pymupdf.TEXT_ALIGN_CENTER,
        )
    return y0_mm + BASLIK_YUK_MM


def kapat_olcek_cercevesi(
    page: pymupdf.Page,
    y_bas_mm: float,
    y_son_mm: float,
    sec_sayisi: int,
) -> None:
    """Ölçek tablosunun dikey sütun çizgilerini ve dış çerçevesini tamamlar."""
    sutun_gen = SECENEK_BAND_GEN_MM / sec_sayisi
    for i in range(sec_sayisi + 1):
        x_mm = SECENEK_X0_MM + i * sutun_gen
        y_top = y_bas_mm if x_mm in (SECENEK_X0_MM, ICERIK_X1_MM) else y_bas_mm + 5.5
        page.draw_line(
            pymupdf.Point(x_mm * MM, y_top * MM),
            pymupdf.Point(x_mm * MM, y_son_mm * MM),
            color=(0.78, 0.78, 0.78),
            width=0.4,
        )
    page.draw_rect(
        rect_mm(ICERIK_X0_MM, y_bas_mm, ICERIK_GEN_MM, y_son_mm - y_bas_mm),
        color=(0.45, 0.45, 0.45),
        fill=None,
        width=0.7,
    )


def olcek_tablosu_ciz(
    baglam: SayfaBaglami,
    olcek_sorulari: list[dict],
    secenekler: list[str],
    olcek_basligi: str,
    y_olcek_bas: float,
) -> tuple[list[dict], float]:
    """Dinamik ölçek tablosunu otomatik sayfalama ile çizer; satırları ve kutu boyutunu döndürür."""
    sec_sayisi = len(secenekler)
    sutun_gen = SECENEK_BAND_GEN_MM / sec_sayisi if sec_sayisi > 0 else SECENEK_BAND_GEN_MM
    kutu_boyut_mm = min(KUTU_BOYUT_MM, round(sutun_gen * 0.52, 2)) if sec_sayisi > 0 else KUTU_BOYUT_MM
    secenek_norm = secenek_listesi_normla(secenekler)

    olcek_sayisi = len(olcek_sorulari)
    if olcek_sayisi < 100:
        no_gen_mm = 6.5
        metin_x_ofset_mm = 7.8
        soru_metin_gen_mm = SORU_METIN_GEN_MM
    else:
        max_no_mm = baglam.bold_font.text_length(f"{olcek_sayisi}.", fontsize=7.7) / MM
        no_gen_mm = max(6.5, round(max_no_mm + 2.2, 2))
        metin_x_ofset_mm = round(1.5 + no_gen_mm + 0.4, 2)
        soru_metin_gen_mm = round(SORU_SUTUN_GEN_MM - metin_x_ofset_mm - 1.4, 2)

    max_tek_satir_yuk = GUVENLI_Y_ALT_MM - GUVENLI_Y_UST_MM - BASLIK_YUK_MM
    olcek_satirlari: list[dict] = []

    if not olcek_sorulari:
        baglam.y_cur = y_olcek_bas
        return olcek_satirlari, kutu_boyut_mm

    # İlk satır mevcut sayfada başlıkla birlikte sığmıyorsa yeni sayfaya geç
    ilk_soru = olcek_sorulari[0]
    ilk_satir_s = sarilan_satir_sayisi(baglam.reg_font, ilk_soru["metin"], soru_metin_gen_mm, 7.7)
    ilk_yuk = max(MIN_SATIR_YUK_MM, round(ilk_satir_s * 3.5 + 4.4, 2))
    if ilk_yuk > max_tek_satir_yuk:
        raise ValueError(f"Tek ölçek sorusu bir sayfaya sığmıyor ({ilk_yuk} mm): {ilk_soru['alan_kodu']}")
    if y_olcek_bas + BASLIK_YUK_MM + ilk_yuk > GUVENLI_Y_ALT_MM:
        baglam.yeni_sayfa()
        y_olcek_bas = GUVENLI_Y_UST_MM

    tablo_y0 = y_olcek_bas
    ry = ciz_olcek_basligi(baglam.page, tablo_y0, olcek_basligi, secenekler)
    satir_sayfadaki = 0

    for q_no, soru in enumerate(olcek_sorulari, start=1):
        metin = soru["metin"]
        n_lines = sarilan_satir_sayisi(baglam.reg_font, metin, soru_metin_gen_mm, 7.7)
        satir_yuk = max(MIN_SATIR_YUK_MM, round(n_lines * 3.5 + 4.4, 2))
        if satir_yuk > max_tek_satir_yuk:
            raise ValueError(f"Tek ölçek sorusu bir sayfaya sığmıyor ({satir_yuk} mm): {soru['alan_kodu']}")

        if ry + satir_yuk > GUVENLI_Y_ALT_MM:
            kapat_olcek_cercevesi(baglam.page, tablo_y0, ry, sec_sayisi)
            baglam.yeni_sayfa()
            tablo_y0 = GUVENLI_Y_UST_MM
            ry = ciz_olcek_basligi(baglam.page, tablo_y0, olcek_basligi, secenekler)
            satir_sayfadaki = 0

        if satir_sayfadaki > 0:
            baglam.page.draw_line(
                pymupdf.Point(ICERIK_X0_MM * MM, ry * MM),
                pymupdf.Point(ICERIK_X1_MM * MM, ry * MM),
                color=(0.80, 0.80, 0.80),
                width=0.4,
            )

        y_metin = ry + (1.8 if n_lines > 1 else 3.6)
        baglam.page.insert_textbox(
            rect_mm(ICERIK_X0_MM + 1.5, y_metin, no_gen_mm, satir_yuk - 2.0),
            f"{q_no}.",
            fontname="FBold",
            fontsize=7.7,
            color=(0.15, 0.15, 0.15),
            align=pymupdf.TEXT_ALIGN_LEFT,
        )
        baglam.page.insert_textbox(
            rect_mm(ICERIK_X0_MM + metin_x_ofset_mm, y_metin, soru_metin_gen_mm, satir_yuk - 2.0),
            metin,
            fontname="FReg",
            fontsize=7.7,
            color=(0.08, 0.08, 0.08),
            align=pymupdf.TEXT_ALIGN_LEFT,
        )

        secenek_kutulari = []
        for col in range(sec_sayisi):
            kx = SECENEK_X0_MM + col * sutun_gen + (sutun_gen - kutu_boyut_mm) / 2
            ky = ry + (satir_yuk - kutu_boyut_mm) / 2
            baglam.page.draw_rect(
                rect_mm(kx, ky, kutu_boyut_mm, kutu_boyut_mm),
                color=(0.48, 0.48, 0.48),
                fill=(1, 1, 1),
                width=0.65,
            )
            secenek_kutulari.append({
                "secenek": col + 1,
                "x_mm": round(kx, 3),
                "y_mm": round(ky, 3),
                "w_mm": kutu_boyut_mm,
                "h_mm": kutu_boyut_mm,
            })

        olcek_sayisi_satir = {
            "alan_kodu": soru["alan_kodu"],
            "soru_turu": TUR_ADI,
            "metin": metin,
            "secenekler": [dict(s) for s in secenek_norm],
            "sayfa": baglam.sayfa_no,
            "satir_y0_mm": round(ry, 3),
            "satir_h_mm": satir_yuk,
            "kutular": secenek_kutulari,
        }
        olcek_satirlari.append(olcek_sayisi_satir)
        ry += satir_yuk
        satir_sayfadaki += 1

    kapat_olcek_cercevesi(baglam.page, tablo_y0, ry, sec_sayisi)
    baglam.y_cur = ry
    return olcek_satirlari, kutu_boyut_mm


def sentetik_doldur(doc: pymupdf.Document, alan: dict, kayit: dict) -> None:
    """Sentetik ölçek yanıtını ilgili seçenek kutularına mavi çarpı olarak işler."""
    if not kayit or not kayit.get("deger"):
        return
    secimler = [int(x) for x in str(kayit["deger"]).split(";")]
    sayfa = doc[alan["sayfa"] - 1]
    for s in secimler:
        k = alan["kutular"][s - 1]
        isaret_mm = round(k["w_mm"] * 0.72, 2)
        ciz_carpi_mm(
            sayfa,
            k["x_mm"] + k["w_mm"] / 2,
            k["y_mm"] + k["h_mm"] / 2,
            gen_mm=isaret_mm,
            yuk_mm=isaret_mm,
        )
