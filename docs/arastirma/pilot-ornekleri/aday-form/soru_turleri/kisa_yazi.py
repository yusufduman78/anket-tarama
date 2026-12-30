"""Kısa yazı soru türü modülü (`kisa_yazi`): üst bilgi ızgarası ve tekil kısa alan."""

from __future__ import annotations

import pymupdf

from .ortak import (
    GUVENLI_Y_ALT_MM,
    GUVENLI_Y_UST_MM,
    ICERIK_GEN_MM,
    ICERIK_X0_MM,
    KALEM_MAVI,
    KUTU_BOYUT_MM,
    MM,
    SayfaBaglami,
    rect_mm,
    sarilan_satir_sayisi,
    secenek_listesi_normla,
)

TUR_ADI = "kisa_yazi"

UST_KUTU_GEN_MM = 85.0
UST_KUTU_YUK_MM = 10.5
UST_SUTUN_X_MM = (16.0, 109.0)
UST_SATIR_ADIM_MM = 16.5
# Üst bilgi ızgarasında kutucuklu (OMR) tek seçim: kutu + etiket arasındaki ve seçenekler arasındaki boşluk
UST_SECIM_IC_PAY_MM = 3.0
UST_SECIM_ETIKET_PAY_MM = 1.6
UST_SECIM_ARALIK_MM = 5.0
UST_SECIM_TURLERI = ("tek_secim",)
UST_SECIM_EN_COK = 4


def ust_secim_mi(ua: dict) -> bool:
    """Üst bilgi ızgarasındaki alan el yazısı yerine kutucuklu tek seçim mi?"""
    return str(ua.get("soru_turu") or "") in UST_SECIM_TURLERI


def dogrula(soru: dict) -> None:
    """Kısa yazı sorusunun zorunlu metin/etiket alanını doğrular."""
    metin = str(soru.get("metin") or soru.get("etiket") or "").strip()
    if not metin:
        raise ValueError(f"kisa_yazi sorusunda metin/etiket boş olamaz: {soru.get('alan_kodu')}")


def ust_secim_dogrula(ua: dict) -> None:
    """Üst bilgi ızgarasına konacak kutucuklu tek seçimin etiket ve seçeneklerini doğrular."""
    etiket = str(ua.get("etiket") or ua.get("metin") or "").strip()
    if not etiket:
        raise ValueError(f"Üst bilgi seçiminde etiket boş olamaz: {ua.get('alan_kodu')}")
    ham = ua.get("secenekler")
    if not isinstance(ham, list) or not (2 <= len(ham) <= UST_SECIM_EN_COK):
        raise ValueError(f"Üst bilgi seçiminde 2..{UST_SECIM_EN_COK} seçenek olmalı: {ua.get('alan_kodu')}")


def ust_secim_sigar_mi(font: pymupdf.Font, secenekler: list) -> bool:
    """Seçenekler tek satırda hücreye sığıyor mu? `_ust_secim_ciz` ile aynı ölçü."""
    etiketler = [s["etiket"] for s in secenek_listesi_normla(secenekler)]
    genislik = UST_SECIM_IC_PAY_MM + UST_SECIM_ARALIK_MM * (len(etiketler) - 1) + sum(
        KUTU_BOYUT_MM + UST_SECIM_ETIKET_PAY_MM + font.text_length(e, fontsize=8.0) / MM for e in etiketler
    )
    return genislik <= UST_KUTU_GEN_MM - 1.0


