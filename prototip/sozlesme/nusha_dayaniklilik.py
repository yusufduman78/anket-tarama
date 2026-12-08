"""aday-v2 nüsha kodu okuyucusunun tarama bozulmalarına dayanıklılık ölçümü (#105).

Bu modül iki amaçla çalışır:
1. Sentetik tarama bozulmaları altında (`python -m prototip.sozlesme.nusha_dayaniklilik`)
   çözünürlük, döndürme/kayma, JPEG sıkıştırma, bulanıklık, gürültü, açık toner,
   yarım ton (dither), alt kenar kırpılması, şerit üstü yerel bozulmalar ve rastgele
   birleşimlerde `doğru`, `okunamadı` (gerekçesiyle) ve `yanlış_numara` sayılarını ölçer.
2. Fiziksel baskı/tarama denemesinde (`--tara TARAMA.pdf ...`) taranan sayfaları okuyup
   nüsha numaralarını, 180° ters sayfaları ve olası fotokopi tekrarlarını raporlar.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
import json
from pathlib import Path
import sys
from typing import Callable, Sequence

import cv2
import numpy as np

from .nusha_kodu import (
    MAX_NUSHA_NO,
    aday_v2_sentetik_sozlesme,
    nusha_bitleri_uret,
    nusha_kodlu_goruntuler,
)
from .okuyucu import DPI, Sozlesme, girdi_goruntuleri, sayfa_hizala, sozlesme_yukle

DEPO_KOKU = Path(__file__).resolve().parents[2]
VARSAYILAN_GEOMETRI = (
    DEPO_KOKU / "docs" / "arastirma" / "pilot-ornekleri" / "aday-form" / "aday-form-geometri.json"
)
VARSAYILAN_BOS_PDF = (
    DEPO_KOKU / "docs" / "arastirma" / "pilot-ornekleri" / "aday-form" / "aday-form-bos.pdf"
)

# 16 bitlik alanın (1..65535) seyrek, yoğun, ardışık ve rastgele bit örüntülerini kapsayan 20 nüsha.
VARSAYILAN_NUSHA_NOLARI: tuple[int, ...] = (
    1,
    2,
    7,
    15,
    37,
    64,
    127,
    255,
    512,
    1024,
    2048,
    4095,
    8192,
    12345,
    21845,
    32768,
    43690,
    54321,
    65000,
    65535,
)

VARSAYILAN_TOHUM = 20260416

_BAYER_4 = (
    np.array(
        [
            [0, 8, 2, 10],
            [12, 4, 14, 6],
            [3, 11, 1, 9],
            [15, 7, 13, 5],
        ],
        dtype=np.float32,
    )
    + 0.5
) / 16.0

_BAYER_8 = (
    np.array(
        [
            [0, 32, 8, 40, 2, 34, 10, 42],
            [48, 16, 56, 24, 50, 18, 58, 26],
            [12, 44, 4, 36, 14, 46, 6, 38],
            [60, 28, 52, 20, 62, 30, 54, 22],
            [3, 35, 11, 43, 1, 33, 9, 41],
            [51, 19, 59, 27, 49, 17, 57, 25],
            [15, 47, 7, 39, 13, 45, 5, 37],
            [63, 31, 55, 23, 61, 29, 53, 21],
        ],
        dtype=np.float32,
    )
    + 0.5
) / 64.0


# --------------------------------------------------------------------------- temel yardımcılar


def sozlesme_hazirla(
    geometri_json: str | Path | None = None,
    bos_pdf: str | Path | None = None,
) -> tuple[Sozlesme, dict]:
    """`aday-v1` temelinden `aday-v2` okuyucu sözleşmesi ve `nusha_kodu` tanımını hazırlar."""
    geo_yol = Path(geometri_json) if geometri_json is not None else VARSAYILAN_GEOMETRI
    pdf_yol = Path(bos_pdf) if bos_pdf is not None else VARSAYILAN_BOS_PDF
    temel = sozlesme_yukle(geo_yol, pdf_yol)
    nc = temel.geometri.get("nusha_kodu")
    if nc:
        return temel, nc
    v2_geo = aday_v2_sentetik_sozlesme(temel.geometri)
    v2_sozlesme = Sozlesme(v2_geo, temel.sablonlar, kaynak=temel.kaynak)
    return v2_sozlesme, v2_geo["nusha_kodu"]


@dataclass
class _GoruntuOnbellegi:
    """`(nusha_no, dpi)` çiftleri için bellekte sentetik nüsha sayfalarını önbellekler."""

    bos_pdf: Path
    nc: dict
    _depo: dict[tuple[int, int], list[np.ndarray]] = field(default_factory=dict)

    def sayfa(self, nusha_no: int, sayfa_no: int = 1, dpi: int = DPI) -> np.ndarray:
        anahtar = (int(nusha_no), int(dpi))
        if anahtar not in self._depo:
            self._depo[anahtar] = nusha_kodlu_goruntuler(
                self.bos_pdf, int(nusha_no), self.nc, dpi=int(dpi)
            )
        sayfalar = self._depo[anahtar]
        indeks = (sayfa_no - 1) % len(sayfalar)
        return sayfalar[indeks].copy()


def _sayfa_mm(s: Sozlesme) -> tuple[float, float]:
    sb = s.geometri.get("sayfa_boyutu_mm") or {}
    return float(sb.get("w", 210.0)), float(sb.get("h", 297.0))


def _px_per_mm(gri: np.ndarray, sayfa_mm: tuple[float, float] = (210.0, 297.0)) -> tuple[float, float]:
    h, w = gri.shape[:2]
    return w / sayfa_mm[0], h / sayfa_mm[1]


# --------------------------------------------------------------------------- bozulma işlevleri


def dondur(gri: np.ndarray, aci_derece: float) -> np.ndarray:
    """Görüntüyü sayfa merkezi etrafında verilen açı kadar (derece) döndürür."""
    h, w = gri.shape[:2]
    matris = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), float(aci_derece), 1.0)
    return cv2.warpAffine(
        gri,
        matris,
        (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=255,
    )


def kaydir(
    gri: np.ndarray,
    dx_mm: float,
    dy_mm: float,
    sayfa_mm: tuple[float, float] = (210.0, 297.0),
) -> np.ndarray:
    """Görüntüyü verilen milimetre miktarı kadar kaydırır."""
    h, w = gri.shape[:2]
    px_x, px_y = _px_per_mm(gri, sayfa_mm)
    matris = np.float32([[1.0, 0.0, float(dx_mm) * px_x], [0.0, 1.0, float(dy_mm) * px_y]])
    return cv2.warpAffine(
        gri,
        matris,
        (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=255,
    )


def jpeg_sikistir(gri: np.ndarray, kalite: int) -> np.ndarray:
    """Verilen JPEG kalite düzeyiyle kodlayıp yeniden çözer."""
    ok, tampon = cv2.imencode(".jpg", gri, [int(cv2.IMWRITE_JPEG_QUALITY), int(kalite)])
    if not ok:
        raise RuntimeError(f"JPEG kodlama başarısız: kalite={kalite}")
    cozulen = cv2.imdecode(tampon, cv2.IMREAD_GRAYSCALE)
    if cozulen is None:
        raise RuntimeError(f"JPEG çözme başarısız: kalite={kalite}")
    return cozulen


def bulaniklastir(gri: np.ndarray, sigma_px: float) -> np.ndarray:
    """Gauss bulanıklığı uygular (`sigma_px <= 0` ise kopya döner)."""
    if sigma_px <= 0:
        return gri.copy()
    return cv2.GaussianBlur(gri, (0, 0), sigmaX=float(sigma_px), sigmaY=float(sigma_px))


def gurultu_ekle(gri: np.ndarray, sigma: float, rng: np.random.Generator) -> np.ndarray:
    """Toplamsal Gauss gürültüsü uygular."""
    if sigma <= 0:
        return gri.copy()
    gurultu = rng.normal(0.0, float(sigma), size=gri.shape)
    return np.clip(gri.astype(np.float32) + gurultu, 0.0, 255.0).astype(np.uint8)


def acik_toner_uygula(gri: np.ndarray, gri_duzeyi: float) -> np.ndarray:
    """Açık toner / düşük karşıtlık: siyahı (0) verilen `[0..1]` gri düzeyine çeker."""
    duzey = float(np.clip(gri_duzeyi, 0.0, 0.99))
    sonuc = 255.0 - (255.0 - gri.astype(np.float32)) * (1.0 - duzey)
    return np.clip(sonuc, 0.0, 255.0).astype(np.uint8)


def yarim_ton_uygula(
    gri: np.ndarray,
    desen: np.ndarray = _BAYER_4,
    acik_toner: float = 0.0,
) -> np.ndarray:
    """Düzenli Bayer eşik matrisiyle yarım ton (dither) baskı taklidi uygular."""
    taban = acik_toner_uygula(gri, acik_toner) if acik_toner > 0 else gri
    h, w = taban.shape[:2]
    dh, dw = desen.shape
    esik = np.tile(desen, (h // dh + 1, w // dw + 1))[:h, :w] * 255.0
    return np.where(taban.astype(np.float32) >= esik, 255, 0).astype(np.uint8)


def alt_kirpma_beyaz(
    gri: np.ndarray,
    kirp_mm: float,
    sayfa_mm: tuple[float, float] = (210.0, 297.0),
) -> np.ndarray:
    """Alt kenardan `kirp_mm` yüksekliğindeki bölgeyi tarayıcı boşluğu gibi beyaza çeker."""
    sonuc = gri.copy()
    if kirp_mm <= 0:
        return sonuc
    _, px_y = _px_per_mm(gri, sayfa_mm)
    kes_px = max(1, int(round(float(kirp_mm) * px_y)))
    sonuc[max(0, gri.shape[0] - kes_px) :, :] = 255
    return sonuc


def alt_kirpma_kesik(
    gri: np.ndarray,
    kirp_mm: float,
    sayfa_mm: tuple[float, float] = (210.0, 297.0),
) -> np.ndarray:
    """Alt kenardan `kirp_mm` yüksekliğindeki pikselleri fiziksel olarak keser."""
    if kirp_mm <= 0:
        return gri.copy()
    _, px_y = _px_per_mm(gri, sayfa_mm)
    kes_px = max(1, int(round(float(kirp_mm) * px_y)))
    yeni_h = max(16, gri.shape[0] - kes_px)
    return gri[:yeni_h, :].copy()


def _hedef_bit_indeksi(bitler: Sequence[int], aranan_bit: int) -> int:
    """Şerit üzerinde hedeflenen bit değerine sahip ilk veri/CRC indeksini seçer."""
    adaylar = [i for i in range(2, len(bitler) - 1) if bitler[i] == aranan_bit]
    if adaylar:
        return adaylar[len(adaylar) // 2]
    tum = [i for i, b in enumerate(bitler) if b == aranan_bit]
    return tum[0] if tum else len(bitler) // 2


def _bit_merkezi_px(
    gri: np.ndarray,
    nc: dict,
    bit_idx: int,
    sayfa_mm: tuple[float, float],
) -> tuple[int, int, float, float]:
    px_x, px_y = _px_per_mm(gri, sayfa_mm)
    boyut = float(nc["boyut_mm"])
    adim = float(nc["adim_mm"])
    cx_mm = float(nc["x0_mm"]) + bit_idx * adim + boyut / 2.0
    cy_mm = float(nc["y0_mm"]) + boyut / 2.0
    return int(round(cx_mm * px_x)), int(round(cy_mm * px_y)), px_x, px_y


def serit_bozulma_uygula(
    gri: np.ndarray,
    nusha_no: int,
    nc: dict,
    tur: str,
    sayfa_mm: tuple[float, float] = (210.0, 297.0),
) -> np.ndarray:
    """Şablon koordinatlı sayfada nüsha şeridine kalem çizgisi, leke veya zımba deliği ekler."""
    sonuc = gri.copy()
    bitler = nusha_bitleri_uret(nusha_no, nc)
    adim_mm = float(nc["adim_mm"])
    boyut_mm = float(nc["boyut_mm"])

    if tur == "kalem_tek_bit":
        idx = _hedef_bit_indeksi(bitler, 0)
        cx, cy, px_x, px_y = _bit_merkezi_px(sonuc, nc, idx, sayfa_mm)
        yarim_en = max(2, int(round(boyut_mm * 0.65 * px_x)))
        yarim_boy = max(2, int(round(boyut_mm * 0.85 * px_y)))
        kalinlik = max(2, int(round(1.0 * px_x)))
        cv2.line(sonuc, (cx - yarim_en, cy - yarim_boy), (cx + yarim_en, cy + yarim_boy), 25, kalinlik)
        cv2.line(sonuc, (cx - yarim_en, cy + yarim_boy // 2), (cx + yarim_en, cy - yarim_boy // 2), 25, kalinlik)
        return sonuc

    if tur == "kalem_cok_bit":
        bas = min(max(2, _hedef_bit_indeksi(bitler, 0)), len(bitler) - 5)
        cx0, cy, px_x, px_y = _bit_merkezi_px(sonuc, nc, bas, sayfa_mm)
        cx1, _, _, _ = _bit_merkezi_px(sonuc, nc, bas + 3, sayfa_mm)
        kalinlik = max(3, int(round(1.4 * px_y)))
        dy = max(2, int(round(0.9 * px_y)))
        cv2.line(sonuc, (cx0 - 4, cy - dy), (cx1 + 4, cy + dy), 20, kalinlik)
        cv2.line(sonuc, (cx0 - 4, cy + dy // 2), (cx1 + 4, cy - dy // 2), 20, kalinlik)
        return sonuc

    if tur == "leke_tek_bit":
        idx = _hedef_bit_indeksi(bitler, 0)
        cx, cy, px_x, _ = _bit_merkezi_px(sonuc, nc, idx, sayfa_mm)
        yaricap = max(4, int(round(1.8 * px_x)))
        maske = np.zeros(sonuc.shape[:2], dtype=np.uint8)
        cv2.circle(maske, (cx, cy), yaricap, 255, -1)
        secili = maske > 0
        sonuc[secili] = np.clip(sonuc[secili].astype(np.float32) * 0.38, 0, 255).astype(np.uint8)
        return sonuc

    if tur == "leke_cok_bit":
        idx = min(max(4, _hedef_bit_indeksi(bitler, 0)), len(bitler) - 4)
        cx, cy, px_x, px_y = _bit_merkezi_px(sonuc, nc, idx, sayfa_mm)
        rx = max(10, int(round(2.4 * adim_mm * px_x)))
        ry = max(6, int(round(4.5 * px_y)))
        maske = np.zeros(sonuc.shape[:2], dtype=np.uint8)
        cv2.ellipse(maske, (cx, cy), (rx, ry), 0, 0, 360, 255, -1)
        secili = maske > 0
        sonuc[secili] = np.clip(sonuc[secili].astype(np.float32) * 0.40, 0, 255).astype(np.uint8)
        return sonuc

    if tur == "zimba_tek_bit":
        idx = _hedef_bit_indeksi(bitler, 1)
        cx, cy, px_x, _ = _bit_merkezi_px(sonuc, nc, idx, sayfa_mm)
        yaricap = max(5, int(round(2.1 * px_x)))
        cv2.circle(sonuc, (cx, cy), yaricap, 255, -1)
        return sonuc

    if tur == "zimba_cok_bit":
        idx = min(max(3, _hedef_bit_indeksi(bitler, 1)), len(bitler) - 3)
        cx, cy, px_x, px_y = _bit_merkezi_px(sonuc, nc, idx, sayfa_mm)
        rx = max(8, int(round(1.5 * adim_mm * px_x)))
        ry = max(6, int(round(2.6 * px_y)))
        cv2.ellipse(sonuc, (cx, cy), (rx, ry), 0, 0, 360, 255, -1)
        return sonuc

    raise ValueError(f"Bilinmeyen şerit bozulma türü: {tur!r}")


# --------------------------------------------------------------------------- ölçüm motoru


def ornek_degerlendir(
    gri: np.ndarray,
    s: Sozlesme,
    beklenen_nusha_no: int,
) -> tuple[str, str | None, int | None, list[str]]:
    """Tek sayfayı `sayfa_hizala` ile okuyup `(durum, gerekce, okunan_nusha_no, notlar)` döndürür."""
    h = sayfa_hizala(gri, s)
    if h.basarili and h.nusha_no is not None:
        if h.nusha_no == beklenen_nusha_no:
            return "dogru", None, h.nusha_no, list(h.notlar)
        return "yanlis_numara", "yanlis_numara", h.nusha_no, list(h.notlar)
    return "okunamadi", h.gerekce or "bilinmeyen", h.nusha_no, list(h.notlar)


def _kisa_not(notlar: Sequence[str]) -> str:
    if not notlar:
        return "-"
    parca = notlar[0]
    if ":" in parca:
        parca = parca.split(":", 1)[-1].strip()
    return parca


def _senaryo_olustur_ve_kos(
    kategori: str,
    ad: str,
    siddet: str,
    nusha_nolari: Sequence[int],
    onbellek: _GoruntuOnbellegi,
    s: Sozlesme,
    nc: dict,
    donustur: Callable[[np.ndarray, int, int], np.ndarray],
    dpi: int = DPI,
) -> dict:
    sayfa_mm = _sayfa_mm(s)
    _ = sayfa_mm  # okunurluk için çağrıyı belgelemek adına korunur
    dogru = 0
    okunamadi = 0
    yanlis_numara = 0
    gerekceler: Counter[str] = Counter()
    not_ozetleri: Counter[str] = Counter()
    yanlis_ornekler: list[dict] = []

    for idx, no in enumerate(nusha_nolari):
        sayfa_no = (idx % len(s.sablonlar)) + 1
        taban = onbellek.sayfa(no, sayfa_no=sayfa_no, dpi=dpi)
        bozuk = donustur(taban, no, idx)
        durum, gerekce, okunan, notlar = ornek_degerlendir(bozuk, s, no)
        if durum == "dogru":
            dogru += 1
        elif durum == "yanlis_numara":
            yanlis_numara += 1
            yanlis_ornekler.append(
                {
                    "beklenen": int(no),
                    "okunan": okunan,
                    "sayfa": sayfa_no,
                    "notlar": notlar,
                }
            )
        else:
            okunamadi += 1
            gerekceler[gerekce or "bilinmeyen"] += 1
            not_ozetleri[_kisa_not(notlar)] += 1

    toplam = len(nusha_nolari)
    return {
        "kategori": kategori,
        "ad": ad,
        "siddet": siddet,
        "toplam": toplam,
        "dogru": dogru,
        "okunamadi": okunamadi,
        "yanlis_numara": yanlis_numara,
        "dogru_orani": round(dogru / toplam, 4) if toplam else 0.0,
        "gerekceler": dict(gerekceler),
        "not_ozetleri": dict(not_ozetleri),
        "yanlis_ornekler": yanlis_ornekler,
    }


def _rastgele_birlesimler_olustur_ve_kos(
    adet: int,
    tohum: int,
    onbellek: _GoruntuOnbellegi,
    s: Sozlesme,
    nc: dict,
    havuz_boyutu: int = 60,
) -> dict:
    """Sabit tohumla rastgele çoklu bozulma birleşimleri uygular (en az 20 farklı nüsha ile)."""
    rng = np.random.default_rng(tohum)
    sayfa_mm = _sayfa_mm(s)

    havuz_nolari = list(VARSAYILAN_NUSHA_NOLARI)
    while len(havuz_nolari) < max(len(VARSAYILAN_NUSHA_NOLARI), havuz_boyutu):
        aday = int(rng.integers(1, MAX_NUSHA_NO + 1))
        if aday not in havuz_nolari:
            havuz_nolari.append(aday)

    dogru = 0
    okunamadi = 0
    yanlis_numara = 0
    gerekceler: Counter[str] = Counter()
    not_ozetleri: Counter[str] = Counter()
    yanlis_ornekler: list[dict] = []
    alt_dagilim = {
        "makul_kesimsiz": {"toplam": 0, "dogru": 0, "okunamadi": 0, "yanlis_numara": 0},
        "sert_veya_engelli": {"toplam": 0, "dogru": 0, "okunamadi": 0, "yanlis_numara": 0},
    }

    for i in range(adet):
        no = havuz_nolari[int(rng.integers(0, len(havuz_nolari)))]
        sayfa_no = int(rng.integers(1, len(s.sablonlar) + 1))
        dpi = int(rng.choice([300, 200, 150], p=[0.4, 0.4, 0.2]))
        aci = float(rng.uniform(-2.0, 2.0))
        dx_mm = float(rng.uniform(-2.0, 2.0))
        dy_mm = float(rng.uniform(-2.0, 2.0))
        jpeg_kalite = int(rng.choice([90, 70, 50, 30], p=[0.30, 0.35, 0.25, 0.10]))
        bulanik_sigma = float(rng.choice([0.0, 0.5, 1.0, 1.5, 2.0], p=[0.30, 0.25, 0.25, 0.12, 0.08]))
        gurultu_sigma = float(rng.choice([0.0, 8.0, 15.0, 25.0], p=[0.35, 0.35, 0.20, 0.10]))
        acik_toner = float(rng.choice([0.0, 0.25, 0.40, 0.55, 0.70], p=[0.45, 0.20, 0.15, 0.12, 0.08]))
        yarim_ton = bool(rng.random() < 0.20)

        serit_turu: str | None = None
        if rng.random() < 0.22:
            serit_turu = str(
                rng.choice(
                    [
                        "kalem_tek_bit",
                        "kalem_cok_bit",
                        "leke_tek_bit",
                        "leke_cok_bit",
                        "zimba_tek_bit",
                        "zimba_cok_bit",
                    ]
                )
            )

        kirp_mm = 0.0
        kirp_kesik = False
        if rng.random() < 0.20:
            kirp_mm = float(rng.choice([2.0, 5.0, 8.0, 12.0]))
            kirp_kesik = bool(rng.random() < 0.5)

        g = onbellek.sayfa(no, sayfa_no=sayfa_no, dpi=dpi)
        if serit_turu is not None:
            g = serit_bozulma_uygula(g, no, nc, serit_turu, sayfa_mm=sayfa_mm)
        if acik_toner > 0:
            g = acik_toner_uygula(g, acik_toner)
        if yarim_ton:
            g = yarim_ton_uygula(g, _BAYER_4, acik_toner=0.0)
        if bulanik_sigma > 0:
            g = bulaniklastir(g, bulanik_sigma)
        if gurultu_sigma > 0:
            g = gurultu_ekle(g, gurultu_sigma, rng)
        if kirp_mm > 0:
            g = alt_kirpma_kesik(g, kirp_mm, sayfa_mm) if kirp_kesik else alt_kirpma_beyaz(g, kirp_mm, sayfa_mm)
        g = dondur(g, aci)
        g = kaydir(g, dx_mm, dy_mm, sayfa_mm=sayfa_mm)
        g = jpeg_sikistir(g, jpeg_kalite)

        durum, gerekce, okunan, notlar = ornek_degerlendir(g, s, no)
        makul_mu = (
            dpi >= 200
            and jpeg_kalite >= 50
            and abs(aci) <= 1.5
            and bulanik_sigma <= 1.0
            and acik_toner <= 0.45
            and kirp_mm <= 2.0
            and serit_turu is None
        )
        alt_anahtar = "makul_kesimsiz" if makul_mu else "sert_veya_engelli"
        alt_dagilim[alt_anahtar]["toplam"] += 1

        if durum == "dogru":
            dogru += 1
            alt_dagilim[alt_anahtar]["dogru"] += 1
        elif durum == "yanlis_numara":
            yanlis_numara += 1
            alt_dagilim[alt_anahtar]["yanlis_numara"] += 1
            yanlis_ornekler.append(
                {
                    "indeks": i,
                    "beklenen": int(no),
                    "okunan": okunan,
                    "dpi": dpi,
                    "aci": round(aci, 2),
                    "jpeg": jpeg_kalite,
                    "serit_turu": serit_turu,
                    "kirp_mm": kirp_mm,
                    "notlar": notlar,
                }
            )
        else:
            okunamadi += 1
            alt_dagilim[alt_anahtar]["okunamadi"] += 1
            gerekceler[gerekce or "bilinmeyen"] += 1
            not_ozetleri[_kisa_not(notlar)] += 1

    return {
        "kategori": "rastgele_birlesim",
        "ad": f"Rastgele çoklu bozulma ({adet} örnek)",
        "siddet": f"n={adet}, tohum={tohum}",
        "toplam": adet,
        "dogru": dogru,
        "okunamadi": okunamadi,
        "yanlis_numara": yanlis_numara,
        "dogru_orani": round(dogru / adet, 4) if adet else 0.0,
        "gerekceler": dict(gerekceler),
        "not_ozetleri": dict(not_ozetleri),
        "yanlis_ornekler": yanlis_ornekler,
        "alt_dagilim": alt_dagilim,
    }


def _kirilma_esikleri(senaryolar: Sequence[dict]) -> dict[str, str]:
    """Her kategoride okumanın ilk kez %100'ün altına düştüğü şiddeti özetler."""
    gruplar: dict[str, list[dict]] = {}
    for s in senaryolar:
        gruplar.setdefault(s["kategori"], []).append(s)

    esikler: dict[str, str] = {}
    for kat, liste in gruplar.items():
        bozulanlar = [x for x in liste if x["dogru"] < x["toplam"]]
        if not bozulanlar:
            esikler[kat] = "bozulmadı (tümü %100)"
        else:
            ilk = bozulanlar[0]
            esikler[kat] = (
                f"{ilk['siddet']} (doğru {ilk['dogru']}/{ilk['toplam']}, "
                f"%{ilk['dogru_orani'] * 100:.1f})"
            )
    return esikler


