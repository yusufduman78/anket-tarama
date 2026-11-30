"""Issue #16 için dinamik anket şablonu üretici servisi (tanim.json -> PDF + geometri.json)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import pymupdf

KOK = Path(__file__).resolve().parents[4]
if str(KOK) not in sys.path:
    sys.path.insert(0, str(KOK))

from prototip.olcek import okuyucu

MM = 72.0 / 25.4
A4_W_MM = 210.0
A4_H_MM = 297.0
A4_W_PT = A4_W_MM * MM
A4_H_PT = A4_H_MM * MM

# Köşe hizalama işaretleri (4.5 mm siyah kare, merkezi kenarlardan 12 mm içeride)
KOSE_BOYUT_MM = 4.5
KOSE_KENAR_MM = 12.0
KOSE_MERKEZLERI_MM = [
    (KOSE_KENAR_MM, KOSE_KENAR_MM),
    (A4_W_MM - KOSE_KENAR_MM, KOSE_KENAR_MM),
    (A4_W_MM - KOSE_KENAR_MM, A4_H_MM - KOSE_KENAR_MM),
    (KOSE_KENAR_MM, A4_H_MM - KOSE_KENAR_MM),
]

# 16 bitlik üst optik ikili kod şeridi: [1, 1] + 6-bit sablon_kodu + 6-bit sayfa_no + 1-bit parite + [0]
BIT_X0_MM = 118.0
BIT_Y0_MM = 10.4
BIT_BOYUT_MM = 3.2
BIT_ADIM_MM = 4.2
SABLON_KODU_BIT = 6
MAX_SABLON_KODU = (1 << SABLON_KODU_BIT) - 1  # 63
SAYFA_NO_BIT = 6
MAX_SAYFA_NO = (1 << SAYFA_NO_BIT) - 1  # 63
BIT_SAYISI = 2 + SABLON_KODU_BIT + SAYFA_NO_BIT + 2  # 16

# Sayfa içi güvenli içerik sınırları (köşe kareleri çevresinde >= 5 mm beyaz koruma alanı)
ICERIK_X0_MM = 16.0
ICERIK_X1_MM = 194.0
ICERIK_GEN_MM = ICERIK_X1_MM - ICERIK_X0_MM  # 178.0 mm
GUVENLI_Y_UST_MM = 20.0
GUVENLI_Y_ALT_MM = 276.0

# Üst bilgi alanları (2 sütunlu dinamik ızgara)
UST_KUTU_GEN_MM = 85.0
UST_KUTU_YUK_MM = 10.5
UST_SUTUN_X_MM = (16.0, 109.0)
UST_SATIR_ADIM_MM = 16.5

# Ölçek tablosu yerleşimi
SORU_SUTUN_GEN_MM = 88.0
SECENEK_BAND_GEN_MM = ICERIK_GEN_MM - SORU_SUTUN_GEN_MM  # 90.0 mm
SECENEK_X0_MM = ICERIK_X0_MM + SORU_SUTUN_GEN_MM        # 104.0 mm
SORU_METIN_GEN_MM = SORU_SUTUN_GEN_MM - 9.2             # 78.8 mm
BASLIK_YUK_MM = 17.0
MIN_SATIR_YUK_MM = 11.6
KUTU_BOYUT_MM = 5.0

# Açık uçlu sorular yerleşimi
ACIK_SORU_X1_MM = 80.0
ACIK_KUTU_X0_MM = 83.0
ACIK_KUTU_GEN_MM = ICERIK_X1_MM - ACIK_KUTU_X0_MM       # 111.0 mm
MIN_ACIK_KUTU_YUK_MM = 17.2
ACIK_KUTU_BOSLUK_MM = 2.6

# Stres testi tanımları (mevcut-form-zor.pdf ve aday-form-zor.pdf arasında birebir aynı mm)
INCE_TIKLER = [
    ("OLCEK_05", 3, "kısa soru / dar Fikrim yok sütunu"),
    ("OLCEK_06", 5, "4 satırlık uzun soru / geniş sütun"),
    ("OLCEK_18", 3, "kısa soru / dar Fikrim yok sütunu"),
    ("OLCEK_21", 1, "3 satırlık uzun soru / sol sütun"),
]
KAYIK_CARPILAR = [
    ("OLCEK_08", 3, +3.5, 0.0, "dar sütundan sağa (+3.5 mm) kayma"),
    ("OLCEK_10", 3, -3.5, 0.0, "dar sütundan sola (-3.5 mm) kayma"),
    ("OLCEK_12", 2, 0.0, +2.4, "satır içinde aşağı (+2.4 mm) kayma"),
    ("OLCEK_20", 3, +3.5, 0.0, "dar sütundan sağa (+3.5 mm) kayma"),
]


def _yazi_tipi_bul() -> tuple[str, str]:
    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    adaylar = [
        # Windows TrueType yazı tipleri (Türkçe tam karakter desteği)
        (str(win_fonts / "arial.ttf"), str(win_fonts / "arialbd.ttf")),
        (str(win_fonts / "segoeui.ttf"), str(win_fonts / "segoeuib.ttf")),
        (str(win_fonts / "calibri.ttf"), str(win_fonts / "calibrib.ttf")),
        (str(win_fonts / "times.ttf"), str(win_fonts / "timesbd.ttf")),
        # macOS TrueType yazı tipleri
        (
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ),
        # Linux TrueType yazı tipleri
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ),
        (
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ),
    ]
    for reg, bold in adaylar:
        if Path(reg).exists() and Path(bold).exists():
            return reg, bold
    raise FileNotFoundError(
        "Türkçe destekli TrueType yazı tipi bulunamadı (Windows/macOS/Linux aday yolları denendi)."
    )


def _rect_mm(x_mm: float, y_mm: float, w_mm: float, h_mm: float) -> pymupdf.Rect:
    return pymupdf.Rect(x_mm * MM, y_mm * MM, (x_mm + w_mm) * MM, (y_mm + h_mm) * MM)


def _sarilan_satir_sayisi(font: pymupdf.Font, metin: str, genislik_mm: float, fontsize: float) -> int:
    """Metnin verilen mm genişliğinde kaç satıra sığacağını gerçek yazı tipi ölçümüyle hesapla."""
    max_pt = genislik_mm * MM
    paragraflar = metin.splitlines() or [""]
    toplam_satir = 0
    for paragraf in paragraflar:
        kelimeler = paragraf.split()
        if not kelimeler:
            toplam_satir += 1
            continue
        satirlar = 1
        mevcut = ""
        for kelime in kelimeler:
            kelime_pt = font.text_length(kelime, fontsize=fontsize)
            if kelime_pt > max_pt:
                if mevcut:
                    satirlar += 1
                    mevcut = ""
                satirlar += max(1, math.ceil(kelime_pt / max_pt))
                continue
            if not mevcut:
                mevcut = kelime
                continue
            aday = f"{mevcut} {kelime}"
            if font.text_length(aday, fontsize=fontsize) <= max_pt:
                mevcut = aday
            else:
                satirlar += 1
                mevcut = kelime
        toplam_satir += satirlar
    return max(1, toplam_satir)


def optik_bitler_uret(sablon_kodu: int, sayfa_no: int) -> list[int]:
    """16 bitlik şablon+sayfa optik kodu: [1,1] + 6-bit sablon + 6-bit sayfa + parite + [0]."""
    if not (1 <= sablon_kodu <= MAX_SABLON_KODU):
        raise ValueError(f"sablon_kodu 1..{MAX_SABLON_KODU} aralığında olmalı: {sablon_kodu}")
    if not (1 <= sayfa_no <= MAX_SAYFA_NO):
        raise ValueError(f"sayfa_no 1..{MAX_SAYFA_NO} aralığında olmalı: {sayfa_no}")
    s_bits = [(sablon_kodu >> i) & 1 for i in range(SABLON_KODU_BIT - 1, -1, -1)]
    p_bits = [(sayfa_no >> i) & 1 for i in range(SAYFA_NO_BIT - 1, -1, -1)]
    veri = s_bits + p_bits
    parite = sum(veri) % 2
    return [1, 1] + veri + [parite, 0]


def _tanimi_dogrula(tanim: dict) -> tuple[int, list[dict], list[str], list[dict], list[dict]]:
    """Bildirimsel anket tanımını üretmeden önce sınır ve benzersizlik açısından doğrula."""
    sablon_kodu = int(tanim.get("sablon_kodu", 1))
    if not (1 <= sablon_kodu <= MAX_SABLON_KODU):
        raise ValueError(f"sablon_kodu 1..{MAX_SABLON_KODU} aralığında olmalı: {sablon_kodu}")

    ust_alanlar = list(tanim.get("ust_alanlar", []))
    olcek_sorulari = list(tanim.get("olcek_sorulari", []))
    acik_uclu_sorular = list(tanim.get("acik_uclu_sorular", []))
    secenekler = list(tanim.get("olcek_secenekleri", []))

    if olcek_sorulari and not (2 <= len(secenekler) <= 12):
        raise ValueError(f"olcek_secenekleri sayısı 2..12 aralığında olmalı: {len(secenekler)}")

    gorulen: set[str] = set()
    yinelenenler: list[str] = []
    for bolum in (ust_alanlar, olcek_sorulari, acik_uclu_sorular):
        for oge in bolum:
            kod = oge.get("alan_kodu")
            if not kod or not isinstance(kod, str):
                raise ValueError(f"Geçersiz veya eksik alan_kodu: {oge}")
            if kod in gorulen:
                yinelenenler.append(kod)
            gorulen.add(kod)
    if yinelenenler:
        raise ValueError(f"Yinelenen alan_kodu değerleri bulundu: {', '.join(yinelenenler)}")

    return sablon_kodu, ust_alanlar, secenekler, olcek_sorulari, acik_uclu_sorular


def _ciz_kose_ve_ust_alt(
    page: pymupdf.Page,
    sablon_surumu: str,
    sablon_kodu: int,
    sayfa_no: int,
    toplam_sayfa: int,
    bold_font: pymupdf.Font | None = None,
) -> list[int]:
    # 4 köşe hizalama karesi
    for cx, cy in KOSE_MERKEZLERI_MM:
        r = _rect_mm(cx - KOSE_BOYUT_MM / 2, cy - KOSE_BOYUT_MM / 2, KOSE_BOYUT_MM, KOSE_BOYUT_MM)
        page.draw_rect(r, color=None, fill=(0, 0, 0))

    # Sol üst: şablon ve sayfa etiketi (optik kod şeridine yaklaşmasın)
    ust_etiket = f"Şablon: {sablon_surumu}  |  Sayfa {sayfa_no} / {toplam_sayfa}"
    etiket_fs = 8.0
    if bold_font is not None and bold_font.text_length(ust_etiket, fontsize=etiket_fs) > 92.0 * MM:
        etiket_fs = 6.8
    page.insert_text(
        pymupdf.Point(22.0 * MM, 13.0 * MM),
        ust_etiket,
        fontname="FBold",
        fontsize=etiket_fs,
        color=(0.15, 0.15, 0.15),
    )

    # Sağ üst: 16 bitlik yüksek kontrastlı optik ikili kod
    bitler = optik_bitler_uret(sablon_kodu, sayfa_no)
    for i, bit in enumerate(bitler):
        bx = BIT_X0_MM + i * BIT_ADIM_MM
        r = _rect_mm(bx, BIT_Y0_MM, BIT_BOYUT_MM, BIT_BOYUT_MM)
        if bit == 1:
            page.draw_rect(r, color=(0, 0, 0), fill=(0, 0, 0), width=0.45)
        else:
            page.draw_rect(r, color=(0.72, 0.72, 0.72), fill=(1, 1, 1), width=0.40)

    # Alt bilgi ve isteğe bağlı nüsha kodu alanı
    page.insert_text(
        pymupdf.Point(22.0 * MM, 286.2 * MM),
        f"Anket Tarama · Aday Baskı Düzeni ({sablon_surumu})",
        fontname="FReg",
        fontsize=7.2,
        color=(0.35, 0.35, 0.35),
    )
    page.insert_text(
        pymupdf.Point(132.0 * MM, 286.2 * MM),
        "Nüsha Kodu (isteğe bağlı):",
        fontname="FReg",
        fontsize=7.2,
        color=(0.35, 0.35, 0.35),
    )
    page.draw_rect(
        _rect_mm(163.0, 282.5, 25.0, 5.2),
        color=(0.55, 0.55, 0.55),
        fill=(1, 1, 1),
        width=0.5,
    )
    return bitler


def _yeni_sayfa_ac(doc: pymupdf.Document, reg_font: str, bold_font: str) -> pymupdf.Page:
    p = doc.new_page(width=A4_W_PT, height=A4_H_PT)
    p.insert_font(fontname="FReg", fontfile=reg_font)
    p.insert_font(fontname="FBold", fontfile=bold_font)
    return p


def _ciz_olcek_basligi(
    page: pymupdf.Page,
    y0_mm: float,
    olcek_basligi: str,
    secenekler: list[str],
) -> float:
    """Ölçek başlık bandını çiz ve satırların başlayacağı y konumunu döndür."""
    sec_sayisi = len(secenekler)
    sutun_gen = SECENEK_BAND_GEN_MM / sec_sayisi
    page.draw_rect(
        _rect_mm(ICERIK_X0_MM, y0_mm, ICERIK_GEN_MM, BASLIK_YUK_MM),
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
        _rect_mm(ICERIK_X0_MM + 2.0, y0_mm + 6.5, SORU_SUTUN_GEN_MM - 4.0, 9.0),
        "Soru",
        fontname="FBold",
        fontsize=8.5,
        color=(0.1, 0.1, 0.1),
        align=pymupdf.TEXT_ALIGN_LEFT,
    )
    page.insert_textbox(
        _rect_mm(SECENEK_X0_MM, y0_mm + 1.0, SECENEK_BAND_GEN_MM, 4.2),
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
            _rect_mm(cx0 + 0.4, y0_mm + 6.2, sutun_gen - 0.8, 10.5),
            f"({col + 1})\n{etiket_goster}",
            fontname="FBold",
            fontsize=etiket_fs,
            color=(0.1, 0.1, 0.1),
            align=pymupdf.TEXT_ALIGN_CENTER,
        )
    return y0_mm + BASLIK_YUK_MM


def _kapat_olcek_cercevesi(
    page: pymupdf.Page,
    y_bas_mm: float,
    y_son_mm: float,
    sec_sayisi: int,
) -> None:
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
        _rect_mm(ICERIK_X0_MM, y_bas_mm, ICERIK_GEN_MM, y_son_mm - y_bas_mm),
        color=(0.45, 0.45, 0.45),
        fill=None,
        width=0.7,
    )


def sablon_uret(tanim: dict, hedef_pdf: Path, geometri_json: Path) -> dict:
    """Bildirimsel anket tanımından baskıya hazır PDF ve makinece okunabilir geometri üret.

    Sorular, seçenekler ve soru uzunlukları değiştiğinde dinamik satır yüksekliği ve
    otomatik sayfalama ile taşma olmadan yeni sayfalar ve güncel geometri sözleşmesi üretir.
    """
    sablon_kodu, ust_alanlar, secenekler, olcek_sorulari, acik_uclu_sorular = _tanimi_dogrula(tanim)

    reg_font_path, bold_font_path = _yazi_tipi_bul()
    reg_font = pymupdf.Font(fontfile=reg_font_path)
    bold_font = pymupdf.Font(fontfile=bold_font_path)

    sablon_surumu = str(tanim["sablon_surumu"])
    sec_sayisi = len(secenekler)
    sutun_gen = SECENEK_BAND_GEN_MM / sec_sayisi if sec_sayisi > 0 else SECENEK_BAND_GEN_MM
    kutu_boyut_mm = min(KUTU_BOYUT_MM, round(sutun_gen * 0.52, 2)) if sec_sayisi > 0 else KUTU_BOYUT_MM

    # 3+ basamaklı soru numaraları (100., 1000.) için numara sütunu genişliğini dinamik ayarla
    olcek_sayisi = len(olcek_sorulari)
    if olcek_sayisi < 100:
        no_gen_mm = 6.5
        metin_x_ofset_mm = 7.8
        soru_metin_gen_mm = SORU_METIN_GEN_MM
    else:
        max_no_mm = bold_font.text_length(f"{olcek_sayisi}.", fontsize=7.7) / MM
        no_gen_mm = max(6.5, round(max_no_mm + 2.2, 2))
        metin_x_ofset_mm = round(1.5 + no_gen_mm + 0.4, 2)
        soru_metin_gen_mm = round(SORU_SUTUN_GEN_MM - metin_x_ofset_mm - 1.4, 2)

    doc = pymupdf.open()
    page = _yeni_sayfa_ac(doc, reg_font_path, bold_font_path)
    sayfa_no = 1

    # --- Sayfa 1 Başlık ve Yönerge ---
    baslik_satir = _sarilan_satir_sayisi(bold_font, tanim["baslik"], ICERIK_GEN_MM, 12.5)
    baslik_yuk = max(6.5, round(baslik_satir * 5.2 + 1.3, 2))
    page.insert_textbox(
        _rect_mm(ICERIK_X0_MM, 20.5, ICERIK_GEN_MM, baslik_yuk),
        tanim["baslik"],
        fontname="FBold",
        fontsize=12.5,
        color=(0.05, 0.05, 0.05),
        align=pymupdf.TEXT_ALIGN_CENTER,
    )
    yonerge_y = 20.5 + baslik_yuk + 1.0
    yonerge_satir = _sarilan_satir_sayisi(reg_font, tanim["yonerge"], 134.0, 8.0)
    yonerge_yuk = max(9.0, round(yonerge_satir * 3.8 + 1.4, 2))
    page.insert_textbox(
        _rect_mm(ICERIK_X0_MM, yonerge_y, 134.0, yonerge_yuk),
        tanim["yonerge"],
        fontname="FReg",
        fontsize=8.0,
        color=(0.15, 0.15, 0.15),
        align=pymupdf.TEXT_ALIGN_LEFT,
    )
    ornek_y = yonerge_y - 0.2
    page.draw_rect(_rect_mm(154.0, ornek_y, 40.0, 8.2), color=(0.78, 0.78, 0.78), fill=(0.97, 0.97, 0.98), width=0.5)
    page.draw_rect(_rect_mm(157.0, ornek_y + 2.0, 4.2, 4.2), color=(0.45, 0.45, 0.45), fill=(1, 1, 1), width=0.6)
    page.draw_line(pymupdf.Point(157.8 * MM, (ornek_y + 2.8) * MM), pymupdf.Point(160.4 * MM, (ornek_y + 5.4) * MM), color=(0.05, 0.25, 0.55), width=1.1)
    page.draw_line(pymupdf.Point(160.4 * MM, (ornek_y + 2.8) * MM), pymupdf.Point(157.8 * MM, (ornek_y + 5.4) * MM), color=(0.05, 0.25, 0.55), width=1.1)
    page.insert_text(pymupdf.Point(163.0 * MM, (ornek_y + 5.0) * MM), "Örnek işaretleme", fontname="FBold", fontsize=7.3, color=(0.2, 0.2, 0.2))

    # --- Dinamik Üst Bilgi Kutuları (2 sütunlu çok sayfalı ızgara) ---
    y_ust_bas = max(44.0, round(yonerge_y + max(yonerge_yuk, 9.0) + 7.0, 2))
    y_ust = y_ust_bas
    y_cur = y_ust_bas - 3.5
    ust_kutular = []
    for idx, ua in enumerate(ust_alanlar):
        sutun_i = idx % 2
        if idx > 0 and sutun_i == 0:
            y_ust += UST_SATIR_ADIM_MM
        if sutun_i == 0 and y_ust + UST_KUTU_YUK_MM > GUVENLI_Y_ALT_MM:
            page = _yeni_sayfa_ac(doc, reg_font_path, bold_font_path)
            sayfa_no += 1
            y_ust = GUVENLI_Y_UST_MM + 4.0
        kx = UST_SUTUN_X_MM[sutun_i]
        ky = y_ust
        etiket = ua["etiket"].rstrip(":")
        page.insert_text(
            pymupdf.Point(kx * MM, (ky - 1.2) * MM),
            f"{etiket}:",
            fontname="FBold",
            fontsize=8.0,
            color=(0.1, 0.1, 0.1),
        )
        page.draw_rect(
            _rect_mm(kx, ky, UST_KUTU_GEN_MM, UST_KUTU_YUK_MM),
            color=(0.40, 0.40, 0.40),
            fill=(1, 1, 1),
            width=0.7,
        )
        ust_kutular.append({
            "alan_kodu": ua["alan_kodu"],
            "etiket": etiket,
            "sayfa": sayfa_no,
            "x_mm": kx,
            "y_mm": round(ky, 3),
            "w_mm": UST_KUTU_GEN_MM,
            "h_mm": UST_KUTU_YUK_MM,
        })
        y_cur = ky + UST_KUTU_YUK_MM

    # 4 üst alanla Sayfa 1'de ölçek tablosunun tam y=75.0 mm'de başlamasını koru
    y_olcek_bas = 75.0 if len(ust_alanlar) == 4 and sayfa_no == 1 and y_ust_bas == 44.0 else y_cur + 4.5

    # --- Dinamik Ölçek Tablosu ve Otomatik Sayfalama ---
    max_tek_satir_yuk = GUVENLI_Y_ALT_MM - GUVENLI_Y_UST_MM - BASLIK_YUK_MM
    olcek_satirlari = []
    if olcek_sorulari:
        # İlk satır sığmıyorsa yeni sayfaya geç
        ilk_soru = olcek_sorulari[0]
        ilk_satir_s = _sarilan_satir_sayisi(reg_font, ilk_soru["metin"], soru_metin_gen_mm, 7.7)
        ilk_yuk = max(MIN_SATIR_YUK_MM, round(ilk_satir_s * 3.5 + 4.4, 2))
        if ilk_yuk > max_tek_satir_yuk:
            raise ValueError(f"Tek ölçek sorusu bir sayfaya sığmıyor ({ilk_yuk} mm): {ilk_soru['alan_kodu']}")
        if y_olcek_bas + BASLIK_YUK_MM + ilk_yuk > GUVENLI_Y_ALT_MM:
            page = _yeni_sayfa_ac(doc, reg_font_path, bold_font_path)
            sayfa_no += 1
            y_olcek_bas = GUVENLI_Y_UST_MM

        tablo_y0 = y_olcek_bas
        ry = _ciz_olcek_basligi(page, tablo_y0, tanim["olcek_basligi"], secenekler)
        satir_sayfadaki = 0

        for q_no, soru in enumerate(olcek_sorulari, start=1):
            metin = soru["metin"]
            n_lines = _sarilan_satir_sayisi(reg_font, metin, soru_metin_gen_mm, 7.7)
            satir_yuk = max(MIN_SATIR_YUK_MM, round(n_lines * 3.5 + 4.4, 2))
            if satir_yuk > max_tek_satir_yuk:
                raise ValueError(f"Tek ölçek sorusu bir sayfaya sığmıyor ({satir_yuk} mm): {soru['alan_kodu']}")

            if ry + satir_yuk > GUVENLI_Y_ALT_MM:
                _kapat_olcek_cercevesi(page, tablo_y0, ry, sec_sayisi)
                page = _yeni_sayfa_ac(doc, reg_font_path, bold_font_path)
                sayfa_no += 1
                tablo_y0 = GUVENLI_Y_UST_MM
                ry = _ciz_olcek_basligi(page, tablo_y0, tanim["olcek_basligi"], secenekler)
                satir_sayfadaki = 0

            if satir_sayfadaki > 0:
                page.draw_line(
                    pymupdf.Point(ICERIK_X0_MM * MM, ry * MM),
                    pymupdf.Point(ICERIK_X1_MM * MM, ry * MM),
                    color=(0.80, 0.80, 0.80),
                    width=0.4,
                )

            y_metin = ry + (1.8 if n_lines > 1 else 3.6)
            page.insert_textbox(
                _rect_mm(ICERIK_X0_MM + 1.5, y_metin, no_gen_mm, satir_yuk - 2.0),
                f"{q_no}.",
                fontname="FBold",
                fontsize=7.7,
                color=(0.15, 0.15, 0.15),
                align=pymupdf.TEXT_ALIGN_LEFT,
            )
            page.insert_textbox(
                _rect_mm(ICERIK_X0_MM + metin_x_ofset_mm, y_metin, soru_metin_gen_mm, satir_yuk - 2.0),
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
                page.draw_rect(
                    _rect_mm(kx, ky, kutu_boyut_mm, kutu_boyut_mm),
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

            olcek_satirlari.append({
                "alan_kodu": soru["alan_kodu"],
                "sayfa": sayfa_no,
                "satir_y0_mm": round(ry, 3),
                "satir_h_mm": satir_yuk,
                "kutular": secenek_kutulari,
            })
            ry += satir_yuk
            satir_sayfadaki += 1

        _kapat_olcek_cercevesi(page, tablo_y0, ry, sec_sayisi)
        y_cur = ry
    else:
        y_cur = y_olcek_bas

    # --- Dinamik Açık Uçlu Sorular ve Otomatik Sayfalama ---
    acik_kutular = []
    if acik_uclu_sorular:
        baslik_yuk_acik = 7.0
        max_tek_acik_yuk = GUVENLI_Y_ALT_MM - GUVENLI_Y_UST_MM - baslik_yuk_acik
        ilk_acik = acik_uclu_sorular[0]
        ilk_a_lines = _sarilan_satir_sayisi(reg_font, f"1. {ilk_acik['metin']}", ACIK_SORU_X1_MM - ICERIK_X0_MM, 7.9)
        ilk_a_yuk = max(MIN_ACIK_KUTU_YUK_MM, round(ilk_a_lines * 3.6 + 3.0, 2))
        if ilk_a_yuk > max_tek_acik_yuk:
            raise ValueError(f"Tek açık uçlu soru bir sayfaya sığmıyor ({ilk_a_yuk} mm): {ilk_acik['alan_kodu']}")
        y_acik_baslik = y_cur + 4.4

        # Yetim başlık bırakmamak için başlık + ilk kutunun birlikte sığmasını kontrol et
        if y_acik_baslik + baslik_yuk_acik + ilk_a_yuk > GUVENLI_Y_ALT_MM:
            page = _yeni_sayfa_ac(doc, reg_font_path, bold_font_path)
            sayfa_no += 1
            y_acik_baslik = GUVENLI_Y_UST_MM

        gizlilik_notu = str(tanim.get("acik_uclu_gizlilik_notu", ""))

        def _ciz_acik_baslik(p: pymupdf.Page, yb: float, devam: bool = False) -> float:
            bas = "Açık Uçlu Sorular (devam)" if devam else "Açık Uçlu Sorular"
            p.insert_text(
                pymupdf.Point(ICERIK_X0_MM * MM, (yb + 4.0) * MM),
                bas,
                fontname="FBold",
                fontsize=9.5,
                color=(0.08, 0.08, 0.08),
            )
            if gizlilik_notu:
                p.insert_text(
                    pymupdf.Point(108.0 * MM, (yb + 4.0) * MM),
                    gizlilik_notu,
                    fontname="FReg",
                    fontsize=7.3,
                    color=(0.40, 0.40, 0.40),
                )
            return yb + baslik_yuk_acik

        qy = _ciz_acik_baslik(page, y_acik_baslik, devam=False)
        for idx, soru in enumerate(acik_uclu_sorular, start=1):
            tam_metin = f"{idx}. {soru['metin']}"
            a_lines = _sarilan_satir_sayisi(reg_font, tam_metin, ACIK_SORU_X1_MM - ICERIK_X0_MM, 7.9)
            kutu_yuk = max(MIN_ACIK_KUTU_YUK_MM, round(a_lines * 3.6 + 3.0, 2))
            if kutu_yuk > max_tek_acik_yuk:
                raise ValueError(f"Tek açık uçlu soru bir sayfaya sığmıyor ({kutu_yuk} mm): {soru['alan_kodu']}")

            if qy + kutu_yuk > GUVENLI_Y_ALT_MM:
                page = _yeni_sayfa_ac(doc, reg_font_path, bold_font_path)
                sayfa_no += 1
                qy = _ciz_acik_baslik(page, GUVENLI_Y_UST_MM, devam=True)

            page.insert_textbox(
                _rect_mm(ICERIK_X0_MM, qy + 1.5, ACIK_SORU_X1_MM - ICERIK_X0_MM, kutu_yuk - 2.0),
                tam_metin,
                fontname="FReg",
                fontsize=7.9,
                color=(0.08, 0.08, 0.08),
                align=pymupdf.TEXT_ALIGN_LEFT,
            )
            page.draw_rect(
                _rect_mm(ACIK_KUTU_X0_MM, qy, ACIK_KUTU_GEN_MM, kutu_yuk),
                color=(0.40, 0.40, 0.40),
                fill=(1, 1, 1),
                width=0.7,
            )
            acik_kutular.append({
                "alan_kodu": soru["alan_kodu"],
                "sayfa": sayfa_no,
                "x_mm": ACIK_KUTU_X0_MM,
                "y_mm": round(qy, 3),
                "w_mm": ACIK_KUTU_GEN_MM,
                "h_mm": kutu_yuk,
            })
            qy += kutu_yuk + ACIK_KUTU_BOSLUK_MM

    # --- İkinci Geçiş: Her Sayfaya Köşe İşaretleri, 16-Bit Optik Kod ve Alt Bilgi Bas ---
    toplam_sayfa = len(doc)
    if toplam_sayfa > MAX_SAYFA_NO:
        raise ValueError(f"Üretilen sayfa sayısı {MAX_SAYFA_NO} sınırını aştı: {toplam_sayfa}")
    sayfa_bitleri = {}
    for s_no, p in enumerate(doc, start=1):
        sayfa_bitleri[str(s_no)] = _ciz_kose_ve_ust_alt(
            p, sablon_surumu, sablon_kodu, s_no, toplam_sayfa, bold_font=bold_font
        )

    hedef_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.set_metadata({
        "title": f"{tanim['baslik']} — Aday Baskı Düzeni ({sablon_surumu})",
        "subject": "Issue #16 dinamik makine okuma şablonu",
    })
    doc.subset_fonts()
    doc.save(hedef_pdf, garbage=4, deflate=True)
    doc.close()

    kanonik = json.dumps(tanim, ensure_ascii=False, sort_keys=True).encode("utf-8")
    tanim_ozeti = hashlib.sha256(kanonik).hexdigest()[:12]

    geometri = {
        "sablon_surumu": sablon_surumu,
        "sablon_kodu": sablon_kodu,
        "tanim_ozeti": tanim_ozeti,
        "toplam_sayfa": toplam_sayfa,
        "olcek_secenek_sayisi": sec_sayisi,
        "olcek_kutu_boyut_mm": kutu_boyut_mm,
        "sayfa_boyutu_mm": {"w": A4_W_MM, "h": A4_H_MM},
        "guvenli_icerik_y_mm": {"ust": GUVENLI_Y_UST_MM, "alt": GUVENLI_Y_ALT_MM},
        "kose_isaretleri": {
            "boyut_mm": KOSE_BOYUT_MM,
            "merkezler_mm": [
                {"ad": ad, "x_mm": cx, "y_mm": cy}
                for ad, (cx, cy) in zip(["sol_ust", "sag_ust", "sag_alt", "sol_alt"], KOSE_MERKEZLERI_MM)
            ],
        },
        "optik_kod": {
            "x0_mm": BIT_X0_MM,
            "y0_mm": BIT_Y0_MM,
            "boyut_mm": BIT_BOYUT_MM,
            "adim_mm": BIT_ADIM_MM,
            "bit_sayisi": BIT_SAYISI,
            "baslangic_bitler": [1, 1],
            "bitis_bitler": [0],
            "sablon_kodu_bit_sayisi": SABLON_KODU_BIT,
            "sayfa_bit_sayisi": SAYFA_NO_BIT,
            "max_sablon_kodu": MAX_SABLON_KODU,
            "max_sayfa": MAX_SAYFA_NO,
            "sayfalar": sayfa_bitleri,
        },
        "ust_alanlar": ust_kutular,
        "olcek_satirlari": olcek_satirlari,
        "acik_uclu_alanlar": acik_kutular,
    }
    geometri_json.parent.mkdir(parents=True, exist_ok=True)
    geometri_json.write_text(json.dumps(geometri, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return geometri


def _ciz_carpi_mm(
    page: pymupdf.Page,
    cx_mm: float,
    cy_mm: float,
    gen_mm: float = 3.6,
    yuk_mm: float = 3.6,
    renk: tuple[float, float, float] = (0.08, 0.24, 0.56),
    kalinlik_mm: float = 0.65,
) -> None:
    hx, hy = gen_mm / 2, yuk_mm / 2
    w_pt = kalinlik_mm * MM
    page.draw_line(
        pymupdf.Point((cx_mm - hx) * MM, (cy_mm - hy) * MM),
        pymupdf.Point((cx_mm + hx) * MM, (cy_mm + hy) * MM),
        color=renk,
        width=w_pt,
    )
    page.draw_line(
        pymupdf.Point((cx_mm + hx) * MM, (cy_mm - hy) * MM),
        pymupdf.Point((cx_mm - hx) * MM, (cy_mm + hy) * MM),
        color=renk,
        width=w_pt,
    )


def _ciz_tik_mm(
    page: pymupdf.Page,
    cx_mm: float,
    cy_mm: float,
    gen_mm: float = 3.5,
    yuk_mm: float = 3.5,
    renk: tuple[float, float, float] = (95 / 255.0, 95 / 255.0, 95 / 255.0),
    kalinlik_mm: float = 0.42,
) -> None:
    w_pt = kalinlik_mm * MM
    p_sol = pymupdf.Point((cx_mm - gen_mm * 0.45) * MM, (cy_mm + yuk_mm * 0.05) * MM)
    p_dip = pymupdf.Point((cx_mm - gen_mm * 0.08) * MM, (cy_mm + yuk_mm * 0.42) * MM)
    p_sag = pymupdf.Point((cx_mm + gen_mm * 0.48) * MM, (cy_mm - yuk_mm * 0.44) * MM)
    page.draw_line(p_sol, p_dip, color=renk, width=w_pt)
    page.draw_line(p_dip, p_sag, color=renk, width=w_pt)


def formu_sentetik_doldur(doc: pymupdf.Document, geometri: dict, referans: dict) -> None:
    """Boş aday PDF'yi verilen geometri haritası ve sentetik referans sözlüğüyle doldur."""
    reg_font, _ = _yazi_tipi_bul()
    for p in doc:
        p.insert_font(fontname="FPen", fontfile=reg_font)

    mavi = (0.09, 0.26, 0.56)
    for ua in geometri["ust_alanlar"]:
        kayit = referans.get(ua["alan_kodu"])
        if not kayit or not kayit.get("deger"):
            continue
        doc[ua["sayfa"] - 1].insert_text(
            pymupdf.Point((ua["x_mm"] + 2.5) * MM, (ua["y_mm"] + 6.8) * MM),
            str(kayit["deger"]),
            fontname="FPen",
            fontsize=9.5,
            color=mavi,
        )

    for sr in geometri["olcek_satirlari"]:
        kayit = referans.get(sr["alan_kodu"])
        if not kayit or not kayit.get("deger"):
            continue
        secimler = [int(x) for x in str(kayit["deger"]).split(";")]
        sayfa = doc[sr["sayfa"] - 1]
        for s in secimler:
            k = sr["kutular"][s - 1]
            isaret_mm = round(k["w_mm"] * 0.72, 2)
            _ciz_carpi_mm(
                sayfa,
                k["x_mm"] + k["w_mm"] / 2,
                k["y_mm"] + k["h_mm"] / 2,
                gen_mm=isaret_mm,
                yuk_mm=isaret_mm,
            )

    for aa in geometri["acik_uclu_alanlar"]:
        kayit = referans.get(aa["alan_kodu"])
        if not kayit or not kayit.get("deger"):
            continue
        doc[aa["sayfa"] - 1].insert_textbox(
            _rect_mm(aa["x_mm"] + 2.5, aa["y_mm"] + 3.0, aa["w_mm"] - 5.0, aa["h_mm"] - 4.0),
            str(kayit["deger"]),
            fontname="FPen",
            fontsize=8.8,
            color=mavi,
            align=pymupdf.TEXT_ALIGN_LEFT,
        )


