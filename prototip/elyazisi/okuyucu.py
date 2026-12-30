"""Türkçe el yazısı alanları (üst kısa alanlar + açık uçlu yanıtlar) okuyucusu ve #4 metin ölçütleri.

Kurallar:
- Sayfa gruplaması (#15): Çok sayfalı girdiler `sayfa_gruplamasi="doğrulanmış"` verilmedikçe
  birleştirilmez; form `belirsiz_eslesme` gerekçesiyle insan incelemesine gider.
- Puanlama normalizasyonu (#4): Unicode NFC, baştaki/sondaki boşlukların kaldırılması,
  satır sonu ve ardışık boşlukların tek boşluğa indirilmesi. Türkçe harfler, büyük/küçük
  harf ve noktalama korunur.
- Çıktı şeması (#17): `ham_deger` korunur; kısa alanlarda opsiyonel sözlük eşleştirmesi
  `norm_deger` alanında tutulur.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from pathlib import Path

import cv2
import numpy as np
import regex

from .kirpici import (
    ACIK_ALAN_KODLARI,
    UST_ALAN_KODLARI,
    AlanKirpimi,
    kirp,
    kirp_hizali,
    kirp_sozlesme,
)
from .motor import MetinMotoru, SadeceKirpmaMotoru, bilinen_alan, toplu_kirpim_oku
from .sozluk import BOLUM_KISALTMALARI, PROGRAM_KISALTMALARI, UYRUK_KISALTMALARI

TUM_METIN_KODLARI = UST_ALAN_KODLARI + ACIK_ALAN_KODLARI
SOZLUK_OTOMATIK_ESIK = 0.90
SOZLUK_ONERI_ESIK = 0.80  # 0.65 kısa kelimeleri uzun listede alakasız kayda bağlıyordu ("Alevi" → "Malavi")
GUVEN_OTOMATIK_ESIK = 0.80
GRAFEM = regex.compile(r"\X")
OCR_TURKCE_HARFLER = str.maketrans("çğıöşü", "cgiosu")

VARSAYILAN_KISALTMALAR = {
    "bilg müh": "Bilgisayar Mühendisliği",
    "bilg muh": "Bilgisayar Mühendisliği",
    "bm": "Bilgisayar Mühendisliği",
    "yl": "Yüksek Lisans",
    "y l": "Yüksek Lisans",
    "dr": "Doktora",
    "tc": "Türkiye",
    "tr": "Türkiye",
    "türk": "Türkiye",
    "turk": "Türkiye",
    "müh": "Mühendislik",
    "müh fak": "Mühendislik Fakültesi",
}
# Kısaltma yalnız hedefi alanın kendi listesindeyse kullanılır.
VARSAYILAN_KISALTMALAR.update({**UYRUK_KISALTMALARI, **BOLUM_KISALTMALARI, **PROGRAM_KISALTMALARI})


# --------------------------------------------------------------------------- #4 metin ölçütleri

def metin_normalize(metin: str | None) -> str:
    """#4 puanlama kuralı: Unicode NFC, kırpma ve boşluk sadeleştirme; harf/büyük-küçük korunur."""
    if not metin:
        return ""
    nfc = unicodedata.normalize("NFC", metin)
    return re.sub(r"\s+", " ", nfc).strip()


def turkce_kucult(metin: str | None) -> str:
    """Türkçe `İ->i` ve `I->ı` dönüşümünü koruyarak metni küçük harfe indirger."""
    temiz = metin_normalize(metin)
    return temiz.replace("İ", "i").replace("I", "ı").lower()


def _anahtar_sadelestir(metin: str) -> str:
    kucuk = turkce_kucult(metin)
    return re.sub(r"[^\wçğıöşü]+", " ", kucuk).strip()


def _levenshtein(a: list[str], b: list[str]) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    onceki = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        simdiki = [i]
        for j, cb in enumerate(b, 1):
            ekle = onceki[j] + 1
            sil = simdiki[j - 1] + 1
            degistir = onceki[j - 1] + (0 if ca == cb else 1)
            simdiki.append(min(ekle, sil, degistir))
        onceki = simdiki
    return onceki[-1]


