"""Üst kısa alanlar (Sayfa 1) ve açık uçlu yanıt alanları (Sayfa 2) için bölge kırpıcı.

Akış:
1. Sayfa tipini (1 veya 2) ölçek modülündeki tablo çizgisi tespitiyle belirle.
2. Sayfa 1'de üst bilgi satırlarını (başlık satırı ile ölçek başlığı arasındaki 4 satır)
   tablo çizgilerinden bul, basılı etiket payını çıkararak yanıt bölgesini kırp.
3. Sayfa 2'de açık uçlu tabloyu (sol dış çerçevenin ikinci parçası) ve soru/yanıt
   dikey ayracını bul, sağ sütundaki 5 yanıt kutusunu kırp.
4. Kırpılan kutuda koyu piksel sayısı ve oranı eşiğin altındaysa kutuyu `bos_mu=True`
   işaretle (ön filtre: boş kutular VLM/OCR motoruna gönderilmez).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from prototip.olcek.okuyucu import (
    _cizgi_maskesi,
    _grupla,
    _yatay_cizgiler,
    pdf_sayfalari,
    sayfa_yapisi,
)

UST_ALAN_KODLARI = ("UST_BOLUM", "UST_PROGRAM", "UST_UYRUK", "UST_CINSIYET")
ACIK_ALAN_KODLARI = ("ACIK_01", "ACIK_02", "ACIK_03", "ACIK_04", "ACIK_05")

# Kırpma ve boş kutu eşikleri (150 dpi sentetik örneklerde ölçüldü; gerçek taramada sınanmalı)
KENAR_PAYI = 6          # açık uçlu tablo çift çizgisini dışarıda bırakmak için iç pay (piksel)
UST_DIKEY_PAY = 3       # dar üst bilgi satırlarında ş/ç/ğ/y uzantılarını kesmemek için dikey pay
UST_ETIKET_ORANI = 0.11 # üst bilgi tablosunda en geniş basılı etiket ('Programı:') payı
MUREKKEP_ESIK = 180     # bu gri değerin altı mürekkep/yazı pikseli sayılır
BOS_PIKSEL_ESIK = 25    # bu sayıdan az koyu piksel varsa gürültü/boş kabul edilir
BOS_ORAN_ESIK = 0.0005  # çok geniş kutularda kısa kelimeleri kaçırmamak için düşük oran eşiği


@dataclass
class AlanKirpimi:
    alan_kodu: str
    bolum: str                       # "ust_bilgi" veya "acik_uclu"
    sayfa_tipi: int                  # 1 veya 2
    sayfa_indeksi: int               # girdideki 0-tabanlı sayfa sırası
    kutu: tuple[int, int, int, int]  # (x0, y0, x1, y1)
    goruntu: np.ndarray
    koyu_piksel: int
    doluluk_orani: float
    bos_mu: bool


def _bos_kontrol(goruntu: np.ndarray) -> tuple[int, float, bool]:
    if goruntu.size == 0:
        return 0, 0.0, True
    koyu = int((goruntu < MUREKKEP_ESIK).sum())
    oran = koyu / goruntu.size
    bos_mu = koyu < BOS_PIKSEL_ESIK or oran < BOS_ORAN_ESIK
    return koyu, round(oran, 5), bos_mu


def _dis_yatay_sinirlar(dikey: np.ndarray, y0: int, y1: int) -> tuple[int, int] | None:
    """Belirtilen dikey aralıkta tablonun sol ve sağ dış çerçeve x koordinatlarını bul."""
    aralik = dikey[max(0, y0):min(dikey.shape[0], y1), :]
    if aralik.size == 0:
        return None
    esik = max(20, int(aralik.shape[0] * 0.25))
    xs = [a for a, _ in _grupla(np.where(aralik.sum(axis=0) > esik)[0], bosluk=6)]
    if len(xs) < 2:
        return None
    return xs[0], xs[-1]


def ust_alanlari_bul(gri: np.ndarray, sayfa_indeksi: int) -> tuple[list[AlanKirpimi] | None, list[str]]:
    """Sayfa 1'deki 4 üst bilgi yanıt bölgesini tablo çizgilerinden kırp."""
    notlar: list[str] = []
    yatay = _cizgi_maskesi(gri, "yatay")
    dikey = _cizgi_maskesi(gri, "dikey")

    # Ölçek tablosu başlığının üstündeki tüm tam genişlikli yatay ayırıcıları bul.
    soru_cizgileri = _yatay_cizgiler(yatay, 170, 400)
    secenek_cizgileri = _yatay_cizgiler(yatay, 450, 1150)
    baslik_ici = [y for y in secenek_cizgileri if all(abs(y - s) > 3 for s in soru_cizgileri)]
    if not baslik_ici:
        notlar.append("üst bilgi sınırları için ölçek başlığı bulunamadı")
        return None, notlar

    tum = sorted(set(secenek_cizgileri))
    olcek_baslik_ust = max((y for y in tum if y < baslik_ici[0] - 3), default=None)
    if olcek_baslik_ust is None:
        notlar.append("ölçek başlığı üst çizgisi bulunamadı")
        return None, notlar

    # Başlık + 4 üst alan + yönerge paragrafı ayırıcıları:
    # Beklenen sıra: [tablo_ust, baslik_alt, alan1_alt, alan2_alt, alan3_alt, alan4_alt, yonerge_alt]
    ust_cizgiler = [y for y in _yatay_cizgiler(yatay[:olcek_baslik_ust + 5, :], 170, 1100)
                    if y <= olcek_baslik_ust + 2]
    if len(ust_cizgiler) < 6:
        notlar.append(f"üst bilgi ayırıcı sayısı yetersiz ({len(ust_cizgiler)})")
        return None, notlar

    # İlk aralık başlık (ÖĞRENCİ MEMNUNİYET...), sonraki 4 aralık 4 üst bilgi alanıdır.
    satir_araliklari = list(zip(ust_cizgiler[1:5], ust_cizgiler[2:6]))
    if len(satir_araliklari) != len(UST_ALAN_KODLARI):
        notlar.append("4 üst bilgi satırı doğrulanamadı")
        return None, notlar

    yatay_sinir = _dis_yatay_sinirlar(dikey, ust_cizgiler[0], ust_cizgiler[5])
    if yatay_sinir is None:
        notlar.append("üst bilgi dış çerçevesi bulunamadı")
        return None, notlar

    x_sol, x_sag = yatay_sinir
    tablo_genislik = x_sag - x_sol
    x0 = x_sol + int(tablo_genislik * UST_ETIKET_ORANI)
    x1 = x_sag - KENAR_PAYI
    if x1 <= x0:
        notlar.append("üst bilgi kırpma genişliği geçersiz")
        return None, notlar

    kirpimlar: list[AlanKirpimi] = []
    for kod, (y0, y1) in zip(UST_ALAN_KODLARI, satir_araliklari):
        ky0, ky1 = y0 + UST_DIKEY_PAY, y1 - UST_DIKEY_PAY
        if ky1 <= ky0:
            notlar.append(f"{kod} satır yüksekliği geçersiz")
            return None, notlar
        parca = gri[ky0:ky1, x0:x1].copy()
        koyu, oran, bos_mu = _bos_kontrol(parca)
        kirpimlar.append(AlanKirpimi(
            alan_kodu=kod,
            bolum="ust_bilgi",
            sayfa_tipi=1,
            sayfa_indeksi=sayfa_indeksi,
            kutu=(x0, ky0, x1, ky1),
            goruntu=parca,
            koyu_piksel=koyu,
            doluluk_orani=oran,
            bos_mu=bos_mu,
        ))
    return kirpimlar, notlar


