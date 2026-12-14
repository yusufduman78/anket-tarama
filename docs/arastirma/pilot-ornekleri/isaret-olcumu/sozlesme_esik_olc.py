"""Sözleşme okuyucusu (`prototip/sozlesme/okuyucu.py`) eşik duyarlılığı ve fiziksel tarama ölçümü (#50).

İki veri kaynağını aynı üretim okuyucusu ve 6 farklı eşik profiliyle ölçer:
  A) Sentetik 26 satırlık kalem işareti çeşitliliği matrisi (`SATIR_PLANI`: tik, X, daire,
     kısa eğik çizgi, dolu kutu, hafif kurşun kalem, 6 zor vaka, 3 boş kontrol) —
     `300dpi_duz` ve `200dpi_golge_leke` tarama taklidi koşullarında.
  B) Depodaki 3 fiziksel `aday-v1` taraması (`tarama-2026-12-01/form-01..03.pdf`, 78 ölçek satırı) —
     geliştirme içi gözlem (kör test değildir; `form-03` 6 satırında niyet anahtarı yoktur).
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

import pymupdf

KOK = Path(__file__).resolve().parents[4]
ISARET_OLCUMU_DIR = Path(__file__).resolve().parent
for _yol in (KOK, ISARET_OLCUMU_DIR):
    if str(_yol) not in sys.path:
        sys.path.insert(0, str(_yol))

from isaret_karsilastir import (  # noqa: E402
    SATIR_PLANI,
    _doldur_planli_aday,
    _golge_ve_leke_ekle,
    _tarama_taklidi_yukle,
)
from prototip.sozlesme import okuyucu as o  # noqa: E402

ADAY_DIR = KOK / "docs" / "arastirma" / "pilot-ornekleri" / "aday-form"
TARAMA_DIR = KOK / "docs" / "arastirma" / "pilot-ornekleri" / "tarama-2026-12-01"
FORM03_ANAHTARSIZ = ("OLCEK_05", "OLCEK_07", "OLCEK_19", "OLCEK_20", "OLCEK_21", "OLCEK_22")

ESIK_PROFILLERI: list[dict] = [
    {
        "ad": "varsayilan",
        "etiket": "Varsayılan (0.035 / 0.015 · fark=40 · kor=0.70)",
        "ISARET_ESIK": 0.035,
        "BELIRSIZ_ESIK": 0.015,
        "FARK_ESIK": 40,
        "KORIDOR_ALAN_ESIK_MM2": 0.70,
    },
    {
        "ad": "gevsek_oran",
        "etiket": "Gevşek oran (0.020 / 0.008 · fark=40 · kor=0.70)",
        "ISARET_ESIK": 0.020,
        "BELIRSIZ_ESIK": 0.008,
        "FARK_ESIK": 40,
        "KORIDOR_ALAN_ESIK_MM2": 0.70,
    },
    {
        "ad": "siki_oran",
        "etiket": "Sıkı oran (0.050 / 0.020 · fark=40 · kor=0.70)",
        "ISARET_ESIK": 0.050,
        "BELIRSIZ_ESIK": 0.020,
        "FARK_ESIK": 40,
        "KORIDOR_ALAN_ESIK_MM2": 0.70,
    },
    {
        "ad": "hassas_fark",
        "etiket": "Hassas fark (0.035 / 0.015 · fark=25 · kor=0.70)",
        "ISARET_ESIK": 0.035,
        "BELIRSIZ_ESIK": 0.015,
        "FARK_ESIK": 25,
        "KORIDOR_ALAN_ESIK_MM2": 0.70,
    },
    {
        "ad": "koridor_siki",
        "etiket": "Sıkı koridor (0.035 / 0.015 · fark=40 · kor=0.40)",
        "ISARET_ESIK": 0.035,
        "BELIRSIZ_ESIK": 0.015,
        "FARK_ESIK": 40,
        "KORIDOR_ALAN_ESIK_MM2": 0.40,
    },
    {
        "ad": "koridor_kapali",
        "etiket": "Koridor kapalı (0.035 / 0.015 · fark=40 · kor=999)",
        "ISARET_ESIK": 0.035,
        "BELIRSIZ_ESIK": 0.015,
        "FARK_ESIK": 40,
        "KORIDOR_ALAN_ESIK_MM2": 999.0,
    },
]

_ESIK_ANAHTARLARI = ("ISARET_ESIK", "BELIRSIZ_ESIK", "FARK_ESIK", "KORIDOR_ALAN_ESIK_MM2")


ZOR_VAKA_SAYISI = sum(1 for m in SATIR_PLANI if m["grup"] == "zor_vaka_inceleme")


@contextmanager
def _esik_ayarla(ayar: dict):
    """Ölçüm süresince `prototip.sozlesme.okuyucu` eşiklerini geçici olarak değiştir ve geri yükle."""
    onceki = {k: getattr(o, k) for k in _ESIK_ANAHTARLARI}
    try:
        for k in _ESIK_ANAHTARLARI:
            if k in ayar:
                setattr(o, k, ayar[k])
        yield
    finally:
        for k, v in onceki.items():
            setattr(o, k, v)


def _sentetik_matris_goruntuleri(s: o.Sozlesme) -> dict[str, list]:
    """26 satırlık işaret çeşitliliği PDF'inden `300dpi_duz` ve `200dpi_golge_leke` sayfalarını üret."""
    taklit = _tarama_taklidi_yukle()
    bos_pdf = ADAY_DIR / "aday-form-bos.pdf"
    with tempfile.TemporaryDirectory() as gecici:
        gd = Path(gecici)
        dolu_pdf = gd / "aday-26-dolu.pdf"
        _doldur_planli_aday(bos_pdf, s.geometri, dolu_pdf)
        p300 = gd / "aday-300dpi.pdf"
        p200_ham = gd / "aday-200dpi-ham.pdf"
        p200 = gd / "aday-200dpi-golge-leke.pdf"
        with pymupdf.open(dolu_pdf) as doc:
            taklit.ornek_uret(doc, p300, 300, 0.7, (1.5, 2.0), 85)
            taklit.ornek_uret(doc, p200_ham, 200, 1.25, (2.0, 3.0), 60)
        _golge_ve_leke_ekle(p200_ham, p200, tohum=50)
        return {
            "300dpi_duz": o.pdf_sayfalari(p300),
            "200dpi_golge_leke": o.pdf_sayfalari(p200),
        }


