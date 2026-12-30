"""Sözleşme okuyucusunu sentetik aday-v1 girdileriyle ölç (#68).

    python -m prototip.sozlesme.olc docs/arastirma/pilot-ornekleri

Her senaryo bir boş ya da sentetik doldurulmuş aday-v1 PDF'inden üretilir ve beklenen yanıtlarla
karşılaştırılır. Temel ölçüt: yanlış otomatik kabul olmamalı. Bir kontrol başarısız olursa çıkış
kodu 1 olur. Gerçek taramalar bu ölçüme girmez; onların sonuçları #68'de raporlanır.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pymupdf

from prototip.sozlesme import okuyucu as o
from prototip.sozlesme.nusha_kodu import aday_v2_sentetik_sozlesme, nusha_bitleri_uret, nusha_kodlu_goruntuler

MM = 72.0 / 25.4
# docs/arastirma/pilot-ornekleri/tarama_taklidi.py profilleriyle aynı koşullar
TARAMA_PROFILLERI = {"300 dpi": (300, 0.7, (1.5, 2.0), 85), "200 dpi": (200, 1.25, (2.0, 3.0), 60)}


def _sayfa_goruntuleri(doc: pymupdf.Document, dpi: int = o.DPI) -> list[np.ndarray]:
    out = []
    for sayfa in doc:
        pix = sayfa.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
        out.append(np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy())
    return out


def tarama_taklidi(goruntuler: list[np.ndarray], profil: str) -> list[np.ndarray]:
    """tarama_taklidi.ornek_uret'in dönüşümü: dpi'ye ölçekle, döndür, kaydır, JPEG'le."""
    dpi, aci, kayma, jpeg = TARAMA_PROFILLERI[profil]
    out = []
    for sira, g in enumerate(goruntuler):
        olcek = dpi / o.DPI
        g = cv2.resize(g, None, fx=olcek, fy=olcek, interpolation=cv2.INTER_AREA)
        h, w = g.shape
        yon = 1 if sira % 2 == 0 else -1
        m = cv2.getRotationMatrix2D(((w - 1) / 2, (h - 1) / 2), yon * aci, 1.0)
        m[0, 2] += yon * kayma[0] * dpi / 25.4
        m[1, 2] += yon * kayma[1] * dpi / 25.4
        g = cv2.warpAffine(g, m, (w, h), flags=cv2.INTER_LINEAR, borderValue=255)
        _, veri = cv2.imencode(".jpg", g, [cv2.IMWRITE_JPEG_QUALITY, jpeg])
        out.append(cv2.imdecode(veri, cv2.IMREAD_GRAYSCALE))
    return out


def dikey_esneme(g: np.ndarray, oran: float = 0.012) -> np.ndarray:
    """Besleyicili tarayıcının sayfa boyunca artan dikey esnemesi (doğrusal olmayan, alt kenarda ~%1,2).

    Gerçek taramada kutuların yerel kayması 7 piksele kadar çıktı (#68); bu esneme ~8 piksel üretir."""
    h, w = g.shape
    y = np.arange(h, dtype=np.float32)
    kaynak_y = y / (1 + oran * (y / h))
    harita_x, harita_y = np.meshgrid(np.arange(w, dtype=np.float32), kaynak_y)
    return cv2.remap(g, harita_x, harita_y, cv2.INTER_LINEAR, borderValue=255)


def kodu_gri_bas(g: np.ndarray, s: o.Sozlesme, yarim_ton: bool) -> np.ndarray:
    """Optik kod karelerini gerçek baskıdaki gibi gri bas (yalnız düz, şablon boyutlu sayfada).

    yarim_ton: kare noktalarla (%40 koyu) basılır, ortalama ~150; değilse düz gri 155."""
    g = g.copy()
    oc = s.geometri["optik_kod"]
    x0, y0 = s.mm_px(oc["x0_mm"] - 1, oc["y0_mm"] - 1)
    x1, y1 = s.mm_px(oc["x0_mm"] + oc["bit_sayisi"] * oc["adim_mm"] + 1, oc["y0_mm"] + oc["boyut_mm"] + 1)
    bolge = g[int(y0):int(y1), int(x0):int(x1)]
    koyu = bolge < 128
    if yarim_ton:
        rng = np.random.default_rng(68)
        bolge[koyu] = np.where(rng.random(int(koyu.sum())) < 0.4, 40, 235).astype(np.uint8)
    else:
        bolge[koyu] = 155
    return g


def nusha_kodunu_gri_bas(g: np.ndarray, s: o.Sozlesme, yarim_ton: bool) -> np.ndarray:
    """Nüsha kodu karelerini gerçek baskıdaki gibi yarım ton veya düz gri bas (şablon boyutlu sayfada)."""
    g = g.copy()
    nc = s.geometri["nusha_kodu"]
    x0, y0 = s.mm_px(nc["x0_mm"] - 1, nc["y0_mm"] - 1)
    x1, y1 = s.mm_px(
        nc["x0_mm"] + nc["bit_sayisi"] * nc["adim_mm"] + 1,
        nc["y0_mm"] + nc["boyut_mm"] + 1,
    )
    bolge = g[int(y0):int(y1), int(x0):int(x1)]
    koyu = bolge < 128
    if yarim_ton:
        rng = np.random.default_rng(105)
        bolge[koyu] = np.where(rng.random(int(koyu.sum())) < 0.4, 40, 235).astype(np.uint8)
    else:
        bolge[koyu] = 155
    return g


