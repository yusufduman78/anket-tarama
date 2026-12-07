"""Okuma Önizleme ekranı için sayfa görüntüsü ve kutu katmanı verisi (#76).

    python -m prototip.birlesik.onizleme --pdf tarama.pdf --geometri geometri.json \
        --sablon bos.pdf --gruplama doğrulanmış --cikti onizleme --ciz

Her taranmış sayfa için düzeltilmiş görüntüyü ve üstüne çizilecek alanları üretir. Kutuların yeri
sözleşmeden ve okuyucunun ölçtüğü yerel kaymadan gelir; burada ayrı bir yerleşim hesabı ya da karar
yapılmaz. Konumlar sayfa genişliğinin ve yüksekliğinin oranıdır (0–1), böylece ekran görüntüyü
hangi boyutta gösterirse göstersin katman yerine oturur.

Renkler: `kabul` (yeşil) otomatik kabul, `inceleme` (sarı) insan incelemesi, `hata` (kırmızı)
sayfa ya da kutu hizalanamadı.

Çıktı gerçek tarama görüntüsü içerir; depo dışında, kurumun izin verdiği klasörde tutulmalıdır (#19).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

from prototip.birlesik.sozlesme_kirpici import sozlesme_alan_haritasi
from prototip.sozlesme import okuyucu as o

SEMA_SURUMU = "1.0"
EKRAN_DPI = 200              # ekrana verilen sayfa görüntüsünün en yüksek çözünürlüğü (A4 genişliğine göre)
ALAN_GRUPLARI = ("ust_alanlar", "olcek_satirlari", "alanlar", "acik_uclu_alanlar")
HATA_GEREKCELERI = {"yerel_hizalama_belirsiz", "eksik_sayfa"}
RENKLER_BGR = {"kabul": (70, 160, 40), "inceleme": (0, 165, 255), "hata": (40, 40, 220)}


def _sinif(karar: str | None, gerekce: str | None) -> str:
    if gerekce in HATA_GEREKCELERI:
        return "hata"
    return "kabul" if karar == o.KABUL else "inceleme"


def _oran_kutu(x0: float, y0: float, x1: float, y1: float, w: int, h: int) -> dict[str, float]:
    """Piksel dikdörtgenini sayfa içine kırpılmış oranlara çevir."""
    x0, x1 = max(0.0, x0 / w), min(1.0, x1 / w)
    y0, y1 = max(0.0, y0 / h), min(1.0, y1 / h)
    return {"x": round(x0, 5), "y": round(y0, 5), "w": round(x1 - x0, 5), "h": round(y1 - y0, 5)}


def _kutu_sinifi(doluluk: float | None, iz: bool) -> str | None:
    """Kutunun okuyucu eşiklerine göre durumu; kutu ölçülmediyse None."""
    if doluluk is None:
        return None
    if doluluk >= o.ISARET_ESIK:
        return "isaretli"
    if doluluk >= o.BELIRSIZ_ESIK:
        return "belirsiz"
    return "iz" if iz else "bos"


def _alan_onizleme(alan: dict, meta: dict, kayit: dict, s: o.Sozlesme) -> dict:
    """Bir alanın sayfa üzerindeki yeri, kararı ve ölçülen değerleri."""
    w, h = s.boyut
    doluluk, kayma = kayit.get("doluluk"), kayit.get("kayma_px")
    izler = {str(i) for i in kayit.get("iz") or []}
    if meta["soru_turu"] == "kutucuklu_sayi" and kayit.get("deger"):
        secili = {f"h{idx}_{ch}" for idx, ch in enumerate(str(kayit["deger"]).strip(), start=1) if ch.isdigit()}
    else:
        secili = {p for p in str(kayit.get("deger") or "").split(";") if p}
    etiketler = {e["kod"]: e["etiket"] for e in meta["secenekler"]}
    kutular = []
    for i, k in enumerate(alan.get("kutular") or []):
        x0, y0, x1, y1 = s.kutu_px(k)
        dx, dy = kayma[i] if kayma else (0, 0)
        kod = str(k["secenek"])
        oran = doluluk[i] if doluluk else None
        kutular.append({
            "secenek": kod,
            "etiket": etiketler.get(str(k.get("rakam", kod)), kod),
            "konum": _oran_kutu(x0 + dx, y0 + dy, x1 + dx, y1 + dy, w, h),
            "doluluk": oran,
            "durum": _kutu_sinifi(oran, kod in izler),
            "secili": kod in secili,
        })
    konum = None
    if meta["kutu_mm"] is not None:
        mx0, my0, mx1, my1 = meta["kutu_mm"]
        konum = _oran_kutu(*s.mm_px(mx0, my0), *s.mm_px(mx1, my1), w, h)
    gerekce = kayit.get("inceleme_gerekcesi")
    return {
        "alan_kodu": meta["alan_kodu"],
        "soru_turu": meta["soru_turu"],
        "soru_metni": meta["soru_metni"],
        "sinif": _sinif(kayit.get("inceleme_karari"), gerekce),
        "durum": kayit.get("durum"),
        "deger": kayit.get("deger"),
        "inceleme_karari": kayit.get("inceleme_karari"),
        "inceleme_gerekcesi": gerekce,
        "konum": konum,
        "kutular": kutular,
        "koridor_mm2": kayit.get("koridor_mm2"),
        "ham_deger": kayit.get("ham_deger"),
        "norm_deger": kayit.get("norm_deger"),
    }


def _ekran_goruntusu(gri: np.ndarray) -> np.ndarray:
    """Görüntüyü ekran için gerekirse küçült; büyütme yapılmaz."""
    hedef = int(round(o.A4_MM[0] / 25.4 * EKRAN_DPI))
    if gri.shape[1] <= hedef:
        return gri
    return cv2.resize(gri, (hedef, int(round(gri.shape[0] * hedef / gri.shape[1]))), interpolation=cv2.INTER_AREA)


def _png_yaz(yol: Path, goruntu: np.ndarray) -> None:
    """cv2.imwrite Windows'ta Türkçe karakterli yollarda sessizce başarısız olabildiği için baytla yaz."""
    ok, tampon = cv2.imencode(".png", goruntu)
    if not ok:
        raise OSError(f"PNG kodlanamadı: {yol}")
    yol.write_bytes(tampon.tobytes())