def karakter_hatalari(tahmin: str | None, referans: str | None) -> tuple[int, int]:
    """Düzenleme sayısını ve referanstaki grafem kümesi sayısını ver."""
    t = GRAFEM.findall(metin_normalize(tahmin))
    r = GRAFEM.findall(metin_normalize(referans))
    return _levenshtein(t, r), len(r)


def kelime_hatalari(tahmin: str | None, referans: str | None) -> tuple[int, int]:
    """Düzenleme sayısını ve referanstaki kelime sayısını ver."""
    t_kelimeler = metin_normalize(tahmin).split()
    r_kelimeler = metin_normalize(referans).split()
    return _levenshtein(t_kelimeler, r_kelimeler), len(r_kelimeler)


def cer(tahmin: str | None, referans: str | None) -> float:
    hata, birim = karakter_hatalari(tahmin, referans)
    return hata / birim if birim else float(bool(hata))


def wer(tahmin: str | None, referans: str | None) -> float:
    hata, birim = kelime_hatalari(tahmin, referans)
    return hata / birim if birim else float(bool(hata))


# --------------------------------------------------------------------------- kısa alan sözlük

def _noktali_kisaltma_adaylari(metin: str, adaylar: list[str], devami_olan: bool = False) -> set[str]:
    """"Halk Sağ. Hem." gibi noktayla kısaltılmış, en az iki kelimelik adın uyduğu listedeki adlar.

    Kelime sayısı ve sırası aynı olmalı ("ve" sayılmaz). Noktalı kelime baş harfleriyle, noktasız
    kelime tamamıyla uymalıdır. Tek kelime ("Fiz.") ve yalnız baş harfler ("T.C.") değerlendirilmez.
    `devami_olan`: sonunda fazladan kelime bulunan adları da ver ("Tıbbi Biy." → "Tıbbi Biyoloji ve Genetik").
    """
    def kelimeler(ad: str) -> list[tuple[str, str]]:
        parcalar = re.findall(r"(\w+)(\.?)", turkce_kucult(ad).translate(OCR_TURKCE_HARFLER))
        return [(k, nokta) for k, nokta in parcalar if k != "ve"]

    aranan = kelimeler(metin)
    if len(aranan) < 2 or not any(n for _, n in aranan) or max(len(k) for k, _ in aranan) < 3:
        return set()

    def uyar(hedef: list[tuple[str, str]]) -> bool:
        if len(hedef) != len(aranan) and not (devami_olan and len(hedef) > len(aranan)):
            return False
        return all(h.startswith(k) if nokta else h == k for (k, nokta), (h, _) in zip(aranan, hedef))

    # Tireli ad iki kelime de tek kelime de sayılır: "Doğ. Kad. Sağ. …" ve "Doğ. Sağ. …".
    return {aday for aday in adaylar if uyar(kelimeler(aday)) or uyar(kelimeler(aday.replace("-", "")))}


