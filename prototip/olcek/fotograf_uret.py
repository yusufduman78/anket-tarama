"""Sentetik pilot sayfalarından programatik "fotoğraf" üret.

Gerçek fotoğraf yerine geçmez. Hizalama adımının geometri ve ışık bozulmalarına
dayanıklılığını, gerçek dönüşüm bilindiği için piksel hatasıyla birlikte ölçmeye yarar.
Üretilen görüntüler ölçüm sırasında geçici klasöre yazılır, depoya eklenmez.

Her profil şunları uygular: sayfayı koyu bir zemin üzerine döndürerek ve perspektifle
yerleştirme, ölçek değişimi, eğimli aydınlatma ve gölge, bulanıklık, gürültü, JPEG sıkıştırma.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class Profil:
    aci: float          # derece; döndürme açısının üst sınırı (ters için 180 eklenir)
    perspektif: float   # köşe kaydırma oranı (sayfa genişliğine göre)
    olcek: float        # fotoğraftaki sayfa genişliği / şablon genişliği
    isik: float         # aydınlatma eğiminin derinliği (0 = düz)
    golge: bool
    bulanik: float      # Gauss sigma (piksel)
    gurultu: float      # gürültü std
    jpeg: int
    ters: bool = False
    kirp: float = 0.0   # sayfanın alttan fotoğraf dışında kalan oranı (negatif deneme)
    kivrim: float = 0.0 # kâğıt kıvrımı: dikey sinüs bükülmesinin genliği (şablon pikseli)
    zemin: float = 95   # masa zemininin ortalama parlaklığı (açık zeminde kâğıt kenarı seçilemez)


PROFILLER = {
    "düz": Profil(aci=2, perspektif=0.02, olcek=1.6, isik=0.15, golge=False, bulanik=0.8, gurultu=3, jpeg=90),
    "açılı": Profil(aci=7, perspektif=0.08, olcek=1.3, isik=0.30, golge=False, bulanik=1.0, gurultu=5, jpeg=85),
    "gölgeli": Profil(aci=4, perspektif=0.04, olcek=1.2, isik=0.45, golge=True, bulanik=1.2, gurultu=6, jpeg=75),
    "ters tutulmuş": Profil(aci=3, perspektif=0.03, olcek=1.4, isik=0.20, golge=False, bulanik=0.8, gurultu=4,
                            jpeg=85, ters=True),
}

# Kâğıt kıvrımı düzlemsel değildir; homografi düzeltemez. Bu profillerde tam okuma değil,
# yanlış otomatik kabul olmaması ve güçlü kıvrımın yakalanması beklenir.
KIVRIK = {
    "hafif kıvrık (3 px)": Profil(aci=3, perspektif=0.03, olcek=1.4, isik=0.25, golge=False, bulanik=0.9,
                                  gurultu=4, jpeg=85, kivrim=3),
    "güçlü kıvrık (8 px)": Profil(aci=3, perspektif=0.03, olcek=1.4, isik=0.25, golge=False, bulanik=0.9,
                                  gurultu=4, jpeg=85, kivrim=8),
}

# Sayfanın alt kısmı fotoğraf dışında. KENARI_KIRPILMIS yalnızca boş kenar payını keser (basılı
# tablo görünür, okunmalı); ICERIGI_KIRPILMIS basılı tablonun altını da keser (okunmamalı).
KENARI_KIRPILMIS = Profil(aci=2, perspektif=0.02, olcek=1.5, isik=0.15, golge=False, bulanik=0.8, gurultu=3,
                          jpeg=90, kirp=0.08)
ICERIGI_KIRPILMIS = Profil(aci=2, perspektif=0.02, olcek=1.5, isik=0.15, golge=False, bulanik=0.8, gurultu=3,
                           jpeg=90, kirp=0.25)


# Tarayıcı taklidi profilleri (#53'teki tarama_taklidi.py ile aynı değerler): dpi, dönme (°),
# kayma (mm, x ve y), JPEG kalitesi. Sayfalar ters yönlerde döner ve kayar.
TARAMA_PROFILLERI = {
    "300 dpi": (300, 0.7, (1.5, 2.0), 85),
    "200 dpi": (200, 1.25, (2.0, 3.0), 60),
}


def tara(sayfa: np.ndarray, profil: tuple, sira: int, kaynak_dpi: int = 150) -> np.ndarray:
    """Düz sayfayı tarayıcı besleyicisinden geçmiş gibi yap: hedef dpi'ye ölçekle, küçük dönme ve
    öteleme uygula (çift sıralı sayfada ters yönde), JPEG sıkıştır. Gerçek optik çözünürlük
    etkisini ölçmez; kaynak 150 dpi rasterdir."""
    dpi, aci, kayma_mm, jpeg = profil
    k = dpi / kaynak_dpi
    g = cv2.resize(sayfa, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
    yon = 1 if sira % 2 == 0 else -1
    M = cv2.getRotationMatrix2D(((g.shape[1] - 1) / 2, (g.shape[0] - 1) / 2), yon * aci, 1.0)
    M[0, 2] += yon * kayma_mm[0] * dpi / 25.4
    M[1, 2] += yon * kayma_mm[1] * dpi / 25.4
    g = cv2.warpAffine(g, M, (g.shape[1], g.shape[0]), flags=cv2.INTER_LINEAR, borderValue=255)
    _, buf = cv2.imencode(".jpg", g, [cv2.IMWRITE_JPEG_QUALITY, jpeg])
    return cv2.imdecode(buf, cv2.IMREAD_GRAYSCALE)


def kadraji_daralt(foto: "Fotograf", sayfa: np.ndarray, pay: int = 30) -> "Fotograf":
    """Fotoğrafı sayfanın basılı alanının (koyu piksellerin) biraz dışından kırp: kâğıdın köşeleri
    ve kenarları kadraja girmez, basılı alan tam görünür."""
    ys, xs = np.where(sayfa < 200)
    kose = np.float32([[xs.min(), ys.min()], [xs.max(), ys.min()], [xs.max(), ys.max()], [xs.min(), ys.max()]])
    fk = cv2.perspectiveTransform(kose.reshape(-1, 1, 2), foto.donusum).reshape(-1, 2)
    h, w = foto.goruntu.shape
    x0, y0 = max(0, int(fk[:, 0].min()) - pay), max(0, int(fk[:, 1].min()) - pay)
    x1, y1 = min(w, int(fk[:, 0].max()) + pay), min(h, int(fk[:, 1].max()) + pay)
    T = np.float64([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]])
    return Fotograf(foto.goruntu[y0:y1, x0:x1].copy(), T @ foto.donusum)


def farkli_baski(sayfa: np.ndarray) -> np.ndarray:
    """Aynı içeriğin farklı yerleşimli bir baskısını taklit et.

    Yatayda içerik %90'a ölçeklenip sağa kaydırılır (sütun sınırları değişir); dikeyde satır
    aralıkları doğrusal olmayan, monoton bir eğriyle değişir (sayfanın ortasında satırlar ~35 px
    aşağı kayar). Çizgiler düz kalır, ama sayfa temiz.pdf'e tek bir homografiyle eşlenemez.
    Gerçek baskının Word PDF'inden farklı olması durumunu sınamak içindir."""
    h, w = sayfa.shape
    y = np.arange(h, dtype=np.float32)
    f = y + 35 * np.sin(np.pi * y / h)                 # kaynak y -> baskı y (monoton)
    kaynak_y = np.interp(y, f, y).astype(np.float32)   # baskı y -> kaynak y
    kaynak_x = ((np.arange(w, dtype=np.float32) - 70) / 0.9).astype(np.float32)
    mx, my = np.meshgrid(kaynak_x, kaynak_y)
    return cv2.remap(sayfa, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=255)


