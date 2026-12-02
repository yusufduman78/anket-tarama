"""Seçenekli soru türleri modülü (`evet_hayir`, `tek_secim`, `coklu_secim`)."""

from __future__ import annotations

import pymupdf

from .ortak import (
    GUVENLI_Y_ALT_MM,
    GUVENLI_Y_UST_MM,
    ICERIK_GEN_MM,
    ICERIK_X0_MM,
    ICERIK_X1_MM,
    KUTU_BOYUT_MM,
    SayfaBaglami,
    ciz_carpi_mm,
    rect_mm,
    sarilan_satir_sayisi,
    secenek_listesi_normla,
)

TUR_ADLARI = ("evet_hayir", "tek_secim", "coklu_secim")
VARSAYILAN_EVET_HAYIR = ["Evet", "Hayır"]


def _secenekleri_al(soru: dict) -> list[dict[str, str]]:
    tur = str(soru.get("soru_turu") or "")
    ham = soru.get("secenekler")
    if tur == "evet_hayir" and ham is None:
        return secenek_listesi_normla(VARSAYILAN_EVET_HAYIR)
    if not isinstance(ham, list):
        raise ValueError(f"{tur} sorusunda secenekler liste olmalı: {soru.get('alan_kodu')}")
    return secenek_listesi_normla(ham)


def dogrula(soru: dict) -> None:
    """Seçim sorusunun türüne göre seçenek sayısı ve soru metni kurallarını doğrular."""
    tur = str(soru.get("soru_turu") or "")
    if tur not in TUR_ADLARI:
        raise ValueError(f"Desteklenmeyen seçim türü: {tur}")
    metin = str(soru.get("metin") or "").strip()
    if not metin:
        raise ValueError(f"{tur} sorusunda metin boş olamaz: {soru.get('alan_kodu')}")

    secenekler = _secenekleri_al(soru)
    if tur == "evet_hayir":
        if len(secenekler) != 2:
            raise ValueError(
                f"evet_hayir sorusunda tam 2 seçenek olmalı ({len(secenekler)}): {soru.get('alan_kodu')}"
            )
    elif not (2 <= len(secenekler) <= 12):
        raise ValueError(
            f"{tur} sorusunda seçenek sayısı 2..12 aralığında olmalı ({len(secenekler)}): {soru.get('alan_kodu')}"
        )


def _evet_hayir_yatay_ciz(
    baglam: SayfaBaglami,
    soru: dict,
    sira_no: int,
    sec_norm: list[dict[str, str]],
) -> dict:
    metin = str(soru["metin"]).strip()
    baslik = f"{sira_no}. {metin}"
    metin_gen = 110.0
    satir_sayisi = sarilan_satir_sayisi(baglam.bold_font, baslik, metin_gen, 8.0)
    kart_yuk = max(10.0, round(satir_sayisi * 3.8 + 4.4, 2))
    max_kart = GUVENLI_Y_ALT_MM - GUVENLI_Y_UST_MM
    if kart_yuk > max_kart:
        raise ValueError(f"evet_hayir sorusu bir sayfaya sığmıyor ({kart_yuk} mm): {soru['alan_kodu']}")

    if baglam.y_cur + kart_yuk > GUVENLI_Y_ALT_MM:
        baglam.yeni_sayfa()

    y0 = baglam.y_cur
    baglam.page.draw_rect(
        rect_mm(ICERIK_X0_MM, y0, ICERIK_GEN_MM, kart_yuk),
        color=(0.72, 0.72, 0.72),
        fill=(1, 1, 1),
        width=0.55,
    )
    metin_y = y0 + (2.4 if satir_sayisi == 1 else 2.0)
    baglam.page.insert_textbox(
        rect_mm(ICERIK_X0_MM + 2.5, metin_y, metin_gen, kart_yuk - 3.0),
        baslik,
        fontname="FBold",
        fontsize=8.0,
        color=(0.1, 0.1, 0.1),
        align=pymupdf.TEXT_ALIGN_LEFT,
    )

    kutu_xlar = (134.0, 163.0)
    etiket_gen = (21.5, 22.0)
    kutular: list[dict] = []
    ky = round(y0 + (kart_yuk - KUTU_BOYUT_MM) / 2, 3)
    for idx, (kx, egen, sec) in enumerate(zip(kutu_xlar, etiket_gen, sec_norm), start=1):
        baglam.page.draw_rect(
            rect_mm(kx, ky, KUTU_BOYUT_MM, KUTU_BOYUT_MM),
            color=(0.48, 0.48, 0.48),
            fill=(1, 1, 1),
            width=0.65,
        )
        baglam.page.insert_textbox(
            rect_mm(kx + KUTU_BOYUT_MM + 1.5, y0 + (kart_yuk - 4.0) / 2, egen, 4.5),
            sec["etiket"],
            fontname="FReg",
            fontsize=7.8,
            color=(0.12, 0.12, 0.12),
            align=pymupdf.TEXT_ALIGN_LEFT,
        )
        kutular.append({
            "secenek": sec["kod"] if sec["kod"].isdigit() is False else int(sec["kod"]),
            "x_mm": round(kx, 3),
            "y_mm": ky,
            "w_mm": KUTU_BOYUT_MM,
            "h_mm": KUTU_BOYUT_MM,
        })

    baglam.y_cur = round(y0 + kart_yuk + 3.0, 3)
    return {
        "alan_kodu": soru["alan_kodu"],
        "soru_turu": "evet_hayir",
        "metin": metin,
        "secenekler": sec_norm,
        "secim_kurali": "tek",
        "sayfa": baglam.sayfa_no,
        "satir_x0_mm": ICERIK_X0_MM,
        "satir_x1_mm": ICERIK_X1_MM,
        "satir_y0_mm": round(y0, 3),
        "satir_h_mm": kart_yuk,
        "kutular": kutular,
    }