def sozluk_eslestir(
    ham: str,
    adaylar: list[str] | None,
    kisaltmalar: dict[str, str] | None = None,
    *,
    ocr_harflerini_esle: bool = False,
) -> tuple[str | None, float, str | None]:
    """Kısa alan ham çıktısını Türkçe büyük/küçük harf ve kısaltma duyarlı sözlükle eşleştir.

    Dönüş: (norm_deger, benzerlik, inceleme_gerekcesi)
    """
    if not adaylar or not ham:
        return None, 0.0, None
    temiz = metin_normalize(ham)
    if temiz in adaylar:
        return temiz, 1.0, None

    kucuk_adaylar = {turkce_kucult(a): a for a in adaylar}
    temiz_kucuk = turkce_kucult(temiz)
    if temiz_kucuk in kucuk_adaylar:
        return kucuk_adaylar[temiz_kucuk], 1.0, None

    kis_harita = dict(VARSAYILAN_KISALTMALAR)
    if kisaltmalar:
        kis_harita.update({_anahtar_sadelestir(k): v for k, v in kisaltmalar.items()})
    anahtar = _anahtar_sadelestir(temiz)
    hedef = kis_harita.get(anahtar)
    if not hedef:
        # "Faslı", "Bosnalı" gibi -lı/-li/-lu/-lü ekli sıfatlar: ek atılınca listede ya da kısaltmalarda varsa.
        kok = re.sub(r"(lı|li|lu|lü)$", "", anahtar)
        if kok != anahtar and len(kok) >= 3:
            hedef = kucuk_adaylar.get(kok) or kis_harita.get(kok)
    if hedef:
        hedef_kucuk = turkce_kucult(hedef)
        if hedef_kucuk in kucuk_adaylar:
            return kucuk_adaylar[hedef_kucuk], 0.95, "kisaltma_eslestirme"

    if ocr_harflerini_esle:
        # OCR'da kaybolan Türkçe harfleri yalnız birebir anahtar eşleşmesinde katla.
        ocr_hedefler: dict[str, set[str]] = {}
        for aday in adaylar:
            ocr_anahtari = _anahtar_sadelestir(aday).translate(OCR_TURKCE_HARFLER)
            ocr_hedefler.setdefault(ocr_anahtari, set()).add(aday)
        for kisa_ad, ulke in kis_harita.items():
            aday = kucuk_adaylar.get(turkce_kucult(ulke))
            if aday:
                ocr_anahtari = kisa_ad.translate(OCR_TURKCE_HARFLER)
                ocr_hedefler.setdefault(ocr_anahtari, set()).add(aday)

        ocr_anahtari = anahtar.translate(OCR_TURKCE_HARFLER)
        ocr_eslesenler = ocr_hedefler.get(ocr_anahtari)
        if not ocr_eslesenler:
            kok = re.sub(r"(li|lu)$", "", ocr_anahtari)
            if kok != ocr_anahtari and len(kok) >= 3:
                ocr_eslesenler = ocr_hedefler.get(kok)
        if ocr_eslesenler:
            if len(ocr_eslesenler) == 1:
                return next(iter(ocr_eslesenler)), 0.95, "kisaltma_eslestirme"
            return None, 0.0, "sozluk_belirsiz"
        # "Koreli" → Kuzey Kore / Güney Kore: kök birden çok adın içinde ayrı kelimeyse öneri yok,
        # operatör "Listede yok" yerine "Birden çok eşleşme" görür.
        kok = re.sub(r"(li|lu)$", "", ocr_anahtari)
        if len(kok) >= 3:
            icerenler = {
                aday for aday in adaylar
                if kok in _anahtar_sadelestir(aday).translate(OCR_TURKCE_HARFLER).split()
            }
            if len(icerenler) > 1:
                return None, 0.0, "sozluk_belirsiz"

    noktali = _noktali_kisaltma_adaylari(temiz, adaylar)
    if len(noktali) == 1:
        return noktali.pop(), 0.95, "kisaltma_eslestirme"
    if noktali:
        return None, 0.0, "sozluk_belirsiz"

    en_iyi = None
    en_yuksek = 0.0
    for aday in adaylar:
        oran = difflib.SequenceMatcher(None, temiz_kucuk, turkce_kucult(aday)).ratio()
        if oran > en_yuksek:
            en_yuksek = oran
            en_iyi = aday

    if en_iyi is not None and en_yuksek >= SOZLUK_OTOMATIK_ESIK:
        return en_iyi, round(en_yuksek, 4), "kisaltma_eslestirme"
    if en_iyi is not None and en_yuksek >= SOZLUK_ONERI_ESIK:
        return en_iyi, round(en_yuksek, 4), "kisaltma_eslestirme"
    return None, round(en_yuksek, 4), "sozluk_eslesmedi"


def alan_sozlugu(sozlukler: dict[str, list[str]], kod: str, etiket: str | None) -> list[str] | None:
    """Hazır listeyi seçerken kâğıttaki alan başlığını dikkate al (başlığı değiştirilen alana liste uygulanmaz)."""
    if kod in {"UST_BOLUM", "UST_PROGRAM", "UST_UYRUK"}:
        bilinen = bilinen_alan(kod, etiket)
        return sozlukler.get(bilinen) if bilinen is not None else None
    return sozlukler.get(kod)


