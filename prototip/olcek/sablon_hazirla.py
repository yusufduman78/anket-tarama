"""Basılı formun boş (ya da referans) fotoğrafından düz şablon görüntüsü hazırla.

Okuyucu ve hizalayıcı, okunacak formların basıldığı baskının düz bir görüntüsünü şablon olarak
kullanır (okuyucu.sablon_yukle). Taranmış boş form zaten düzdür ve doğrudan verilebilir. Telefonla
çekilmiş boş formun fotoğrafı ise önce düzleştirilmelidir:

1. Kâğıt, koyu zemin üzerindeki en büyük açık renkli dörtgen olarak bulunur.
2. Kâğıdın dört köşesi A4 oranında, SABLON_GENISLIK genişliğinde düz bir görüntüye taşınır.
3. Işık farkları dengelenir.
4. İki sayfa birlikte okuyucunun geometri çıkarımıyla doğrulanır (sayfa tipleri 1 ve 2, 26
   ölçek satırı). Bir sayfa ters çekilmişse 180° döndürülüp yeniden denenir.

Kullanım:
    python -m prototip.olcek.sablon_hazirla bos-1.jpg bos-2.jpg --cikti sablon-klasoru

Çıktı klasörüne sablon-1.png, sablon-2.png ve kontrol için sablon-onizleme.png yazılır. Okuma
ve ölçümde şablon olarak bu iki PNG verilir (ör. olc.py --sablon sablon-1.png sablon-2.png).
Gerçek formların ya da kurumdan gelen boş form fotoğraflarının çıktıları depoya eklenmez.
"""
from __future__ import annotations

import argparse
import itertools
import os
import sys

import cv2
import numpy as np

from . import hizalama, okuyucu

A4_ORANI = 297 / 210


def kagidi_bul(gri: np.ndarray) -> np.ndarray | None:
    """Kâğıdın dört köşesini (sol üst, sağ üst, sağ alt, sol alt) bul; bulunamazsa None."""
    kucuk_olcek = min(1.0, 1200 / max(gri.shape))
    kucuk = cv2.resize(gri, None, fx=kucuk_olcek, fy=kucuk_olcek, interpolation=cv2.INTER_AREA)
    bulanik = cv2.GaussianBlur(kucuk, (0, 0), 3)
    _, ikili = cv2.threshold(bulanik, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    ikili = cv2.morphologyEx(ikili, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    konturlar, _ = cv2.findContours(ikili, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not konturlar:
        return None
    kontur = max(konturlar, key=cv2.contourArea)
    if cv2.contourArea(kontur) < 0.15 * kucuk.size:
        return None
    cevre = cv2.arcLength(kontur, True)
    yaklasik = cv2.approxPolyDP(kontur, 0.02 * cevre, True)
    if len(yaklasik) != 4:
        yaklasik = cv2.boxPoints(cv2.minAreaRect(kontur))
    k = np.float32(yaklasik).reshape(4, 2) / kucuk_olcek
    # Köşeleri sırala: toplam en küçük sol üst, en büyük sağ alt; fark ile sağ üst / sol alt.
    toplam, fark = k.sum(axis=1), np.diff(k, axis=1).ravel()
    return np.float32([k[toplam.argmin()], k[fark.argmin()], k[toplam.argmax()], k[fark.argmax()]])


def duzlestir(gri: np.ndarray, kose: np.ndarray) -> np.ndarray:
    """Kâğıdı dikey A4 oranında SABLON_GENISLIK genişliğinde düz görüntüye taşı."""
    w = okuyucu.SABLON_GENISLIK
    h = int(round(w * A4_ORANI))
    ust = np.linalg.norm(kose[1] - kose[0])
    sol = np.linalg.norm(kose[3] - kose[0])
    if ust > sol:  # yatay duran kâğıt: köşe sırasını bir kaydırarak dikey yap
        kose = np.roll(kose, -1, axis=0)
    hedef = np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]])
    M = cv2.getPerspectiveTransform(kose, hedef)
    duz = cv2.warpPerspective(gri, M, (w, h), flags=cv2.INTER_CUBIC, borderValue=255)
    return hizalama.isik_dengele(duz)