def _sentetik_degerlendir(sonuc: dict) -> dict:
    """`SATIR_PLANI` (26 ölçek satırı) çıktısını `#50` metrikleriyle puanla."""
    alanlar = {
        a["alan_kodu"]: a
        for a in sonuc.get("alanlar", [])
        if a["alan_kodu"].startswith("OLCEK_")
    }
    dogru_oto = 0
    oto_toplam = 0
    inceleme = 0
    zor_yakalanan = 0
    hafif_dogru = 0
    bos_dogru = 0
    yanlis_detay: list[dict] = []
    kabul_isaretli_min: float | None = None
    kabul_bos_maks: float | None = None
    grup_ozeti: dict[str, dict] = {}

    for madde in SATIR_PLANI:
        kod = f"OLCEK_{madde['no']:02d}"
        grup = madde["grup"]
        g_ozet = grup_ozeti.setdefault(
            grup, {"toplam": 0, "dogru_oto": 0, "yanlis_oto": 0, "inceleme": 0}
        )
        g_ozet["toplam"] += 1
        a = alanlar[kod]
        karar = a["inceleme_karari"]
        maks_dol = max(a.get("doluluk") or [0.0])

        if karar == o.KABUL:
            oto_toplam += 1
            beklenen_durum = madde["durum"]
            beklenen_deger = madde["deger"]
            eslesiyor = (
                madde["karar"] == o.KABUL
                and a["durum"] == beklenen_durum
                and a["deger"] == beklenen_deger
            )
            if eslesiyor:
                dogru_oto += 1
                g_ozet["dogru_oto"] += 1
                if beklenen_durum == "tek seçim":
                    kabul_isaretli_min = (
                        maks_dol if kabul_isaretli_min is None else min(kabul_isaretli_min, maks_dol)
                    )
                elif beklenen_durum == "boş":
                    bos_dogru += 1
                    kabul_bos_maks = (
                        maks_dol if kabul_bos_maks is None else max(kabul_bos_maks, maks_dol)
                    )
                if grup == "hafif_kursun_kalem":
                    hafif_dogru += 1
            else:
                g_ozet["yanlis_oto"] += 1
                yanlis_detay.append(
                    {
                        "alan_kodu": kod,
                        "grup": grup,
                        "beklenen": f"{madde['karar']} ({beklenen_durum} {beklenen_deger})",
                        "okunan": f"{a['durum']} {a['deger']}",
                        "doluluk": a.get("doluluk"),
                        "koridor_mm2": a.get("koridor_mm2"),
                    }
                )
        else:
            inceleme += 1
            g_ozet["inceleme"] += 1
            if grup == "zor_vaka_inceleme":
                zor_yakalanan += 1

    return {
        "satir_sayisi": len(SATIR_PLANI),
        "dogru_oto": dogru_oto,
        "oto_toplam": oto_toplam,
        "yanlis_oto": len(yanlis_detay),
        "inceleme": inceleme,
        "zor_vaka_yakalanan": zor_yakalanan,
        "hafif_kursun_dogru": hafif_dogru,
        "bos_dogru": bos_dogru,
        "kabul_isaretli_min_doluluk": kabul_isaretli_min,
        "kabul_bos_maks_doluluk": kabul_bos_maks,
        "yanlis_detay": yanlis_detay,
        "grup_ozeti": grup_ozeti,
    }