def dayaniklilik_olc(
    bos_pdf: str | Path | None = None,
    geometri_json: str | Path | None = None,
    nusha_nolari: Sequence[int] = VARSAYILAN_NUSHA_NOLARI,
    rastgele_adet: int = 500,
    tohum: int = VARSAYILAN_TOHUM,
) -> dict:
    """Tüm sentetik tarama bozulma senaryolarını çalıştırır ve toplu raporu döndürür."""
    pdf_yol = Path(bos_pdf) if bos_pdf is not None else VARSAYILAN_BOS_PDF
    s, nc = sozlesme_hazirla(geometri_json=geometri_json, bos_pdf=pdf_yol)
    sayfa_mm = _sayfa_mm(s)
    onbellek = _GoruntuOnbellegi(pdf_yol, nc)
    nolari = [int(n) for n in nusha_nolari]
    if len(set(nolari)) < 1:
        raise ValueError("En az bir nüsha numarası verilmelidir.")

    senaryolar: list[dict] = []

    # 1. Çözünürlük
    for dpi in (300, 200, 150):
        senaryolar.append(
            _senaryo_olustur_ve_kos(
                "cozunurluk",
                "Çözünürlük",
                f"{dpi} dpi",
                nolari,
                onbellek,
                s,
                nc,
                lambda g, _no, _i: g,
                dpi=dpi,
            )
        )

    # 2. Döndürme (±0.5°, ±1.0°, ±2.0°)
    for aci in (0.5, -0.5, 1.0, -1.0, 2.0, -2.0):
        isaret = "+" if aci > 0 else ""
        senaryolar.append(
            _senaryo_olustur_ve_kos(
                "dondurme",
                "Döndürme",
                f"{isaret}{aci:.1f}°",
                nolari,
                onbellek,
                s,
                nc,
                lambda g, _no, _i, a=aci: dondur(g, a),
            )
        )

    # 3. Kayma (±2 mm)
    for dx, dy in ((2.0, 0.0), (-2.0, 0.0), (0.0, 2.0), (0.0, -2.0)):
        senaryolar.append(
            _senaryo_olustur_ve_kos(
                "kayma",
                "Kayma",
                f"({dx:+.0f}, {dy:+.0f}) mm",
                nolari,
                onbellek,
                s,
                nc,
                lambda g, _no, _i, x=dx, y=dy: kaydir(g, x, y, sayfa_mm),
            )
        )

    # 4. JPEG sıkıştırma
    for q in (90, 70, 50, 30):
        senaryolar.append(
            _senaryo_olustur_ve_kos(
                "jpeg",
                "JPEG sıkıştırma",
                f"Q={q}",
                nolari,
                onbellek,
                s,
                nc,
                lambda g, _no, _i, k=q: jpeg_sikistir(g, k),
            )
        )

    # 5. Gauss bulanıklık
    for sigma in (0.5, 1.0, 1.5, 2.0):
        senaryolar.append(
            _senaryo_olustur_ve_kos(
                "bulaniklik",
                "Bulanıklık (Gauss)",
                f"σ={sigma:.1f} px",
                nolari,
                onbellek,
                s,
                nc,
                lambda g, _no, _i, sg=sigma: bulaniklastir(g, sg),
            )
        )

    # 6. Gauss gürültü
    for g_sigma in (8.0, 15.0, 25.0, 40.0):
        gurultu_rng = np.random.default_rng(tohum + int(g_sigma))
        senaryolar.append(
            _senaryo_olustur_ve_kos(
                "gurultu",
                "Gürültü (Gauss)",
                f"σ={g_sigma:.0f}",
                nolari,
                onbellek,
                s,
                nc,
                lambda g, _no, _i, gs=g_sigma, r=gurultu_rng: gurultu_ekle(g, gs, r),
            )
        )

    # 7. Açık toner / düşük karşıtlık
    for duzey in (0.4, 0.5, 0.6, 0.7):
        senaryolar.append(
            _senaryo_olustur_ve_kos(
                "acik_toner",
                "Açık toner / düşük karşıtlık",
                f"gri={duzey:.1f}",
                nolari,
                onbellek,
                s,
                nc,
                lambda g, _no, _i, d=duzey: acik_toner_uygula(g, d),
            )
        )

    # 8. Yarım ton (dither) baskı
    yarim_ton_profilleri = (
        ("Bayer 4×4 (siyah)", _BAYER_4, 0.0),
        ("Bayer 8×8 (siyah)", _BAYER_8, 0.0),
        ("Bayer 4×4 + gri 0.35", _BAYER_4, 0.35),
        ("Bayer 4×4 + gri 0.55", _BAYER_4, 0.55),
    )
    for etiket, mat, toner in yarim_ton_profilleri:
        senaryolar.append(
            _senaryo_olustur_ve_kos(
                "yarim_ton",
                "Yarım ton (dither)",
                etiket,
                nolari,
                onbellek,
                s,
                nc,
                lambda g, _no, _i, m=mat, t=toner: yarim_ton_uygula(g, m, t),
            )
        )

    # 9. Alt kenar kırpılması (beyaz şerit ve fiziksel kırpma)
    for kirp_mm in (2.0, 5.0, 8.0, 12.0):
        senaryolar.append(
            _senaryo_olustur_ve_kos(
                "alt_kirpma_beyaz",
                "Alt kenar boşluğu (beyaz)",
                f"{kirp_mm:.0f} mm",
                nolari,
                onbellek,
                s,
                nc,
                lambda g, _no, _i, mm=kirp_mm: alt_kirpma_beyaz(g, mm, sayfa_mm),
            )
        )
    for kirp_mm in (2.0, 5.0, 8.0, 12.0):
        senaryolar.append(
            _senaryo_olustur_ve_kos(
                "alt_kirpma_kesik",
                "Alt kenar kesimi (boyut kırpık)",
                f"{kirp_mm:.0f} mm",
                nolari,
                onbellek,
                s,
                nc,
                lambda g, _no, _i, mm=kirp_mm: alt_kirpma_kesik(g, mm, sayfa_mm),
            )
        )

    # 10. Şerit üstü yerel bozulma (kalem, leke, zımba deliği)
    serit_turleri = (
        ("kalem_tek_bit", "Kalem çizgisi (tek bit)"),
        ("kalem_cok_bit", "Kalem çizgisi (4 bit)"),
        ("leke_tek_bit", "Leke (tek bit)"),
        ("leke_cok_bit", "Leke (5 bit)"),
        ("zimba_tek_bit", "Zımba deliği (tek bit)"),
        ("zimba_cok_bit", "Zımba / yırtık (3 bit)"),
    )
    for tur, etiket in serit_turleri:
        senaryolar.append(
            _senaryo_olustur_ve_kos(
                "serit_bozulma",
                "Şerit üstü engel",
                etiket,
                nolari,
                onbellek,
                s,
                nc,
                lambda g, no, _i, t=tur: serit_bozulma_uygula(g, no, nc, t, sayfa_mm),
            )
        )

    # 11. Rastgele bozulma birleşimleri
    if rastgele_adet > 0:
        havuz = max(60, len(nolari)) if rastgele_adet >= 200 else max(20, len(nolari))
        senaryolar.append(
            _rastgele_birlesimler_olustur_ve_kos(
                adet=rastgele_adet,
                tohum=tohum,
                onbellek=onbellek,
                s=s,
                nc=nc,
                havuz_boyutu=havuz,
            )
        )

    toplam_ornek = sum(x["toplam"] for x in senaryolar)
    toplam_dogru = sum(x["dogru"] for x in senaryolar)
    toplam_okunamadi = sum(x["okunamadi"] for x in senaryolar)
    toplam_yanlis = sum(x["yanlis_numara"] for x in senaryolar)

    return {
        "tohum": int(tohum),
        "nusha_sayisi": len(set(nolari)),
        "toplam_ornek": toplam_ornek,
        "toplam_dogru": toplam_dogru,
        "toplam_okunamadi": toplam_okunamadi,
        "toplam_yanlis_numara": toplam_yanlis,
        "senaryolar": senaryolar,
        "bozulma_esikleri": _kirilma_esikleri(senaryolar),
    }