def _raster_kopya(kaynak_pdf: Path, hedef_pdf: Path, dpi: int = 150) -> None:
    """Kaynak çözünürlüğünü mevcut temiz.pdf (150 dpi) ile eşitleyen raster ara kopya üret."""
    with pymupdf.open(kaynak_pdf) as src, pymupdf.open() as dst:
        for sayfa in src:
            pix = sayfa.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
            yeni = dst.new_page(width=sayfa.rect.width, height=sayfa.rect.height)
            yeni.insert_image(yeni.rect, stream=pix.tobytes("png"))
        dst.set_metadata({"title": f"{kaynak_pdf.stem} ({dpi} dpi kontrol)"})
        dst.save(hedef_pdf, garbage=4, deflate=True)


def _mevcut_form_hucre_merkezleri(temiz_pdf: Path) -> dict[str, list[tuple[int, float, float]]]:
    """temiz.pdf içindeki her sorunun 5 hücresinin fiziksel mm merkezini döndür."""
    goruntuler = okuyucu.pdf_sayfalari(str(temiz_pdf))
    merkezler: dict[str, list[tuple[int, float, float]]] = {}
    q_idx = 0
    for s_idx, gri in enumerate(goruntuler):
        gh, gw = gri.shape
        sy = okuyucu.sayfa_yapisi(s_idx, gri)
        for y0, y1 in sy.satirlar:
            q_idx += 1
            kod = f"OLCEK_{q_idx:02d}"
            cy_mm = ((y0 + y1) / 2.0) * A4_H_MM / gh
            merkezler[kod] = [
                (s_idx, ((x0 + x1) / 2.0) * A4_W_MM / gw, cy_mm)
                for x0, x1 in sy.sutunlar
            ]
    return merkezler


