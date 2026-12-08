"""Aday şablon üreticisi için paylaşılan sabitler, bağlam ve çizim yardımcıları."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path

import pymupdf

SEMA_SURUMU = "2.0"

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

KUTU_BOYUT_MM = 5.0
KALEM_MAVI = (0.09, 0.26, 0.56)


@dataclass
class SayfaBaglami:
    """Çok sayfalı PDF üretimi sırasında aktif sayfa ve dikey yerleşim durumunu taşır."""

    doc: pymupdf.Document
    reg_font_path: str
    bold_font_path: str
    reg_font: pymupdf.Font
    bold_font: pymupdf.Font
    page: pymupdf.Page
    sayfa_no: int = 1
    y_cur: float = GUVENLI_Y_UST_MM

    def yeni_sayfa(self) -> pymupdf.Page:
        """Yeni A4 sayfa ekler, yazı tiplerini yükler ve y imlecini sıfırlar."""
        self.page = sayfa_ekle(self.doc, self.reg_font_path, self.bold_font_path)
        self.sayfa_no += 1
        self.y_cur = GUVENLI_Y_UST_MM
        return self.page


def yazi_tipi_bul() -> tuple[str, str]:
    """Windows, macOS ve Linux için Türkçe destekli normal/kalın TrueType yazı tipi çifti bul."""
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
        # Liberation Sans, Arial ile aynı ölçülere sahip; Linux'ta üretilen PDF Windows/macOS ile aynı yerleşimi verir.
        (
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ),
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ),
    ]
    for reg, bold in adaylar:
        if Path(reg).exists() and Path(bold).exists():
            return reg, bold
    raise FileNotFoundError(
        "Türkçe destekli TrueType yazı tipi bulunamadı (Windows/macOS/Linux aday yolları denendi)."
    )


def sayfa_ekle(doc: pymupdf.Document, reg_font: str, bold_font: str) -> pymupdf.Page:
    """Belgeye A4 boyutunda yeni bir sayfa açar ve standart yazı tiplerini bağlar."""
    p = doc.new_page(width=A4_W_PT, height=A4_H_PT)
    p.insert_font(fontname="FReg", fontfile=reg_font)
    p.insert_font(fontname="FBold", fontfile=bold_font)
    return p


def rect_mm(x_mm: float, y_mm: float, w_mm: float, h_mm: float) -> pymupdf.Rect:
    """Milimetre koordinatlarından PyMuPDF dikdörtgeni üret."""
    return pymupdf.Rect(x_mm * MM, y_mm * MM, (x_mm + w_mm) * MM, (y_mm + h_mm) * MM)


def sarilan_satir_sayisi(font: pymupdf.Font, metin: str, genislik_mm: float, fontsize: float) -> int:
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


def ciz_carpi_mm(
    page: pymupdf.Page,
    cx_mm: float,
    cy_mm: float,
    gen_mm: float = 3.6,
    yuk_mm: float = 3.6,
    renk: tuple[float, float, float] = (0.08, 0.24, 0.56),
    kalinlik_mm: float = 0.65,
) -> None:
    """Verilen mm merkezine çarpı (X) işareti çizer."""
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


def ciz_tik_mm(
    page: pymupdf.Page,
    cx_mm: float,
    cy_mm: float,
    gen_mm: float = 3.5,
    yuk_mm: float = 3.5,
    renk: tuple[float, float, float] = (95 / 255.0, 95 / 255.0, 95 / 255.0),
    kalinlik_mm: float = 0.42,
) -> None:
    """Verilen mm merkezine ince tik işareti çizer."""
    w_pt = kalinlik_mm * MM
    p_sol = pymupdf.Point((cx_mm - gen_mm * 0.45) * MM, (cy_mm + yuk_mm * 0.05) * MM)
    p_dip = pymupdf.Point((cx_mm - gen_mm * 0.08) * MM, (cy_mm + yuk_mm * 0.42) * MM)
    p_sag = pymupdf.Point((cx_mm + gen_mm * 0.48) * MM, (cy_mm - yuk_mm * 0.44) * MM)
    page.draw_line(p_sol, p_dip, color=renk, width=w_pt)
    page.draw_line(p_dip, p_sag, color=renk, width=w_pt)


def secenek_listesi_normla(secenekler: list) -> list[dict[str, str]]:
    """Seçenek listesini standart `[{"kod": "...", "etiket": "..."}, ...]` biçimine çevirir."""
    sonuc: list[dict[str, str]] = []
    for idx, oge in enumerate(secenekler, start=1):
        if isinstance(oge, dict):
            kod = str(oge.get("kod", oge.get("secenek", idx))).strip()
            etiket = str(oge.get("etiket") or oge.get("metin") or kod).strip()
        else:
            kod = str(idx)
            etiket = str(oge).strip()
        if not kod or not etiket:
            raise ValueError(f"Geçersiz seçenek öğesi: {oge}")
        sonuc.append({"kod": kod, "etiket": etiket})
    return sonuc