def _nokta(sayfa: pymupdf.Page, k: dict, cap_mm: float, renk: float, dx_mm: float = 0.0, dy_mm: float = 0.0) -> None:
    cx, cy = k["x_mm"] + k["w_mm"] / 2 + dx_mm, k["y_mm"] + k["h_mm"] / 2 + dy_mm
    sayfa.draw_circle(pymupdf.Point(cx * MM, cy * MM), cap_mm / 2 * MM, color=None, fill=(renk,) * 3, width=0)


def _carpi(sayfa: pymupdf.Page, k: dict, yari_oran: float = 0.36, renk: tuple = (0.08, 0.24, 0.56)) -> None:
    cx, cy, h = k["x_mm"] + k["w_mm"] / 2, k["y_mm"] + k["h_mm"] / 2, k["w_mm"] * yari_oran
    w = 0.65 * MM
    sayfa.draw_line(pymupdf.Point((cx - h) * MM, (cy - h) * MM), pymupdf.Point((cx + h) * MM, (cy + h) * MM), color=renk, width=w)
    sayfa.draw_line(pymupdf.Point((cx + h) * MM, (cy - h) * MM), pymupdf.Point((cx - h) * MM, (cy + h) * MM), color=renk, width=w)


def _kutu_yazisi(sayfa: pymupdf.Page, k: dict, satir1: str, satir2: str) -> None:
    renk = (0.08, 0.24, 0.56)
    sayfa.insert_text(pymupdf.Point((k["x_mm"] + 1.1) * MM, (k["y_mm"] + 2.15) * MM),
                      satir1, fontname="helv", fontsize=4.5, color=renk)
    sayfa.insert_text(pymupdf.Point((k["x_mm"] + 1.4) * MM, (k["y_mm"] + 4.05) * MM),
                      satir2, fontname="helv", fontsize=4.5, color=renk)


def _cizgi_tasma(sayfa: pymupdf.Page, k: dict, dx_mm: float) -> None:
    cx, cy = k["x_mm"] + k["w_mm"] / 2, k["y_mm"] + k["h_mm"] / 2
    renk, w = (0.08, 0.24, 0.56), 0.65 * MM
    sayfa.draw_line(pymupdf.Point((cx - 1.2) * MM, (cy - 1.2) * MM), pymupdf.Point(cx * MM, (cy + 1.2) * MM), color=renk, width=w)
    sayfa.draw_line(pymupdf.Point(cx * MM, (cy + 1.2) * MM), pymupdf.Point((cx + dx_mm) * MM, (cy - 0.8) * MM), color=renk, width=w)


def emniyet_formu(bos_pdf: Path, s: o.Sozlesme) -> tuple[list[np.ndarray], dict]:
    """Kutu içi yazı, koridora taşan/koridorda çizilen işaret ve büyük normal çarpı senaryoları üret."""
    satirlar = {r["alan_kodu"]: r for r in s.geometri["olcek_satirlari"]}
    beklenen = {}
    with pymupdf.open(bos_pdf) as doc:
        def sayfa(kod):
            return doc[satirlar[kod]["sayfa"] - 1]

        def kutu(kod, n):
            return satirlar[kod]["kutular"][n - 1]

        # Kutu içi kısa kelime ("evet"): doluluk eşiğini geçer ama birden çok parça var
        _kutu_yazisi(sayfa("OLCEK_02"), kutu("OLCEK_02", 3), "ev", "et")
        beklenen["OLCEK_02"] = ("tek_iz_degil", None)
        _kutu_yazisi(sayfa("OLCEK_20"), kutu("OLCEK_20", 4), "ev", "et")
        beklenen["OLCEK_20"] = ("tek_iz_degil", None)

        # İşaret kutusundan koridora taşan ama başka kutuya girmeyen tik: tek işarettir, kabul edilir
        _cizgi_tasma(sayfa("OLCEK_04"), kutu("OLCEK_04", 2), dx_mm=8.0)
        beklenen["OLCEK_04"] = (None, "tek seçim 2")
        # Kuyruğu yandaki kutunun içine giren tik: incelemeye gitmeli (gerekçe kutu ölçümünden gelir)
        _cizgi_tasma(sayfa("OLCEK_10"), kutu("OLCEK_10", 2), dx_mm=18.0)
        beklenen["OLCEK_10"] = ("inceleme", None)
        # İşaretli kutu + başka kutunun yanında kopuk çizgi (karalanıp bırakılmış ikinci cevap olabilir)
        _carpi(sayfa("OLCEK_12"), kutu("OLCEK_12", 2))
        k4 = kutu("OLCEK_12", 4)
        sayfa("OLCEK_12").draw_line(
            pymupdf.Point((k4["x_mm"] - 6.0) * MM, (k4["y_mm"] + k4["h_mm"]) * MM),
            pymupdf.Point((k4["x_mm"] - 1.5) * MM, k4["y_mm"] * MM),
            color=(0.08, 0.24, 0.56), width=0.65 * MM,
        )
        beklenen["OLCEK_12"] = ("koridor_tasma", None)

        # Kutular boş ama iki kutu arasına çizilmiş çarpı
        k4, k5 = kutu("OLCEK_06", 4), kutu("OLCEK_06", 5)
        ara_45 = {"x_mm": (k4["x_mm"] + k4["w_mm"] + k5["x_mm"] - k4["w_mm"]) / 2,
                  "y_mm": k4["y_mm"], "w_mm": k4["w_mm"], "h_mm": k4["h_mm"]}
        _carpi(sayfa("OLCEK_06"), ara_45)
        beklenen["OLCEK_06"] = ("koridor_tasma", None)

        k2, k3 = kutu("OLCEK_21", 2), kutu("OLCEK_21", 3)
        ara_23 = {"x_mm": (k2["x_mm"] + k2["w_mm"] + k3["x_mm"] - k2["w_mm"]) / 2,
                  "y_mm": k2["y_mm"], "w_mm": k2["h_mm"], "h_mm": k2["h_mm"]}
        _carpi(sayfa("OLCEK_21"), ara_23)
        beklenen["OLCEK_21"] = ("koridor_tasma", None)

        # Çerçeveden hafifçe (~1,2 mm) taşan büyük ama normal X -> otomatik kabul kalmalı
        _carpi(sayfa("OLCEK_08"), kutu("OLCEK_08", 2), yari_oran=0.74)
        beklenen["OLCEK_08"] = (None, "tek seçim 2")

        # İşaretin üzerinden iki yana uzanan yataya yakın çizgi iptal olabilir.
        for kod, egim_mm in (("OLCEK_09", 0.0), ("OLCEK_11", 1.0), ("OLCEK_13", 3.0)):
            k = kutu(kod, 2)
            _carpi(sayfa(kod), k)
            orta_y = k["y_mm"] + k["h_mm"] / 2
            sayfa(kod).draw_line(
                pymupdf.Point((k["x_mm"] - 5.0) * MM, (orta_y - egim_mm / 2) * MM),
                pymupdf.Point((k["x_mm"] + k["w_mm"] + 5.0) * MM, (orta_y + egim_mm / 2) * MM),
                color=(0.08, 0.24, 0.56), width=0.65 * MM,
            )
            beklenen[kod] = ("koridor_tasma", None)
        goruntuler = _sayfa_goruntuleri(doc)
    return goruntuler, beklenen