def _izgara_secim_ciz(
    baglam: SayfaBaglami,
    soru: dict,
    sira_no: int,
    sec_norm: list[dict[str, str]],
) -> dict:
    tur = str(soru["soru_turu"])
    metin = str(soru["metin"]).strip()
    baslik = f"{sira_no}. {metin}"
    baslik_gen = ICERIK_GEN_MM - 5.0  # 173.0 mm
    baslik_satir = sarilan_satir_sayisi(baglam.bold_font, baslik, baslik_gen, 8.0)
    baslik_yuk = round(baslik_satir * 3.8 + 2.5, 2)
    not_yuk = 4.2 if tur == "coklu_secim" else 0.0

    sutun_metin_gen = 76.0
    cift_satirlar = [sec_norm[i:i + 2] for i in range(0, len(sec_norm), 2)]
    satir_yukseklikleri: list[float] = []
    for cift in cift_satirlar:
        max_l = max(
            sarilan_satir_sayisi(baglam.reg_font, f"({s['kod']}) {s['etiket']}", sutun_metin_gen, 7.6)
            for s in cift
        )
        satir_yukseklikleri.append(max(8.2, round(max_l * 3.5 + 3.0, 2)))

    kart_yuk = round(2.2 + baslik_yuk + not_yuk + sum(satir_yukseklikleri) + 1.8, 2)
    max_kart = GUVENLI_Y_ALT_MM - GUVENLI_Y_UST_MM
    if kart_yuk > max_kart:
        raise ValueError(f"{tur} sorusu bir sayfaya sığmıyor ({kart_yuk} mm): {soru['alan_kodu']}")

    if baglam.y_cur + kart_yuk > GUVENLI_Y_ALT_MM:
        baglam.yeni_sayfa()

    y0 = baglam.y_cur
    baglam.page.draw_rect(
        rect_mm(ICERIK_X0_MM, y0, ICERIK_GEN_MM, kart_yuk),
        color=(0.72, 0.72, 0.72),
        fill=(1, 1, 1),
        width=0.55,
    )
    baglam.page.insert_textbox(
        rect_mm(ICERIK_X0_MM + 2.5, y0 + 2.0, baslik_gen, baslik_yuk),
        baslik,
        fontname="FBold",
        fontsize=8.0,
        color=(0.1, 0.1, 0.1),
        align=pymupdf.TEXT_ALIGN_LEFT,
    )

    sec_y = y0 + 2.2 + baslik_yuk
    if tur == "coklu_secim":
        baglam.page.insert_textbox(
            rect_mm(ICERIK_X0_MM + 2.5, sec_y - 0.5, baslik_gen, not_yuk),
            "(Birden fazla seçenek işaretlenebilir)",
            fontname="FReg",
            fontsize=7.0,
            color=(0.40, 0.40, 0.40),
            align=pymupdf.TEXT_ALIGN_LEFT,
        )
        sec_y += not_yuk

    col_x = (19.0, 107.0)
    kutular: list[dict] = []
    for cift, rh in zip(cift_satirlar, satir_yukseklikleri):
        for col_idx, sec in enumerate(cift):
            kx = col_x[col_idx]
            ky = round(sec_y + (rh - KUTU_BOYUT_MM) / 2, 3)
            baglam.page.draw_rect(
                rect_mm(kx, ky, KUTU_BOYUT_MM, KUTU_BOYUT_MM),
                color=(0.48, 0.48, 0.48),
                fill=(1, 1, 1),
                width=0.65,
            )
            baglam.page.insert_textbox(
                rect_mm(kx + KUTU_BOYUT_MM + 2.0, sec_y + 1.8, sutun_metin_gen, rh - 1.6),
                f"({sec['kod']}) {sec['etiket']}",
                fontname="FReg",
                fontsize=7.6,
                color=(0.1, 0.1, 0.1),
                align=pymupdf.TEXT_ALIGN_LEFT,
            )
            kutular.append({
                "secenek": int(sec["kod"]) if sec["kod"].isdigit() else sec["kod"],
                "x_mm": round(kx, 3),
                "y_mm": ky,
                "w_mm": KUTU_BOYUT_MM,
                "h_mm": KUTU_BOYUT_MM,
            })
        sec_y += rh

    baglam.y_cur = round(y0 + kart_yuk + 3.0, 3)
    return {
        "alan_kodu": soru["alan_kodu"],
        "soru_turu": tur,
        "metin": metin,
        "secenekler": sec_norm,
        "secim_kurali": "coklu" if tur == "coklu_secim" else "tek",
        "sayfa": baglam.sayfa_no,
        "satir_x0_mm": ICERIK_X0_MM,
        "satir_x1_mm": ICERIK_X1_MM,
        "satir_y0_mm": round(y0, 3),
        "satir_h_mm": kart_yuk,
        "kutular": kutular,
    }


