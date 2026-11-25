"""Basılı formun boş (ya da referans) fotoğrafından düz şablon görüntüsü hazırla.

Okuyucu ve hizalayıcı, okunacak formların basıldığı baskının düz bir görüntüsünü şablon olarak
kullanır (okuyucu.sablon_yukle). Taranmış boş form zaten düzdür ve doğrudan verilebilir. Telefonla
çekilmiş boş formun fotoğrafı ise önce düzleştirilmelidir. Her sayfa için şu yollar denenir:

1. Kâğıt köşeleri: kâğıt, koyu zemin üzerindeki en büyük açık renkli dörtgen olarak bulunur ve
   A4 oranında SABLON_GENISLIK genişliğinde düz bir görüntüye taşınır.
2. Basılı tablo çizgileri: kâğıdın köşeleri fotoğrafta görünmüyorsa ya da zeminden ayrılmıyorsa,
   fotoğraftaki uzun yatay ve dikey çizgilerin kapsadığı dörtgen (basılı tablo alanı) düz bir
   dikdörtgene taşınır ve A4 sayfaya kenar payıyla yerleştirilir.
3. Elle verilen köşeler (--kose1 / --kose2): kâğıdın dört köşesi fotoğraf pikselinde verilir.

Her yolun düzleştirdiği sayfa (ters çekilmişse 180° döndürülmüş hâli de) iki sayfa birlikte
okuyucunun geometri çıkarımıyla doğrulanır: sayfa tipleri 1 ve 2, toplam 26 ölçek satırı. İlk
doğrulanan birleşim kullanılır; hangi yolun seçildiği yazdırılır.

Kullanım:
    python -m prototip.olcek.sablon_hazirla bos-1.jpg bos-2.jpg --cikti sablon-klasoru
    python -m prototip.olcek.sablon_hazirla bos-1.jpg bos-2.jpg --cikti sablon \\
        --kose1 120,80,1830,95,1850,2540,100,2520

Çıktı klasörüne sablon-1.png, sablon-2.png ve kontrol için sablon-onizleme.png yazılır. Okuma
ve ölçümde şablon olarak bu iki PNG verilir (ör. oku.py --sablon sablon-1.png sablon-2.png).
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
TABLO_GENISLIK_ORANI = 0.82   # tablo yolunda basılı alanın sayfa genişliğine oranı (temiz.pdf'te ~0,82)
TABLO_UST_PAY = 150           # tablo yolunda basılı alanın sayfa üstünden uzaklığı (piksel)


def _sirala(k: np.ndarray) -> np.ndarray:
    """Dört köşeyi sol üst, sağ üst, sağ alt, sol alt sırasına koy."""
    k = np.float32(k).reshape(4, 2)
    toplam, fark = k.sum(axis=1), np.diff(k, axis=1).ravel()
    return np.float32([k[toplam.argmin()], k[fark.argmin()], k[toplam.argmax()], k[fark.argmax()]])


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
    return _sirala(np.float32(yaklasik).reshape(4, 2) / kucuk_olcek)


def _egim(gri: np.ndarray) -> float:
    """Görüntüdeki uzun çizgilerin baskın eğimi (derece, yataya göre; ±45° içinde)."""
    kenar = cv2.Canny(gri, 50, 150)
    cizgiler = cv2.HoughLinesP(kenar, 1, np.pi / 720, threshold=100,
                               minLineLength=max(gri.shape) // 8, maxLineGap=5)
    if cizgiler is None:
        return 0.0
    acilar = []
    for x1, y1, x2, y2 in cizgiler.reshape(-1, 4):
        a = np.degrees(np.arctan2(y2 - y1, x2 - x1))
        a = (a + 45) % 90 - 45          # yatay ve dikey çizgiler aynı eğimi verir
        acilar.append(a)
    return float(np.median(acilar))


def tabloyu_bul(gri: np.ndarray) -> np.ndarray | None:
    """Basılı tablo alanının dört köşesini bul: uzun yatay ve dikey çizgilerin dış dörtgeni.

    Kâğıdın kenarları görünmese de tablo görünüyorsa çalışır. Çizgiler yerel eşikle bulunur
    (gölge ve eğimli ışığa dayanıklı); kısa izler (yazı) morfolojik açma ile elenir."""
    kucuk_olcek = min(1.0, 1600 / max(gri.shape))
    kucuk = cv2.resize(gri, None, fx=kucuk_olcek, fy=kucuk_olcek, interpolation=cv2.INTER_AREA)
    # Fotoğraf döndürülmüşse yatay/dikey çekirdekler eğik çizgileri yakalayamaz: önce baskın eğimi
    # (Hough çizgilerinin ortanca açısı) düzelt, köşeleri sonra orijinal fotoğrafa geri taşı.
    aci = _egim(kucuk)
    oh, ow = kucuk.shape
    R = cv2.getRotationMatrix2D((ow / 2, oh / 2), aci, 1.0)
    cos, sin = abs(R[0, 0]), abs(R[0, 1])
    yw, yh = int(oh * sin + ow * cos), int(oh * cos + ow * sin)
    R[0, 2] += yw / 2 - ow / 2
    R[1, 2] += yh / 2 - oh / 2
    kucuk = cv2.warpAffine(kucuk, R, (yw, yh), flags=cv2.INTER_LINEAR, borderValue=int(np.median(kucuk)))
    h, w = kucuk.shape
    koyu = cv2.adaptiveThreshold(kucuk, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 12)
    yatay = cv2.morphologyEx(koyu, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(20, w // 40), 1)))
    dikey = cv2.morphologyEx(koyu, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(20, h // 40))))
    cizgi = cv2.dilate(yatay | dikey, np.ones((3, 3), np.uint8))
    sayi, etiket, istat, _ = cv2.connectedComponentsWithStats(cizgi, 8)
    if sayi < 2:
        return None
    # Tabloya ait büyük bileşenler: en büyük kenarı fotoğrafın %20'sinden uzun ve içinde en az üç uzun
    # yatay çizgi olanlar. Kâğıdın zeminle sınırı da yerel eşikte uzun çizgi gibi görünür, ama bu
    # dış çerçevede en fazla iki yatay çizgi (üst ve alt kenar) bulunur.
    ysay, yetiket, yistat, _ = cv2.connectedComponentsWithStats((yatay > 0).astype(np.uint8), 8)
    buyuk = []
    for i in range(1, sayi):
        bw, bh = istat[i, cv2.CC_STAT_WIDTH], istat[i, cv2.CC_STAT_HEIGHT]
        if max(bw, bh) <= 0.2 * max(h, w):
            continue
        uzun = {int(j) for j in np.unique(yetiket[(etiket == i) & (yetiket > 0)])
                if yistat[j, cv2.CC_STAT_WIDTH] > 0.3 * bw}
        if len(uzun) >= 3:
            buyuk.append(i)
    if not buyuk:
        return None
    ys, xs = np.where(np.isin(etiket, buyuk))
    zarf = cv2.convexHull(np.column_stack([xs, ys]).astype(np.float32)).reshape(-1, 2)
    if cv2.contourArea(zarf) < 0.05 * h * w:
        return None
    # Köşeler, zarfın köşegen yönlerindeki uç noktaları: perspektifte de dörtgenin köşeleridir.
    toplam, fark = zarf.sum(axis=1), zarf[:, 0] - zarf[:, 1]
    kose = np.float32([zarf[toplam.argmin()], zarf[fark.argmax()], zarf[toplam.argmax()], zarf[fark.argmin()]])
    kose = cv2.transform(kose.reshape(-1, 1, 2), cv2.invertAffineTransform(R)).reshape(4, 2)
    return np.float32(kose / kucuk_olcek)


def _dikey_yap(kose: np.ndarray) -> np.ndarray:
    ust = np.linalg.norm(kose[1] - kose[0])
    sol = np.linalg.norm(kose[3] - kose[0])
    return np.roll(kose, -1, axis=0) if ust > sol else kose  # yatay duran kâğıdı dikey yap


def duzlestir(gri: np.ndarray, kose: np.ndarray) -> np.ndarray:
    """Kâğıdın köşelerini dikey A4 oranında SABLON_GENISLIK genişliğinde düz görüntüye taşı."""
    kose = _dikey_yap(kose)
    w = okuyucu.SABLON_GENISLIK
    h = int(round(w * A4_ORANI))
    hedef = np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]])
    M = cv2.getPerspectiveTransform(kose, hedef)
    return hizalama.isik_dengele(cv2.warpPerspective(gri, M, (w, h), flags=cv2.INTER_CUBIC, borderValue=255))


def tablodan_duzlestir(gri: np.ndarray, kose: np.ndarray) -> np.ndarray:
    """Basılı tablo alanının köşelerini, A4 sayfada kenar payıyla yerleşen düz dikdörtgene taşı.

    Dikdörtgenin en/boy oranı karşılıklı kenar uzunluklarının ortalamasından kestirilir. Şablonun
    mutlak konumu önemli değildir: okunan fotoğraflar bu şablona hizalanır ve geometri bu
    şablondan çıkarılır."""
    w = okuyucu.SABLON_GENISLIK
    h = int(round(w * A4_ORANI))
    genislik = (np.linalg.norm(kose[1] - kose[0]) + np.linalg.norm(kose[2] - kose[3])) / 2
    yukseklik = (np.linalg.norm(kose[3] - kose[0]) + np.linalg.norm(kose[2] - kose[1])) / 2
    tw = TABLO_GENISLIK_ORANI * w
    th = tw * yukseklik / genislik
    if TABLO_UST_PAY + th > h - 60:  # sayfaya sığmazsa küçült
        th = h - 60 - TABLO_UST_PAY
        tw = th * genislik / yukseklik
    x0, y0 = (w - tw) / 2, TABLO_UST_PAY
    hedef = np.float32([[x0, y0], [x0 + tw, y0], [x0 + tw, y0 + th], [x0, y0 + th]])
    M = cv2.getPerspectiveTransform(kose, hedef)
    return hizalama.isik_dengele(cv2.warpPerspective(gri, M, (w, h), flags=cv2.INTER_CUBIC, borderValue=255))


def _duzluk(sayfalar: list[np.ndarray], geo: okuyucu.Geometri) -> float:
    """Düzleştirilmiş iki sayfadaki tablo çizgilerinin en büyük sapması (piksel; küçük daha iyi)."""
    return max(okuyucu.cizgi_sapmasi(g, okuyucu.sayfa_yapisi(i, g, geo), geo) for i, g in enumerate(sayfalar))


def _adaylar(gri: np.ndarray, elle: np.ndarray | None) -> list[tuple[str, np.ndarray]]:
    """Bir sayfa için düzleştirilmiş aday görüntüler: (yol adı, görüntü)."""
    if elle is not None:
        return [("elle verilen köşeler", duzlestir(gri, _sirala(elle)))]
    adaylar = []
    kose = kagidi_bul(gri)
    if kose is not None:
        adaylar.append(("kâğıt köşeleri", duzlestir(gri, kose)))
    kose = tabloyu_bul(gri)
    if kose is not None:
        adaylar.append(("tablo çizgileri", tablodan_duzlestir(gri, kose)))
    return adaylar


def sablon_hazirla(goruntuler: list[np.ndarray], koseler: list[np.ndarray | None] | None = None
                   ) -> tuple[list[np.ndarray], okuyucu.Geometri, list[str]]:
    """İki sayfanın fotoğrafından düz şablon sayfaları, doğrulanmış geometri ve her sayfada
    kullanılan düzleştirme yolu."""
    if len(goruntuler) != 2:
        raise ValueError("iki sayfa gerekli")
    koseler = koseler or [None, None]
    sayfa_adaylari = []
    for i, (g, k) in enumerate(zip(goruntuler, koseler)):
        adaylar = _adaylar(g, k)
        if not adaylar:
            raise ValueError(f"sayfa {i + 1}: ne kâğıt ne basılı tablo bulunabildi; köşeleri --kose{i + 1} ile verin")
        # Ters çekilmiş sayfa için 180° döndürülmüş hâlleri de dene.
        sayfa_adaylari.append(adaylar + [(f"{ad}, 180° döndürülmüş", cv2.rotate(d, cv2.ROTATE_180))
                                         for ad, d in adaylar])
    # Geometriyi doğrulayan birleşimler arasından tablo çizgileri en düz olanı seç. Yanlış bulunan
    # kâğıt dörtgeni de geometriyi geçebilir, ama çizgileri eğik bırakır.
    ilk_hata, en_iyi = None, None
    for (ad1, d1), (ad2, d2) in itertools.product(*sayfa_adaylari):
        try:
            geo = okuyucu.geometri_cikar([d1, d2])
        except ValueError as e:
            ilk_hata = ilk_hata or str(e)
            continue
        sapma = _duzluk([d1, d2], geo)
        if en_iyi is None or sapma < en_iyi[0]:
            en_iyi = (sapma, [d1, d2], geo, [ad1, ad2])
    if en_iyi is not None:
        sapma, sayfalar, geo, yollar = en_iyi
        if sapma <= okuyucu.BUKULME_ESIK:
            return sayfalar, geo, yollar
        ilk_hata = f"en düz adayda bile tablo çizgileri {sapma:.1f} piksel sapıyor ({', '.join(yollar)})"
    denenen = "; ".join(f"sayfa {i + 1}: {', '.join(ad for ad, _ in a[:len(a) // 2])}"
                        for i, a in enumerate(sayfa_adaylari))
    raise ValueError(f"şablon doğrulanamadı (denenen yollar: {denenen}). İlk hata: {ilk_hata}")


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
            cv2.putText(renkli, str(n + 1), (max(5, geo.sol - 45), (y0 + y1) // 2 + 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        cv2.putText(renkli, f"sayfa {yapi.tip}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 2)
        cizimler.append(renkli)
    return np.hstack(cizimler)


def _kose_oku(metin: str | None) -> np.ndarray | None:
    if not metin:
        return None
    sayilar = [float(x) for x in metin.replace(";", ",").split(",") if x.strip()]
    if len(sayilar) != 8:
        raise argparse.ArgumentTypeError("köşeler 8 sayı olmalı: x1,y1,x2,y2,x3,y3,x4,y4")
    return np.float32(sayilar).reshape(4, 2)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sayfalar", nargs=2, help="boş formun iki sayfasının fotoğrafı ya da taraması")
    ap.add_argument("--cikti", required=True, help="şablon görüntülerinin yazılacağı klasör")
    ap.add_argument("--kose1", default=None, help="1. fotoğrafta kâğıdın dört köşesi: x1,y1,...,x4,y4 (piksel)")
    ap.add_argument("--kose2", default=None, help="2. fotoğrafta kâğıdın dört köşesi")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    goruntuler = okuyucu.girdi_goruntuleri(list(args.sayfalar))
    try:
        koseler = [_kose_oku(args.kose1), _kose_oku(args.kose2)]
        sayfalar, geo, yollar_ = sablon_hazirla(goruntuler, koseler)
    except (ValueError, argparse.ArgumentTypeError) as e:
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
    print(f"Düzleştirme: sayfa 1 → {yollar_[0]}; sayfa 2 → {yollar_[1]}")
    print(f"Geometri: {geo.ozet()}")
    print(f"Satırlar: sayfa 1'de {sablon.sayfa1_soru}, sayfa 2'de {okuyucu.SORU_SAYISI - sablon.sayfa1_soru}")
    print("sablon-onizleme.png üzerinde sütun sınırlarını ve 26 satırı gözle kontrol edin.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