def turler_zor_formu(bos_pdf: Path, s: o.Sozlesme) -> tuple[list[np.ndarray], dict]:
    """Yeni soru türlerinde hatalı işaretleme ve koridor taşması senaryoları üret."""
    alanlar = {r["alan_kodu"]: r for r in [*s.geometri.get("olcek_satirlari", []), *s.geometri.get("alanlar", [])]}
    beklenen = {}
    with pymupdf.open(bos_pdf) as doc:
        def sayfa(kod):
            return doc[alanlar[kod]["sayfa"] - 1]

        def kutu(kod, idx):
            return alanlar[kod]["kutular"][idx]

        # evet_hayir çift işaret -> coklu_isaret
        _carpi(sayfa("EH_01"), kutu("EH_01", 0))
        _carpi(sayfa("EH_01"), kutu("EH_01", 1))
        beklenen["EH_01"] = ("coklu_isaret", None)

        # tek_secim: 1. ve 3. kutu arasındaki dikey koridora çarpı -> koridor_tasma
        k1, k3 = kutu("TEK_01", 0), kutu("TEK_01", 2)
        ara_13 = {"x_mm": k1["x_mm"], "y_mm": (k1["y_mm"] + k1["h_mm"] + k3["y_mm"] - k1["h_mm"]) / 2,
                  "w_mm": k1["w_mm"], "h_mm": k1["h_mm"]}
        _carpi(sayfa("TEK_01"), ara_13, yari_oran=0.28)
        beklenen["TEK_01"] = ("koridor_tasma", None)

        # coklu_secim: yalnız tek kutu işaretli -> tek seçim otomatik kabul
        _carpi(sayfa("COKLU_01"), kutu("COKLU_01", 3))
        beklenen["COKLU_01"] = (None, "tek seçim 4")

        # coklu_secim: 1. kutuda çarpı + 3. kutuda küçük koyu nokta -> kutuda_iz
        _carpi(sayfa("COKLU_02"), kutu("COKLU_02", 0))
        _nokta(sayfa("COKLU_02"), kutu("COKLU_02", 2), 0.3, 0.05)
        beklenen["COKLU_02"] = ("kutuda_iz", None)

        # kutucuklu_sayi: yalnız ilk hanede çarpı -> eksik_hane
        _carpi(sayfa("SAYI_01"), alanlar["SAYI_01"]["haneler"][0]["kutular"][3])
        beklenen["SAYI_01"] = ("eksik_hane", None)

        # kutucuklu_sayi: ilk hanede çift rakam -> coklu_isaret
        h0 = alanlar["SAYI_02"]["haneler"][0]["kutular"]
        _carpi(sayfa("SAYI_02"), h0[0])
        _carpi(sayfa("SAYI_02"), h0[5])
        _carpi(sayfa("SAYI_02"), alanlar["SAYI_02"]["haneler"][1]["kutular"][0])
        _carpi(sayfa("SAYI_02"), alanlar["SAYI_02"]["haneler"][2]["kutular"][2])
        _carpi(sayfa("SAYI_02"), alanlar["SAYI_02"]["haneler"][3]["kutular"][5])
        beklenen["SAYI_02"] = ("coklu_isaret", None)

        goruntuler = _sayfa_goruntuleri(doc)
    return goruntuler, beklenen