def yakin_adaylar(ham: str | None, adaylar: list[str] | None, en_cok: int = 4) -> list[str]:
    """Operatöre birlikte gösterilecek, birbiriyle karışabilecek liste adları (#184).

    Öneri varsa ilk sırada o, ardından ona benzeyen ya da kelimeleri onu içeren adlar gelir
    ("Bilişim Sistemleri" / "Yönetim Bilişim Sistemleri"). Öneri yoksa yalnız okuma birkaç adın
    içinde geçiyorsa o adlar döner. Karışacak ad yoksa liste boştur. Kayda yazılmaz.
    """
    if not ham or not adaylar:
        return []
    norm, _, gerekce = sozluk_eslestir(ham, adaylar, ocr_harflerini_esle=True)

    def sade(metin: str) -> str:
        return _anahtar_sadelestir(metin).translate(OCR_TURKCE_HARFLER)

    def oran(a: str, b: str) -> float:
        return difflib.SequenceMatcher(None, a, b).ratio()

    okunan = sade(ham)
    kisaltilan = _noktali_kisaltma_adaylari(metin_normalize(ham), adaylar, devami_olan=True)
    if norm is not None:
        hedef = sade(norm)
        benzer = [
            a for a in adaylar
            if a != norm and (
                a in kisaltilan or f" {hedef} " in f" {sade(a)} " or f" {sade(a)} " in f" {hedef} "
                or oran(hedef, sade(a)) >= SOZLUK_ONERI_ESIK
            )
        ]
        benzer.sort(key=lambda a: -oran(okunan, sade(a)))
        return [norm, *benzer][:en_cok] if benzer else []
    if gerekce == "sozluk_belirsiz":
        kok = re.sub(r"(li|lu)$", "", okunan)
        gecen = [a for a in adaylar if sade(a) == okunan or kok in sade(a).split() or a in kisaltilan]
        return gecen if 2 <= len(gecen) <= en_cok else []
    return []


# --------------------------------------------------------------------------- kayıt ve png yardımcısı

def _kayit(
    alan_kodu: str,
    bolum: str,
    sayfa_no: int,
    durum: str,
    deger: str | None,
    inceleme_karari: str,
    ham_deger: str | None = None,
    norm_deger: str | None = None,
    guven_puani: float | None = None,
    inceleme_gerekcesi: str | None = None,
    **ek,
) -> dict:
    k = {
        "alan_kodu": alan_kodu,
        "bolum": bolum,
        "sayfa_no": sayfa_no,
        "durum": durum,
        "ham_deger": ham_deger,
        "norm_deger": norm_deger,
        "deger": deger,
        "guven_puani": guven_puani,
        "inceleme_karari": inceleme_karari,
    }
    if inceleme_gerekcesi:
        k["inceleme_gerekcesi"] = inceleme_gerekcesi
    k.update(ek)
    return k


def _bolum_ve_sayfa(kod: str) -> tuple[str, int]:
    if kod in UST_ALAN_KODLARI:
        return "ust_bilgi", 1
    return "acik_uclu", 2


def _png_yaz(yol: Path, goruntu: np.ndarray) -> None:
    ok, tampon = cv2.imencode(".png", goruntu)
    if not ok:
        raise OSError(f"PNG kodlanamadı: {yol}")
    yol.write_bytes(tampon.tobytes())


