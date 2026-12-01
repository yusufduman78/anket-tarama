"""#50 için fiziksel taramalarda doluluk ve tek iz kontrolünü karşılaştırır."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import cv2
import numpy as np


def tek_iz_var(gri, zemin, cizgiler, kutu, kopukluk_payli):
    """150 dpi hizalı hücrede tek, sınırlı büyüklükte ve kenardan ayrık iz ara."""
    x0, y0, x1, y1 = kutu
    bolge = np.s_[y0:y1, x0:x1]
    g = gri[bolge].astype(np.int16)
    iz = (g < 220) & (zemin[bolge].astype(np.int16) - g > 30) & ~cizgiler[bolge]
    maske = iz.astype(np.uint8)
    if kopukluk_payli:
        cekirdek = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        maske = cv2.morphologyEx(maske, cv2.MORPH_CLOSE, cekirdek)
    _, _, stats, _ = cv2.connectedComponentsWithStats(maske, connectivity=8)
    parcalar = [p for p in stats[1:] if p[cv2.CC_STAT_AREA] >= 6]
    if len(parcalar) != 1:
        return False
    x, y, w, h, alan = map(int, parcalar[0])
    bosluk = min(x, y, g.shape[1] - x - w, g.shape[0] - y - h)
    return alan >= 12 and max(w, h) <= 53 and bosluk >= 6


def degerlendir(sayac, karar, durum, deger, referans):
    zor = referans["durum"] in {"belirsiz", "çoklu"}
    if karar != "otomatik kabul":
        sayac["inceleme"] += 1
        sayac["zor_incelemede"] += int(zor)
    elif (durum, deger) == (referans["durum"], referans["deger"]) and not zor:
        sayac["dogru"] += 1
    else:
        sayac["yanlis"] += 1


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--okuyucu-koku", required=True, type=Path, help="#48 / 3e712ee kaynak klasörü")
    ap.add_argument("--tarama", required=True, type=Path, help="#60 beklenen.json ve tarama PDF'lerinin klasörü")
    args = ap.parse_args()
    sys.path.insert(0, str(args.okuyucu_koku.resolve()))
    from prototip.olcek import hizalama, okuyucu, sablon_hazirla

    ref = json.loads((args.tarama / "beklenen.json").read_text(encoding="utf-8"))["referans_formlar"]
    sayaclar = {ad: Counter(dogru=0, yanlis=0, inceleme=0, zor_incelemede=0)
                for ad in ("%2", "%1", "%0,5", "%0,5 + tek iz", "%0,5 + kopukluk payı")}
    with TemporaryDirectory() as gecici:
        duz, _, _ = sablon_hazirla.sablon_hazirla(okuyucu.pdf_sayfalari(str(args.tarama / "bos-form.pdf")))
        yollar = []
        for i, g in enumerate(duz):
            yol = str(Path(gecici) / f"sablon-{i}.png")
            if not cv2.imwrite(yol, g):
                raise OSError(yol)
            yollar.append(yol)
        sablon = okuyucu.sablon_yukle(yollar)
        hizalayici = hizalama.Hizalayici(sablon)
        for i in range(1, 7):
            pdf = str(args.tarama / f"form-{i:02}.pdf")
            sayfalar = sorted((hizalayici.hizala(g) for g in okuyucu.pdf_sayfalari(pdf)), key=lambda s: s.tip)
            if [s.tip for s in sayfalar] != [1, 2]:
                raise ValueError(f"{pdf}: iki sayfa hizalanamadı")
            iz_yontemleri = {"%0,5 + tek iz": False, "%0,5 + kopukluk payı": True}
            satirlar = {ad: [] for ad in iz_yontemleri}
            for n, s in enumerate(sayfalar):
                g = s.goruntu
                yapi = okuyucu.sayfa_yapisi(n, g, sablon.geometri)
                if len(yapi.satirlar) != (15, 11)[n] or len(yapi.sutunlar) != 5:
                    raise ValueError(f"{pdf}: fiziksel pilotun satır/sütun düzeni doğrulanamadı")
                zemin = okuyucu.yerel_zemin(g)
                maske = okuyucu.tablo_cizgileri(g, yapi)
                for y0, y1 in yapi.satirlar:
                    for yontem, pay in iz_yontemleri.items():
                        satirlar[yontem].append([tek_iz_var(g, zemin, maske, (x0, y0, x1, y1), pay)
                                                for x0, x1 in yapi.sutunlar])
            for ad, esik in (("%2", .02), ("%1", .01), ("%0,5", .005)):
                okuyucu.ISARET_ESIK = esik
                sonuc = okuyucu.oku(pdf, sablon, "doğrulanmış", hizalayici)
                if len(sonuc["alanlar"]) != 26:
                    raise ValueError(f"{pdf}: eksik ölçek çıktısı")
                for a in sonuc["alanlar"]:
                    kod = a["alan_kodu"]
                    r = ref[f"TARAMA-{i:02}"][kod]
                    karar, durum, deger = a["inceleme_karari"], a["durum"], a["deger"]
                    degerlendir(sayaclar[ad], karar, durum, deger, r)
                    if ad != "%0,5":
                        continue
                    for yontem, satir_izleri in satirlar.items():
                        son_karar = karar
                        if karar == "otomatik kabul" and durum == "tek seçim":
                            if not satir_izleri[int(kod[-2:]) - 1][int(deger) - 1]:
                                son_karar = "insan incelemesi gerekli"
                        degerlendir(sayaclar[yontem], son_karar, durum, deger, r)
                        if son_karar != "otomatik kabul":
                            adaylar = [str(j) for j, oran in enumerate(a.get("doluluk", []), 1)
                                       if oran >= okuyucu.BELIRSIZ_ESIK]
                            if len(adaylar) == 1:
                                dogru = (r["durum"], r["deger"]) == ("tek seçim", adaylar[0])
                                sayaclar[yontem]["dogru_oneri" if dogru else "yanlis_oneri"] += 1
    print(json.dumps(sayaclar, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