def iz_formu(bos_pdf: Path, s: o.Sozlesme) -> tuple[list[np.ndarray], dict]:
    """Boş baskıya nokta, leke ve işaret + nokta senaryoları çiz; beklenen kararları döndür."""
    satirlar = {r["alan_kodu"]: r for r in s.geometri["olcek_satirlari"]}
    beklenen = {}
    with pymupdf.open(bos_pdf) as doc:
        def sayfa(kod):
            return doc[satirlar[kod]["sayfa"] - 1]

        def kutu(kod, n):
            return satirlar[kod]["kutular"][n - 1]
        # Gerçek taramadaki kalem noktaları 0,06–0,17 mm² (#68). Doluluk eşiğinin altında
        # kalan küçük koyu nokta yalnız iz denetimiyle yakalanır: gerekçe "kutuda_iz" olmalı.
        _nokta(sayfa("OLCEK_02"), kutu("OLCEK_02", 2), 0.3, 0.05)
        beklenen["OLCEK_02"] = ("kutuda_iz", None)
        _nokta(sayfa("OLCEK_03"), kutu("OLCEK_03", 4), 0.3, 0.05, dx_mm=1.2, dy_mm=-1.2)  # kenara yakın
        beklenen["OLCEK_03"] = ("kutuda_iz", None)
        _carpi(sayfa("OLCEK_04"), kutu("OLCEK_04", 1))  # işaret + başka kutuda nokta
        _nokta(sayfa("OLCEK_04"), kutu("OLCEK_04", 5), 0.3, 0.05)
        beklenen["OLCEK_04"] = ("kutuda_iz", None)
        _nokta(sayfa("OLCEK_20"), kutu("OLCEK_20", 3), 0.3, 0.05)  # sayfa 2
        beklenen["OLCEK_20"] = ("kutuda_iz", None)
        # Daha büyük nokta (0,5 mm): hangi gerekçeyle olursa olsun incelemeye gitmeli
        _nokta(sayfa("OLCEK_07"), kutu("OLCEK_07", 3), 0.5, 0.05)
        beklenen["OLCEK_07"] = ("inceleme", None)
        # Açık gri toz (0,25 mm, gri 225; gerçek taramada toz farkı çoğunlukla ≤ 100): boş kalmalı
        _nokta(sayfa("OLCEK_05"), kutu("OLCEK_05", 3), 0.25, 225 / 255)
        beklenen["OLCEK_05"] = (None, "boş")
        _carpi(sayfa("OLCEK_06"), kutu("OLCEK_06", 2))  # işaret + açık gri toz
        _nokta(sayfa("OLCEK_06"), kutu("OLCEK_06", 4), 0.25, 225 / 255)
        beklenen["OLCEK_06"] = (None, "tek seçim 2")
        goruntuler = _sayfa_goruntuleri(doc)
    return goruntuler, beklenen


def _deger_metni(a: dict) -> str:
    return a["durum"] if a["durum"] == "boş" else f"{a['durum']} {a['deger']}"


def form_karsilastir(c: dict, ref: dict) -> dict:
    alanlar = [a for a in c.get("alanlar", []) if a["alan_kodu"] in ref]
    otomatik = [a for a in alanlar if a["inceleme_karari"] == o.KABUL]
    yanlis = [a["alan_kodu"] for a in otomatik
              if (a["durum"], a["deger"]) != (ref[a["alan_kodu"]]["durum"], ref[a["alan_kodu"]]["deger"])]
    yerlesim = [a["alan_kodu"] for a in alanlar if a.get("inceleme_gerekcesi") == "yerel_hizalama_belirsiz"]
    return {"otomatik": len(otomatik), "inceleme": len(alanlar) - len(otomatik), "yanlis": yanlis,
            "yerlesim": yerlesim, "birlesik": c.get("birlesik_form_sayisi")}