def gercek_tarama_kontrol(
    girdiler: Sequence[str | Path],
    geometri_json: str | Path,
    bos_pdf: str | Path,
) -> dict:
    """Fiziksel tarama PDF/görüntülerindeki sayfaların nüsha kodlarını okuyup kontrol eder."""
    s = sozlesme_yukle(geometri_json, bos_pdf)
    sayfalar_rapor: list[dict] = []
    gorulen_nusha_sayfa: dict[tuple[int, int], list[int]] = {}
    kaynak_no = 0

    for girdi in girdiler:
        yol_str = str(girdi)
        for goruntu in girdi_goruntuleri(girdi):
            kaynak_no += 1
            h = sayfa_hizala(goruntu, s)
            kayit = {
                "kaynak_sayfa": kaynak_no,
                "dosya": yol_str,
                "basarili": h.basarili,
                "sayfa": h.sayfa,
                "dondurme_180": h.dondurme_180,
                "nusha_no": h.nusha_no,
                "nusha_kodu": h.nusha_kodu,
                "gerekce": h.gerekce,
                "notlar": list(h.notlar),
            }
            sayfalar_rapor.append(kayit)
            if h.basarili and h.nusha_no is not None and h.sayfa is not None:
                gorulen_nusha_sayfa.setdefault((h.nusha_no, h.sayfa), []).append(kaynak_no)

    tekrarlar = [
        {"nusha_no": no, "sayfa": syf, "kaynak_sayfalar": liste}
        for (no, syf), liste in sorted(gorulen_nusha_sayfa.items())
        if len(liste) > 1
    ]
    basarili_sayisi = sum(1 for r in sayfalar_rapor if r["basarili"])
    return {
        "sablon_surumu": s.geometri.get("sablon_surumu"),
        "toplam_sayfa": len(sayfalar_rapor),
        "okunan_sayfa": basarili_sayisi,
        "okunamayan_sayfa": len(sayfalar_rapor) - basarili_sayisi,
        "tekrarlanan_nusha_sayfalar": tekrarlar,
        "sayfalar": sayfalar_rapor,
    }