def acik_uclu_alanlari_bul(gri: np.ndarray, sayfa_indeksi: int) -> tuple[list[AlanKirpimi] | None, list[str]]:
    """Sayfa 2'deki 5 açık uçlu yanıt hücresini tablo çizgilerinden kırp."""
    notlar: list[str] = []
    yatay = _cizgi_maskesi(gri, "yatay")
    dikey = _cizgi_maskesi(gri, "dikey")

    # Sol dış çerçevenin ikinci kesintisiz parçası açık uçlu tablodur.
    sol = dikey[:, 140:165].any(axis=1)
    parcalar = [p for p in _grupla(np.where(sol)[0], bosluk=3) if p[1] - p[0] > 50]
    if len(parcalar) < 2:
        notlar.append("açık uçlu tablo çerçevesi bulunamadı")
        return None, notlar

    ay0, ay1 = parcalar[1]
    dikey_bolge = dikey[ay0:ay1 + 5, :]
    dikey_esik = max(30, int((ay1 - ay0) * 0.4))
    xs = [a for a, _ in _grupla(np.where(dikey_bolge.sum(axis=0) > dikey_esik)[0], bosluk=6)]
    if len(xs) != 3:
        notlar.append(f"açık uçlu dikey ayraç sayısı beklenenden farklı ({len(xs)})")
        return None, notlar

    _, x_ayrac, x_sag = xs
    ust_offset = max(0, ay0 - 5)
    alt_sinir = min(gri.shape[0], ay1 + 5)
    # Sağ sütunda (yanıt hücresinde) satır ayırıcılarını bul.
    ys_goreli = _yatay_cizgiler(yatay[ust_offset:alt_sinir, :], x_ayrac + 15, x_sag - 15)
    ys = [y + ust_offset for y in ys_goreli]
    if len(ys) != len(ACIK_ALAN_KODLARI) + 1:
        notlar.append(f"açık uçlu satır sayısı doğrulanamadı ({max(0, len(ys) - 1)} satır)")
        return None, notlar

    x0, x1 = x_ayrac + KENAR_PAYI, x_sag - KENAR_PAYI
    if x1 <= x0:
        notlar.append("açık uçlu kırpma genişliği geçersiz")
        return None, notlar

    kirpimlar: list[AlanKirpimi] = []
    for kod, (y0, y1) in zip(ACIK_ALAN_KODLARI, zip(ys, ys[1:])):
        ky0, ky1 = y0 + KENAR_PAYI, y1 - KENAR_PAYI
        if ky1 <= ky0:
            notlar.append(f"{kod} satır yüksekliği geçersiz")
            return None, notlar
        parca = gri[ky0:ky1, x0:x1].copy()
        koyu, oran, bos_mu = _bos_kontrol(parca)
        kirpimlar.append(AlanKirpimi(
            alan_kodu=kod,
            bolum="acik_uclu",
            sayfa_tipi=2,
            sayfa_indeksi=sayfa_indeksi,
            kutu=(x0, ky0, x1, ky1),
            goruntu=parca,
            koyu_piksel=koyu,
            doluluk_orani=oran,
            bos_mu=bos_mu,
        ))
    return kirpimlar, notlar


def kirp(pdf: str) -> dict:
    """Bir PDF'teki tüm sayfaları inceleyip el yazısı kırpımlarını döndür."""
    goruntuler = pdf_sayfalari(pdf)
    sayfalar = []
    for i, gri in enumerate(goruntuler):
        sy = sayfa_yapisi(i, gri)
        kirpimlar: list[AlanKirpimi] | None = None
        notlar = list(sy.notlar)
        if sy.tip == 1:
            kirpimlar, ek = ust_alanlari_bul(gri, i)
            notlar.extend(ek)
        elif sy.tip == 2:
            kirpimlar, ek = acik_uclu_alanlari_bul(gri, i)
            notlar.extend(ek)
        sayfalar.append({
            "indeks": i,
            "tip": sy.tip,
            "kirpimlar": kirpimlar,
            "notlar": notlar,
        })
    return {"girdi": pdf, "sayfa_sayisi": len(goruntuler), "sayfalar": sayfalar}
