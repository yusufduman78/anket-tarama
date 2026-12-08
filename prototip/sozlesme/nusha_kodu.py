"""aday-v2 nüsha numarası optik kodu: sözleşme, CRC-5 hata denetimi ve sentetik üretim (#105).

Her sayfanın sağ altındaki nüsha kodu alanı (sayfa içerik sınırının altında ve alt köşe
karelerinin dikey merkezinde) üstteki 16 bitlik optik kodla aynı yüksek karşıtlıklı ikili kare
biçimini kullanır:

    [1, 1] + 16 bit nüsha_no (1..65.535) + 5 bit CRC-5-USB + [0] = 24 bit

Okunur etiket (`N-000037`) şeridin soluna basılır ve katılımcı kimliği taşımaz (#19).
"""
from __future__ import annotations

import copy
import math
from pathlib import Path
from typing import Sequence

import numpy as np
import pymupdf

MM = 72.0 / 25.4

NUSHA_X0_MM = 102.0
NUSHA_Y0_MM = 283.7
NUSHA_BOYUT_MM = 2.6
NUSHA_ADIM_MM = 3.4
NUSHA_BASLANGIC_BITLER = [1, 1]
NUSHA_BITIS_BITLER = [0]
NUSHA_NO_BIT_SAYISI = 16
MAX_NUSHA_NO = (1 << NUSHA_NO_BIT_SAYISI) - 1  # 65535
NUSHA_CRC_BIT_SAYISI = 5
NUSHA_CRC_POLINOM = 0x05  # x^5 + x^2 + 1 (CRC-5-USB ilkel polinomu)
NUSHA_CRC_BASLANGIC = 0x1F
NUSHA_CRC_SON_XOR = 0x1F
NUSHA_BIT_SAYISI = (
    len(NUSHA_BASLANGIC_BITLER)
    + NUSHA_NO_BIT_SAYISI
    + NUSHA_CRC_BIT_SAYISI
    + len(NUSHA_BITIS_BITLER)
)
NUSHA_HATA_DENETIMI = "crc5"
NUSHA_ETIKET_ONEKI = "N-"
NUSHA_ETIKET_BASAMAK = 6
NUSHA_ETIKET_X_MM = 83.0
NUSHA_ETIKET_Y_MM = 286.2


def _nusha_no_dogrula(nusha_no: int, en_fazla: int = MAX_NUSHA_NO) -> int:
    if isinstance(nusha_no, bool) or not isinstance(nusha_no, int):
        raise ValueError(f"nusha_no tam sayı olmalı (1..{en_fazla}): {nusha_no!r}")
    if not (1 <= nusha_no <= en_fazla):
        raise ValueError(f"nusha_no 1..{en_fazla} aralığında olmalı: {nusha_no}")
    return nusha_no


def nusha_kodu_etiketi(
    nusha_no: int,
    onek: str = NUSHA_ETIKET_ONEKI,
    basamak: int = NUSHA_ETIKET_BASAMAK,
) -> str:
    """Nüsha numarasını okunur etikete dönüştür (ör. `37` -> `'N-000037'`)."""
    no = _nusha_no_dogrula(nusha_no)
    return f"{onek}{no:0{basamak}d}"


def nusha_crc5(
    nusha_no: int,
    veri_bit_sayisi: int = NUSHA_NO_BIT_SAYISI,
    crc_bit_sayisi: int = NUSHA_CRC_BIT_SAYISI,
    polinom: int = NUSHA_CRC_POLINOM,
    baslangic: int = NUSHA_CRC_BASLANGIC,
    son_xor: int = NUSHA_CRC_SON_XOR,
) -> int:
    """Nüsha numarası için MSB-ilk CRC denetim değerini hesaplar."""
    _nusha_no_dogrula(nusha_no, (1 << veri_bit_sayisi) - 1)
    maske = (1 << crc_bit_sayisi) - 1
    en_ust_bit = 1 << (crc_bit_sayisi - 1)
    kaydirici = baslangic & maske
    for i in range(veri_bit_sayisi - 1, -1, -1):
        bit = (nusha_no >> i) & 1
        ust = 1 if (kaydirici & en_ust_bit) else 0
        kaydirici = (kaydirici << 1) & maske
        if ust ^ bit:
            kaydirici ^= polinom
    return (kaydirici ^ son_xor) & maske