@dataclass
class Fotograf:
    goruntu: np.ndarray     # gri fotoğraf
    donusum: np.ndarray     # şablon sayfası -> fotoğraf homografisi (gerçek değer)


def fotografla(sayfa: np.ndarray, profil: Profil, tohum: int) -> Fotograf:
    rng = np.random.default_rng(tohum)
    h, w = sayfa.shape
    if profil.kivrim:
        # Düzlemsel olmayan bozulma: homografinin düzeltemeyeceği hafif kâğıt kıvrımı.
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        sayfa = cv2.remap(sayfa, xx, yy + profil.kivrim * np.sin(np.pi * xx / w), cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=255)
    s = profil.olcek
    kose = np.float32([[0, 0], [w, 0], [w, h], [0, h]])

    # Hedef köşeler: ölçekle, döndür, perspektif için her köşeyi rastgele kaydır.
    merkez = np.float32([w * s / 2, h * s / 2])
    aci = np.deg2rad(rng.uniform(-profil.aci, profil.aci) + (180 if profil.ters else 0))
    R = np.float32([[np.cos(aci), -np.sin(aci)], [np.sin(aci), np.cos(aci)]])
    hedef = (kose * s - merkez) @ R.T
    hedef += rng.uniform(-1, 1, size=(4, 2)).astype(np.float32) * profil.perspektif * w * s
    pay = 0.08 * max(w, h) * s
    hedef -= hedef.min(axis=0) - pay
    tuval = (int(hedef[:, 0].max() + pay), int(hedef[:, 1].max() + pay))
    if profil.kirp:
        # Sayfanın alt kenarının bir kısmı fotoğraf dışında kalsın.
        alt = (hedef[2] + hedef[3]) / 2
        ust = (hedef[0] + hedef[1]) / 2
        sinir = ust + (alt - ust) * (1 - profil.kirp)
        tuval = (tuval[0], int(min(tuval[1], sinir[1])) if alt[1] > ust[1] else tuval[1])
    M = cv2.getPerspectiveTransform(kose, hedef.astype(np.float32))

    # Zemin: koyu, hafif dokulu masa yüzeyi.
    zemin = rng.normal(profil.zemin, 12, size=(tuval[1], tuval[0])).astype(np.float32)
    zemin = cv2.GaussianBlur(zemin, (0, 0), 6)
    kagit = cv2.warpPerspective(sayfa.astype(np.float32), M, tuval, flags=cv2.INTER_LINEAR,
                                borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    maske = cv2.warpPerspective(np.ones_like(sayfa, np.float32), M, tuval, flags=cv2.INTER_LINEAR)
    foto = kagit * maske + zemin * (1 - maske)

    # Aydınlatma: rastgele yönde doğrusal eğim, isteğe bağlı yumuşak gölge.
    yy, xx = np.mgrid[0:tuval[1], 0:tuval[0]].astype(np.float32)
    yon = rng.uniform(0, 2 * np.pi)
    egim = (np.cos(yon) * xx / tuval[0] + np.sin(yon) * yy / tuval[1])
    egim = (egim - egim.min()) / max(1e-6, egim.max() - egim.min())
    isik = 1 - profil.isik * egim
    if profil.golge:
        cx, cy = rng.uniform(0.2, 0.8) * tuval[0], rng.uniform(0.2, 0.8) * tuval[1]
        r = 0.35 * max(tuval)
        isik *= 1 - 0.35 * np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r)))
    foto *= isik

    foto = cv2.GaussianBlur(foto, (0, 0), profil.bulanik)
    foto += rng.normal(0, profil.gurultu, size=foto.shape).astype(np.float32)
    foto = np.clip(foto, 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".jpg", foto, [cv2.IMWRITE_JPEG_QUALITY, profil.jpeg])
    foto = cv2.imdecode(buf, cv2.IMREAD_GRAYSCALE)
    return Fotograf(foto, M)


def bos_kagit(tohum: int, boyut=(1900, 2600)) -> np.ndarray:
    """Formsuz bir kâğıt fotoğrafı (hizalamanın reddetmesi beklenir)."""
    rng = np.random.default_rng(tohum)
    w, h = boyut
    foto = rng.normal(95, 12, size=(h, w)).astype(np.float32)
    foto = cv2.GaussianBlur(foto, (0, 0), 6)
    kose = np.float32([[200, 180], [w - 220, 210], [w - 180, h - 200], [230, h - 170]])
    cv2.fillConvexPoly(foto, kose.astype(np.int32), 235)
    for _ in range(12):  # birkaç rastgele kalem çizgisi
        p = rng.integers([300, 300], [w - 300, h - 300], size=(2, 2))
        cv2.line(foto, tuple(map(int, p[0])), tuple(map(int, p[1])), 60, 2)
    foto += rng.normal(0, 4, size=foto.shape).astype(np.float32)
    return np.clip(cv2.GaussianBlur(foto, (0, 0), 0.8), 0, 255).astype(np.uint8)