def _alanlari_oku(
    beklenen_alanlar: list[tuple[str, str, int]],
    sayfalar: list[dict],
    eksik_sayfalar: list[int],
    aktif_motor: MetinMotoru,
    dosya_oneki: str,
    kirpim_klasoru: str | Path | None,
    sozlukler: dict[str, list[str]] | None,
    *,
    etiketler: dict[str, str] | None = None,
) -> tuple[list[dict], list[str]]:
    if kirpim_klasoru:
        Path(kirpim_klasoru).mkdir(parents=True, exist_ok=True)

    bulunan_kirpimlar: dict[str, AlanKirpimi] = {}
    sinir_hatali_tipler: set[int] = set()
    for s in sayfalar:
        if s["kirpimlar"] is None:
            if s.get("tip") is not None:
                sinir_hatali_tipler.add(int(s["tip"]))
        else:
            for k in s["kirpimlar"]:
                bulunan_kirpimlar[k.alan_kodu] = k

    alanlar: list[dict | None] = [None] * len(beklenen_alanlar)
    notlar: list[str] = []
    motor_isler: list[tuple[int, str, str, int, np.ndarray, dict]] = []

    for idx, (kod, bolum, sayfa_no) in enumerate(beklenen_alanlar):
        if sayfa_no in eksik_sayfalar:
            alanlar[idx] = _kayit(
                kod, bolum, sayfa_no,
                durum="görüntü eksik",
                deger=None,
                inceleme_karari="insan incelemesi gerekli",
                inceleme_gerekcesi="eksik_sayfa",
            )
            continue

        kirpim = bulunan_kirpimlar.get(kod)
        if kirpim is None or sayfa_no in sinir_hatali_tipler:
            alanlar[idx] = _kayit(
                kod, bolum, sayfa_no,
                durum="belirsiz",
                deger=None,
                inceleme_karari="insan incelemesi gerekli",
                inceleme_gerekcesi="alan_siniri_dogrulanamadi",
            )
            continue

        kirpim_yolu = None
        if kirpim_klasoru:
            hedef = Path(kirpim_klasoru) / f"{dosya_oneki}_{kod}.png"
            _png_yaz(hedef, kirpim.goruntu)
            kirpim_yolu = str(hedef)

        ek = {
            "kutu": list(kirpim.kutu),
            "doluluk_orani": kirpim.doluluk_orani,
            "koyu_piksel": kirpim.koyu_piksel,
        }
        if kirpim.soru_turu:
            ek["soru_turu"] = kirpim.soru_turu
        if kirpim_yolu:
            ek["kirpim_referansi"] = kirpim_yolu

        # Ön filtre: boş kutu modele gönderilmez (halüsinasyon önleme ve hız kazancı).
        if kirpim.bos_mu:
            if kirpim.supheli_iz:
                alanlar[idx] = _kayit(
                    kod, bolum, sayfa_no,
                    durum="belirsiz",
                    deger=None,
                    inceleme_karari="insan incelemesi gerekli",
                    ham_deger="",
                    inceleme_gerekcesi="supheli_zayif_iz",
                    sure_sn=0.0,
                    **ek,
                )
            else:
                alanlar[idx] = _kayit(
                    kod, bolum, sayfa_no,
                    durum="boş",
                    deger=None,
                    inceleme_karari="otomatik kabul",
                    ham_deger="",
                    sure_sn=0.0,
                    **ek,
                )
            continue

        motor_isler.append((idx, kod, bolum, sayfa_no, kirpim.goruntu, ek))

    motor_sonuclari = toplu_kirpim_oku(
        [(goruntu, kod, bolum) for _, kod, bolum, _, goruntu, _ in motor_isler],
        aktif_motor,
        etiketler=etiketler,
    )

    for (idx, kod, bolum, sayfa_no, _, ek), ms in zip(motor_isler, motor_sonuclari):
        notlar.extend(ms.notlar)
        ek["sure_sn"] = round(ms.sure_sn, 4)

        if ms.gerekce == "yanit_kesildi":
            ham_kesik = unicodedata.normalize("NFC", ms.metin)
            norm_kesik = unicodedata.normalize("NFC", ms.oneri) if ms.oneri else None
            alanlar[idx] = _kayit(
                kod, bolum, sayfa_no,
                durum="kısmen okunabilir" if ham_kesik.strip() else "belirsiz",
                deger=None,
                inceleme_karari="insan incelemesi gerekli",
                ham_deger=ham_kesik,
                norm_deger=norm_kesik,
                guven_puani=ms.guven,
                inceleme_gerekcesi="yanit_kesildi",
                **ek,
            )
            continue

        if ms.gerekce:
            alanlar[idx] = _kayit(
                kod, bolum, sayfa_no,
                durum="belirsiz",
                deger=None,
                inceleme_karari="insan incelemesi gerekli",
                ham_deger=None,
                guven_puani=ms.guven,
                inceleme_gerekcesi=ms.gerekce,
                **ek,
            )
            continue

        ham = unicodedata.normalize("NFC", ms.metin)
        if not ham.strip():
            alanlar[idx] = _kayit(
                kod, bolum, sayfa_no,
                durum="okunaksız",
                deger=None,
                inceleme_karari="insan incelemesi gerekli",
                ham_deger="",
                guven_puani=ms.guven,
                inceleme_gerekcesi="okunaksiz",
                **ek,
            )
            continue

        norm_deger = None
        gerekce = None
        if bolum == "ust_bilgi":
            adaylar = alan_sozlugu(sozlukler, kod, (etiketler or {}).get(kod)) if sozlukler else None
            if adaylar:
                norm_deger, _, gerekce = sozluk_eslestir(ham, adaylar, ocr_harflerini_esle=True)
            if norm_deger is None and ms.oneri:
                # Listede karşılığı yoksa Türkçe düzeltme önerisi kaybolmasın.
                norm_deger = unicodedata.normalize("NFC", ms.oneri)

        if ms.guven is None:
            gerekce = gerekce or "guven_puani_yok"
        elif not GUVEN_OTOMATIK_ESIK <= ms.guven <= 1:
            gerekce = gerekce or "dusuk_guven"

        karar = "insan incelemesi gerekli" if gerekce else "otomatik kabul"
        son_deger = (norm_deger if norm_deger is not None else ham) if karar == "otomatik kabul" else None
        if bolum == "acik_uclu" and ms.supheli_kelimeler:
            ek["supheli_kelimeler"] = ms.supheli_kelimeler
        alanlar[idx] = _kayit(
            kod, bolum, sayfa_no,
            durum="okunabilir",
            deger=son_deger,
            inceleme_karari=karar,
            ham_deger=ham,
            norm_deger=norm_deger,
            guven_puani=ms.guven,
            inceleme_gerekcesi=gerekce,
            **ek,
        )

    return [a for a in alanlar if a is not None], notlar


