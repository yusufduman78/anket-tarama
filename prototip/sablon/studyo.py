"""Şablon Stüdyosu: form tanımını denetle, önizle ve kaydet (#76).

    python -m prototip.sablon.studyo --tanim tanim.json --onizle onizleme-klasoru
    python -m prototip.sablon.studyo --tanim tanim.json --kaydet sablonlar-klasoru

Baskı PDF'ini ve `geometri.json`'ı #67'deki üretici (`aday_form_uret.sablon_uret`) yapar; burada çizim
kodu yoktur. Stüdyo üreticinin üstüne, formu hazırlayan kişinin fark edemeyeceği hataları ekler:

- Tanımdaki bütün hatalar, hangi alanda olduklarıyla birlikte tek seferde listelenir.
- Basılı formda kaybolan, sayfadan taşan ya da üst üste binen yazı bulunur. PDF kitaplığı kutusuna
  sığmayan metni hata vermeden hiç basmaz.
- Şablon kodu ve sürüm adı başka bir formla paylaşılamaz. Okuyucu formu koddan tanır; aynı kodlu iki
  farklı formdan biri ötekinin sözleşmesiyle okunursa yanıtlar yanlış sorulara otomatik yazılır.
- Kaydetmeden önce boş ve işaretli form üretilip okuyucuya okutulur.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import pymupdf

from prototip.birlesik.sozlesme_kirpici import sozlesme_alan_haritasi
from prototip.sozlesme import okuyucu as o
from prototip.sozlesme.nusha_kodu import nusha_kodu_ciz, nusha_kodu_sozlesmesini_dogrula

URETICI_KLASORU = Path(__file__).resolve().parents[2] / "docs" / "arastirma" / "pilot-ornekleri" / "aday-form"
if str(URETICI_KLASORU) not in sys.path:
    sys.path.insert(0, str(URETICI_KLASORU))

import aday_form_uret as uretici  # noqa: E402
from soru_turleri import EK_SORU_DOGRULAYICILAR  # noqa: E402
from soru_turleri.acik_uclu import BASLIK_PUNTO, GIZLILIK_NOTU_X_MM, yerlesim_sorunlari  # noqa: E402
from soru_turleri.kisa_yazi import UST_SECIM_EN_COK, ust_secim_mi, ust_secim_sigar_mi  # noqa: E402
from soru_turleri.ortak import ICERIK_X0_MM, ICERIK_X1_MM, MM  # noqa: E402

ONIZLEME_DPI = 110
TASMA_PAYI_MM = 2.0          # içerik sınırının bu kadar dışına çıkan kelime taşmış sayılır
BINDIRME_ORANI = 0.25        # iki kelimenin kesişimi küçüğünün bu oranını geçerse üst üste binmiş sayılır

ALAN_KODU = re.compile(r"[A-Z][A-Z0-9_]{0,39}")
SURUM = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]{0,38}[A-Za-z0-9])?")
SECENEK_KODU = re.compile(r"[A-Za-z0-9_]+")
AYRILMIS_ALAN_KODLARI = {"FORM_ESLESME"}  # birleşik akışın form satırı
WINDOWS_AYRILMIS = {"con", "prn", "aux", "nul", *(f"{a}{i}" for a in ("com", "lpt") for i in range(1, 10))}

# Tanımdaki liste -> (soru türü, metin anahtarı). `ek_sorular` türünü kendisi taşır.
GRUPLAR = {
    "ust_alanlar": ("kisa_yazi", "etiket"),
    "olcek_sorulari": ("olcek", "metin"),
    "acik_uclu_sorular": ("acik_uclu", "metin"),
    "ek_sorular": (None, "metin"),
}
TUR_BILGILERI = (
    ("kisa_yazi", "Kısa yazı", "ust_alanlar"),
    ("olcek", "Ölçek satırı", "olcek_sorulari"),
    ("acik_uclu", "Açık uçlu", "acik_uclu_sorular"),
    ("evet_hayir", "Evet / hayır", "ek_sorular"),
    ("tek_secim", "Tek seçim", "ek_sorular"),
    ("coklu_secim", "Çoklu seçim", "ek_sorular"),
    ("kutucuklu_sayi", "Kutucuklu sayı", "ek_sorular"),
)


class SablonHatasi(ValueError):
    """Kaydedilemeyen tanım; `sorunlar` ekranda gösterilecek listedir."""

    def __init__(self, sorunlar: list[dict]):
        super().__init__("; ".join(s["mesaj"] for s in sorunlar))
        self.sorunlar = sorunlar


def _sorun(yol: str, mesaj: str, alan_kodu: str | None = None) -> dict:
    return {"yol": yol, "alan_kodu": alan_kodu, "mesaj": mesaj}


def soru_turleri() -> list[dict]:
    """Ekranın soru ekleme listesi. `otomatik_okunur` false ise türün yanıtları şimdilik incelemeye gider."""
    return [{"tur": tur, "ad": ad, "grup": grup, "otomatik_okunur": tur in o.TUR_OKUYUCULARI}
            for tur, ad, grup in TUR_BILGILERI]


def yerlesik_tanimlar() -> list[dict]:
    """Depodaki hazır tanımlar; stüdyo bunlardan biriyle başlar."""
    return [json.loads(yol.read_text(encoding="utf-8")) for yol in sorted(URETICI_KLASORU.glob("*-tanim.json"))]


# --------------------------------------------------------------------------- kayıtlı şablonlar

def kayitli_sablonlar(kok: str | Path | None = None) -> list[dict]:
    """Yerleşik şablonlar ile `kok` altına kaydedilenlerin kimlikleri."""
    yollar = [(yol, True) for yol in sorted(URETICI_KLASORU.glob("*-geometri.json"))]
    if kok is not None and Path(kok).is_dir():
        yollar += [(yol, False) for yol in sorted(Path(kok).glob("*/geometri.json"))
                   if not yol.parent.name.startswith(".")]  # kaydedilmekte olan form
    sonuc = []
    for yol, yerlesik in yollar:
        g = json.loads(yol.read_text(encoding="utf-8"))
        sonuc.append({"sablon_surumu": g["sablon_surumu"], "sablon_kodu": g["sablon_kodu"],
                      "tanim_ozeti": g["tanim_ozeti"], "toplam_sayfa": g["toplam_sayfa"],
                      "yerlesik": yerlesik, "klasor": None if yerlesik else str(yol.parent)})
    return sonuc


def bos_sablon_kodu(kok: str | Path | None = None) -> int:
    """Kullanılmayan en küçük şablon kodu."""
    dolu = {s["sablon_kodu"] for s in kayitli_sablonlar(kok)}
    for kod in range(1, uretici.MAX_SABLON_KODU + 1):
        if kod not in dolu:
            return kod
    raise ValueError(f"Boş şablon kodu kalmadı (en çok {uretici.MAX_SABLON_KODU} şablon).")


def _kimlik_sorunlari(geometri: dict, kok: str | Path | None) -> list[dict]:
    sorunlar = []
    for s in kayitli_sablonlar(kok):
        if s["tanim_ozeti"] == geometri["tanim_ozeti"]:
            continue  # aynı form
        if s["sablon_kodu"] == geometri["sablon_kodu"]:
            sorunlar.append(_sorun("sablon_kodu", f"{s['sablon_kodu']} kodunu {s['sablon_surumu']} kullanıyor. "
                                   "Farklı formun kodu farklı olmalı, yoksa yanıtlar yanlış sorulara yazılır."))
        if s["sablon_surumu"].lower() == geometri["sablon_surumu"].lower():
            sorunlar.append(_sorun("sablon_surumu", f"{s['sablon_surumu']} adında başka bir form var; yeni bir ad verin."))
    return sorunlar


# --------------------------------------------------------------------------- tanım denetimi

def _metinler(tanim: dict) -> list[tuple[str, str | None, str]]:
    """Formda basılması beklenen metinler: (tanımdaki yol, alan kodu, metin)."""
    sonuc = [(k, None, tanim.get(k)) for k in ("baslik", "yonerge")]
    if tanim.get("olcek_sorulari"):
        sonuc.append(("olcek_basligi", None, tanim.get("olcek_basligi")))
        sonuc += [(f"olcek_secenekleri/{i}", None, m) for i, m in enumerate(tanim.get("olcek_secenekleri") or [])]
    if tanim.get("acik_uclu_sorular"):
        sonuc.append(("acik_uclu_basligi", None, tanim.get("acik_uclu_basligi")))
        sonuc.append(("acik_uclu_gizlilik_notu", None, tanim.get("acik_uclu_gizlilik_notu")))
    if tanim.get("ek_sorular"):
        sonuc.append(("ek_sorular_basligi", None, tanim.get("ek_sorular_basligi")))
    for grup, (_, anahtar) in GRUPLAR.items():
        for i, soru in enumerate(tanim.get(grup) or []):
            kod = soru["alan_kodu"]
            metin_anahtari = anahtar if soru.get(anahtar) else "etiket"
            sonuc.append((f"{grup}/{i}/{metin_anahtari}", kod, soru.get(metin_anahtari)))
            for liste in ("secenekler", "hane_etiketleri"):
                for j, e in enumerate(soru.get(liste) or []):
                    sonuc.append((f"{grup}/{i}/{liste}/{j}", kod, e.get("etiket") if isinstance(e, dict) else e))
    return [(yol, kod, m.strip()) for yol, kod, m in sonuc if isinstance(m, str) and m.strip()]


def tanimi_denetle(tanim: dict) -> list[dict]:
    """Form üretilmeden görülebilen bütün hatalar; boş liste üretilebilir demektir."""
    if not isinstance(tanim, dict):
        return [_sorun("", "Form tanımı bir nesne olmalı.")]
    sorunlar: list[dict] = []

    surum = tanim.get("sablon_surumu")
    if not isinstance(surum, str) or not SURUM.fullmatch(surum) or surum.split(".")[0].lower() in WINDOWS_AYRILMIS:
        sorunlar.append(_sorun("sablon_surumu", "Şablon adı 1–40 karakter olmalı; yalnız İngilizce harf, rakam, nokta, "
                               "tire ve alt çizgi içerebilir, harf ya da rakamla başlayıp bitmeli."))
    kod = tanim.get("sablon_kodu")
    if not isinstance(kod, int) or isinstance(kod, bool) or not 1 <= kod <= uretici.MAX_SABLON_KODU:
        sorunlar.append(_sorun("sablon_kodu", f"Şablon kodu 1–{uretici.MAX_SABLON_KODU} arasında bir tam sayı olmalı."))
    for anahtar, ad in (("baslik", "Form başlığı"), ("yonerge", "Yönerge")):
        if not isinstance(tanim.get(anahtar), str) or not tanim[anahtar].strip():
            sorunlar.append(_sorun(anahtar, f"{ad} boş olamaz."))
    for anahtar in ("olcek_basligi", "acik_uclu_basligi", "acik_uclu_gizlilik_notu", "ek_sorular_basligi"):
        if anahtar in tanim and not isinstance(tanim[anahtar], str):
            sorunlar.append(_sorun(anahtar, "Metin olmalı."))

    gorulen: dict[str, str] = {}
    toplam = 0
    for grup, (sabit_tur, anahtar) in GRUPLAR.items():
        sorular = tanim.get(grup, [])
        if not isinstance(sorular, list):
            sorunlar.append(_sorun(grup, "Soru listesi olmalı."))
            continue
        for i, soru in enumerate(sorular):
            yol = f"{grup}/{i}"
            toplam += 1
            if not isinstance(soru, dict):
                sorunlar.append(_sorun(yol, "Soru bir nesne olmalı."))
                continue
            alan = soru.get("alan_kodu")
            if not isinstance(alan, str) or not ALAN_KODU.fullmatch(alan) or alan in AYRILMIS_ALAN_KODLARI:
                sorunlar.append(_sorun(f"{yol}/alan_kodu", "Alan kodu büyük İngilizce harfle başlamalı; yalnız büyük harf, "
                                       f"rakam ve alt çizgi içerebilir, en çok 40 karakter: {alan!r}"))
                alan = None
            elif alan in gorulen:
                sorunlar.append(_sorun(f"{yol}/alan_kodu", f"{alan} kodu iki soruda birden kullanılmış.", alan))
            else:
                gorulen[alan] = yol
            sorunlar += _soru_sorunlari(soru, sabit_tur, anahtar, yol, alan)
    if not toplam:
        sorunlar.append(_sorun("", "Formda en az bir soru olmalı."))

    if tanim.get("olcek_sorulari"):
        secenekler = tanim.get("olcek_secenekleri")
        if not isinstance(secenekler, list) or not 2 <= len(secenekler) <= 12:
            sorunlar.append(_sorun("olcek_secenekleri", "Ölçek için 2–12 seçenek yazılmalı."))
        elif not all(isinstance(s, str) for s in secenekler):
            sorunlar.append(_sorun("olcek_secenekleri", "Ölçek seçenekleri metin olmalı."))
        else:
            sorunlar += _secenek_sorunlari(secenekler, "olcek_secenekleri", None)

    if not sorunlar:
        sorunlar = _yazi_tipi_sorunlari(tanim)
    return sorunlar


def _soru_sorunlari(soru: dict, sabit_tur: str | None, anahtar: str, yol: str, alan: str | None) -> list[dict]:
    sorunlar = []
    tur = sabit_tur or soru.get("soru_turu")
    metin = soru.get(anahtar) or (soru.get("etiket") if tur == "kisa_yazi" else None)
    metin_var = isinstance(metin, str) and bool(metin.strip())
    if not metin_var:
        sorunlar.append(_sorun(f"{yol}/{anahtar}", "Soru metni boş olamaz.", alan))
    if sabit_tur == "kisa_yazi":
        return sorunlar + _ust_bilgi_sorunlari(soru, yol, alan)
    if tur == "acik_uclu":
        sorunlar.extend(_sorun(f"{yol}/{alan_adi}", mesaj, alan)
                        for alan_adi, mesaj in yerlesim_sorunlari(soru))
    if sabit_tur is not None:
        return sorunlar
    dogrulayici = EK_SORU_DOGRULAYICILAR.get(tur) if isinstance(tur, str) else None
    if dogrulayici is None:
        sorunlar.append(_sorun(f"{yol}/soru_turu", f"Bilinmeyen soru türü: {tur!r}", alan))
        return sorunlar
    for liste in ("secenekler", "hane_etiketleri"):
        if isinstance(soru.get(liste), list):
            sorunlar += _secenek_sorunlari(soru[liste], f"{yol}/{liste}", alan)
    if not sorunlar:  # metin ya da seçenek hatası varken üretici aynı hatayı ikinci kez söyler
        try:
            dogrulayici(soru)
        except (TypeError, ValueError) as exc:
            sorunlar.append(_sorun(yol, str(exc), alan))
    return sorunlar


def _ust_bilgi_sorunlari(soru: dict, yol: str, alan: str | None) -> list[dict]:
    """Üst bilgide el yazısı kutusu ya da yan yana kutucuklu tek seçim olabilir (#176)."""
    tur = soru.get("soru_turu")
    if tur in (None, "kisa_yazi"):
        return []
    if not isinstance(tur, str) or not ust_secim_mi(soru):
        return [_sorun(f"{yol}/soru_turu", f"Üst bilgide kullanılamayan soru türü: {tur!r}", alan)]
    secenekler = soru.get("secenekler")
    if not isinstance(secenekler, list) or not 2 <= len(secenekler) <= UST_SECIM_EN_COK:
        return [_sorun(yol, f"Üst bilgide 2–{UST_SECIM_EN_COK} seçenek olmalı.", alan)]
    sorunlar = _secenek_sorunlari(secenekler, f"{yol}/secenekler", alan)
    if not sorunlar and not ust_secim_sigar_mi(pymupdf.Font(fontfile=uretici._yazi_tipi_bul()[0]), secenekler):
        sorunlar.append(_sorun(yol, "Seçenekler yan yana sığmıyor. Kısaltın ya da soruyu Diğer sorular'a ekleyin.", alan))
    return sorunlar


def _secenek_sorunlari(secenekler: list, yol: str, alan: str | None) -> list[dict]:
    sorunlar, etiketler, kodlar = [], set(), set()
    for j, s in enumerate(secenekler):
        etiket = s.get("etiket") if isinstance(s, dict) else s
        if not isinstance(etiket, str) or not etiket.strip():
            sorunlar.append(_sorun(f"{yol}/{j}", "Seçenek adı boş olamaz.", alan))
            continue
        kod = str(s.get("kod", j + 1)) if isinstance(s, dict) else str(j + 1)
        if not SECENEK_KODU.fullmatch(kod) or kod in kodlar:
            sorunlar.append(_sorun(f"{yol}/{j}", f"Seçenek kodu geçersiz ya da yinelenmiş: {kod!r}", alan))
        if etiket.strip().casefold() in etiketler:
            sorunlar.append(_sorun(f"{yol}/{j}", f"Aynı seçenek iki kez yazılmış: {etiket.strip()}", alan))
        etiketler.add(etiket.strip().casefold())
        kodlar.add(kod)
    return sorunlar


def _yazi_tipi_sorunlari(tanim: dict) -> list[dict]:
    """Yazı tipinde bulunmayan karakter (emoji gibi) formda boş kutu olarak basılır."""
    font = pymupdf.Font(fontfile=uretici._yazi_tipi_bul()[0])
    sorunlar = []
    for yol, alan, metin in _metinler(tanim):
        eksik = sorted({c for c in metin if not c.isspace() and not font.has_glyph(ord(c))})
        if eksik:
            sorunlar.append(_sorun(yol, f"Basılamayan karakter: {' '.join(eksik)}", alan))
    return sorunlar


# --------------------------------------------------------------------------- basılan formun denetimi

def _sade(metin: str) -> str:
    """Boşluksuz metin. Yazı tipi tireyi yumuşak tire olarak geri verebildiği için ikisi eşitlenir."""
    return "".join(metin.replace("­", "-").split())


def _baski_sorunlari(tanim: dict, pdf: Path, geometri: dict) -> list[dict]:
    """Üretilen PDF'te eksik, taşan ya da üst üste binen yazıları bul."""
    beklenen = _metinler(tanim)
    sorunlar = []
    with pymupdf.open(pdf) as doc:
        metinler = [_sade(sayfa.get_text("text")) for sayfa in doc]
        kelimeler = [sayfa.get_text("words") for sayfa in doc]
    hepsi = "".join(metinler)
    olcek_sayfalari = {s["sayfa"] for s in geometri["olcek_satirlari"]}
    for yol, alan, metin in beklenen:
        aranan = _sade(metin)
        if yol == "acik_uclu_basligi":
            bolum_sayfalari = sorted({s["sayfa"] for s in geometri["acik_uclu_alanlar"]})
            devam = " (devam)" if len(bolum_sayfalari) > 1 else ""
            sag = GIZLILIK_NOTU_X_MM - 2 if tanim.get("acik_uclu_gizlilik_notu") else ICERIK_X1_MM
            font = pymupdf.Font(fontfile=uretici._yazi_tipi_bul()[1])
            genislik = font.text_length(metin + devam, fontsize=BASLIK_PUNTO)
            if len(metin.splitlines()) != 1 or genislik > (sag - ICERIK_X0_MM) * MM:
                sorunlar.append(_sorun(yol, "Bölüm başlığı ayrılan yere sığmıyor, kısaltın."))
                continue
            basildi = all(
                aranan + ("(devam)" if i else "") in metinler[s - 1]
                for i, s in enumerate(bolum_sayfalari)
            )
        elif yol.startswith("olcek_secenekleri/"):  # tablo başlığı ölçek olan her sayfada yinelenir
            aranan = f"({int(yol.split('/')[1]) + 1}){aranan}"
            basildi = all(aranan in metinler[s - 1] for s in olcek_sayfalari)
        elif yol == "olcek_basligi":
            basildi = all(aranan in metinler[s - 1] for s in olcek_sayfalari)
        else:
            basildi = aranan in hepsi
        if not basildi:
            sorunlar.append(_sorun(yol, f"Yazı yerine sığmadığı için formda basılmıyor, kısaltın: {metin[:80]}", alan))

    bildirilen = {s["yol"] for s in sorunlar}

    def bildir(kelime: str, neden: str) -> None:
        # Kelime birden çok metinde geçebilir; sığmayan büyük olasılıkla en uzunudur.
        adaylar = [b for b in beklenen if _sade(kelime).strip(":") in _sade(b[2])]
        yol, alan, metin = max(adaylar, key=lambda b: len(b[2])) if adaylar else ("", None, kelime)
        if yol not in bildirilen:
            bildirilen.add(yol)
            sorunlar.append(_sorun(yol, f"Yazı {neden}, kısaltın: {metin[:80]}", alan))

    sinir = (ICERIK_X1_MM + TASMA_PAYI_MM) * MM
    for sayfa in kelimeler:
        for i, a in enumerate(sayfa):
            if a[2] > sinir:
                bildir(a[4], "sayfanın sağ kenarından taşıyor")
            for b in sayfa[i + 1:]:
                w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
                if w <= 0 or h <= 0:
                    continue
                kucuk = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
                if w * h > BINDIRME_ORANI * kucuk:
                    bildir(a[4], "başka bir yazının üstüne biniyor")
    return sorunlar


def _okuma_sorunlari(pdf: Path, geometri_json: Path, geometri: dict) -> list[dict]:
    """Boş ve her satırı işaretli formu okuyucuya okut; yanlış ya da okunamayan satırları döndür."""
    s = o.sozlesme_yukle(geometri_json, pdf)
    isaretli: dict[str, dict] = {}
    for i, satir in enumerate(geometri["olcek_satirlari"]):
        isaretli[satir["alan_kodu"]] = {
            "durum": "tek seçim",
            "deger": str(satir["kutular"][i % len(satir["kutular"])]["secenek"]),
        }
    for i, alan in enumerate(geometri.get("alanlar", [])):
        tur = alan.get("soru_turu")
        if tur in ("evet_hayir", "tek_secim"):
            isaretli[alan["alan_kodu"]] = {
                "durum": "tek seçim",
                "deger": str(alan["kutular"][i % len(alan["kutular"])]["secenek"]),
            }
        elif tur == "coklu_secim":
            isaretli[alan["alan_kodu"]] = {
                "durum": "çoklu",
                "deger": f"{alan['kutular'][0]['secenek']};{alan['kutular'][-1]['secenek']}",
            }
        elif tur == "kutucuklu_sayi":
            isaretli[alan["alan_kodu"]] = {
                "durum": "dolu",
                "deger": "".join(str((i + h) % 10) for h in range(alan["hane_sayisi"])),
            }
    sorunlar = []
    nc = nusha_kodu_sozlesmesini_dogrula(geometri)
    with pymupdf.open(pdf) as doc:
        if nc:
            # Nüsha kodlu form numarasız okunamaz; deneme okuması için geçici bir numara basılır
            # (kaydedilen boş şablon numarasız kalır, numaralar baskı sırasında verilir).
            for sayfa in doc:
                nusha_kodu_ciz(sayfa, 1, nc)
        for ad, beklenen in (("Boş", {}), ("İşaretli", isaretli)):
            if beklenen:
                uretici.formu_sentetik_doldur(doc, geometri, beklenen)
            sonuc = o.oku(list(_sayfa_goruntuleri(doc)), s, "doğrulanmış")
            if sonuc["birlesik_form_sayisi"] != 1:
                return [_sorun("", f"{ad} form okuyucuyla tanınamadı: {sonuc.get('inceleme_gerekcesi')}")]
            for a in sonuc["alanlar"]:
                b = beklenen.get(a["alan_kodu"], {"durum": "boş", "deger": None})
                if (a["inceleme_karari"], a["durum"], a["deger"]) != (o.KABUL, b["durum"], b["deger"]):
                    sorunlar.append(_sorun("", f"{ad} formda satır doğru okunamadı "
                                           f"({a.get('inceleme_gerekcesi') or a['durum']}).", a["alan_kodu"]))
    return sorunlar


def _sayfa_goruntuleri(doc: pymupdf.Document):
    for sayfa in doc:
        pix = sayfa.get_pixmap(dpi=o.DPI, colorspace=pymupdf.csGRAY, alpha=False)
        yield np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()


def _taslak_secenekleri_duzelt(
    ham: object,
    en_az: int,
    en_cok: int,
    varsayilanlar: tuple[str, ...] = (),
) -> list:
    """Taslak çiziminde boş veya geçersiz seçenekleri güvenli yer tutucularla tamamlar."""
    liste = list(ham) if isinstance(ham, list) else []
    sonuc: list = []
    kodlar: set[str] = set()
    for j, oge in enumerate(liste[:en_cok]):
        yedek = varsayilanlar[j] if j < len(varsayilanlar) else f"(Seçenek {j + 1})"
        if isinstance(oge, dict):
            etiket = oge.get("etiket")
            temiz_etiket = etiket if isinstance(etiket, str) and etiket.strip() else yedek
            kod = str(oge.get("kod", j + 1))
            if not SECENEK_KODU.fullmatch(kod) or kod in kodlar:
                aday = str(j + 1)
                while aday in kodlar:
                    aday = f"{aday}_x"
                kod = aday
            kodlar.add(kod)
            sonuc.append({"kod": kod, "etiket": temiz_etiket})
        else:
            temiz_etiket = oge if isinstance(oge, str) and oge.strip() else yedek
            kodlar.add(str(j + 1))
            sonuc.append(temiz_etiket)
    while len(sonuc) < en_az:
        j = len(sonuc)
        sonuc.append(varsayilanlar[j] if j < len(varsayilanlar) else f"(Seçenek {j + 1})")
    return sonuc


def _taslak_cizim_tanimi(tanim: dict) -> dict | None:
    """Eksik alanları bulunan form tanımından yalnızca önizleme çizimi için güvenli kopya üretir."""
    if not isinstance(tanim, dict):
        return None
    t = copy.deepcopy(tanim)

    surum = t.get("sablon_surumu")
    if not isinstance(surum, str) or not SURUM.fullmatch(surum) or surum.split(".")[0].lower() in WINDOWS_AYRILMIS:
        t["sablon_surumu"] = "taslak-onizleme"
    kod = t.get("sablon_kodu")
    if isinstance(kod, bool) or not isinstance(kod, int) or not 1 <= kod <= uretici.MAX_SABLON_KODU:
        t["sablon_kodu"] = 1
    if not isinstance(t.get("baslik"), str) or not t["baslik"].strip():
        t["baslik"] = "(Form başlığı)"
    if not isinstance(t.get("yonerge"), str) or not t["yonerge"].strip():
        t["yonerge"] = "(Yönerge)"
    for anahtar in ("olcek_basligi", "acik_uclu_basligi", "acik_uclu_gizlilik_notu", "ek_sorular_basligi"):
        if anahtar in t and not isinstance(t[anahtar], str):
            t.pop(anahtar, None)

    gorulen: set[str] = set()
    sayac = 1
    for grup, (sabit_tur, anahtar) in GRUPLAR.items():
        ham_liste = t.get(grup)
        if not isinstance(ham_liste, list):
            t[grup] = []
            continue
        temiz_liste = []
        for oge in ham_liste:
            if not isinstance(oge, dict):
                continue
            tur = sabit_tur or oge.get("soru_turu")
            if sabit_tur is None and (not isinstance(tur, str) or tur not in EK_SORU_DOGRULAYICILAR):
                continue
            alan = oge.get("alan_kodu")
            if (
                not isinstance(alan, str)
                or not ALAN_KODU.fullmatch(alan)
                or alan in AYRILMIS_ALAN_KODLARI
                or alan in gorulen
            ):
                while f"TASLAK_{sayac}" in gorulen:
                    sayac += 1
                alan = f"TASLAK_{sayac}"
                sayac += 1
                oge["alan_kodu"] = alan
            gorulen.add(alan)

            if grup == "ust_alanlar":
                if not isinstance(oge.get("etiket"), str) or not oge["etiket"].strip():
                    oge["etiket"] = "(Alan adı)"
                if ust_secim_mi(oge):
                    oge["secenekler"] = _taslak_secenekleri_duzelt(oge.get("secenekler"), 2, UST_SECIM_EN_COK)
                else:
                    oge.pop("soru_turu", None)
            else:
                mevcut_metin = oge.get(anahtar)
                if not isinstance(mevcut_metin, str) or not mevcut_metin.strip():
                    oge[anahtar] = "(Soru metni)"

            if tur == "acik_uclu":
                for alan_adi, _ in yerlesim_sorunlari(oge):
                    oge.pop(alan_adi, None)
            elif tur == "evet_hayir":
                if oge.get("secenekler") is not None:
                    oge["secenekler"] = _taslak_secenekleri_duzelt(oge.get("secenekler"), 2, 2, ("Evet", "Hayır"))
            elif tur in ("tek_secim", "coklu_secim"):
                oge["secenekler"] = _taslak_secenekleri_duzelt(oge.get("secenekler"), 2, 12)
            elif tur == "kutucuklu_sayi":
                hs = oge.get("hane_sayisi")
                if isinstance(hs, bool) or not isinstance(hs, int) or not 1 <= hs <= 8:
                    hs = 2
                    oge["hane_sayisi"] = hs
                if "hane_etiketleri" in oge and oge["hane_etiketleri"] is not None:
                    if not isinstance(oge["hane_etiketleri"], list):
                        oge.pop("hane_etiketleri", None)
                    else:
                        oge["hane_etiketleri"] = [
                            (oge["hane_etiketleri"][j]
                             if j < len(oge["hane_etiketleri"])
                             and isinstance(oge["hane_etiketleri"][j], str)
                             and oge["hane_etiketleri"][j].strip()
                             else f"H{j + 1}")
                            for j in range(hs)
                        ]
            temiz_liste.append(oge)
        t[grup] = temiz_liste

    if t.get("olcek_sorulari"):
        t["olcek_secenekleri"] = _taslak_secenekleri_duzelt(t.get("olcek_secenekleri"), 2, 12)

    if sum(len(t.get(g) or []) for g in GRUPLAR) == 0:
        return None
    return t


# --------------------------------------------------------------------------- önizleme ve kayıt

def onizle(
    tanim: dict,
    hedef_klasor: str | Path,
    kok: str | Path | None = None,
    taslak_onizleme: bool = False,
) -> dict:
    """Formu üret; `sablon.pdf`, `geometri.json` ve `sayfa-N.png` dosyalarını hedef klasöre yaz.

    Hatalı tanımda istisna fırlatmaz, `sorunlar` listesini döndürür. `taslak_onizleme=True`
    verildiğinde eksik metin/seçenekler yalnız çizim kopyasında yer tutucuyla gösterilir;
    `kaydedilebilir` yine `False` kalır. Alan konumları sayfaya oran (0–1) olarak verilir.
    """
    klasor = Path(hedef_klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    for eski in [*klasor.glob("sayfa-*.png"), klasor / "sablon.pdf", klasor / "geometri.json"]:
        eski.unlink(missing_ok=True)  # önceki denemenin sayfaları yeni formla karışmasın
    sonuc = {"uretildi": False, "kaydedilebilir": False, "sorunlar": tanimi_denetle(tanim),
             "toplam_sayfa": 0, "sayfalar": []}
    taslak_mi = bool(sonuc["sorunlar"])
    if taslak_mi:
        if not taslak_onizleme:
            return sonuc
        cizim_tanimi = _taslak_cizim_tanimi(tanim)
        if cizim_tanimi is None:
            return sonuc
    else:
        cizim_tanimi = tanim

    pdf, geo_yol = klasor / "sablon.pdf", klasor / "geometri.json"
    try:
        geometri = uretici.sablon_uret(cizim_tanimi, pdf, geo_yol)
    except (ValueError, TypeError, KeyError) as exc:  # soru bir sayfaya sığmıyor, sayfa sayısı aşıldı
        pdf.unlink(missing_ok=True)
        geo_yol.unlink(missing_ok=True)
        if not taslak_mi:
            mesaj = str(exc)
            alan = next((k for k in re.findall(r"[A-Z][A-Z0-9_]*", mesaj)
                         if any(q["alan_kodu"] == k for g in GRUPLAR for q in tanim.get(g) or [])), None)
            sonuc["sorunlar"] = [_sorun("", mesaj, alan)]
        return sonuc

    harita = sozlesme_alan_haritasi(geometri)
    sw, sh = geometri["sayfa_boyutu_mm"]["w"], geometri["sayfa_boyutu_mm"]["h"]
    with pymupdf.open(pdf) as doc:
        for no, sayfa in enumerate(doc, start=1):
            dosya = f"sayfa-{no}.png"
            pix = sayfa.get_pixmap(dpi=ONIZLEME_DPI, alpha=False)
            (klasor / dosya).write_bytes(pix.tobytes("png"))
            alanlar = []
            for kod, m in harita.items():
                if m["sayfa"] == no and m["kutu_mm"]:
                    x0, y0, x1, y1 = m["kutu_mm"]
                    alanlar.append({"alan_kodu": kod, "soru_turu": m["soru_turu"],
                                    "konum": {"x": round(x0 / sw, 5), "y": round(y0 / sh, 5),
                                              "w": round((x1 - x0) / sw, 5), "h": round((y1 - y0) / sh, 5)}})
            sonuc["sayfalar"].append({"sayfa_no": no, "goruntu": dosya, "genislik": pix.width,
                                      "yukseklik": pix.height, "alanlar": alanlar})
    if taslak_mi:
        sonuc.update(uretildi=True, kaydedilebilir=False, toplam_sayfa=geometri["toplam_sayfa"])
        return sonuc
    sonuc.update(uretildi=True, toplam_sayfa=geometri["toplam_sayfa"],
                 sorunlar=_kimlik_sorunlari(geometri, kok) + _baski_sorunlari(tanim, pdf, geometri))
    sonuc["kaydedilebilir"] = not sonuc["sorunlar"]
    return sonuc


def kaydet(tanim: dict, kok: str | Path) -> dict:
    """Formu `kok/<sablon_surumu>/` altına `tanim.json`, `sablon.pdf` ve `geometri.json` olarak kaydet.

    Kayıtlı form değiştirilemez: basılmış kâğıtlar o sözleşmeyle okunacaktır. Değişiklik yeni ad ve yeni
    kodla kaydedilir. Sorun varsa hiçbir şey yazılmaz ve `SablonHatasi` fırlatılır.
    """
    kok = Path(kok)
    kok.mkdir(parents=True, exist_ok=True)
    gecici = Path(tempfile.mkdtemp(prefix=".hazirlaniyor-", dir=kok))
    try:
        sonuc = onizle(tanim, gecici, kok)
        if sonuc["sorunlar"]:
            raise SablonHatasi(sonuc["sorunlar"])
        surum = tanim["sablon_surumu"]
        if any(s["sablon_surumu"].lower() == surum.lower() for s in kayitli_sablonlar(kok)):
            raise SablonHatasi([_sorun("sablon_surumu", f"{surum} zaten kayıtlı.")])
        geometri = json.loads((gecici / "geometri.json").read_text(encoding="utf-8"))
        okuma = _okuma_sorunlari(gecici / "sablon.pdf", gecici / "geometri.json", geometri)
        if okuma:
            raise SablonHatasi(okuma)
        for png in gecici.glob("sayfa-*.png"):
            png.unlink()
        (gecici / "tanim.json").write_text(json.dumps(tanim, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        hedef = kok / surum
        gecici.rename(hedef)
    except BaseException:
        shutil.rmtree(gecici, ignore_errors=True)
        raise
    return {"sablon_surumu": surum, "sablon_kodu": tanim["sablon_kodu"], "toplam_sayfa": sonuc["toplam_sayfa"],
            "klasor": str(hedef), "sablon_pdf": str(hedef / "sablon.pdf"), "geometri": str(hedef / "geometri.json")}


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tanim", required=True, type=Path, help="form tanımı (JSON)")
    secim = ap.add_mutually_exclusive_group(required=True)
    secim.add_argument("--onizle", type=Path, help="önizleme dosyalarının yazılacağı klasör")
    secim.add_argument("--kaydet", type=Path, help="kayıtlı şablonların ana klasörü")
    args = ap.parse_args(argv)
    tanim = json.loads(args.tanim.read_text(encoding="utf-8"))
    try:
        if args.onizle:
            sonuc = onizle(tanim, args.onizle)
            sorunlar = sonuc["sorunlar"]
            print(f"{sonuc['toplam_sayfa']} sayfa üretildi: {args.onizle}" if sonuc["uretildi"] else "Form üretilemedi.")
        else:
            sorunlar = []
            print("Kaydedildi:", kaydet(tanim, args.kaydet)["klasor"])
    except SablonHatasi as exc:
        sorunlar = exc.sorunlar
        print("Form kaydedilmedi.")
    for s in sorunlar:
        print(f"- {s['alan_kodu'] or s['yol'] or 'form'}: {s['mesaj']}")
    return 1 if sorunlar else 0


if __name__ == "__main__":
    raise SystemExit(main())