def _sonlu_sayi(deger: object, ad: str) -> float:
    if isinstance(deger, bool) or not isinstance(deger, (int, float)) or not math.isfinite(float(deger)):
        raise ValueError(f"nusha_kodu.{ad} sonlu bir sayı olmalı: {deger!r}")
    return float(deger)


def _tam_sayi(deger: object, ad: str, en_az: int = 1, en_cok: int | None = None) -> int:
    if isinstance(deger, bool) or not isinstance(deger, int):
        raise ValueError(f"nusha_kodu.{ad} tam sayı olmalı: {deger!r}")
    if deger < en_az or (en_cok is not None and deger > en_cok):
        raise ValueError(f"nusha_kodu.{ad} geçersiz aralıkta ({deger})")
    return deger


def _bit_listesi(deger: object, ad: str) -> list[int]:
    if not isinstance(deger, list) or not deger:
        raise ValueError(f"nusha_kodu.{ad} boş olmayan 0/1 listesi olmalı: {deger!r}")
    if any(isinstance(b, bool) or b not in (0, 1) for b in deger):
        raise ValueError(f"nusha_kodu.{ad} yalnızca 0 veya 1 içermeli: {deger!r}")
    return list(deger)


def nusha_kodu_sozlesmesini_dogrula(geometri: dict) -> dict | None:
    """`geometri.json` içindeki `nusha_kodu` tanımını doğrular.

    `aday-v1` gibi nüsha kodsuz şablonlarda (`nusha_kodu` anahtarı yoksa ve sürüm
    `aday-v2` değilse) `None` döner. `aday-v2` sözleşmelerinde veya `nusha_kodu`
    anahtarı verilmişse eksik/boş/geçersiz tanım `ValueError` ile reddedilir.
    """
    if not isinstance(geometri, dict):
        raise ValueError("Sözleşme geometrisi bir sözlük olmalı.")
    surum = str(geometri.get("sablon_surumu") or "").strip().lower()
    v2_zorunlu = surum == "aday-v2" or surum.startswith("aday-v2-") or surum.startswith("aday-v2.")
    anahtar_var = "nusha_kodu" in geometri
    if not v2_zorunlu and not anahtar_var:
        return None

    nc = geometri.get("nusha_kodu")
    if not isinstance(nc, dict) or not nc:
        raise ValueError("Sözleşmede geçerli ve boş olmayan 'nusha_kodu' tanımı zorunludur.")

    x0_mm = _sonlu_sayi(nc.get("x0_mm"), "x0_mm")
    y0_mm = _sonlu_sayi(nc.get("y0_mm"), "y0_mm")
    boyut_mm = _sonlu_sayi(nc.get("boyut_mm"), "boyut_mm")
    adim_mm = _sonlu_sayi(nc.get("adim_mm"), "adim_mm")
    if boyut_mm <= 0:
        raise ValueError(f"nusha_kodu.boyut_mm pozitif olmalı: {boyut_mm}")
    if adim_mm < boyut_mm:
        raise ValueError(f"nusha_kodu.adim_mm ({adim_mm}) boyut_mm ({boyut_mm}) değerinden küçük olamaz.")

    bas = _bit_listesi(nc.get("baslangic_bitler"), "baslangic_bitler")
    son = _bit_listesi(nc.get("bitis_bitler"), "bitis_bitler")
    if set(bas + son) != {0, 1}:
        raise ValueError("nusha_kodu çerçeve bitleri hem 0 hem 1 içermeli.")

    nb = _tam_sayi(nc.get("nusha_bit_sayisi"), "nusha_bit_sayisi", en_az=1, en_cok=32)
    db = _tam_sayi(nc.get("denetim_bit_sayisi"), "denetim_bit_sayisi", en_az=1)
    bit_sayisi = _tam_sayi(nc.get("bit_sayisi"), "bit_sayisi", en_az=1)
    beklenen_bit = len(bas) + nb + db + len(son)
    if bit_sayisi != beklenen_bit:
        raise ValueError(f"nusha_kodu.bit_sayisi ({bit_sayisi}) beklenen toplamla ({beklenen_bit}) uyuşmuyor.")

    _tam_sayi(nc.get("max_nusha_no"), "max_nusha_no", en_az=1, en_cok=(1 << nb) - 1)

    denetim = str(nc.get("hata_denetimi") or "").strip().lower()
    if denetim == "crc5":
        if db != NUSHA_CRC_BIT_SAYISI:
            raise ValueError(f"CRC-5 denetimi için denetim_bit_sayisi={NUSHA_CRC_BIT_SAYISI} olmalı: {db}")
        polinom = _tam_sayi(
            nc.get("crc_polinom", NUSHA_CRC_POLINOM), "crc_polinom", en_cok=(1 << db) - 1,
        )
        if polinom % 2 == 0:
            raise ValueError(f"nusha_kodu.crc_polinom sabit terim içermeli: {polinom}")
    elif denetim == "parite":
        if db != 1:
            raise ValueError(f"parite denetimi için denetim_bit_sayisi=1 olmalı: {db}")
    else:
        raise ValueError(f"Desteklenmeyen nusha_kodu.hata_denetimi: {denetim!r}")

    sb = geometri.get("sayfa_boyutu_mm") or {}
    sw = _sonlu_sayi(sb.get("w", 210.0), "sayfa_boyutu_mm.w")
    sh = _sonlu_sayi(sb.get("h", 297.0), "sayfa_boyutu_mm.h")
    x_son = x0_mm + (bit_sayisi - 1) * adim_mm + boyut_mm
    y_son = y0_mm + boyut_mm
    if x0_mm < 0 or y0_mm < 0 or x_son > sw or y_son > sh:
        raise ValueError(f"nusha_kodu konumu sayfa sınırları ({sw}x{sh} mm) dışına taşıyor.")

    return nc


