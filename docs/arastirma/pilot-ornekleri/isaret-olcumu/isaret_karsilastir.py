"""Issue #50 & #16: Mevcut form vs aday form (aday-v1) üzerinde işaret çeşitliliği ve yöntem/eşik karşılaştırması.

`elle-doldurma-plani.md` İkinci Tur (26 satır) senaryolarını birebir aynı fiziksel mm
boyutlarında hem mevcut 15 + 11 forma hem de `aday-v1` şablonuna işler; `#53` tarama
taklidinin iki profilinde (300 dpi düz ve 200 dpi gölgeli + fotokopi lekeli) iki okuma
yöntemini aynı ön işlemle (hizalama -> ışık dengeleme -> boş şablon farkı -> iç pay) ölçer:
  - Yöntem A: Hücre doluluk oranı (%)
  - Yöntem B: Yerel kontrast + 8-komşuluk bağlı kalem izi alanı (mm²)
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
import pymupdf

KOK = Path(__file__).resolve().parents[4]
ADAY_DIR = KOK / "docs" / "arastirma" / "pilot-ornekleri" / "aday-form"
for yol in (KOK, ADAY_DIR):
    if str(yol) not in sys.path:
        sys.path.insert(0, str(yol))

from aday_form_uret import (  # noqa: E402
    _ciz_carpi_mm,
    _ciz_tik_mm,
    _mevcut_form_hucre_merkezleri,
)
from karsilastir import (  # noqa: E402
    ADAY_KUTU_IC_PAY_MM,
    AdayOkuyucu,
    MevcutORBHizalayici,
    _isik_dengele,
)
from prototip.olcek import okuyucu  # noqa: E402

MM = 72.0 / 25.4
A4_W_MM = 210.0
A4_H_MM = 297.0
MEVCUT_DPI = 150
MEVCUT_HUCRE_PAY_PX = 8

# elle-doldurma-plani.md — İkinci Tur · İşaret Çeşitleri (26 satır)
# (soru_no, grup, sekil, secenekler, beklenen_durum, beklenen_deger, beklenen_karar, not)
SATIR_PLANI: list[dict] = [
    {"no": 1, "grup": "normal_tik", "tur": "tik", "cols": [1], "durum": "tek seçim", "deger": "1", "karar": "otomatik kabul"},
    {"no": 2, "grup": "normal_tik", "tur": "tik", "cols": [3], "durum": "tek seçim", "deger": "3", "karar": "otomatik kabul"},
    {"no": 3, "grup": "normal_tik", "tur": "tik", "cols": [5], "durum": "tek seçim", "deger": "5", "karar": "otomatik kabul"},
    {"no": 4, "grup": "carpi_x", "tur": "x", "cols": [2], "durum": "tek seçim", "deger": "2", "karar": "otomatik kabul"},
    {"no": 5, "grup": "carpi_x", "tur": "x", "cols": [3], "durum": "tek seçim", "deger": "3", "karar": "otomatik kabul"},
    {"no": 6, "grup": "carpi_x", "tur": "x", "cols": [4], "durum": "tek seçim", "deger": "4", "karar": "otomatik kabul"},
    {"no": 7, "grup": "daire", "tur": "daire", "cols": [5], "durum": "tek seçim", "deger": "5", "karar": "otomatik kabul"},
    {"no": 8, "grup": "daire", "tur": "daire", "cols": [3], "durum": "tek seçim", "deger": "3", "karar": "otomatik kabul"},
    {"no": 9, "grup": "daire", "tur": "daire", "cols": [1], "durum": "tek seçim", "deger": "1", "karar": "otomatik kabul"},
    {"no": 10, "grup": "kisa_egik_cizgi", "tur": "cizgi", "cols": [1], "durum": "tek seçim", "deger": "1", "karar": "otomatik kabul"},
    {"no": 11, "grup": "kisa_egik_cizgi", "tur": "cizgi", "cols": [3], "durum": "tek seçim", "deger": "3", "karar": "otomatik kabul"},
    {"no": 12, "grup": "kisa_egik_cizgi", "tur": "cizgi", "cols": [4], "durum": "tek seçim", "deger": "4", "karar": "otomatik kabul"},
    {"no": 13, "grup": "dolu_hucre", "tur": "dolu", "cols": [2], "durum": "tek seçim", "deger": "2", "karar": "otomatik kabul"},
    {"no": 14, "grup": "dolu_hucre", "tur": "dolu", "cols": [5], "durum": "tek seçim", "deger": "5", "karar": "otomatik kabul"},
    {"no": 15, "grup": "hafif_kursun_kalem", "tur": "hafif_tik", "cols": [3], "durum": "tek seçim", "deger": "3", "karar": "otomatik kabul"},
    {"no": 16, "grup": "hafif_kursun_kalem", "tur": "hafif_x", "cols": [1], "durum": "tek seçim", "deger": "1", "karar": "otomatik kabul"},
    {"no": 17, "grup": "hafif_kursun_kalem", "tur": "hafif_cizgi", "cols": [5], "durum": "tek seçim", "deger": "5", "karar": "otomatik kabul"},
    # 18: 2. kutudan çıkıp sütun çizgisini geçen ama 3. kutuya girmeyen tik. Önceden incelemeye
    # gidiyordu; işarete bağlı taşma artık tek işaret sayılır (kutuya giren mürekkep yine incelemede).
    {"no": 18, "grup": "tasma_kabul", "tur": "tasma_2_3", "cols": [2], "durum": "tek seçim", "deger": "2", "karar": "otomatik kabul"},
    {"no": 19, "grup": "zor_vaka_inceleme", "tur": "sinirda_4_5", "cols": [4, 5], "durum": "inceleme", "deger": None, "karar": "insan incelemesi gerekli"},
    {"no": 20, "grup": "zor_vaka_inceleme", "tur": "cift_tik_1_5", "cols": [1, 5], "durum": "inceleme", "deger": None, "karar": "insan incelemesi gerekli"},
    {"no": 21, "grup": "zor_vaka_inceleme", "tur": "hafif_x2_tik3", "cols": [2, 3], "durum": "inceleme", "deger": None, "karar": "insan incelemesi gerekli"},
    {"no": 22, "grup": "zor_vaka_inceleme", "tur": "silinmis_2_tik_4", "cols": [2, 4], "durum": "inceleme", "deger": None, "karar": "insan incelemesi gerekli"},
    {"no": 23, "grup": "zor_vaka_inceleme", "tur": "ust_cizili_1_tik_5", "cols": [1, 5], "durum": "inceleme", "deger": None, "karar": "insan incelemesi gerekli"},
    {"no": 24, "grup": "bos_kontrol", "tur": "bos", "cols": [], "durum": "boş", "deger": None, "karar": "otomatik kabul"},
    {"no": 25, "grup": "bos_kontrol", "tur": "bos", "cols": [], "durum": "boş", "deger": None, "karar": "otomatik kabul"},
    {"no": 26, "grup": "bos_kontrol", "tur": "bos", "cols": [], "durum": "boş", "deger": None, "karar": "otomatik kabul"},
]

DOLULUK_AYARLARI = [
    ("A1_doluluk_020_008", 0.020, 0.008),
    ("A2_doluluk_010_005", 0.010, 0.005),
    ("A3_doluluk_006_003", 0.006, 0.003),
    ("A4_doluluk_035_015", 0.035, 0.015),
]

BAGLI_AYARLARI = [
    ("B1_bagli_110_030mm2", 1.10, 0.30, False),
    ("B2_bagli_090_022mm2", 0.90, 0.22, False),
    ("B3_bagli_koridor_110", 1.10, 0.30, True),
]


def _tarama_taklidi_yukle():
    yol = KOK / "docs" / "arastirma" / "pilot-ornekleri" / "tarama_taklidi.py"
    spec = importlib.util.spec_from_file_location("tarama_taklidi", yol)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _gercek_tarama_gozlemi() -> dict:
    """PR #56'dan main'e eklenen gerçek fiziksel taramaların profil ve çizgi tespiti gözlemini topla."""
    tarama_dir = KOK / "docs" / "arastirma" / "pilot-ornekleri" / "tarama-2026-11-30"
    ozet: dict = {"klasor_mevcut": tarama_dir.exists(), "dosyalar": {}}
    if not tarama_dir.exists():
        return ozet

    for ad in ("bos-form.pdf", "form-01.pdf", "form-03.pdf"):
        yol = tarama_dir / ad
        if not yol.exists():
            continue
        sayfalar = []
        with pymupdf.open(yol) as doc:
            for s_idx, page in enumerate(doc):
                imgs = page.get_images(full=True)
                info = doc.extract_image(imgs[0][0])
                gri = cv2.imdecode(np.frombuffer(info["image"], np.uint8), cv2.IMREAD_GRAYSCALE)
                if ad == "bos-form.pdf":
                    gri = cv2.rotate(gri, cv2.ROTATE_180)
                k = 1241.0 / gri.shape[1]
                olcekli = cv2.resize(gri, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
                dikey = okuyucu._cizgi_maskesi(olcekli, "dikey")
                xs = okuyucu._grupla(np.where(dikey.sum(axis=0) > 30)[0], bosluk=6)
                sy = okuyucu.sayfa_yapisi(s_idx, olcekli)
                zemin = gri[100:250, 300:900]
                sayfalar.append({
                    "sayfa": s_idx + 1,
                    "boyut_px": [int(gri.shape[1]), int(gri.shape[0])],
                    "zemin_ortalama_gri": round(float(zemin.mean()), 1),
                    "zemin_std": round(float(zemin.std()), 2),
                    "bulunan_dikey_grup": len(xs),
                    "sayfa_yapisi_notlar": sy.notlar,
                })
        ozet["dosyalar"][ad] = sayfalar
    return ozet


def _mevcut_bos_taban_olustur(temiz_pdf: Path, hedef_pdf: Path) -> None:
    """temiz.pdf içindeki PILOT-A hücre işaretlerini yalnızca hücre içinden beyazlatarak boş mevcut form üret."""
    gors = okuyucu.pdf_sayfalari(str(temiz_pdf))
    with pymupdf.open(temiz_pdf) as src, pymupdf.open() as dst:
        for s_idx, gri in enumerate(gors):
            temiz = gri.copy()
            sy = okuyucu.sayfa_yapisi(s_idx, gri)
            for y0, y1 in sy.satirlar:
                a0, a1 = y0 + 6, y1 - 6
                for x0, x1 in sy.sutunlar:
                    b0, b1 = x0 + 6, x1 - 6
                    if a1 > a0 and b1 > b0:
                        temiz[a0:a1, b0:b1] = 255
            ok, buf = cv2.imencode(".png", temiz)
            if not ok:
                raise RuntimeError("Boş mevcut taban PNG kodlanamadı")
            p = dst.new_page(width=src[s_idx].rect.width, height=src[s_idx].rect.height)
            p.insert_image(p.rect, stream=buf.tobytes())
        dst.save(hedef_pdf, garbage=4, deflate=True)


def _ciz_daire_mm(page: pymupdf.Page, cx_mm: float, cy_mm: float, cap_mm: float, renk, kalinlik_mm: float) -> None:
    r = cap_mm / 2.0
    rect = pymupdf.Rect((cx_mm - r) * MM, (cy_mm - r) * MM, (cx_mm + r) * MM, (cy_mm + r) * MM)
    page.draw_oval(rect, color=renk, fill=None, width=kalinlik_mm * MM)


def _ciz_kisa_egik_mm(page: pymupdf.Page, cx_mm: float, cy_mm: float, uzunluk_mm: float, renk, kalinlik_mm: float) -> None:
    h = uzunluk_mm * 0.42
    page.draw_line(
        pymupdf.Point((cx_mm - h) * MM, (cy_mm + h) * MM),
        pymupdf.Point((cx_mm + h) * MM, (cy_mm - h) * MM),
        color=renk,
        width=kalinlik_mm * MM,
    )


def _ciz_dolu_hucre_mm(page: pymupdf.Page, cx_mm: float, cy_mm: float, boyut_mm: float, renk) -> None:
    h = boyut_mm / 2.0
    rect = pymupdf.Rect((cx_mm - h) * MM, (cy_mm - h) * MM, (cx_mm + h) * MM, (cy_mm + h) * MM)
    page.draw_rect(rect, color=renk, fill=renk, width=0.2 * MM)


def _ciz_ust_cizili_iptal_mm(page: pymupdf.Page, cx_mm: float, cy_mm: float, renk) -> None:
    _ciz_carpi_mm(page, cx_mm, cy_mm, gen_mm=3.8, yuk_mm=3.8, renk=renk, kalinlik_mm=0.55)
    for dy in (-1.2, 0.0, +1.2):
        page.draw_line(
            pymupdf.Point((cx_mm - 2.3) * MM, (cy_mm + dy) * MM),
            pymupdf.Point((cx_mm + 2.3) * MM, (cy_mm + dy - 0.3) * MM),
            color=renk,
            width=0.60 * MM,
        )


def _satir_isaretleri_ciz(page: pymupdf.Page, satir_merkezleri: list[tuple[float, float]], madde: dict) -> None:
    """Belirli bir satırın 5 sütun merkezine planlanan işaret(ler)i fiziksel mm olarak çiz."""
    koyu_mavi = (0.07, 0.22, 0.52)
    hafif_gri = (125 / 255.0, 125 / 255.0, 125 / 255.0)
    silik_gri = (182 / 255.0, 182 / 255.0, 182 / 255.0)
    tur = madde["tur"]
    cols = madde["cols"]

    if tur == "bos":
        return
    if tur == "tik":
        cx, cy = satir_merkezleri[cols[0] - 1]
        _ciz_tik_mm(page, cx, cy, gen_mm=4.2, yuk_mm=4.2, renk=koyu_mavi, kalinlik_mm=0.55)
    elif tur == "x":
        cx, cy = satir_merkezleri[cols[0] - 1]
        _ciz_carpi_mm(page, cx, cy, gen_mm=4.0, yuk_mm=4.0, renk=koyu_mavi, kalinlik_mm=0.55)
    elif tur == "daire":
        cx, cy = satir_merkezleri[cols[0] - 1]
        _ciz_daire_mm(page, cx, cy, cap_mm=4.2, renk=koyu_mavi, kalinlik_mm=0.52)
    elif tur == "cizgi":
        cx, cy = satir_merkezleri[cols[0] - 1]
        _ciz_kisa_egik_mm(page, cx, cy, uzunluk_mm=3.2, renk=koyu_mavi, kalinlik_mm=0.55)
    elif tur == "dolu":
        cx, cy = satir_merkezleri[cols[0] - 1]
        _ciz_dolu_hucre_mm(page, cx, cy, boyut_mm=3.8, renk=koyu_mavi)
    elif tur == "hafif_tik":
        cx, cy = satir_merkezleri[cols[0] - 1]
        _ciz_tik_mm(page, cx, cy, gen_mm=3.4, yuk_mm=3.4, renk=hafif_gri, kalinlik_mm=0.38)
    elif tur == "hafif_x":
        cx, cy = satir_merkezleri[cols[0] - 1]
        _ciz_carpi_mm(page, cx, cy, gen_mm=3.4, yuk_mm=3.4, renk=hafif_gri, kalinlik_mm=0.38)
    elif tur == "hafif_cizgi":
        cx, cy = satir_merkezleri[cols[0] - 1]
        _ciz_kisa_egik_mm(page, cx, cy, uzunluk_mm=3.2, renk=hafif_gri, kalinlik_mm=0.38)
    elif tur == "tasma_2_3":
        cx2, cy2 = satir_merkezleri[1]
        cx3, _ = satir_merkezleri[2]
        # 2. kutuda başlayıp 2|3 sınırını geçerek 3. hücre içine uzanan geniş tik
        p1 = pymupdf.Point((cx2 - 1.2) * MM, (cy2 + 0.1) * MM)
        p2 = pymupdf.Point((cx2 + 0.3) * MM, (cy2 + 1.8) * MM)
        p3 = pymupdf.Point(((cx2 + cx3) * 0.5 + 3.2) * MM, (cy2 - 2.0) * MM)
        page.draw_line(p1, p2, color=koyu_mavi, width=0.55 * MM)
        page.draw_line(p2, p3, color=koyu_mavi, width=0.55 * MM)
    elif tur == "sinirda_4_5":
        cx4, cy4 = satir_merkezleri[3]
        cx5, _ = satir_merkezleri[4]
        _ciz_carpi_mm(page, (cx4 + cx5) / 2.0, cy4, gen_mm=8.5, yuk_mm=4.4, renk=koyu_mavi, kalinlik_mm=0.55)
    elif tur == "cift_tik_1_5":
        for c in cols:
            cx, cy = satir_merkezleri[c - 1]
            _ciz_tik_mm(page, cx, cy, gen_mm=4.0, yuk_mm=4.0, renk=koyu_mavi, kalinlik_mm=0.55)
    elif tur == "hafif_x2_tik3":
        cx2, cy2 = satir_merkezleri[1]
        cx3, cy3 = satir_merkezleri[2]
        _ciz_carpi_mm(page, cx2, cy2, gen_mm=3.2, yuk_mm=3.2, renk=hafif_gri, kalinlik_mm=0.36)
        _ciz_tik_mm(page, cx3, cy3, gen_mm=4.2, yuk_mm=4.2, renk=koyu_mavi, kalinlik_mm=0.58)
    elif tur == "silinmis_2_tik_4":
        cx2, cy2 = satir_merkezleri[1]
        cx4, cy4 = satir_merkezleri[3]
        _ciz_carpi_mm(page, cx2, cy2, gen_mm=3.4, yuk_mm=3.4, renk=silik_gri, kalinlik_mm=0.35)
        _ciz_tik_mm(page, cx4, cy4, gen_mm=4.2, yuk_mm=4.2, renk=koyu_mavi, kalinlik_mm=0.58)
    elif tur == "ust_cizili_1_tik_5":
        cx1, cy1 = satir_merkezleri[0]
        cx5, cy5 = satir_merkezleri[4]
        _ciz_ust_cizili_iptal_mm(page, cx1, cy1, renk=koyu_mavi)
        _ciz_tik_mm(page, cx5, cy5, gen_mm=4.2, yuk_mm=4.2, renk=koyu_mavi, kalinlik_mm=0.58)


def _doldur_planli_mevcut(bos_pdf: Path, hedef_pdf: Path) -> None:
    merkezler = _mevcut_form_hucre_merkezleri(bos_pdf)
    with pymupdf.open(bos_pdf) as doc:
        for madde in SATIR_PLANI:
            kod = f"OLCEK_{madde['no']:02d}"
            hucreler = merkezler[kod]
            s_idx = hucreler[0][0]
            satir_mm = [(cx, cy) for _, cx, cy in hucreler]
            _satir_isaretleri_ciz(doc[s_idx], satir_mm, madde)
        doc.save(hedef_pdf, garbage=4, deflate=True)


def _doldur_planli_aday(bos_pdf: Path, geometri: dict, hedef_pdf: Path) -> None:
    harita = {sr["alan_kodu"]: sr for sr in geometri["olcek_satirlari"]}
    with pymupdf.open(bos_pdf) as doc:
        for madde in SATIR_PLANI:
            sr = harita[f"OLCEK_{madde['no']:02d}"]
            satir_mm = [(k["x_mm"] + k["w_mm"] / 2.0, k["y_mm"] + k["h_mm"] / 2.0) for k in sr["kutular"]]
            _satir_isaretleri_ciz(doc[sr["sayfa"] - 1], satir_mm, madde)
        doc.save(hedef_pdf, garbage=4, deflate=True)


def _golge_ve_leke_ekle(pdf_yol: Path, hedef_pdf: Path, tohum: int = 50) -> None:
    """Taranmış PDF sayfalarına yatay gölge eğimi ve sabit tohumlu fotokopi toz/leke benekleri uygula."""
    rng = np.random.default_rng(tohum)
    with pymupdf.open(pdf_yol) as src, pymupdf.open() as dst:
        for page in src:
            imgs = page.get_images(full=True)
            info = src.extract_image(imgs[0][0])
            gri = cv2.imdecode(np.frombuffer(info["image"], np.uint8), cv2.IMREAD_GRAYSCALE)
            h, w = gri.shape
            egim = np.linspace(0.82, 1.02, w, dtype=np.float32)[None, :]
            bozuk = np.clip(gri.astype(np.float32) * egim, 0, 255).astype(np.uint8)
            for _ in range(90):
                lx = int(rng.integers(20, max(21, w - 20)))
                ly = int(rng.integers(20, max(21, h - 20)))
                r = int(rng.integers(1, 3))
                ton = int(rng.integers(85, 145))
                cv2.circle(bozuk, (lx, ly), r, ton, -1)
            ok, buf = cv2.imencode(".png", bozuk)
            if not ok:
                raise RuntimeError("Lekeli PNG kodlanamadı")
            yeni = dst.new_page(width=page.rect.width, height=page.rect.height)
            yeni.insert_image(yeni.rect, stream=buf.tobytes())
        dst.save(hedef_pdf, garbage=4, deflate=True)


def _hucre_farklari_mevcut(tarama_pdf: Path, bos_pdf: Path) -> list[dict]:
    """Mevcut formu ORB ile hizalayıp ortak ön işlemle (ışık dengeleme + şablon farkı) 26x5 hücre farkını döndür."""
    orb = MevcutORBHizalayici(bos_pdf)
    sablon_gors = {idx + 1: _isik_dengele(g) for idx, g in enumerate(orb.sablon_gors)}
    t_gors = okuyucu.pdf_sayfalari(str(tarama_pdf))
    hizlar = [orb.hizala(g) for g in t_gors]
    if not all(r["basarili"] for r in hizlar):
        raise RuntimeError("Mevcut form ORB hizalaması başarısız oldu")

    px_per_mm = orb.sablon_gors[0].shape[1] / A4_W_MM
    satir_verisi: list[dict] = []
    for r in hizlar:
        tip = r["tip"]
        duz = r["goruntu"]
        sab = sablon_gors[tip]
        fark = np.clip(sab.astype(np.int16) - duz.astype(np.int16), 0, 255).astype(np.uint8)
        cizgi_maske = okuyucu._cizgi_maskesi(orb.sablon_gors[tip - 1], "yatay") | okuyucu._cizgi_maskesi(
            orb.sablon_gors[tip - 1], "dikey"
        )
        cizgi_maske = cv2.dilate(cizgi_maske.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        sy = okuyucu.sayfa_yapisi(tip - 1, orb.sablon_gors[tip - 1])
        x_bant0 = sy.sutunlar[0][0]
        x_bant1 = sy.sutunlar[-1][1]
        for ry0, ry1 in sy.satirlar:
            y0, y1 = ry0 + MEVCUT_HUCRE_PAY_PX, ry1 - MEVCUT_HUCRE_PAY_PX
            hucreler = []
            hucre_kutulari = []
            for x0_s, x1_s in sy.sutunlar:
                x0, x1 = x0_s + MEVCUT_HUCRE_PAY_PX, x1_s - MEVCUT_HUCRE_PAY_PX
                hucreler.append(fark[y0:y1, x0:x1])
                hucre_kutulari.append((x0 - x_bant0, y0 - ry0, x1 - x_bant0, y1 - ry0))
            bant = fark[ry0:ry1, x_bant0:x_bant1].copy()
            # Yatay/dikey dış ve iç çizgilerden uzaklaş: yalnız satır içi orta bant ve dikey çizgi ±4 px maskeli
            bant[:MEVCUT_HUCRE_PAY_PX, :] = 0
            bant[max(0, (ry1 - ry0) - MEVCUT_HUCRE_PAY_PX):, :] = 0
            bant[cizgi_maske[ry0:ry1, x_bant0:x_bant1]] = 0
            satir_verisi.append({
                "sayfa": tip,
                "px_per_mm": px_per_mm,
                "hucreler": hucreler,
                "satir_bant": bant,
                "hucre_kutulari": hucre_kutulari,
            })

    satir_verisi.sort(key=lambda x: x["sayfa"])
    assert len(satir_verisi) == 26
    for i, sv in enumerate(satir_verisi, start=1):
        sv["no"] = i
    return satir_verisi


def _hucre_farklari_aday(tarama_pdf: Path, bos_pdf: Path, geometri: dict) -> list[dict]:
    """Aday formu köşe+kodla hizalayıp ortak ön işlemle 26x5 hücre farkını döndür."""
    aday_ok = AdayOkuyucu(bos_pdf, geometri)
    sablon_gors = {tip: _isik_dengele(g) for tip, g in aday_ok.sablon_gors.items()}
    t_gors = okuyucu.pdf_sayfalari(str(tarama_pdf))
    hizlar = [aday_ok.hizala_sayfa(g) for g in t_gors]
    if not all(r["basarili"] for r in hizlar):
        raise RuntimeError("Aday form köşe+kod hizalaması başarısız oldu")

    duz_harita = {r["tip"]: r["goruntu"] for r in hizlar}
    fark_harita = {
        tip: np.clip(sablon_gors[tip].astype(np.int16) - duz_harita[tip].astype(np.int16), 0, 255).astype(np.uint8)
        for tip in duz_harita
    }
    cizgi_harita = {}
    for tip, sgri in aday_ok.sablon_gors.items():
        bw = (sgri < 190).astype(np.uint8)
        cizgi_harita[tip] = cv2.dilate(bw, np.ones((9, 9), np.uint8)) > 0

    satir_verisi: list[dict] = []
    xb0_px, _ = aday_ok._mm_to_px(104.0, 0.0)
    xb1_px, _ = aday_ok._mm_to_px(194.0, 0.0)
    ix0, ix1 = int(round(xb0_px)), int(round(xb1_px))
    kenar_px = int(round(1.5 * aday_ok.px_per_mm))

    for idx, sr in enumerate(geometri["olcek_satirlari"], start=1):
        tip = sr["sayfa"]
        fark = fark_harita[tip]
        _, ry0_f = aday_ok._mm_to_px(0.0, sr["satir_y0_mm"])
        _, ry1_f = aday_ok._mm_to_px(0.0, sr["satir_y0_mm"] + sr["satir_h_mm"])
        ry0, ry1 = int(round(ry0_f)), int(round(ry1_f))
        hucreler = []
        hucre_kutulari = []
        for k in sr["kutular"]:
            pay = min(ADAY_KUTU_IC_PAY_MM, round(k["w_mm"] * 0.14, 3))
            x0, y0, x1, y1 = aday_ok._mm_kutu_px(k, pay_mm=pay)
            hucreler.append(fark[y0:y1, x0:x1])
            kx0, ky0, kx1, ky1 = aday_ok._mm_kutu_px(k, pay_mm=-1.0)
            hucre_kutulari.append((kx0 - ix0, ky0 - ry0, kx1 - ix0, ky1 - ry0))
        bant = fark[ry0:ry1, ix0:ix1].copy()
        bant[:kenar_px, :] = 0
        bant[max(0, (ry1 - ry0) - kenar_px):, :] = 0
        bant[:, :kenar_px] = 0
        bant[:, max(0, (ix1 - ix0) - kenar_px):] = 0
        bant[cizgi_harita[tip][ry0:ry1, ix0:ix1]] = 0
        satir_verisi.append({
            "no": idx,
            "sayfa": tip,
            "px_per_mm": aday_ok.px_per_mm,
            "hucreler": hucreler,
            "satir_bant": bant,
            "hucre_kutulari": hucre_kutulari,
        })
    return satir_verisi


def _yontem_doluluk_olcut(hucreler: list[np.ndarray], esik_ust: float, esik_alt: float) -> tuple[str, str | None, str, list[float]]:
    oranlar = [round(float((h > 40).mean()), 5) for h in hucreler]
    isaretli = [i + 1 for i, o in enumerate(oranlar) if o >= esik_ust]
    belirsiz = [i + 1 for i, o in enumerate(oranlar) if esik_alt <= o < esik_ust]
    if belirsiz:
        return "belirsiz", None, "insan incelemesi gerekli", oranlar
    if len(isaretli) > 1:
        return "çoklu", ";".join(map(str, isaretli)), "insan incelemesi gerekli", oranlar
    if len(isaretli) == 1:
        return "tek seçim", str(isaretli[0]), "otomatik kabul", oranlar
    return "boş", None, "otomatik kabul", oranlar


def _koridor_tasma_var_mi(sv: dict, secili_indeks: int | None) -> bool:
    """Kutular arası koridorda (veya seçili kutu dışında satır bandında) >= 0.45 mm² bağlı iz olup olmadığını kontrol et."""
    bant = sv["satir_bant"].copy()
    bh, bw_im = bant.shape
    if secili_indeks is not None:
        kx0, ky0, kx1, ky1 = sv["hucre_kutulari"][secili_indeks - 1]
        bant[max(0, ky0):min(bh, ky1), max(0, kx0):min(bw_im, kx1)] = 0
    bw = (bant >= 40).astype(np.uint8)
    n_comp, _, stats, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    mm2_per_px = 1.0 / (sv["px_per_mm"] ** 2)
    toplam_mm2 = 0.0
    for cid in range(1, n_comp):
        a_mm2 = float(stats[cid, cv2.CC_STAT_AREA]) * mm2_per_px
        if a_mm2 >= 0.25:
            toplam_mm2 += a_mm2
    return toplam_mm2 >= 0.70


def _yontem_bagli_iz_olcut(
    sv: dict, alan_ust_mm2: float, alan_alt_mm2: float, koridor_kontrol: bool = False
) -> tuple[str, str | None, str, list[float]]:
    hucreler = sv["hucreler"]
    px_per_mm = sv["px_per_mm"]
    mm2_per_px = 1.0 / (px_per_mm * px_per_mm)
    alanlar_mm2 = []
    for h in hucreler:
        bw = (h >= 22).astype(np.uint8)
        n_comp, _, stats, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
        toplam = 0.0
        for cid in range(1, n_comp):
            a_mm2 = float(stats[cid, cv2.CC_STAT_AREA]) * mm2_per_px
            if a_mm2 >= 0.15:  # 1-2 px tekil fotokopi lekesini ele
                toplam += a_mm2
        alanlar_mm2.append(round(toplam, 3))

    isaretli = [i + 1 for i, a in enumerate(alanlar_mm2) if a >= alan_ust_mm2]
    belirsiz = [i + 1 for i, a in enumerate(alanlar_mm2) if alan_alt_mm2 <= a < alan_ust_mm2]
    if belirsiz:
        return "belirsiz", None, "insan incelemesi gerekli", alanlar_mm2
    if len(isaretli) > 1:
        return "çoklu", ";".join(map(str, isaretli)), "insan incelemesi gerekli", alanlar_mm2
    if len(isaretli) == 1:
        if koridor_kontrol and _koridor_tasma_var_mi(sv, isaretli[0]):
            return "belirsiz", None, "insan incelemesi gerekli", alanlar_mm2
        return "tek seçim", str(isaretli[0]), "otomatik kabul", alanlar_mm2
    if koridor_kontrol and _koridor_tasma_var_mi(sv, None):
        return "belirsiz", None, "insan incelemesi gerekli", alanlar_mm2
    return "boş", None, "otomatik kabul", alanlar_mm2


def _degerlendir(satirlar: list[dict], yontem_fn) -> dict:
    """#50 ölçütlerine göre ham sayıları, hata türlerini, zor vakaları ve Fikrim yok sütununu değerlendir."""
    oto_toplam = dogru_oto = yanlis_oto = inceleme = 0
    gerekli_inceleme = yakalanan_inceleme = 0
    hata_turleri = {
        "isaretli_bos": 0,
        "bos_isaretli": 0,
        "yanlis_secenek": 0,
        "zor_vaka_oto_kabul": 0,
    }
    grup_ozet: dict[str, dict] = {}
    fikrim_yok = {"toplam": 0, "dogru": 0, "yanlis_oto": 0, "inceleme": 0}
    hatali_satirlar = []

    for sv, madde in zip(satirlar, SATIR_PLANI):
        durum, deger, karar, skorlar = yontem_fn(sv)
        grup = madde["grup"]
        g = grup_ozet.setdefault(grup, {"toplam": 0, "dogru_oto": 0, "inceleme": 0, "yanlis_oto": 0})
        g["toplam"] += 1

        dar_sutun = madde["cols"] == [3]
        if dar_sutun:
            fikrim_yok["toplam"] += 1

        if madde["karar"] == "insan incelemesi gerekli":
            gerekli_inceleme += 1

        if karar == "insan incelemesi gerekli":
            inceleme += 1
            g["inceleme"] += 1
            if madde["karar"] == "insan incelemesi gerekli":
                yakalanan_inceleme += 1
            if dar_sutun:
                fikrim_yok["inceleme"] += 1
            continue

        # Otomatik kabul edilen satırlar
        oto_toplam += 1
        if madde["karar"] == "insan incelemesi gerekli":
            yanlis_oto += 1
            g["yanlis_oto"] += 1
            hata_turleri["zor_vaka_oto_kabul"] += 1
            hatali_satirlar.append({"no": madde["no"], "tur": madde["tur"], "beklenen": "inceleme", "okunan": (durum, deger), "skor": skorlar})
            continue

        if durum == madde["durum"] and deger == madde["deger"]:
            dogru_oto += 1
            g["dogru_oto"] += 1
            if dar_sutun:
                fikrim_yok["dogru"] += 1
        else:
            yanlis_oto += 1
            g["yanlis_oto"] += 1
            if dar_sutun:
                fikrim_yok["yanlis_oto"] += 1
            if madde["durum"] == "boş" and durum != "boş":
                hata_turleri["bos_isaretli"] += 1
            elif madde["durum"] == "tek seçim" and durum == "boş":
                hata_turleri["isaretli_bos"] += 1
            else:
                hata_turleri["yanlis_secenek"] += 1
            hatali_satirlar.append({"no": madde["no"], "tur": madde["tur"], "beklenen": (madde["durum"], madde["deger"]), "okunan": (durum, deger), "skor": skorlar})

    return {
        "dogru_oto_orani": f"{dogru_oto}/{len(SATIR_PLANI)}",
        "yanlis_oto_orani": f"{yanlis_oto}/{oto_toplam}",
        "inceleme_yuk_orani": f"{inceleme}/{len(SATIR_PLANI)}",
        "gerekli_inceleme_yakalama": f"{yakalanan_inceleme}/{gerekli_inceleme}",
        "dogru_oto": dogru_oto,
        "yanlis_oto": yanlis_oto,
        "oto_toplam": oto_toplam,
        "inceleme": inceleme,
        "yakalanan_inceleme": yakalanan_inceleme,
        "gerekli_inceleme": gerekli_inceleme,
        "hata_turleri": hata_turleri,
        "fikrim_yok_dar_sutun": fikrim_yok,
        "grup_ozet": grup_ozet,
        "hatali_satirlar": hatali_satirlar,
    }


def karsilastirma_calistir(cikti_json: Path) -> dict:
    pilot_dir = KOK / "docs" / "arastirma" / "pilot-ornekleri"
    temiz_pdf = pilot_dir / "temiz.pdf"
    aday_bos_pdf = ADAY_DIR / "aday-form-bos.pdf"
    geometri = json.loads((ADAY_DIR / "aday-form-geometri.json").read_text(encoding="utf-8"))
    tt = _tarama_taklidi_yukle()

    rapor: dict = {
        "gercek_tarama_gozlemi": _gercek_tarama_gozlemi(),
        "formlar": {},
    }

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        mevcut_bos_pdf = tmp_dir / "mevcut-bos-taban.pdf"
        _mevcut_bos_taban_olustur(temiz_pdf, mevcut_bos_pdf)

        mevcut_dolu_pdf = tmp_dir / "mevcut-planli.pdf"
        aday_dolu_pdf = tmp_dir / "aday-planli.pdf"
        _doldur_planli_mevcut(mevcut_bos_pdf, mevcut_dolu_pdf)
        _doldur_planli_aday(aday_bos_pdf, geometri, aday_dolu_pdf)

        for form_ad, bos_p, dolu_p in [
            ("mevcut_form", mevcut_bos_pdf, mevcut_dolu_pdf),
            ("aday_form_v1", aday_bos_pdf, aday_dolu_pdf),
        ]:
            kosullar: dict = {}
            with pymupdf.open(dolu_p) as src:
                tarama_300 = tmp_dir / f"{form_ad}-300dpi.pdf"
                tt.ornek_uret(src, tarama_300, 300, 0.7, (1.5, 2.0), 85)

                tarama_200_ham = tmp_dir / f"{form_ad}-200dpi-ham.pdf"
                tt.ornek_uret(src, tarama_200_ham, 200, 1.25, (2.0, 3.0), 60)
                tarama_200 = tmp_dir / f"{form_ad}-200dpi-golge-leke.pdf"
                _golge_ve_leke_ekle(tarama_200_ham, tarama_200, tohum=50)

            for kosul_ad, t_pdf in [("300dpi_duz", tarama_300), ("200dpi_golge_leke", tarama_200)]:
                if form_ad == "mevcut_form":
                    satirlar = _hucre_farklari_mevcut(t_pdf, bos_p)
                else:
                    satirlar = _hucre_farklari_aday(t_pdf, bos_p, geometri)

                yontemler: dict = {}
                for ad, u, a in DOLULUK_AYARLARI:
                    yontemler[ad] = _degerlendir(
                        satirlar, lambda sv, eu=u, ea=a: _yontem_doluluk_olcut(sv["hucreler"], eu, ea)
                    )
                for ad, u, a, kk in BAGLI_AYARLARI:
                    yontemler[ad] = _degerlendir(
                        satirlar, lambda sv, au=u, aa=a, kor=kk: _yontem_bagli_iz_olcut(sv, au, aa, koridor_kontrol=kor)
                    )
                kosullar[kosul_ad] = yontemler
            rapor["formlar"][form_ad] = kosullar

    cikti_json.parent.mkdir(parents=True, exist_ok=True)
    cikti_json.write_text(json.dumps(rapor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rapor


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cikti",
        type=Path,
        default=Path("olcum-50-isaret.json"),
        help="Ölçüm JSON çıktısı yolu",
    )
    args = parser.parse_args()
    rapor = karsilastirma_calistir(args.cikti)
    for form_ad, kosullar in rapor["formlar"].items():
        print(f"\n=== {form_ad} ===")
        for kosul_ad, yontemler in kosullar.items():
            print(f"  [{kosul_ad}]")
            for y_ad, s in yontemler.items():
                print(
                    f"    {y_ad:22s}: dogru={s['dogru_oto_orani']} | yanlis={s['yanlis_oto_orani']} "
                    f"| inc={s['inceleme_yuk_orani']} | zor_yak={s['gerekli_inceleme_yakalama']} "
                    f"| fikrim_yok={s['fikrim_yok_dar_sutun']} | hatalar={s['hata_turleri']}"
                )


if __name__ == "__main__":
    main()