def _fiziksel_form_ozetle(sonuc: dict) -> dict:
    """Tek bir `tarama-2026-12-01` fiziksel taraması sonucunu özetle (anahtarsız gözlem)."""
    olcekler = [
        a for a in sonuc.get("alanlar", []) if a["alan_kodu"].startswith("OLCEK_")
    ]
    otomatik = [a for a in olcekler if a["inceleme_karari"] == o.KABUL]
    incelemeler = [a for a in olcekler if a["inceleme_karari"] == o.INCELEME]
    gerekce_dagilimi = dict(
        Counter(a.get("inceleme_gerekcesi") or "belirtilmemis" for a in incelemeler)
    )

    secili_en_dusuk: dict | None = None
    bos_en_yuksek: dict | None = None
    for a in otomatik:
        dol = a.get("doluluk") or []
        if not dol:
            continue
        if a["durum"] == "tek seçim" and a["deger"] is not None:
            secili_val = dol[int(a["deger"]) - 1]
            if secili_en_dusuk is None or secili_val < secili_en_dusuk["doluluk"]:
                secili_en_dusuk = {"alan_kodu": a["alan_kodu"], "doluluk": secili_val}
            diger = [d for idx, d in enumerate(dol) if idx != int(a["deger"]) - 1]
            if diger:
                en_buyuk_diger = max(diger)
                if bos_en_yuksek is None or en_buyuk_diger > bos_en_yuksek["doluluk"]:
                    bos_en_yuksek = {"alan_kodu": a["alan_kodu"], "doluluk": en_buyuk_diger}
        elif a["durum"] == "boş":
            en_buyuk = max(dol)
            if bos_en_yuksek is None or en_buyuk > bos_en_yuksek["doluluk"]:
                bos_en_yuksek = {"alan_kodu": a["alan_kodu"], "doluluk": en_buyuk}

    alan_harita = {a["alan_kodu"]: a for a in olcekler}
    anahtarsiz_satirlar = {}
    for kod in FORM03_ANAHTARSIZ:
        if kod in alan_harita:
            a = alan_harita[kod]
            anahtarsiz_satirlar[kod] = {
                "karar": a["inceleme_karari"],
                "durum": a["durum"],
                "deger": a["deger"],
                "gerekce": a.get("inceleme_gerekcesi"),
                "doluluk": a.get("doluluk"),
                "koridor_mm2": a.get("koridor_mm2"),
            }

    return {
        "satir_sayisi": len(olcekler),
        "otomatik_kabul": len(otomatik),
        "inceleme": len(incelemeler),
        "gerekce_dagilimi": gerekce_dagilimi,
        "secili_en_dusuk_doluluk": secili_en_dusuk,
        "bos_en_yuksek_doluluk": bos_en_yuksek,
        "anahtarsiz_satirlar": anahtarsiz_satirlar,
    }