def calistir(klasor: Path) -> list[dict]:
    aday = klasor / "aday-form"
    s = o.sozlesme_yukle(aday / "aday-form-geometri.json", aday / "aday-form-bos.pdf")
    pilot_a = json.loads((klasor / "beklenen.json").read_text(encoding="utf-8"))["referans_formlar"]["PILOT-A"]
    zor = json.loads((aday / "zor-beklenen.json").read_text(encoding="utf-8"))["referans"]
    olcek = lambda ref: {k: v for k, v in ref.items() if k.startswith("OLCEK_")}  # noqa: E731
    tekil = lambda ref: sum(v["durum"] in ("tek seçim", "boş") for v in ref.values())  # noqa: E731
    bolumler = []

    def bolum(ad):
        b = {"ad": ad, "kontroller": []}
        bolumler.append(b)
        return b

    def kontrol(b, ad, gecti, ayrinti=""):
        b["kontroller"].append((ad, bool(gecti), ayrinti))

    with pymupdf.open(aday / "aday-form-sentetik.pdf") as d:
        sentetik = _sayfa_goruntuleri(d)
    with pymupdf.open(aday / "aday-form-zor.pdf") as d:
        zor_sayfalar = _sayfa_goruntuleri(d)
    with pymupdf.open(aday / "aday-form-bos.pdf") as d:
        bos = _sayfa_goruntuleri(d)

    # 1. Doldurulmuş formlar: düz, iki tarama profili, doğrusal olmayan esneme
    for form_ad, sayfalar, ref, tam in (("sentetik (PILOT-A)", sentetik, olcek(pilot_a), True),
                                         ("zor vakalar", zor_sayfalar, olcek(zor), False)):
        kosullar = {"düz": sayfalar, **{p: tarama_taklidi(sayfalar, p) for p in TARAMA_PROFILLERI},
                    "300 dpi + %1,2 dikey esneme": tarama_taklidi([dikey_esneme(g) for g in sayfalar], "300 dpi")}
        for kosul, goruntuler in kosullar.items():
            b = bolum(f"{form_ad}: {kosul}")
            c = o.oku(goruntuler, s, "doğrulanmış")
            k = form_karsilastir(c, ref)
            b["ozet"] = k
            kontrol(b, "form birleşti, iki sayfa tanındı", k["birlesik"] == 1, str([h["sayfa"] for h in c["hizalama"]]))
            kontrol(b, "yanlış otomatik kabul yok", not k["yanlis"], ", ".join(k["yanlis"]))
            kontrol(b, "yerel hizalama kaynaklı inceleme yok", not k["yerlesim"], ", ".join(k["yerlesim"]))
            if tam:
                kontrol(b, "tek seçim ve boş satırların hepsi otomatik kabul", k["otomatik"] == tekil(ref),
                        f"{k['otomatik']}/{tekil(ref)}")
            coklu = [kod for kod, v in ref.items() if v["durum"] == "çoklu"]
            alan = {a["alan_kodu"]: a for a in c.get("alanlar", [])}
            kontrol(b, "çoklu işaretli satırlar incelemede",
                    all(alan.get(kod, {}).get("inceleme_karari") == o.INCELEME for kod in coklu), ", ".join(coklu))

    # 2. Sayfa düzeni: ters sıra, 180° ters, yarım ton kod, eksik, tekrarlanan, gruplanmamış
    b = bolum("sayfa düzeni")
    ref = olcek(pilot_a)
    t300 = tarama_taklidi(sentetik, "300 dpi")
    c = o.oku([t300[1], t300[0]], s, "doğrulanmış")
    kontrol(b, "ters sıra: okundu, sıra hatası işaretlendi",
            c.get("sayfa_sira_hatasi") and form_karsilastir(c, ref)["otomatik"] == tekil(ref) and not form_karsilastir(c, ref)["yanlis"])
    c = o.oku([cv2.rotate(g, cv2.ROTATE_180) for g in t300], s, "doğrulanmış")
    k = form_karsilastir(c, ref)
    kontrol(b, "180° ters taranmış sayfalar düzeltildi ve okundu",
            c.get("ters_sayfalar") == [1, 2] and k["otomatik"] == tekil(ref) and not k["yanlis"], f"{k}")
    for yarim_ton, ad in ((True, "yarım ton"), (False, "düz gri")):
        c = o.oku([kodu_gri_bas(g, s, yarim_ton) for g in sentetik], s, "doğrulanmış")
        k = form_karsilastir(c, ref)
        kontrol(b, f"{ad} basılmış optik kod okundu",
                k["birlesik"] == 1 and k["otomatik"] == tekil(ref) and not k["yanlis"], str(c.get("notlar")))
    c = o.oku([t300[0]], s)
    eksik = [a for a in c.get("alanlar", []) if a.get("inceleme_gerekcesi") == "eksik_sayfa"]
    sayfa1 = [r["alan_kodu"] for r in s.geometri["olcek_satirlari"] if r["sayfa"] == 1]
    ref1 = {kod: ref[kod] for kod in sayfa1}
    k = form_karsilastir(c, ref1)
    kontrol(b, "eksik 2. sayfa: 1. sayfa okundu, 2. sayfa satırları incelemede",
            c.get("eksik_sayfalar") == [2] and len(eksik) == len(ref) - len(sayfa1) and not k["yanlis"]
            and k["otomatik"] == tekil(ref1), f"{k}")
    c = o.oku([t300[0], t300[0]], s, "doğrulanmış")
    kontrol(b, "tekrarlanan sayfa: form okunmadı", c.get("inceleme_gerekcesi") == "tekrarlanan_sayfa" and not c["alanlar"])
    c = o.oku(t300, s)
    kontrol(b, "gruplama bilgisi yok: form okunmadı", c.get("inceleme_gerekcesi") == "belirsiz_eslesme" and not c["alanlar"])

    # 3. Okunmaması gereken sayfalar
    b = bolum("reddedilen sayfalar")
    c = o.oku([np.full_like(bos[0], 255)], s)
    kontrol(b, "boş kâğıt: köşe bulunamadı", c.get("inceleme_gerekcesi") == "kose_bulunamadi", c.get("inceleme_gerekcesi"))
    bozuk = sentetik[0].copy()
    oc = s.geometri["optik_kod"]
    x0, y0, x1, y1 = s.kutu_px({"x_mm": oc["x0_mm"] + 7 * oc["adim_mm"], "y_mm": oc["y0_mm"],
                                "w_mm": oc["boyut_mm"], "h_mm": oc["boyut_mm"]}, pay_mm=-0.3)
    bozuk[y0:y1, x0:x1] = 255  # şablon kodunun dolu bitini sil: parite tutmamalı
    c = o.oku([bozuk], s)
    kontrol(b, "bozuk optik kod: sayfa okunmadı", c.get("inceleme_gerekcesi") == "optik_kod_okunamadi", str(c.get("notlar")))
    kivrik = sentetik[0].copy()
    h, w = kivrik.shape
    kivrik = cv2.warpPerspective(kivrik, cv2.getPerspectiveTransform(
        np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32([[0, 0], [w, 0], [w * 0.94, h], [0, h]])), (w, h), borderValue=255)
    c = o.oku([kivrik], s)
    kontrol(b, "köşeleri dikdörtgen olmayan sayfa: okunmadı", c.get("inceleme_gerekcesi") == "kose_tutarsiz", str(c.get("notlar")))

    # 4. İz denetimi ve emniyet denetimleri (kutu içi yazı, koridor taşması)
    for ad_on, uretici in (("iz denetimi", iz_formu), ("emniyet denetimleri", emniyet_formu)):
        sen_sayfalar, sen_beklenen = uretici(aday / "aday-form-bos.pdf", s)
        for kosul, goruntuler in {"düz": sen_sayfalar, "300 dpi": tarama_taklidi(sen_sayfalar, "300 dpi"),
                                  "200 dpi": tarama_taklidi(sen_sayfalar, "200 dpi")}.items():
            b = bolum(f"{ad_on}: {kosul}")
            c = o.oku(goruntuler, s, "doğrulanmış")
            alanlar = {a["alan_kodu"]: a for a in c.get("alanlar", [])}
            for kod, (gerekce, deger) in sen_beklenen.items():
                a = alanlar.get(kod, {})
                if gerekce == "inceleme":
                    kontrol(b, f"{kod}: incelemeye gitti", a.get("inceleme_karari") == o.INCELEME,
                            f"{a.get('inceleme_gerekcesi')} {a.get('doluluk')}")
                elif gerekce:
                    kontrol(b, f"{kod}: incelemeye gitti ({gerekce})", a.get("inceleme_gerekcesi") == gerekce,
                            f"{a.get('inceleme_gerekcesi')} {a.get('doluluk')} kor={a.get('koridor_mm2')}")
                else:
                    kontrol(b, f"{kod}: {deger} otomatik kabul", a.get("inceleme_karari") == o.KABUL and _deger_metni(a) == deger,
                            f"{_deger_metni(a) if a else '-'} {a.get('inceleme_gerekcesi')} {a.get('doluluk')} kor={a.get('koridor_mm2')}")
            oteki = [a for kod, a in alanlar.items() if kod not in sen_beklenen
                     and not (a["inceleme_karari"] == o.KABUL and a["durum"] == "boş")]
            kontrol(b, "öteki boş satırlar boş otomatik kabul", not oteki, ", ".join(a["alan_kodu"] for a in oteki))

    # 5. Yeni soru türleri (evet_hayir, tek_secim, coklu_secim, kutucuklu_sayi)
    s_turler = o.sozlesme_yukle(aday / "turler-ornek-geometri.json", aday / "turler-ornek-bos.pdf")
    turler_ref_tum = json.loads((aday / "turler-ornek-beklenen.json").read_text(encoding="utf-8"))["referans_formlar"]["TURLER-A"]
    kutulu_kodlar = {a["alan_kodu"] for a in [*s_turler.geometri.get("olcek_satirlari", []), *s_turler.geometri.get("alanlar", [])]}
    turler_ref = {k: v for k, v in turler_ref_tum.items() if k in kutulu_kodlar}
    with pymupdf.open(aday / "turler-ornek-sentetik.pdf") as d:
        turler_sayfalar = _sayfa_goruntuleri(d)
    for kosul, goruntuler in {
        "düz": turler_sayfalar,
        **{p: tarama_taklidi(turler_sayfalar, p) for p in TARAMA_PROFILLERI},
        "300 dpi + %1,2 dikey esneme": tarama_taklidi([dikey_esneme(g) for g in turler_sayfalar], "300 dpi"),
    }.items():
        b = bolum(f"soru türleri: {kosul}")
        c = o.oku(goruntuler, s_turler, "doğrulanmış")
        k = form_karsilastir(c, turler_ref)
        b["ozet"] = k
        kontrol(b, "form birleşti, tüm sayfalar tanındı", k["birlesik"] == 1, str([h["sayfa"] for h in c["hizalama"]]))
        kontrol(b, "yanlış otomatik kabul yok", not k["yanlis"], ", ".join(k["yanlis"]))
        kontrol(b, "yerel hizalama kaynaklı inceleme yok", not k["yerlesim"], ", ".join(k["yerlesim"]))
        kontrol(b, "10 kutulu alanın tamamı otomatik kabul", k["otomatik"] == len(turler_ref), f"{k['otomatik']}/{len(turler_ref)}")

    # 6. Yeni soru türleri: zor / hatalı vakalar
    tz_sayfalar, tz_beklenen = turler_zor_formu(aday / "turler-ornek-bos.pdf", s_turler)
    for kosul, goruntuler in {"düz": tz_sayfalar, "300 dpi": tarama_taklidi(tz_sayfalar, "300 dpi"),
                              "200 dpi": tarama_taklidi(tz_sayfalar, "200 dpi")}.items():
        b = bolum(f"soru türleri zor vakalar: {kosul}")
        c = o.oku(goruntuler, s_turler, "doğrulanmış")
        alanlar = {a["alan_kodu"]: a for a in c.get("alanlar", [])}
        for kod, (gerekce, deger) in tz_beklenen.items():
            a = alanlar.get(kod, {})
            if gerekce:
                kontrol(b, f"{kod}: incelemeye gitti ({gerekce})", a.get("inceleme_gerekcesi") == gerekce,
                        f"{a.get('inceleme_gerekcesi')} {a.get('doluluk')} kor={a.get('koridor_mm2')}")
            else:
                kontrol(b, f"{kod}: {deger} otomatik kabul", a.get("inceleme_karari") == o.KABUL and _deger_metni(a) == deger,
                        f"{_deger_metni(a) if a else '-'} {a.get('inceleme_gerekcesi')} kor={a.get('koridor_mm2')}")
        oteki = [a for kod, a in alanlar.items() if kod not in tz_beklenen
                 and not (a["inceleme_karari"] == o.KABUL and a["durum"] == "boş")]
        kontrol(b, "öteki boş alanlar boş otomatik kabul", not oteki, ", ".join(a["alan_kodu"] for a in oteki))

    # 7. aday-v2 sentetik nüsha kodu (#105)
    s_v2 = o.Sozlesme(aday_v2_sentetik_sozlesme(s.geometri), s.sablonlar, kaynak=s.kaynak)
    v2_sayfalar = nusha_kodlu_goruntuler(aday / "aday-form-sentetik.pdf", 37, s_v2.geometri["nusha_kodu"])
    ref_v2 = olcek(pilot_a)
    for kosul, goruntuler, ters_beklenen in (
        ("düz", v2_sayfalar, []),
        ("300 dpi", tarama_taklidi(v2_sayfalar, "300 dpi"), []),
        ("200 dpi", tarama_taklidi(v2_sayfalar, "200 dpi"), []),
        ("300 dpi + %1,2 dikey esneme", tarama_taklidi([dikey_esneme(g) for g in v2_sayfalar], "300 dpi"), []),
        ("180° ters (300 dpi)", [cv2.rotate(g, cv2.ROTATE_180) for g in tarama_taklidi(v2_sayfalar, "300 dpi")], [1, 2]),
        ("180° ters (200 dpi)", [cv2.rotate(g, cv2.ROTATE_180) for g in tarama_taklidi(v2_sayfalar, "200 dpi")], [1, 2]),
        ("yarım ton gri baskı", [kodu_gri_bas(nusha_kodunu_gri_bas(g, s_v2, True), s_v2, True) for g in v2_sayfalar], []),
        ("düz gri baskı", [kodu_gri_bas(nusha_kodunu_gri_bas(g, s_v2, False), s_v2, False) for g in v2_sayfalar], []),
    ):
        b = bolum(f"aday-v2 nüsha kodu: {kosul}")
        c = o.oku(goruntuler, s_v2)  # sayfa_gruplamasi olmadan nüsha koduyla birleşmeli
        k = form_karsilastir(c, ref_v2)
        b["ozet"] = k
        kontrol(b, "nüsha kodu N-000037 okundu ve form birleşti",
                k["birlesik"] == 1 and c.get("nusha_no") == 37 and c.get("nusha_kodu") == "N-000037",
                f"nusha={c.get('nusha_kodu')} gerekce={c.get('inceleme_gerekcesi')} {c.get('notlar')}")
        if ters_beklenen:
            kontrol(b, "180° ters sayfalar düzeltildi", c.get("ters_sayfalar") == ters_beklenen, str(c.get("ters_sayfalar")))
        kontrol(b, "yanlış otomatik kabul yok", not k["yanlis"], ", ".join(k["yanlis"]))
        kontrol(b, "tek seçim ve boş satırların hepsi otomatik kabul",
                k["otomatik"] == tekil(ref_v2), f"{k['otomatik']}/{tekil(ref_v2)}")

    b = bolum("aday-v2 nüsha kodu hata denetimi")
    c_kodsuz = o.oku([sentetik[0]], s_v2)
    kontrol(b, "nüsha kodsuz aday-v1 sayfası reddedildi",
            c_kodsuz.get("birlesik_form_sayisi") == 0 and c_kodsuz.get("inceleme_gerekcesi") == "nusha_kodu_okunamadi",
            str(c_kodsuz.get("inceleme_gerekcesi")))
    nc_v2 = s_v2.geometri["nusha_kodu"]
    bitler_37 = nusha_bitleri_uret(37, nc_v2)
    dolu_idx = next(i for i in range(2, 23) if bitler_37[i] == 1)
    bozuk_1 = v2_sayfalar[0].copy()
    bx0, by0, bx1, by1 = s_v2.kutu_px(
        {"x_mm": nc_v2["x0_mm"] + dolu_idx * nc_v2["adim_mm"], "y_mm": nc_v2["y0_mm"],
         "w_mm": nc_v2["boyut_mm"], "h_mm": nc_v2["boyut_mm"]}, pay_mm=-0.3)
    bozuk_1[by0:by1, bx0:bx1] = 255
    c_bozuk1 = o.oku([bozuk_1], s_v2)
    kontrol(b, "1 bit bozuk nüsha kodu reddedildi",
            c_bozuk1.get("birlesik_form_sayisi") == 0 and c_bozuk1.get("inceleme_gerekcesi") == "nusha_kodu_okunamadi",
            str(c_bozuk1.get("notlar")))
    v2_38 = nusha_kodlu_goruntuler(aday / "aday-form-sentetik.pdf", 38, nc_v2)
    c_farkli = o.oku([v2_sayfalar[0], v2_38[1]], s_v2)
    kontrol(b, "farklı nüsha kodları birleştirilmedi",
            c_farkli.get("birlesik_form_sayisi") == 0 and c_farkli.get("inceleme_gerekcesi") == "farkli_nusha_kodlari",
            str(c_farkli.get("inceleme_gerekcesi")))
    c_tekrar = o.oku([v2_sayfalar[0], v2_sayfalar[0]], s_v2)
    kontrol(b, "aynı nüsha kodlu tekrarlanan sayfa reddedildi",
            c_tekrar.get("birlesik_form_sayisi") == 0 and c_tekrar.get("inceleme_gerekcesi") == "tekrarlanan_sayfa",
            str(c_tekrar.get("inceleme_gerekcesi")))

    # 8. aday-v2 toplu nüsha bölme (#106)
    b = bolum("aday-v2 toplu nüsha bölme (#106)")
    v2_39 = nusha_kodlu_goruntuler(aday / "aday-form-sentetik.pdf", 39, nc_v2)
    t37 = tarama_taklidi(v2_sayfalar, "300 dpi")
    t38 = tarama_taklidi(v2_38, "300 dpi")
    t39 = tarama_taklidi(v2_39, "300 dpi")
    karisik_deste = [t39[1], t37[0], bozuk_1, t38[0], t37[1], t38[1], t39[0]]
    toplu = o.toplu_oku(karisik_deste, s_v2, beklenen_aralik=range(37, 42))
    kontrol(b, "3 nüsha karışıktan ayrıldı ve 1 bozuk sayfa eşleşmeyenlere ayrıldı",
            toplu["ozet"]["form_sayisi"] == 3
            and len(toplu["formlar"]) == 3
            and [(e["kaynak_sayfa"], e["gerekce"]) for e in toplu["eslesmeyen_sayfalar"]]
            == [(3, "nusha_kodu_okunamadi")],
            str(toplu["ozet"]))
    kontrol(b, "eksik nüshalar [40, 41] ve form_id / kaynak_sayfalar doğru",
            toplu["ozet"]["eksik_nushalar"] == [40, 41]
            and [f["form_id"] for f in toplu["formlar"]] == ["N-000037", "N-000038", "N-000039"]
            and toplu["formlar"][0]["kaynak_sayfalar"] == [2, 5]
            and toplu["formlar"][1]["kaynak_sayfalar"] == [4, 6]
            and toplu["formlar"][2]["kaynak_sayfalar"] == [7, 1],
            str([(f["form_id"], f["kaynak_sayfalar"]) for f in toplu["formlar"]]))
    kontrol(b, "toplu birleştirilen 3 formda yanlış otomatik kabul yok",
            all(not form_karsilastir(f, ref_v2)["yanlis"]
                and form_karsilastir(f, ref_v2)["otomatik"] == tekil(ref_v2)
                for f in toplu["formlar"]))
    fotokopi = o.toplu_oku([t37[0], t37[1], t37[0], t37[1]], s_v2)
    kontrol(b, "fotokopi (aynı numarayla 2 form) tekrarlanan_nusha olarak reddedildi",
            fotokopi["ozet"]["form_sayisi"] == 0
            and fotokopi["ozet"]["tekrarlanan_nushalar"] == [37]
            and fotokopi["formlar"][0].get("inceleme_gerekcesi") == "tekrarlanan_nusha",
            str(fotokopi["ozet"]))
    return bolumler