def _rapor_yazdir(rapor: dict) -> None:
    print(
        f"Nüsha kodu dayanıklılık ölçümü — toplam={rapor['toplam_ornek']}, "
        f"doğru={rapor['toplam_dogru']}, okunamadı={rapor['toplam_okunamadi']}, "
        f"yanlış_numara={rapor['toplam_yanlis_numara']} (tohum={rapor['tohum']})"
    )
    print()
    print("| Kategori | Şiddet | Toplam | Doğru | Okunamadı | Yanlış | Oran | Gerekçe |")
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |")
    for s in rapor["senaryolar"]:
        gerekce = ", ".join(f"{k}:{v}" for k, v in s["gerekceler"].items()) or "-"
        print(
            f"| {s['ad']} | {s['siddet']} | {s['toplam']} | {s['dogru']} | "
            f"{s['okunamadi']} | {s['yanlis_numara']} | {s['dogru_orani'] * 100:.1f}% | {gerekce} |"
        )


def _tarama_yazdir(sonuc: dict) -> None:
    print(
        f"Tarama kontrolü ({sonuc['sablon_surumu']}) — toplam={sonuc['toplam_sayfa']}, "
        f"okunan={sonuc['okunan_sayfa']}, okunamayan={sonuc['okunamayan_sayfa']}, "
        f"tekrar={len(sonuc['tekrarlanan_nusha_sayfalar'])}"
    )
    for r in sonuc["sayfalar"]:
        durum = r["nusha_kodu"] if r["basarili"] else f"HATA({r['gerekce']})"
        ters = " [180° TERS]" if r["dondurme_180"] else ""
        print(f"  - Sayfa #{r['kaynak_sayfa']} (form s.{r['sayfa']}): {durum}{ters}")
    if sonuc["tekrarlanan_nusha_sayfalar"]:
        print("Tekrarlanan (nüsha, sayfa) uyarıları:")
        for t in sonuc["tekrarlanan_nusha_sayfalar"]:
            print(f"  ! Nüsha {t['nusha_no']} sayfa {t['sayfa']}: kaynak sayfalar {t['kaynak_sayfalar']}")