def olcum_calistir(profiller: list[dict] | None = None) -> dict:
    """Sentetik 26 satır matrisini ve 3 fiziksel `aday-v1` taramasını seçili profillerle ölç."""
    secili_profiller = profiller if profiller is not None else ESIK_PROFILLERI
    s = o.sozlesme_yukle(ADAY_DIR / "aday-form-geometri.json", ADAY_DIR / "aday-form-bos.pdf")

    sentetik_girdiler = _sentetik_matris_goruntuleri(s)
    fiziksel_girdiler: dict[str, list] = {}
    for pdf_ad in ("form-01.pdf", "form-02.pdf", "form-03.pdf"):
        yol = TARAMA_DIR / pdf_ad
        if yol.exists():
            fiziksel_girdiler[pdf_ad.removesuffix(".pdf")] = o.pdf_sayfalari(yol)

    sonuclar: list[dict] = []
    for profil in secili_profiller:
        with _esik_ayarla(profil):
            sentetik_cikti = {
                kosul: _sentetik_degerlendir(o.oku(gors, s, "doğrulanmış"))
                for kosul, gors in sentetik_girdiler.items()
            }
            fiziksel_cikti = {
                ad: _fiziksel_form_ozetle(o.oku(gors, s, "doğrulanmış"))
                for ad, gors in fiziksel_girdiler.items()
            }
        sonuclar.append(
            {
                "profil": {k: profil[k] for k in ("ad", "etiket", *_ESIK_ANAHTARLARI)},
                "sentetik": sentetik_cikti,
                "fiziksel": fiziksel_cikti,
            }
        )

    return {
        "sentetik_satir_sayisi": len(SATIR_PLANI),
        "fiziksel_formlar": sorted(fiziksel_girdiler.keys()),
        "profiller": sonuclar,
    }


def markdown_ozet(rapor: dict) -> str:
    """Ölçüm sonucunu özet Markdown tablolarına dönüştür."""
    satirlar = [
        "# Sözleşme Okuyucusu (`prototip/sozlesme/okuyucu.py`) Eşik Duyarlılığı (#50)",
        "",
        "## A. Sentetik 26 Satır İşaret Çeşitliliği (`aday-v1`)",
        "",
        "| Profil | Koşul | Doğru Oto. | Yanlış Oto. / Oto. | İnceleme | Zor Vaka | Hafif Kurşun | Boş |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for kayit_p in rapor["profiller"]:
        ad = kayit_p["profil"]["ad"]
        for kosul, m in kayit_p["sentetik"].items():
            satirlar.append(
                f"| `{ad}` | `{kosul}` | {m['dogru_oto']}/26 | {m['yanlis_oto']}/{m['oto_toplam']} | "
                f"{m['inceleme']}/26 | {m['zor_vaka_yakalanan']}/{ZOR_VAKA_SAYISI} | {m['hafif_kursun_dogru']}/3 | {m['bos_dogru']}/3 |"
            )

    if rapor["fiziksel_formlar"]:
        satirlar += [
            "",
            "## B. Fiziksel `aday-v1` Taramaları (`tarama-2026-12-01`, 78 satır — kör test değil)",
            "",
            "| Profil | Form | Otomatik | İnceleme | İnceleme Gerekçeleri |",
            "| --- | --- | ---: | ---: | --- |",
        ]
        for kayit_p in rapor["profiller"]:
            ad = kayit_p["profil"]["ad"]
            for form_ad, f in kayit_p["fiziksel"].items():
                ger = ", ".join(f"{k}:{v}" for k, v in sorted(f["gerekce_dagilimi"].items())) or "-"
                satirlar.append(
                    f"| `{ad}` | `{form_ad}` | {f['otomatik_kabul']}/{f['satir_sayisi']} | "
                    f"{f['inceleme']}/{f['satir_sayisi']} | {ger} |"
                )

    return "\n".join(satirlar)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cikti", type=Path, help="İsteğe bağlı JSON çıktı yolu")
    args = ap.parse_args()

    rapor = olcum_calistir()
    print(markdown_ozet(rapor))
    if args.cikti:
        args.cikti.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