def stres_ciftleri_uret(
    bos_aday_pdf: Path,
    geometri: dict,
    referans: dict,
    temiz_pdf: Path,
    cikti_dir: Path,
) -> Path:
    """Mevcut ve aday forma birebir aynı fiziksel mm boyutlarında zor işaretler ekle."""
    aday_doc = pymupdf.open(bos_aday_pdf)
    formu_sentetik_doldur(aday_doc, geometri, referans)
    aday_harita = {s["alan_kodu"]: s for s in geometri["olcek_satirlari"]}

    for kod, sec, _ in INCE_TIKLER:
        sr = aday_harita[kod]
        k = sr["kutular"][sec - 1]
        _ciz_tik_mm(aday_doc[sr["sayfa"] - 1], k["x_mm"] + k["w_mm"] / 2, k["y_mm"] + k["h_mm"] / 2)

    for kod, sec, dx, dy, _ in KAYIK_CARPILAR:
        sr = aday_harita[kod]
        k = sr["kutular"][sec - 1]
        _ciz_carpi_mm(
            aday_doc[sr["sayfa"] - 1],
            k["x_mm"] + k["w_mm"] / 2 + dx,
            k["y_mm"] + k["h_mm"] / 2 + dy,
            gen_mm=7.5,
            yuk_mm=5.5,
            renk=(0.08, 0.16, 0.42),
            kalinlik_mm=0.70,
        )
    aday_zor_pdf = cikti_dir / "aday-form-zor.pdf"
    aday_doc.subset_fonts()
    aday_doc.save(aday_zor_pdf, garbage=4, deflate=True)
    aday_doc.close()

    mevcut_merkez = _mevcut_form_hucre_merkezleri(temiz_pdf)
    mevcut_doc = pymupdf.open(temiz_pdf)
    for kod, sec, _ in INCE_TIKLER:
        s_idx, cx_mm, cy_mm = mevcut_merkez[kod][sec - 1]
        _ciz_tik_mm(mevcut_doc[s_idx], cx_mm, cy_mm)

    for kod, sec, dx, dy, _ in KAYIK_CARPILAR:
        s_idx, cx_mm, cy_mm = mevcut_merkez[kod][sec - 1]
        _ciz_carpi_mm(
            mevcut_doc[s_idx],
            cx_mm + dx,
            cy_mm + dy,
            gen_mm=7.5,
            yuk_mm=5.5,
            renk=(0.08, 0.16, 0.42),
            kalinlik_mm=0.70,
        )
    tmp_vec = cikti_dir / "_tmp_mevcut_zor_vec.pdf"
    mevcut_doc.save(tmp_vec)
    mevcut_doc.close()
    mevcut_zor_pdf = cikti_dir / "mevcut-form-zor.pdf"
    _raster_kopya(tmp_vec, mevcut_zor_pdf, dpi=150)
    tmp_vec.unlink()

    zor_beklenen = json.loads(json.dumps(referans))
    zor_aciklama = {}
    for kod, sec, acik in INCE_TIKLER:
        zor_beklenen[kod] = {"durum": "tek seçim", "deger": str(sec)}
        zor_aciklama[kod] = {"tur": "ince_tik", "aciklama": acik}
    for kod, sec, dx, dy, acik in KAYIK_CARPILAR:
        zor_beklenen[kod] = {"durum": "tek seçim", "deger": str(sec)}
        zor_aciklama[kod] = {"tur": "kayik_carpi", "dx_mm": dx, "dy_mm": dy, "aciklama": acik}

    zor_json = cikti_dir / "zor-beklenen.json"
    zor_json.write_text(
        json.dumps({"referans": zor_beklenen, "zorluklar": zor_aciklama}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return zor_json


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    aday_dir = Path(__file__).resolve().parent
    pilot_dir = KOK / "docs/arastirma/pilot-ornekleri"

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tanim", type=Path, default=None, help="Özel anket tanım JSON dosyası")
    parser.add_argument("--cikti-pdf", type=Path, default=None, help="Üretilecek PDF yolu")
    parser.add_argument("--cikti-geometri", type=Path, default=None, help="Üretilecek geometri JSON yolu")
    args = parser.parse_args()

    if args.tanim is not None:
        tanim = json.loads(args.tanim.read_text(encoding="utf-8"))
        hedef_pdf = args.cikti_pdf or args.tanim.with_suffix(".pdf")
        hedef_geo = args.cikti_geometri or args.tanim.with_name(f"{args.tanim.stem}-geometri.json")
        geo = sablon_uret(tanim, hedef_pdf, hedef_geo)
        print(f"Üretildi ({geo['toplam_sayfa']} sayfa): {hedef_pdf} & {hedef_geo}")
        return

    tanim = json.loads((aday_dir / "aday-form-tanim.json").read_text(encoding="utf-8"))
    bos_pdf = aday_dir / "aday-form-bos.pdf"
    geo_json = aday_dir / "aday-form-geometri.json"
    geometri = sablon_uret(tanim, bos_pdf, geo_json)

    beklenen_veri = json.loads((pilot_dir / "beklenen.json").read_text(encoding="utf-8"))
    pilot_a = beklenen_veri["referans_formlar"]["PILOT-A"]

    sentetik_pdf = aday_dir / "aday-form-sentetik.pdf"
    sdoc = pymupdf.open(bos_pdf)
    formu_sentetik_doldur(sdoc, geometri, pilot_a)
    sdoc.subset_fonts()
    sdoc.save(sentetik_pdf, garbage=4, deflate=True)
    sdoc.close()

    sentetik_150_pdf = aday_dir / "aday-form-sentetik-150dpi.pdf"
    _raster_kopya(sentetik_pdf, sentetik_150_pdf, dpi=150)

    stres_ciftleri_uret(bos_pdf, geometri, pilot_a, pilot_dir / "temiz.pdf", aday_dir)
    print(f"Üretildi ({geometri['toplam_sayfa']} sayfa): {aday_dir}")


if __name__ == "__main__":
    main()