def _ust_secim_ciz(baglam: SayfaBaglami, ua: dict, kx: float, ky: float, etiket: str) -> dict:
    """Üst bilgi hücresine (85 x 10,5 mm) yan yana kutucuklu seçenekler çizer; `tek_secim` kaydı döndürür."""
    ust_secim_dogrula(ua)
    sec_norm = secenek_listesi_normla(ua["secenekler"])
    baglam.page.draw_rect(
        rect_mm(kx, ky, UST_KUTU_GEN_MM, UST_KUTU_YUK_MM),
        color=(0.40, 0.40, 0.40),
        fill=(1, 1, 1),
        width=0.7,
    )
    kutu_y = round(ky + (UST_KUTU_YUK_MM - KUTU_BOYUT_MM) / 2, 3)
    x = kx + UST_SECIM_IC_PAY_MM
    kutular: list[dict] = []
    for sec in sec_norm:
        baglam.page.draw_rect(
            rect_mm(x, kutu_y, KUTU_BOYUT_MM, KUTU_BOYUT_MM),
            color=(0.48, 0.48, 0.48),
            fill=(1, 1, 1),
            width=0.65,
        )
        etiket_x = x + KUTU_BOYUT_MM + UST_SECIM_ETIKET_PAY_MM
        baglam.page.insert_text(
            pymupdf.Point(etiket_x * MM, (kutu_y + KUTU_BOYUT_MM / 2 + 1.2) * MM),
            sec["etiket"],
            fontname="FReg",
            fontsize=8.0,
            color=(0.12, 0.12, 0.12),
        )
        kutular.append({
            "secenek": int(sec["kod"]) if sec["kod"].isdigit() else sec["kod"],
            "x_mm": round(x, 3),
            "y_mm": kutu_y,
            "w_mm": KUTU_BOYUT_MM,
            "h_mm": KUTU_BOYUT_MM,
        })
        etiket_mm = baglam.reg_font.text_length(sec["etiket"], fontsize=8.0) / MM
        x = etiket_x + etiket_mm + UST_SECIM_ARALIK_MM
    if x - UST_SECIM_ARALIK_MM > kx + UST_KUTU_GEN_MM - 1.0:
        raise ValueError(f"Üst bilgi seçimi hücreye sığmıyor: {ua['alan_kodu']}")
    return {
        "alan_kodu": ua["alan_kodu"],
        "soru_turu": "tek_secim",
        "etiket": etiket,
        "metin": etiket,
        "secenekler": sec_norm,
        "secim_kurali": "tek",
        "sayfa": baglam.sayfa_no,
        "satir_x0_mm": kx,
        "satir_x1_mm": round(kx + UST_KUTU_GEN_MM, 3),
        "satir_y0_mm": round(ky, 3),
        "satir_h_mm": UST_KUTU_YUK_MM,
        "kutular": kutular,
    }


def ust_alanlari_ciz(
    baglam: SayfaBaglami,
    ust_alanlar: list[dict],
    y_ust_bas: float,
    ust_secimler: list[dict] | None = None,
) -> list[dict]:
    """İki sütunlu dinamik üst bilgi kutularını çizer ve v2 geometri kayıtlarını döndürür.

    `soru_turu: "tek_secim"` olan üst alanlar (ör. Cinsiyet) aynı hücreye kutucuklu seçenek olarak
    çizilir; kayıtları el yazısı alanlarından ayrı tutulsun diye `ust_secimler` listesine eklenir
    (geometride `alanlar` grubuna gider ve okuyucuda OMR ile okunur).
    """
    y_ust = y_ust_bas
    y_cur = y_ust_bas - 3.5
    ust_kutular: list[dict] = []

    for idx, ua in enumerate(ust_alanlar):
        sutun_i = idx % 2
        if idx > 0 and sutun_i == 0:
            y_ust += UST_SATIR_ADIM_MM
        if sutun_i == 0 and y_ust + UST_KUTU_YUK_MM > GUVENLI_Y_ALT_MM:
            baglam.yeni_sayfa()
            y_ust = GUVENLI_Y_UST_MM + 4.0

        kx = UST_SUTUN_X_MM[sutun_i]
        ky = y_ust
        etiket = str(ua.get("etiket") or ua.get("metin") or "").rstrip(":")
        baglam.page.insert_text(
            pymupdf.Point(kx * MM, (ky - 1.2) * MM),
            f"{etiket}:",
            fontname="FBold",
            fontsize=8.0,
            color=(0.1, 0.1, 0.1),
        )
        if ust_secim_mi(ua):
            if ust_secimler is None:
                raise ValueError(f"Üst bilgi seçimi için ust_secimler listesi verilmedi: {ua['alan_kodu']}")
            ust_secimler.append(_ust_secim_ciz(baglam, ua, kx, ky, etiket))
            y_cur = ky + UST_KUTU_YUK_MM
            continue
        baglam.page.draw_rect(
            rect_mm(kx, ky, UST_KUTU_GEN_MM, UST_KUTU_YUK_MM),
            color=(0.40, 0.40, 0.40),
            fill=(1, 1, 1),
            width=0.7,
        )
        ust_kutular.append({
            "alan_kodu": ua["alan_kodu"],
            "soru_turu": TUR_ADI,
            "etiket": etiket,
            "metin": etiket,
            "secenekler": [],
            "sayfa": baglam.sayfa_no,
            "x_mm": kx,
            "y_mm": round(ky, 3),
            "w_mm": UST_KUTU_GEN_MM,
            "h_mm": UST_KUTU_YUK_MM,
        })
        y_cur = ky + UST_KUTU_YUK_MM

    baglam.y_cur = y_cur
    return ust_kutular