def sablon_hazirla(goruntuler: list[np.ndarray]) -> tuple[list[np.ndarray], okuyucu.Geometri]:
    """İki sayfanın fotoğrafından düz şablon sayfaları ve doğrulanmış geometri üret."""
    if len(goruntuler) != 2:
        raise ValueError("iki sayfa gerekli")
    duzler = []
    for i, g in enumerate(goruntuler):
        kose = kagidi_bul(g)
        if kose is None:
            raise ValueError(f"sayfa {i + 1}: kâğıt bulunamadı (kâğıdın dört kenarı koyu zeminde görünmeli)")
        duzler.append(duzlestir(g, kose))
    hatalar = []
    # Ters çekilmiş sayfa için 180° döndürülmüş hâlleri de dene.
    for d1, d2 in itertools.product(*[(d, cv2.rotate(d, cv2.ROTATE_180)) for d in duzler]):
        try:
            return [d1, d2], okuyucu.geometri_cikar([d1, d2])
        except ValueError as e:
            hatalar.append(str(e))
    raise ValueError("şablon doğrulanamadı: " + hatalar[0])


def onizleme(sayfalar: list[np.ndarray], geo: okuyucu.Geometri) -> np.ndarray:
    """Bulunan sütun sınırlarını ve satırları şablonun üzerine çizer (elle kontrol için)."""
    cizimler = []
    for i, g in enumerate(sayfalar):
        renkli = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
        yapi = okuyucu.sayfa_yapisi(i, g, geo)
        for x in (geo.sol, *geo.secenek):
            cv2.line(renkli, (x, 0), (x, g.shape[0]), (255, 0, 0), 1)
        if yapi.tip == 2:
            cv2.line(renkli, (geo.acik_uclu, 0), (geo.acik_uclu, g.shape[0]), (0, 160, 0), 1)
        for n, (y0, y1) in enumerate(yapi.satirlar):
            cv2.rectangle(renkli, (geo.sol, y0), (geo.secenek[-1], y1), (0, 0, 255), 2)
            cv2.putText(renkli, str(n + 1), (geo.sol - 45, (y0 + y1) // 2 + 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        cv2.putText(renkli, f"sayfa {yapi.tip}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 2)
        cizimler.append(renkli)
    return np.hstack(cizimler)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sayfalar", nargs=2, help="boş formun iki sayfasının fotoğrafı ya da taraması")
    ap.add_argument("--cikti", required=True, help="şablon görüntülerinin yazılacağı klasör")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    goruntuler = okuyucu.girdi_goruntuleri(list(args.sayfalar))
    try:
        sayfalar, geo = sablon_hazirla(goruntuler)
    except ValueError as e:
        print(f"Şablon hazırlanamadı: {e}")
        return 1
    os.makedirs(args.cikti, exist_ok=True)
    yollar = []
    for i, g in enumerate(sayfalar):
        yol = os.path.join(args.cikti, f"sablon-{i + 1}.png")
        cv2.imwrite(yol, g)
        yollar.append(yol)
    cv2.imwrite(os.path.join(args.cikti, "sablon-onizleme.png"), onizleme(sayfalar, geo))
    sablon = okuyucu.sablon_yukle(yollar)
    print(f"Şablon yazıldı: {', '.join(yollar)}")
    print(f"Geometri: {geo.ozet()}")
    print(f"Satırlar: sayfa 1'de {sablon.sayfa1_soru}, sayfa 2'de {okuyucu.SORU_SAYISI - sablon.sayfa1_soru}")
    print("sablon-onizleme.png üzerinde sütun sınırlarını ve 26 satırı gözle kontrol edin.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