def onizleme_uret(
    girdi,
    s: o.Sozlesme,
    hedef_klasor: str | Path,
    sayfa_gruplamasi: str | None = None,
    ek_kayitlar: list[dict] | None = None,
) -> dict:
    """Girdiyi oku; `onizleme.json` ile sayfa görüntülerini hedef klasöre yaz ve veriyi döndür.

    ek_kayitlar: Sözleşme okuyucusunun okumadığı alanlar için başka okuyucuların kayıtları
    (ör. el yazısı okuyucusunun `alanlar` listesi). Okuyucunun kendi kararını değiştirmez.
    """
    klasor = Path(hedef_klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    goruntuler = o.girdi_goruntuleri(girdi)
    hizalamalar = [o.sayfa_hizala(gri, s) for gri in goruntuler]
    sonuc = o.oku(goruntuler, s, sayfa_gruplamasi)
    okundu = sonuc.get("birlesik_form_sayisi") == 1

    kayitlar = {k["alan_kodu"]: k for k in ek_kayitlar or []} if okundu else {}
    kayitlar.update({k["alan_kodu"]: k for k in sonuc["alanlar"]})
    # Form okunmadıysa alanların tek gerekçesi formun gerekçesidir; okunduysa kalanların okuyucusu yoktur.
    okunmayan = {"durum": "belirsiz", "inceleme_karari": o.INCELEME,
                 "inceleme_gerekcesi": "otomatik_okuyucu_yok" if okundu else sonuc.get("inceleme_gerekcesi")}

    harita = sozlesme_alan_haritasi(s.geometri)
    ham_alanlar = [a for grup in ALAN_GRUPLARI for a in s.geometri.get(grup, [])]

    sayfalar = []
    for i, (gri, hiz) in enumerate(zip(goruntuler, hizalamalar), start=1):
        dosya = f"sayfa-{i}.png"
        ekran = _ekran_goruntusu(hiz.goruntu if hiz.basarili else gri)
        _png_yaz(klasor / dosya, ekran)
        alanlar = []
        if hiz.basarili:
            alanlar = [_alan_onizleme(a, harita[a["alan_kodu"]], kayitlar.get(a["alan_kodu"], okunmayan), s)
                       for a in ham_alanlar if harita[a["alan_kodu"]]["sayfa"] == hiz.sayfa]
        sayfalar.append({
            "sira": i,
            "sayfa_no": hiz.sayfa,
            "hizalandi": hiz.basarili,
            "ters_cevrildi": hiz.dondurme_180,
            "gerekce": hiz.gerekce,
            "notlar": list(hiz.notlar) if not hiz.basarili else [],
            "goruntu": dosya,
            "genislik": int(ekran.shape[1]),
            "yukseklik": int(ekran.shape[0]),
            "alanlar": alanlar,
        })

    tarananlar = {h.sayfa for h in hizalamalar if h.basarili}
    siniflar = [a["sinif"] for p in sayfalar for a in p["alanlar"]]
    veri = {
        "sema_surumu": SEMA_SURUMU,
        "sablon_surumu": s.geometri["sablon_surumu"],
        "form_okundu": okundu,
        "inceleme_gerekcesi": sonuc.get("inceleme_gerekcesi"),
        "sayfa_sira_hatasi": bool(sonuc.get("sayfa_sira_hatasi")),
        "eksik_sayfalar": [p for p in range(1, s.geometri["toplam_sayfa"] + 1) if p not in tarananlar],
        "gosterilemeyen_alanlar": [kod for kod, m in harita.items() if m["sayfa"] not in tarananlar],
        "ozet": {sinif: siniflar.count(sinif) for sinif in RENKLER_BGR},
        "esikler": {"isaret": o.ISARET_ESIK, "belirsiz": o.BELIRSIZ_ESIK, "koridor_mm2": o.KORIDOR_ALAN_ESIK_MM2},
        "sayfalar": sayfalar,
    }
    (klasor / "onizleme.json").write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    return veri


def katmani_ciz(goruntu: np.ndarray, sayfa: dict) -> np.ndarray:
    """Ekranın göstereceği katmanı görüntüye çiz (arayüz olmadan gözle kontrol için)."""
    renkli = cv2.cvtColor(goruntu, cv2.COLOR_GRAY2BGR) if goruntu.ndim == 2 else goruntu.copy()
    h, w = renkli.shape[:2]

    def dikdortgen(k: dict, renk, kalinlik: int) -> None:
        cv2.rectangle(renkli, (int(round(k["x"] * w)), int(round(k["y"] * h))),
                      (int(round((k["x"] + k["w"]) * w)), int(round((k["y"] + k["h"]) * h))), renk, kalinlik)

    if not sayfa["hizalandi"]:
        cv2.rectangle(renkli, (0, 0), (w - 1, h - 1), RENKLER_BGR["hata"], 12)
    for a in sayfa["alanlar"]:
        renk = RENKLER_BGR[a["sinif"]]
        if a["konum"]:
            dikdortgen(a["konum"], renk, 2)
        for k in a["kutular"]:
            dikdortgen(k["konum"], renk, 4 if k["durum"] not in (None, "bos") else 1)
    return renkli


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pdf", required=True, help="taranmış form PDF'i")
    ap.add_argument("--geometri", required=True, help="geometri.json sözleşmesi")
    ap.add_argument("--sablon", required=True, help="sözleşmeyle üretilmiş boş baskı PDF'i")
    ap.add_argument("--gruplama", default=None, help='sayfalar aynı forma aitse "doğrulanmış"')
    ap.add_argument("--cikti", required=True, help="görüntülerin ve onizleme.json'un yazılacağı klasör")
    ap.add_argument("--ciz", action="store_true", help="renkli katman çizilmiş sayfaları da yaz")
    args = ap.parse_args(argv)

    veri = onizleme_uret(args.pdf, o.sozlesme_yukle(args.geometri, args.sablon), args.cikti, args.gruplama)
    for sayfa in veri["sayfalar"]:
        durum = f"form sayfası {sayfa['sayfa_no']}" if sayfa["hizalandi"] else f"okunamadı ({sayfa['gerekce']})"
        print(f"{sayfa['sira']}. taranan sayfa: {durum}, {len(sayfa['alanlar'])} alan")
        if args.ciz:
            yol = Path(args.cikti) / sayfa["goruntu"]
            gri = cv2.imdecode(np.frombuffer(yol.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
            _png_yaz(yol.with_name(f"katman-{sayfa['sira']}.png"), katmani_ciz(gri, sayfa))
    print("özet:", veri["ozet"], "| form gerekçesi:", veri["inceleme_gerekcesi"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