def tek_ciz(baglam: SayfaBaglami, soru: dict, sira_no: int) -> dict:
    """`ek_sorular` içinde gelen tekil `kisa_yazi` sorusunu tam genişlikte kutu olarak çizer."""
    dogrula(soru)
    etiket = str(soru.get("metin") or soru.get("etiket") or "").strip()
    baslik = f"{sira_no}. {etiket}"
    baslik_satir = sarilan_satir_sayisi(baglam.bold_font, baslik, ICERIK_GEN_MM, 8.0)
    baslik_yuk = round(baslik_satir * 3.8 + 1.4, 2)
    toplam_yuk = baslik_yuk + UST_KUTU_YUK_MM

    if baglam.y_cur + toplam_yuk > GUVENLI_Y_ALT_MM:
        baglam.yeni_sayfa()

    y0 = baglam.y_cur
    baglam.page.insert_textbox(
        rect_mm(ICERIK_X0_MM, y0, ICERIK_GEN_MM, baslik_yuk),
        baslik,
        fontname="FBold",
        fontsize=8.0,
        color=(0.1, 0.1, 0.1),
        align=pymupdf.TEXT_ALIGN_LEFT,
    )
    kutu_y = round(y0 + baslik_yuk, 3)
    baglam.page.draw_rect(
        rect_mm(ICERIK_X0_MM, kutu_y, ICERIK_GEN_MM, UST_KUTU_YUK_MM),
        color=(0.40, 0.40, 0.40),
        fill=(1, 1, 1),
        width=0.7,
    )
    baglam.y_cur = kutu_y + UST_KUTU_YUK_MM + 3.0
    return {
        "alan_kodu": soru["alan_kodu"],
        "soru_turu": TUR_ADI,
        "etiket": etiket,
        "metin": etiket,
        "secenekler": [],
        "sayfa": baglam.sayfa_no,
        "x_mm": ICERIK_X0_MM,
        "y_mm": kutu_y,
        "w_mm": ICERIK_GEN_MM,
        "h_mm": UST_KUTU_YUK_MM,
    }


def sentetik_doldur(doc: pymupdf.Document, alan: dict, kayit: dict) -> None:
    """Sentetik kısa yazı değerini alan kutusunun içine mavi el yazısı benzeri metin olarak basar."""
    if not kayit or not kayit.get("deger"):
        return
    doc[alan["sayfa"] - 1].insert_text(
        pymupdf.Point((alan["x_mm"] + 2.5) * MM, (alan["y_mm"] + 6.8) * MM),
        str(kayit["deger"]),
        fontname="FPen",
        fontsize=9.5,
        color=KALEM_MAVI,
    )