# --------------------------------------------------------------------------- ana okuma

def oku(
    pdf: str,
    motor: MetinMotoru | None = None,
    sayfa_gruplamasi: str | None = None,
    sozlukler: dict[str, list[str]] | None = None,
    kirpim_klasoru: str | None = None,
    sablon=None,
    hizalayici=None,
    dis_pay_px: int = 4,
) -> dict:
    """Bir PDF'teki 4 üst kısa alan ve 5 açık uçlu el yazısı alanını oku.

    `sablon` ve `hizalayici` birlikte verilirse sayfalar `#48` ile hizalanır; aksi hâlde
    çizgi tabanlı doğrudan kırpım kullanılır.
    """
    aktif_motor: MetinMotoru = motor if motor is not None else SadeceKirpmaMotoru()
    if sablon is not None and hizalayici is not None:
        kirpma = kirp_hizali(pdf, sablon, hizalayici, dis_pay_px=dis_pay_px)
    else:
        kirpma = kirp(pdf)
    sayfalar = kirpma["sayfalar"]
    sonuc = {
        "girdi": pdf,
        "motor": aktif_motor.ad,
        "sayfa_sayisi": kirpma["sayfa_sayisi"],
        "notlar": [],
        "alanlar": [],
    }
    for s in sayfalar:
        sonuc["notlar"].extend(f"sayfa {s['indeks'] + 1}: {n}" for n in s["notlar"])

    tipler = [s["tip"] for s in sayfalar]
    if len(sayfalar) > 1 and sayfa_gruplamasi != "doğrulanmış":
        sonuc.update(
            birlesik_form_sayisi=0,
            inceleme_karari="insan incelemesi gerekli",
            inceleme_gerekcesi="belirsiz_eslesme",
        )
        return sonuc
    if None in tipler or len(set(tipler)) != len(tipler):
        sonuc.update(
            birlesik_form_sayisi=0,
            inceleme_karari="insan incelemesi gerekli",
            inceleme_gerekcesi="sayfa_tipi_belirsiz",
        )
        return sonuc

    sonuc["birlesik_form_sayisi"] = 1
    sonuc["sayfa_sira_hatasi"] = tipler != sorted(tipler)
    eksik_sayfalar = [t for t in (1, 2) if t not in tipler]
    sonuc["eksik_sayfalar"] = eksik_sayfalar

    beklenen = [(kod, *_bolum_ve_sayfa(kod)) for kod in TUM_METIN_KODLARI]
    dosya_oneki = Path(pdf).stem
    alanlar, ek_notlar = _alanlari_oku(
        beklenen, sayfalar, eksik_sayfalar, aktif_motor, dosya_oneki, kirpim_klasoru, sozlukler
    )
    sonuc["alanlar"] = alanlar
    sonuc["notlar"].extend(ek_notlar)
    return sonuc


