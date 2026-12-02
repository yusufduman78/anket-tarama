"""Kutucuklu sayı (çok haneli 0-9 rakam ızgarası) soru türü modülü (`kutucuklu_sayi`)."""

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
)

TUR_ADI = "kutucuklu_sayi"

HANE_ETIKET_GEN_MM = 30.0
RAKAM_X0_MM = ICERIK_X0_MM + HANE_ETIKET_GEN_MM   # 46.0 mm
RAKAM_BAND_GEN_MM = ICERIK_X1_MM - RAKAM_X0_MM     # 148.0 mm
BASLIK_BAND_H_MM = 6.0
HANE_SATIR_H_MM = 8.4


def dogrula(soru: dict) -> None:
    """Kutucuklu sayı sorusunun hane sayısı, etiketler ve soru metnini doğrular."""
    metin = str(soru.get("metin") or "").strip()
    if not metin:
        raise ValueError(f"kutucuklu_sayi sorusunda metin boş olamaz: {soru.get('alan_kodu')}")

    hane_sayisi = int(soru.get("hane_sayisi", 2))
    if not (1 <= hane_sayisi <= 8):
        raise ValueError(
            f"kutucuklu_sayi hane_sayisi 1..8 aralığında olmalı ({hane_sayisi}): {soru.get('alan_kodu')}"
        )

    etiketler = soru.get("hane_etiketleri")
    if etiketler is not None and (not isinstance(etiketler, list) or len(etiketler) != hane_sayisi):
        raise ValueError(
            f"hane_etiketleri uzunluğu hane_sayisi ({hane_sayisi}) ile eşleşmeli: {soru.get('alan_kodu')}"
        )


