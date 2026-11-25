"""Fotoğraf ve taramaları boş şablona hizala (karar kaydı 0001, A yöntemi).

Akış:
1. Şablonun iki sayfasında ORB öznitelikleri çıkarılır. İşaretlerin düştüğü seçenek
   hücreleri maskelenir; eşleşmeler basılı metin ve tablo yapısından gelir.
2. Girdi sayfasının öznitelikleri her iki şablon sayfasıyla eşlenir (oran testi) ve
   RANSAC ile homografi bulunur. En çok tutarlı eşleşme veren sayfa, sayfa tipidir.
3. Hizalama kalitesi denetlenir. Şu durumlarda sayfa okunmaz, form incelemeye gider:
   - tutarlı eşleşme az ya da iki şablon sayfası birbirine yakın skor veriyor
   - eşleşmeler sayfanın küçük bir bölgesinde toplanmış (zayıf geometri)
   - şablon sayfasının köşeleri fotoğrafın dışında kalıyor (sayfa kısmen görünür)
4. Görüntü şablon boyutuna düzeltilir ve ışık farkları kâğıt parlaklığına bölünerek
   dengelenir; böylece okuyucunun sabit gri eşikleri kullanılabilir.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from . import okuyucu

ORB_SABLON = 6000         # şablon sayfası başına öznitelik
ORB_GIRDI = 12000         # girdi sayfası başına öznitelik
EN_UZUN_KENAR = 2600      # öznitelik çıkarmadan önce girdinin küçültüleceği üst sınır
ORAN_TESTI = 0.75         # Lowe oran testi
RANSAC_ESIK = 4.0         # şablon pikseli
EN_AZ_TUTARLI = 120       # kabul için gereken en az tutarlı eşleşme
TIP_FARKI = 1.5           # en iyi sayfa skoru ikinciden en az bu kat fazla olmalı
KAPSAMA = 0.6             # tutarlı eşleşmelerin şablonda kapsaması gereken en/boy oranı
ISIK_CEKIRDEK = 31        # kâğıt parlaklığı tahmini için kapama çekirdeği


@dataclass
class SablonSayfasi:
    tip: int
    goruntu: np.ndarray
    noktalar: list
    tanimlayicilar: np.ndarray


@dataclass
class HizalamaSonucu:
    basarili: bool
    tip: int | None = None
    goruntu: np.ndarray | None = None
    homografi: np.ndarray | None = None   # girdi -> şablon
    tutarli: int = 0
    skorlar: dict = field(default_factory=dict)
    gerekce: str | None = None
    notlar: list[str] = field(default_factory=list)

    def ozet(self) -> dict:
        return {"basarili": self.basarili, "tip": self.tip, "tutarli_eslesme": self.tutarli,
                "skorlar": self.skorlar, "gerekce": self.gerekce, "notlar": self.notlar,
                "homografi": None if self.homografi is None else np.round(self.homografi, 8).tolist()}


def isik_dengele(gri: np.ndarray) -> np.ndarray:
    """Kâğıt parlaklığını tahmin edip görüntüyü ona böl (eğimli ışık ve gölge için)."""
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ISIK_CEKIRDEK, ISIK_CEKIRDEK))
    zemin = cv2.morphologyEx(gri, cv2.MORPH_CLOSE, k)
    zemin = cv2.GaussianBlur(zemin, (0, 0), ISIK_CEKIRDEK / 3)
    return cv2.divide(gri, np.maximum(zemin, 1), scale=255)


def _sablon_maskesi(gri: np.ndarray, yapi: okuyucu.SayfaYapisi) -> np.ndarray:
    """İşaretlerin düşebileceği seçenek hücrelerini öznitelik çıkarımı dışında tut."""
    maske = np.full(gri.shape, 255, np.uint8)
    if yapi.sutunlar:
        x0, x1 = yapi.sutunlar[0][0], yapi.sutunlar[-1][1]
        for y0, y1 in yapi.satirlar:
            maske[y0 + 2:y1 - 1, x0:x1] = 0
    return maske


class Hizalayici:
    def __init__(self, sablon_pdf: str):
        cv2.setRNGSeed(0)
        self.orb_sablon = cv2.ORB_create(ORB_SABLON)
        self.orb_girdi = cv2.ORB_create(ORB_GIRDI)
        self.eslestirici = cv2.BFMatcher(cv2.NORM_HAMMING)
        self.sayfalar: list[SablonSayfasi] = []
        for i, gri in enumerate(okuyucu.girdi_goruntuleri(sablon_pdf)):
            yapi = okuyucu.sayfa_yapisi(i, gri)
            if yapi.tip is None:
                raise ValueError(f"şablon sayfası {i + 1} tanınamadı")
            kp, des = self.orb_sablon.detectAndCompute(gri, _sablon_maskesi(gri, yapi))
            self.sayfalar.append(SablonSayfasi(yapi.tip, gri, kp, des))
        if sorted(s.tip for s in self.sayfalar) != [1, 2]:
            raise ValueError("şablonda sayfa 1 ve sayfa 2 bulunamadı")

    def _eslestir(self, kp, des, sablon: SablonSayfasi):
        eslesmeler = self.eslestirici.knnMatch(des, sablon.tanimlayicilar, k=2)
        iyi = [m for m, *n in eslesmeler if n and m.distance < ORAN_TESTI * n[0].distance]
        if len(iyi) < 8:
            return None, None, 0
        kaynak = np.float32([kp[m.queryIdx].pt for m in iyi])
        hedef = np.float32([sablon.noktalar[m.trainIdx].pt for m in iyi])
        cv2.setRNGSeed(0)
        H, ic = cv2.findHomography(kaynak, hedef, cv2.RANSAC, RANSAC_ESIK, maxIters=5000, confidence=0.999)
        if H is None:
            return None, None, 0
        ic = ic.ravel().astype(bool)
        return H, hedef[ic], int(ic.sum())

    def hizala(self, gri: np.ndarray) -> HizalamaSonucu:
        olcek = min(1.0, EN_UZUN_KENAR / max(gri.shape))
        kucuk = cv2.resize(gri, None, fx=olcek, fy=olcek, interpolation=cv2.INTER_AREA) if olcek < 1 else gri
        kp, des = self.orb_girdi.detectAndCompute(kucuk, None)
        if des is None or len(kp) < 50:
            return HizalamaSonucu(False, gerekce="hizalama_basarisiz", notlar=["öznitelik bulunamadı"])

        adaylar = []
        for s in self.sayfalar:
            H, ic_noktalar, n = self._eslestir(kp, des, s)
            adaylar.append((n, s, H, ic_noktalar))
        adaylar.sort(key=lambda a: -a[0])
        skorlar = {f"sayfa {a[1].tip}": a[0] for a in adaylar}
        (n, s, H, ic_noktalar), ikinci = adaylar[0], adaylar[1][0]

        if H is None or n < EN_AZ_TUTARLI:
            return HizalamaSonucu(False, tutarli=n, skorlar=skorlar, gerekce="hizalama_basarisiz",
                                  notlar=[f"tutarlı eşleşme {n} < {EN_AZ_TUTARLI}"])
        if n < TIP_FARKI * ikinci:
            return HizalamaSonucu(False, tutarli=n, skorlar=skorlar, gerekce="sayfa_tipi_belirsiz",
                                  notlar=["iki şablon sayfası yakın skor verdi"])

        sh, sw = s.goruntu.shape
        genislik = np.ptp(ic_noktalar[:, 0]) / sw
        yukseklik = np.ptp(ic_noktalar[:, 1]) / sh
        if genislik < KAPSAMA or yukseklik < KAPSAMA:
            return HizalamaSonucu(False, tip=s.tip, tutarli=n, skorlar=skorlar, gerekce="hizalama_zayif",
                                  notlar=[f"eşleşme kapsaması {genislik:.2f} × {yukseklik:.2f}"])

        # Küçültülmüş görüntüdeki homografiyi tam çözünürlüğe taşı.
        S = np.diag([olcek, olcek, 1.0])
        H = H @ S
        # Şablon sayfasının köşeleri fotoğrafın içinde mi?
        try:
            Hters = np.linalg.inv(H)
        except np.linalg.LinAlgError:
            return HizalamaSonucu(False, tip=s.tip, tutarli=n, skorlar=skorlar, gerekce="hizalama_basarisiz",
                                  notlar=["homografi tersinir değil"])
        kose = np.float32([[0, 0], [sw, 0], [sw, sh], [0, sh]]).reshape(-1, 1, 2)
        fk = cv2.perspectiveTransform(kose, Hters).reshape(-1, 2)
        gh, gw = gri.shape
        if not cv2.isContourConvex(fk.astype(np.float32).reshape(-1, 1, 2)):
            return HizalamaSonucu(False, tip=s.tip, tutarli=n, skorlar=skorlar, gerekce="hizalama_basarisiz",
                                  notlar=["sayfa köşeleri dışbükey değil"])
        disarida = (fk[:, 0] < 0) | (fk[:, 0] > gw - 1) | (fk[:, 1] < 0) | (fk[:, 1] > gh - 1)
        if disarida.any():
            return HizalamaSonucu(False, tip=s.tip, tutarli=n, skorlar=skorlar, gerekce="sayfa_kismen_gorunur",
                                  notlar=[f"{int(disarida.sum())} köşe fotoğraf dışında"])

        duz = cv2.warpPerspective(gri, H, (sw, sh), flags=cv2.INTER_LINEAR, borderValue=255)
        duz = isik_dengele(duz)
        return HizalamaSonucu(True, tip=s.tip, goruntu=duz, homografi=H, tutarli=n, skorlar=skorlar)