def rapor(bolumler: list[dict]) -> tuple[str, bool]:
    satirlar = ["# Sözleşme okuyucusu ölçümü (aday-v1)", "",
                "| Senaryo | Kontroller | Otomatik kabul | Yanlış otomatik kabul | İnceleme |", "|---|---|---|---|---|"]
    hepsi = True
    for b in bolumler:
        gecen = sum(g for _, g, _ in b["kontroller"])
        hepsi &= gecen == len(b["kontroller"])
        oz = b.get("ozet")
        satirlar.append(f"| {b['ad']} | {gecen}/{len(b['kontroller'])} | {oz['otomatik'] if oz else '-'} | "
                        f"{len(oz['yanlis']) if oz else '-'} | {oz['inceleme'] if oz else '-'} |")
    satirlar.append("")
    for b in bolumler:
        satirlar.append(f"## {b['ad']}")
        satirlar += [f"- {'✅' if g else '❌'} {ad}" + (f" ({ay})" if ay else "") for ad, g, ay in b["kontroller"]]
        satirlar.append("")
    toplam = sum(len(b["kontroller"]) for b in bolumler)
    gecen = sum(g for b in bolumler for _, g, _ in b["kontroller"])
    satirlar.append(f"Toplam: {gecen}/{toplam} kontrol geçti.")
    return "\n".join(satirlar), hepsi


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("klasor", type=Path, help="pilot örnekleri klasörü (docs/arastirma/pilot-ornekleri)")
    args = ap.parse_args()
    metin, hepsi = rapor(calistir(args.klasor))
    print(metin)
    return 0 if hepsi else 1


if __name__ == "__main__":
    raise SystemExit(main())