def ciz(baglam: SayfaBaglami, soru: dict, sira_no: int) -> dict:
    """Çok haneli 0-9 kutucuklu sayı ızgarasını çizer ve v2 geometri döndürür."""
    dogrula(soru)
    metin = str(soru["metin"]).strip()
    hane_sayisi = int(soru.get("hane_sayisi", 2))
    etiketler = list(
        soru.get("hane_etiketleri") or [f"Hane {i}" for i in range(1, hane_sayisi + 1)]
    )

    baslik = f"{sira_no}. {metin}"
    baslik_gen = ICERIK_GEN_MM - 5.0
    baslik_satir = sarilan_satir_sayisi(baglam.bold_font, baslik, baslik_gen, 8.0)
    ust_yuk = round(baslik_satir * 3.8 + 3.2, 2)
    kart_yuk = round(ust_yuk + BASLIK_BAND_H_MM + hane_sayisi * HANE_SATIR_H_MM, 2)

    max_kart = GUVENLI_Y_ALT_MM - GUVENLI_Y_UST_MM
    if kart_yuk > max_kart:
        raise ValueError(
            f"kutucuklu_sayi sorusu bir sayfaya sığmıyor ({kart_yuk} mm): {soru['alan_kodu']}"
        )

    if baglam.y_cur + kart_yuk > GUVENLI_Y_ALT_MM:
        baglam.yeni_sayfa()

    y0 = baglam.y_cur
    band_y = y0 + ust_yuk
    tablo_son_y = y0 + kart_yuk

    # Soru başlığı + gri rakam başlık bandı
    baglam.page.insert_textbox(
        rect_mm(ICERIK_X0_MM + 2.5, y0 + 2.0, baslik_gen, ust_yuk - 1.5),
        baslik,
        fontname="FBold",
        fontsize=8.0,
        color=(0.1, 0.1, 0.1),
        align=pymupdf.TEXT_ALIGN_LEFT,
    )
    baglam.page.draw_rect(
        rect_mm(ICERIK_X0_MM, band_y, ICERIK_GEN_MM, BASLIK_BAND_H_MM),
        color=None,
        fill=(0.95, 0.96, 0.97),
    )
    baglam.page.draw_line(
        pymupdf.Point(ICERIK_X0_MM * MM, band_y * MM),
        pymupdf.Point(ICERIK_X1_MM * MM, band_y * MM),
        color=(0.55, 0.55, 0.55),
        width=0.5,
    )
    baglam.page.draw_line(
        pymupdf.Point(ICERIK_X0_MM * MM, (band_y + BASLIK_BAND_H_MM) * MM),
        pymupdf.Point(ICERIK_X1_MM * MM, (band_y + BASLIK_BAND_H_MM) * MM),
        color=(0.45, 0.45, 0.45),
        width=0.65,
    )
    baglam.page.insert_textbox(
        rect_mm(ICERIK_X0_MM + 2.0, band_y + 1.4, HANE_ETIKET_GEN_MM - 4.0, 4.0),
        "Hane",
        fontname="FBold",
        fontsize=7.6,
        color=(0.15, 0.15, 0.15),
        align=pymupdf.TEXT_ALIGN_LEFT,
    )

    sutun_gen = RAKAM_BAND_GEN_MM / 10.0
    for r in range(10):
        cx0 = RAKAM_X0_MM + r * sutun_gen
        baglam.page.insert_textbox(
            rect_mm(cx0, band_y + 1.4, sutun_gen, 4.0),
            str(r),
            fontname="FBold",
            fontsize=7.6,
            color=(0.1, 0.1, 0.1),
            align=pymupdf.TEXT_ALIGN_CENTER,
        )

    haneler: list[dict] = []
    duz_kutular: list[dict] = []
    ry = band_y + BASLIK_BAND_H_MM
    for h_idx, h_etiket in enumerate(etiketler, start=1):
        if h_idx > 1:
            baglam.page.draw_line(
                pymupdf.Point(ICERIK_X0_MM * MM, ry * MM),
                pymupdf.Point(ICERIK_X1_MM * MM, ry * MM),
                color=(0.80, 0.80, 0.80),
                width=0.4,
            )
        baglam.page.insert_textbox(
            rect_mm(ICERIK_X0_MM + 2.0, ry + 2.2, HANE_ETIKET_GEN_MM - 4.0, 4.6),
            str(h_etiket),
            fontname="FReg",
            fontsize=7.6,
            color=(0.15, 0.15, 0.15),
            align=pymupdf.TEXT_ALIGN_LEFT,
        )
        hane_kutulari: list[dict] = []
        ky = round(ry + (HANE_SATIR_H_MM - KUTU_BOYUT_MM) / 2, 3)
        for r in range(10):
            kx = round(RAKAM_X0_MM + r * sutun_gen + (sutun_gen - KUTU_BOYUT_MM) / 2, 3)
            baglam.page.draw_rect(
                rect_mm(kx, ky, KUTU_BOYUT_MM, KUTU_BOYUT_MM),
                color=(0.48, 0.48, 0.48),
                fill=(1, 1, 1),
                width=0.65,
            )
            hane_kutulari.append({
                "secenek": r,
                "x_mm": kx,
                "y_mm": ky,
                "w_mm": KUTU_BOYUT_MM,
                "h_mm": KUTU_BOYUT_MM,
            })
            duz_kutular.append({
                "hane": h_idx,
                "secenek": f"h{h_idx}_{r}",
                "rakam": r,
                "x_mm": kx,
                "y_mm": ky,
                "w_mm": KUTU_BOYUT_MM,
                "h_mm": KUTU_BOYUT_MM,
            })
        haneler.append({
            "hane": h_idx,
            "etiket": str(h_etiket),
            "kutular": hane_kutulari,
        })
        ry += HANE_SATIR_H_MM

    # Dikey sütun çizgileri ve dış çerçeve
    for r in range(11):
        vx = RAKAM_X0_MM + r * sutun_gen
        baglam.page.draw_line(
            pymupdf.Point(vx * MM, band_y * MM),
            pymupdf.Point(vx * MM, tablo_son_y * MM),
            color=(0.78, 0.78, 0.78),
            width=0.4,
        )
    baglam.page.draw_rect(
        rect_mm(ICERIK_X0_MM, y0, ICERIK_GEN_MM, kart_yuk),
        color=(0.55, 0.55, 0.55),
        fill=None,
        width=0.65,
    )

    baglam.y_cur = round(tablo_son_y + 3.0, 3)
    return {
        "alan_kodu": soru["alan_kodu"],
        "soru_turu": TUR_ADI,
        "metin": metin,
        "secenekler": [{"kod": str(r), "etiket": str(r)} for r in range(10)],
        "hane_sayisi": hane_sayisi,
        "sayfa": baglam.sayfa_no,
        "satir_x0_mm": ICERIK_X0_MM,
        "satir_x1_mm": ICERIK_X1_MM,
        "satir_y0_mm": round(y0, 3),
        "satir_h_mm": kart_yuk,
        "haneler": haneler,
        "kutular": duz_kutular,
    }


def sentetik_doldur(doc: pymupdf.Document, alan: dict, kayit: dict) -> None:
    """Sentetik sayı dizesini (örn. `"06"`, `"2025"`) hane kutularına çarpı olarak basar."""
    if not kayit or kayit.get("deger") in (None, ""):
        return
    deger = str(kayit["deger"]).strip()
    haneler = alan.get("haneler", [])
    if len(deger) != len(haneler) or not deger.isdigit():
        raise ValueError(
            f"{alan['alan_kodu']} için {len(haneler)} haneli sayısal değer bekleniyor: {deger!r}"
        )
    sayfa = doc[alan["sayfa"] - 1]
    for hane, ch in zip(haneler, deger):
        k = hane["kutular"][int(ch)]
        isaret_mm = round(k["w_mm"] * 0.72, 2)
        ciz_carpi_mm(
            sayfa,
            k["x_mm"] + k["w_mm"] / 2,
            k["y_mm"] + k["h_mm"] / 2,
            gen_mm=isaret_mm,
            yuk_mm=isaret_mm,
        )
