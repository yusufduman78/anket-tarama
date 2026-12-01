"""Ölçek inceleme kuyruğu için soru metni + 5 şıklı satır kırpıcı (#34, #18, #61).

`prototip/olcek/` modülüne dokunmadan (açık PR #48 ile çakışmadan) mevcut
`okuyucu` sayfa yapısı ve şablon hizalama çıktılarını kullanarak incelemeye
giden ölçek satırlarının kırpım PNG'lerini üretir:
- Kırpım yatayda sol soru metni sınırından beşinci şıkkın sağ çerçevesine
  kadar uzanır; operatör PDF açmadan hem soruyu hem tüm şıkları görür.
- İşaret satırın üst veya alt ayırıcısına taşıyorsa (tablo çizgileri
  dışlandıktan sonra sınır bandında koyu piksel varsa) komşu üst/alt satırlar
  da kırpıma katılır.
- İki sayfaya bölünen satırlarda (`bolunen-satir.pdf`) parçalar dikey olarak
  tek görüntüde birleştirilir; eksik sayfadaki (`görüntü eksik`) satırlar
  atlıp `kirpim_referansi=None` kalır.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

import cv2
import numpy as np

from prototip.olcek import okuyucu

YATAY_KENAR_PAYI = 8
DIKEY_KENAR_PAYI = 6
CIZGI_DISLAMA_PAYI = 3
SUTUN_IC_PAYI = 4
SINIR_KOMSU_DIS_PAY = 4
SINIR_SATIR_IC_PAY = 7
AYIRICI_KOMSU_BOSLUK = 5
TASMA_KOYU = 160
TASMA_MIN_PIKSEL = 6
SINIR_KOMSU_YEDEK_PAY = 24
PARCA_AYIRICI_YUKSEKLIK = 4
PARCA_AYIRICI_DEGER = 180


@dataclass
class OlcekSatirKirpimi:
    """Bir ölçek sorusu için üretilen operatör inceleme kırpımı."""

    alan_kodu: str
    sayfa_indeksleri: tuple[int, ...]
    kutu: tuple[int, int, int, int]
    goruntu: np.ndarray
    ust_tasma: bool
    alt_tasma: bool
    komsu_satir_dahil: bool
    kirpim_referansi: str | None = None


def _guvenli_dosya_oneki(ad: str) -> str:
    temiz = re.sub(r"[^A-Za-z0-9._-]+", "_", ad).strip("._")
    return temiz or "form"


def _png_yaz(yol: Path, goruntu: np.ndarray) -> str:
    """Unicode dosya yollarında (Windows dahil) güvenli PNG yazımı."""
    ok, tampon = cv2.imencode(".png", goruntu)
    if not ok:
        raise OSError(f"PNG kodlanamadı: {yol}")
    yol.write_bytes(tampon.tobytes())
    return str(yol)


def _cizgi_maskesi_birlesik(
    gri: np.ndarray,
    dikey: np.ndarray | None = None,
) -> np.ndarray:
    """Yatay ve dikey tablo çizgilerini kapsayan genişletilmiş maske üret."""
    yatay = okuyucu._cizgi_maskesi(gri, "yatay")
    dikey_maske = dikey if dikey is not None else okuyucu._cizgi_maskesi(gri, "dikey")
    birlesik = (yatay | dikey_maske).astype(np.uint8)
    cekirdek = np.ones((3, 3), np.uint8)
    return cv2.dilate(birlesik, cekirdek) > 0


def _tablo_sol_sinir(dikey: np.ndarray, y0: int, y1: int, secenek_sol: int) -> int:
    """Soru metni sütununun sol dış çerçeve x koordinatını dikey çizgiden bul."""
    arama_sag = max(1, secenek_sol - 10)
    alt_y0 = max(0, y0)
    alt_y1 = min(dikey.shape[0], y1)
    aralik = dikey[alt_y0:alt_y1, :arama_sag]
    if aralik.size:
        esik = max(20, int(aralik.shape[0] * 0.25))
        xs = [a for a, _ in okuyucu._grupla(np.where(aralik.sum(axis=0) > esik)[0], bosluk=6)]
        if xs:
            return xs[0]
    xs_tum = [
        a
        for a, _ in okuyucu._grupla(
            np.where(dikey[:, :arama_sag].sum(axis=0) > 30)[0],
            bosluk=6,
        )
    ]
    return xs_tum[0] if xs_tum else 0


def satir_tasma_kontrolu(
    gri: np.ndarray,
    cizgi_maskesi: np.ndarray,
    y0: int,
    y1: int,
    sutunlar: list[tuple[int, int]],
    ust_komsu_var: bool = False,
    alt_komsu_var: bool = False,
) -> tuple[bool, bool]:
    """Satırın üst veya alt sınır bölgesinde çizgi dışı mürekkep taşması olup olmadığını kontrol et."""
    yukseklik = y1 - y0
    if yukseklik <= 2 * CIZGI_DISLAMA_PAYI + 2 or not sutunlar:
        return False, False

    h, w = gri.shape[:2]
    ust_y0 = max(0, y0 - SINIR_KOMSU_DIS_PAY) if ust_komsu_var else max(0, y0 + CIZGI_DISLAMA_PAYI)
    ust_y1 = max(ust_y0, min(h, y1, y0 + SINIR_SATIR_IC_PAY))
    alt_y0 = max(0, y0, y1 - SINIR_KOMSU_DIS_PAY)
    alt_y1 = max(
        alt_y0,
        min(h, y1 + SINIR_SATIR_IC_PAY) if alt_komsu_var else min(h, y1),
    )

    murekkep = (gri < TASMA_KOYU) & (~cizgi_maskesi)
    ust_koyu = 0
    alt_koyu = 0
    for cx0, cx1 in sutunlar:
        x0 = max(0, cx0 + SUTUN_IC_PAYI)
        x1 = min(w, cx1 - SUTUN_IC_PAYI)
        if x1 <= x0:
            continue
        if ust_y1 > ust_y0:
            ust_koyu += int(murekkep[ust_y0:ust_y1, x0:x1].sum())
        if alt_y1 > alt_y0:
            alt_koyu += int(murekkep[alt_y0:alt_y1, x0:x1].sum())

    return ust_koyu >= TASMA_MIN_PIKSEL, alt_koyu >= TASMA_MIN_PIKSEL


def _parcalari_birlestir(parcalar: list[np.ndarray]) -> np.ndarray:
    """Birden çok sayfa parçasını ince gri bir ayırıcıyla dikey olarak birleştir."""
    if len(parcalar) == 1:
        return parcalar[0]
    en_genis = max(p.shape[1] for p in parcalar)
    ayirici = np.full((PARCA_AYIRICI_YUKSEKLIK, en_genis), PARCA_AYIRICI_DEGER, dtype=parcalar[0].dtype)
    duzenli: list[np.ndarray] = []
    for idx, parca in enumerate(parcalar):
        if parca.shape[1] < en_genis:
            eksik = en_genis - parca.shape[1]
            parca = np.pad(parca, ((0, 0), (0, eksik)), constant_values=255)
        if idx > 0:
            duzenli.append(ayirici)
        duzenli.append(parca)
    return np.vstack(duzenli)


def olcek_satir_kirpimlari_uret(
    pdf: str,
    sablon: okuyucu.Sablon,
    hedef_alanlar: set[str] | list[str] | tuple[str, ...],
    sayfa_gruplamasi: str | None = None,
    kirpim_klasoru: str | None = None,
    form_id: str | None = None,
) -> dict[str, OlcekSatirKirpimi]:
    """Hedef ölçek soruları için soru metni + 5 şıkkı kapsayan satır kırpımları üret."""
    hedef = set(hedef_alanlar)
    if not hedef:
        return {}

    goruntuler = okuyucu.pdf_sayfalari(pdf)
    yapilar = [okuyucu.sayfa_yapisi(i, g) for i, g in enumerate(goruntuler)]
    tipler = [s.tip for s in yapilar]

    if len(yapilar) > 1 and sayfa_gruplamasi != "doğrulanmış":
        return {}
    if None in tipler or len(set(tipler)) != len(tipler):
        return {}

    yapilar.sort(key=lambda s: s.tip)
    eksik_sayfalar = [t for t in (1, 2) if t not in tipler]

    satir_parcalari: list[list[tuple[okuyucu.SayfaYapisi, int, int, int]]] = []
    for s in yapilar:
        for n, (y0, y1) in enumerate(s.satirlar):
            parca = (s, n, y0, y1)
            devam = (
                n == 0
                and not s.ustte_baslik
                and bool(satir_parcalari)
                and yapilar[0].altta_yarim
                and s.tip == 2
            )
            if devam:
                satir_parcalari[-1].append(parca)
            else:
                satir_parcalari.append([parca])

    s1 = sablon.sayfa1_soru
    if eksik_sayfalar == [2]:
        sablon_bas, sablon_son = 0, s1 + (1 if yapilar[0].altta_yarim else 0)
    elif eksik_sayfalar == [1]:
        sablon_bas, sablon_son = s1, okuyucu.SORU_SAYISI
    else:
        sablon_bas, sablon_son = 0, okuyucu.SORU_SAYISI

    yukseklikler = [sum(y1 - y0 for _, _, y0, y1 in p) for p in satir_parcalari]
    hizalama = okuyucu.hizala(yukseklikler, sablon.yukseklikler, sablon_bas, sablon_son)
    varsayilan_sutunlar = yapilar[0].sutunlar or (yapilar[-1].sutunlar if yapilar else [])
    if hizalama is None or not varsayilan_sutunlar:
        return {}

    kirpim_kok: Path | None = None
    if kirpim_klasoru:
        kirpim_kok = Path(kirpim_klasoru)
        kirpim_kok.mkdir(parents=True, exist_ok=True)
    onek = _guvenli_dosya_oneki(form_id or Path(pdf).stem)

    onbellek: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    sonuc: dict[str, OlcekSatirKirpimi] = {}

    for parcalar, (ilk, adet, _fark) in zip(satir_parcalari, hizalama):
        kodlar = [okuyucu.alan_kodu(i) for i in range(ilk, ilk + adet)]
        eslesen_kodlar = [k for k in kodlar if k in hedef]
        if not eslesen_kodlar:
            continue

        kirpilan_parcalar: list[np.ndarray] = []
        sayfa_indeksleri: list[int] = []
        ilk_kutu: tuple[int, int, int, int] | None = None
        ust_tasma_bayrak = False
        alt_tasma_bayrak = False
        komsu_dahil = False

        son_parca_indeksi = len(parcalar) - 1
        for p_idx, (sy, sira_no, y0, y1) in enumerate(parcalar):
            gri = goruntuler[sy.indeks]
            h, w = gri.shape[:2]
            sutunlar = sy.sutunlar or varsayilan_sutunlar

            if sy.indeks not in onbellek:
                dikey = okuyucu._cizgi_maskesi(gri, "dikey")
                cizgi_maskesi = _cizgi_maskesi_birlesik(gri, dikey=dikey)
                onbellek[sy.indeks] = (dikey, cizgi_maskesi)
            dikey, cizgi_maskesi = onbellek[sy.indeks]

            ust_komsu_var = (
                p_idx == 0
                and sira_no > 0
                and (y0 - sy.satirlar[sira_no - 1][1] <= AYIRICI_KOMSU_BOSLUK)
            )
            alt_komsu_var = (
                p_idx == son_parca_indeksi
                and sira_no + 1 < len(sy.satirlar)
                and (sy.satirlar[sira_no + 1][0] - y1 <= AYIRICI_KOMSU_BOSLUK)
            )
            u_tasma, a_tasma = satir_tasma_kontrolu(
                gri,
                cizgi_maskesi,
                y0,
                y1,
                sutunlar,
                ust_komsu_var=ust_komsu_var,
                alt_komsu_var=alt_komsu_var,
            )
            crop_y0, crop_y1 = y0, y1

            if p_idx == 0 and u_tasma:
                ust_tasma_bayrak = True
                if ust_komsu_var:
                    crop_y0 = sy.satirlar[sira_no - 1][0]
                    komsu_dahil = True
                else:
                    crop_y0 = max(0, y0 - SINIR_KOMSU_YEDEK_PAY)

            if p_idx == son_parca_indeksi and a_tasma:
                alt_tasma_bayrak = True
                if alt_komsu_var:
                    crop_y1 = sy.satirlar[sira_no + 1][1]
                    komsu_dahil = True
                else:
                    crop_y1 = min(h, y1 + SINIR_KOMSU_YEDEK_PAY)

            tablo_y0 = sy.satirlar[0][0]
            tablo_y1 = sy.satirlar[-1][1]
            x_sol = _tablo_sol_sinir(dikey, tablo_y0, tablo_y1, sutunlar[0][0])
            x_sag = sutunlar[-1][1]

            x0 = max(0, x_sol - YATAY_KENAR_PAYI)
            x1 = min(w, x_sag + YATAY_KENAR_PAYI)
            yb = max(0, crop_y0 - DIKEY_KENAR_PAYI)
            ys = min(h, crop_y1 + DIKEY_KENAR_PAYI)

            if p_idx == 0:
                ilk_kutu = (int(x0), int(yb), int(x1), int(ys))
            sayfa_indeksleri.append(sy.indeks)
            kirpilan_parcalar.append(gri[yb:ys, x0:x1].copy())

        if not kirpilan_parcalar or ilk_kutu is None:
            continue
        birlesik_goruntu = _parcalari_birlestir(kirpilan_parcalar)

        for kod in eslesen_kodlar:
            kirpim_ref: str | None = None
            if kirpim_kok is not None:
                kirpim_ref = _png_yaz(kirpim_kok / f"{onek}_{kod}.png", birlesik_goruntu)
            sonuc[kod] = OlcekSatirKirpimi(
                alan_kodu=kod,
                sayfa_indeksleri=tuple(sayfa_indeksleri),
                kutu=ilk_kutu,
                goruntu=birlesik_goruntu,
                ust_tasma=ust_tasma_bayrak,
                alt_tasma=alt_tasma_bayrak,
                komsu_satir_dahil=komsu_dahil,
                kirpim_referansi=kirpim_ref,
            )

    return sonuc