def oku_sozlesme(
    girdi,
    sozlesme,
    motor: MetinMotoru | None = None,
    sayfa_gruplamasi: str | None = None,
    sozlukler: dict[str, list[str]] | None = None,
    kirpim_klasoru: str | Path | None = None,
    dis_pay_mm: float = 2.0,
    hizali_sayfalar: dict[int, np.ndarray] | None = None,
) -> dict:
    """`geometri.json` v2 sözleşmesi üzerinden 300 dpi el yazısı (`kisa_yazi`, `acik_uclu`) alanlarını oku."""
    aktif_motor: MetinMotoru = motor if motor is not None else SadeceKirpmaMotoru()
    etkin_gruplama = "doğrulanmış" if hizali_sayfalar is not None else sayfa_gruplamasi
    kirpma = kirp_sozlesme(girdi, sozlesme, dis_pay_mm=dis_pay_mm, hizali_sayfalar=hizali_sayfalar)
    sayfalar = kirpma["sayfalar"]

    sonuc = {
        "girdi": str(girdi) if isinstance(girdi, (str, Path)) else None,
        "sablon_surumu": sozlesme.geometri.get("sablon_surumu"),
        "motor": aktif_motor.ad,
        "sayfa_sayisi": kirpma["sayfa_sayisi"],
        "notlar": [],
        "alanlar": [],
    }
    for s in sayfalar:
        sonuc["notlar"].extend(f"sayfa {s['indeks'] + 1}: {n}" for n in s["notlar"])

    if any(s["tip"] is None for s in sayfalar):
        ilk_hata = next((s.get("hizalama_gerekcesi") for s in sayfalar if s["tip"] is None), "hizalama_basarisiz")
        sonuc.update(
            birlesik_form_sayisi=0,
            inceleme_karari="insan incelemesi gerekli",
            inceleme_gerekcesi=ilk_hata,
        )
        return sonuc

    if len(sayfalar) > 1 and etkin_gruplama != "doğrulanmış":
        sonuc.update(
            birlesik_form_sayisi=0,
            inceleme_karari="insan incelemesi gerekli",
            inceleme_gerekcesi="belirsiz_eslesme",
        )
        return sonuc

    tipler = [int(s["tip"]) for s in sayfalar]
    if len(set(tipler)) != len(tipler):
        sonuc.update(
            birlesik_form_sayisi=0,
            inceleme_karari="insan incelemesi gerekli",
            inceleme_gerekcesi="tekrarlanan_sayfa",
        )
        return sonuc

    sonuc["birlesik_form_sayisi"] = 1
    sonuc["sayfa_sira_hatasi"] = tipler != sorted(tipler)
    sonuc["ters_sayfalar"] = [s["indeks"] + 1 for s in sayfalar if s.get("dondurme_180")]
    toplam_sayfa = int(sozlesme.geometri["toplam_sayfa"])
    eksik_sayfalar = [p for p in range(1, toplam_sayfa + 1) if p not in tipler]
    sonuc["eksik_sayfalar"] = eksik_sayfalar

    from prototip.birlesik.sozlesme_kirpici import sozlesme_alan_haritasi

    harita = sozlesme_alan_haritasi(sozlesme.geometri)
    beklenen = [
        (
            kod,
            "ust_bilgi" if meta.get("soru_turu") == "kisa_yazi" else "acik_uclu",
            int(meta["sayfa"]),
        )
        for kod, meta in harita.items()
        if meta.get("soru_turu") in {"kisa_yazi", "acik_uclu"}
    ]
    dosya_oneki = Path(girdi).stem if isinstance(girdi, (str, Path)) else "sozlesme_form"
    etiketler = {
        kod: meta["soru_metni"]
        for kod, meta in harita.items()
        if meta["soru_turu"] == "kisa_yazi" and meta["soru_metni"]
    }
    alanlar, ek_notlar = _alanlari_oku(
        beklenen, sayfalar, eksik_sayfalar, aktif_motor, dosya_oneki, kirpim_klasoru, sozlukler,
        etiketler=etiketler,
    )
    sonuc["alanlar"] = alanlar
    sonuc["notlar"].extend(ek_notlar)
    return sonuc