def ciz(baglam: SayfaBaglami, soru: dict, sira_no: int) -> dict:
    """Seçim sorusunu (`evet_hayir`, `tek_secim`, `coklu_secim`) çizer ve geometri döndürür."""
    dogrula(soru)
    tur = str(soru["soru_turu"])
    sec_norm = _secenekleri_al(soru)
    if tur == "evet_hayir" and all(len(s["etiket"]) <= 14 for s in sec_norm):
        return _evet_hayir_yatay_ciz(baglam, soru, sira_no, sec_norm)
    return _izgara_secim_ciz(baglam, soru, sira_no, sec_norm)


def sentetik_doldur(doc: pymupdf.Document, alan: dict, kayit: dict) -> None:
    """Sentetik seçim değerini (`"1"` veya `"1;3;5"`) ilgili kutulara çarpı olarak işler."""
    if not kayit or not kayit.get("deger"):
        return
    secimler = [p.strip() for p in str(kayit["deger"]).split(";") if p.strip()]
    kutu_harita = {str(k["secenek"]): k for k in alan["kutular"]}
    sayfa = doc[alan["sayfa"] - 1]
    for sec in secimler:
        if sec not in kutu_harita:
            raise ValueError(f"{alan['alan_kodu']} içinde geçersiz seçenek kodu: {sec}")
        k = kutu_harita[sec]
        isaret_mm = round(k["w_mm"] * 0.72, 2)
        ciz_carpi_mm(
            sayfa,
            k["x_mm"] + k["w_mm"] / 2,
            k["y_mm"] + k["h_mm"] / 2,
            gen_mm=isaret_mm,
            yuk_mm=isaret_mm,
        )