def nusha_kodu_sozlesmesi() -> dict:
    """`geometri.json['nusha_kodu']` sözleşmesinin standart aday-v2 alanlarını döndürür."""
    return {
        "x0_mm": NUSHA_X0_MM,
        "y0_mm": NUSHA_Y0_MM,
        "boyut_mm": NUSHA_BOYUT_MM,
        "adim_mm": NUSHA_ADIM_MM,
        "bit_sayisi": NUSHA_BIT_SAYISI,
        "baslangic_bitler": list(NUSHA_BASLANGIC_BITLER),
        "bitis_bitler": list(NUSHA_BITIS_BITLER),
        "nusha_bit_sayisi": NUSHA_NO_BIT_SAYISI,
        "max_nusha_no": MAX_NUSHA_NO,
        "hata_denetimi": NUSHA_HATA_DENETIMI,
        "denetim_bit_sayisi": NUSHA_CRC_BIT_SAYISI,
        "crc_polinom": NUSHA_CRC_POLINOM,
        "crc_baslangic": NUSHA_CRC_BASLANGIC,
        "crc_son_xor": NUSHA_CRC_SON_XOR,
        "etiket_oneki": NUSHA_ETIKET_ONEKI,
        "etiket_basamak": NUSHA_ETIKET_BASAMAK,
        "etiket_x_mm": NUSHA_ETIKET_X_MM,
        "etiket_y_mm": NUSHA_ETIKET_Y_MM,
    }


def _sozlesme_parametreleri(nc: dict | None) -> dict:
    temel = nusha_kodu_sozlesmesi()
    if nc:
        temel.update(nc)
    return temel