def _cli_ayristir(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m prototip.sozlesme.nusha_dayaniklilik",
        description="aday-v2 nüsha kodu sentetik bozulma ölçümü ve fiziksel tarama kontrolü.",
    )
    p.add_argument(
        "--geometri",
        type=Path,
        default=VARSAYILAN_GEOMETRI,
        help="Sözleşme geometri JSON dosyası.",
    )
    p.add_argument(
        "--bos",
        type=Path,
        default=VARSAYILAN_BOS_PDF,
        help="Boş şablon PDF dosyası.",
    )
    p.add_argument(
        "--rastgele-adet",
        type=int,
        default=500,
        help="Rastgele çoklu bozulma örnek sayısı (varsayılan: 500).",
    )
    p.add_argument(
        "--tohum",
        type=int,
        default=VARSAYILAN_TOHUM,
        help="Rastgele üreteç tohumu (varsayılan: 20260416).",
    )
    p.add_argument(
        "--tara",
        nargs="+",
        type=Path,
        default=None,
        help="Sentetik ölçüm yerine verilen tarama PDF/görüntü dosyalarını kontrol eder.",
    )
    p.add_argument(
        "--json",
        type=Path,
        default=None,
        help="Ölçüm veya tarama sonucunu JSON olarak kaydedilecek dosya yolu.",
    )
    return p.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    args = _cli_ayristir(argv)
    if args.tara:
        sonuc = gercek_tarama_kontrol(args.tara, args.geometri, args.bos)
        _tarama_yazdir(sonuc)
    else:
        sonuc = dayaniklilik_olc(
            bos_pdf=args.bos,
            geometri_json=args.geometri,
            rastgele_adet=args.rastgele_adet,
            tohum=args.tohum,
        )
        _rapor_yazdir(sonuc)

    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