def nusha_bitleri_uret(nusha_no: int, nc: dict | None = None) -> list[int]:
    """Verilen nüsha numarası için çerçeveli + hata denetimli bit dizisini üretir."""
    p = _sozlesme_parametreleri(nc)
    nb = int(p["nusha_bit_sayisi"])
    en_fazla = int(p.get("max_nusha_no", (1 << nb) - 1))
    no = _nusha_no_dogrula(nusha_no, min(en_fazla, (1 << nb) - 1))

    veri_bitleri = [(no >> i) & 1 for i in range(nb - 1, -1, -1)]
    denetim_turu = str(p.get("hata_denetimi", NUSHA_HATA_DENETIMI)).lower()
    db = int(p["denetim_bit_sayisi"])
    if denetim_turu == "crc5":
        crc = nusha_crc5(
            no,
            veri_bit_sayisi=nb,
            crc_bit_sayisi=db,
            polinom=int(p.get("crc_polinom", NUSHA_CRC_POLINOM)),
            baslangic=int(p.get("crc_baslangic", NUSHA_CRC_BASLANGIC)),
            son_xor=int(p.get("crc_son_xor", NUSHA_CRC_SON_XOR)),
        )
        denetim_bitleri = [(crc >> i) & 1 for i in range(db - 1, -1, -1)]
    elif denetim_turu == "parite":
        if db != 1:
            raise ValueError(f"parite denetimi için denetim_bit_sayisi=1 olmalı: {db}")
        denetim_bitleri = [sum(veri_bitleri) % 2]
    else:
        raise ValueError(f"Desteklenmeyen nüsha kodu hata denetimi: {denetim_turu!r}")

    return list(p["baslangic_bitler"]) + veri_bitleri + denetim_bitleri + list(p["bitis_bitler"])


def nusha_bitlerini_coz(
    bitler: Sequence[int],
    nc: dict | None = None,
) -> tuple[int | None, str | None]:
    """Okunan bit şeridini çerçeve ve CRC/parite açısından doğrula: `(nusha_no, hata)`."""
    p = _sozlesme_parametreleri(nc)
    bas = list(p["baslangic_bitler"])
    son = list(p["bitis_bitler"])
    nb = int(p["nusha_bit_sayisi"])
    db = int(p["denetim_bit_sayisi"])
    beklenen_uzunluk = len(bas) + nb + db + len(son)

    if len(bitler) != beklenen_uzunluk:
        return None, f"nüsha kodu bit uzunluğu tutmuyor ({len(bitler)} != {beklenen_uzunluk})"
    okunan = list(bitler)
    if any(isinstance(b, bool) or b not in (0, 1) for b in okunan):
        return None, "nüsha kodu bitleri 0/1 dışında değer içeriyor"
    if okunan[:len(bas)] != bas or (son and okunan[-len(son):] != son):
        return None, "nüsha kodu çerçevesi tutmuyor"

    veri_bas = len(bas)
    denetim_bas = veri_bas + nb
    veri_bitleri = okunan[veri_bas:denetim_bas]
    denetim_bitleri = okunan[denetim_bas:denetim_bas + db]

    nusha_no = int("".join(str(b) for b in veri_bitleri), 2)
    en_fazla = int(p.get("max_nusha_no", (1 << nb) - 1))
    if not (1 <= nusha_no <= en_fazla):
        return None, f"nüsha numarası geçerli aralık dışında ({nusha_no})"

    denetim_turu = str(p.get("hata_denetimi", NUSHA_HATA_DENETIMI)).lower()
    if denetim_turu == "crc5":
        beklenen_crc = nusha_crc5(
            nusha_no,
            veri_bit_sayisi=nb,
            crc_bit_sayisi=db,
            polinom=int(p.get("crc_polinom", NUSHA_CRC_POLINOM)),
            baslangic=int(p.get("crc_baslangic", NUSHA_CRC_BASLANGIC)),
            son_xor=int(p.get("crc_son_xor", NUSHA_CRC_SON_XOR)),
        )
        okunan_crc = int("".join(str(b) for b in denetim_bitleri), 2)
        if okunan_crc != beklenen_crc:
            return None, "nüsha kodu CRC denetimi tutmuyor"
    elif denetim_turu == "parite":
        if db != 1:
            return None, f"geçersiz parite bit sayısı ({db})"
        if sum(veri_bitleri) % 2 != denetim_bitleri[0]:
            return None, "nüsha kodu paritesi tutmuyor"
    else:
        return None, f"desteklenmeyen hata denetimi ({denetim_turu})"

    return nusha_no, None


def aday_v2_sentetik_sozlesme(aday_v1_geometri: dict, sablon_surumu: str = "aday-v2") -> dict:
    """Mevcut `aday-v1` geometrisini bozmadan `nusha_kodu` alanlı `aday-v2` sözleşmesi türetir."""
    geo = copy.deepcopy(aday_v1_geometri)
    geo["sablon_surumu"] = sablon_surumu
    geo["nusha_kodu"] = nusha_kodu_sozlesmesi()
    return geo


def _rect_mm(x_mm: float, y_mm: float, w_mm: float, h_mm: float) -> pymupdf.Rect:
    return pymupdf.Rect(x_mm * MM, y_mm * MM, (x_mm + w_mm) * MM, (y_mm + h_mm) * MM)


def nusha_kodu_ciz(
    page: pymupdf.Page,
    nusha_no: int,
    nc: dict | None = None,
    fontname: str = "helv",
) -> list[int]:
    """PDF sayfasının sağ alt nüsha bölgesine okunur etiket ve 24 bitlik optik nüsha kodunu çizer."""
    p = _sozlesme_parametreleri(nc)
    bitler = nusha_bitleri_uret(nusha_no, p)

    # Mevcut boş `Nüsha Kodu (isteğe bağlı)` kutusunu ve yazısını temizle
    x_temiz = min(float(p["etiket_x_mm"]), float(p["x0_mm"])) - 2.0
    x_sag = max(190.0, float(p["x0_mm"]) + (len(bitler) - 1) * float(p["adim_mm"]) + float(p["boyut_mm"]) + 2.0)
    page.draw_rect(
        _rect_mm(x_temiz, float(p["y0_mm"]) - 2.0, x_sag - x_temiz, float(p["boyut_mm"]) + 4.0),
        color=None,
        fill=(1, 1, 1),
    )

    etiket = nusha_kodu_etiketi(
        nusha_no,
        onek=str(p.get("etiket_oneki", NUSHA_ETIKET_ONEKI)),
        basamak=int(p.get("etiket_basamak", NUSHA_ETIKET_BASAMAK)),
    )
    page.insert_text(
        pymupdf.Point(float(p["etiket_x_mm"]) * MM, float(p["etiket_y_mm"]) * MM),
        etiket,
        fontname=fontname,
        fontsize=7.2,
        color=(0.25, 0.25, 0.25),
    )

    for i, bit in enumerate(bitler):
        bx = float(p["x0_mm"]) + i * float(p["adim_mm"])
        r = _rect_mm(bx, float(p["y0_mm"]), float(p["boyut_mm"]), float(p["boyut_mm"]))
        if bit == 1:
            page.draw_rect(r, color=(0, 0, 0), fill=(0, 0, 0), width=0.45)
        else:
            page.draw_rect(r, color=(0.72, 0.72, 0.72), fill=(1, 1, 1), width=0.40)

    return bitler


def nusha_kodlu_goruntuler(
    kaynak_pdf: str | Path,
    nusha_no: int | Sequence[int],
    nc: dict | None = None,
    dpi: int = 300,
) -> list[np.ndarray]:
    """Bir PDF'i bellekte kopyalayıp sayfalarına nüsha kodu basılmış gri görüntüler döndürür."""
    with pymupdf.open(kaynak_pdf) as doc:
        sayfa_sayisi = len(doc)
        if isinstance(nusha_no, Sequence) and not isinstance(nusha_no, (str, bytes)):
            nolari = list(nusha_no)
            if len(nolari) != sayfa_sayisi:
                raise ValueError(
                    f"Sayfa sayısı ({sayfa_sayisi}) ile nüsha no sayısı ({len(nolari)}) uyuşmuyor."
                )
        else:
            nolari = [int(nusha_no)] * sayfa_sayisi

        goruntuler: list[np.ndarray] = []
        for page, no in zip(doc, nolari):
            nusha_kodu_ciz(page, no, nc)
            pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
            goruntuler.append(
                np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()
            )
    return goruntuler
