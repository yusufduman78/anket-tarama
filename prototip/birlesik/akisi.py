"""Uçtan uca anket birleştirici ve #17 (Katman A/B) + #18 (İnceleme Kuyruğu) üreticisi.

`prototip/olcek/` ve `prototip/elyazisi/` modüllerini değiştirmeden çağırır; 35 alanın
tamamını tek form kaydında toplar:
- Katman A (`katman_a.csv` UTF-8 BOM, `katman_a.jsonl`): Alan bazlı uzun tablo (#17).
- Katman B (`katman_b.csv` UTF-8 BOM): Form bazlı geniş analiz tablosu (#17).
  Yalnızca `otomatik kabul` alanlarının `son_deger` bilgisi yazılır; incelenmemiş ham
  çıktılar analiz tablosuna sızdırılmaz.
- İnceleme Kuyruğu (`inceleme_kuyrugu.csv` UTF-8 BOM): #18 4 aşamalı öncelik sırası
  (1: sayfa/form, 2: ölçek, 3: kısa el yazısı, 4: açık uçlu).
"""
from __future__ import annotations

from contextlib import nullcontext
import csv
import json
import os
from pathlib import Path

from prototip.elyazisi import okuyucu as elyazisi_okuyucu
from prototip.elyazisi.kirpici import ACIK_ALAN_KODLARI, UST_ALAN_KODLARI
from prototip.elyazisi.motor import MetinMotoru
from prototip.olcek import okuyucu as olcek_okuyucu
from prototip.sozlesme import okuyucu as sozlesme_okuyucu

from .olcek_kirpici import olcek_satir_kirpimlari_uret
from .sozlesme_kirpici import sozlesme_alan_haritasi, sozlesme_alan_kirpimlari_uret

KABUL = "otomatik kabul"
ONCELIK_1_GEREKCELERI = {
    "eksik_sayfa",
    "yinelenen_sayfa",
    "belirsiz_eslesme",
    "sayfa_tipi_belirsiz",
    "yerlesim_belirsiz",
    "tekrarlanan_sayfa",
    "kose_bulunamadi",
    "kose_tutarsiz",
    "optik_kod_okunamadi",
    "nusha_kodu_okunamadi",
    "farkli_nusha_kodlari",
    "tekrarlanan_nusha",
}
OLCEK_ALAN_KODLARI = tuple(olcek_okuyucu.alan_kodu(i) for i in range(olcek_okuyucu.SORU_SAYISI))
TUM_ALAN_SIRASI = UST_ALAN_KODLARI + OLCEK_ALAN_KODLARI + ACIK_ALAN_KODLARI

# #17 Katman A 16 standart sütun sırası (docs/arastirma/cikti-bicimi.md)
KATMAN_A_SUTUNLARI = (
    "form_id",
    "sablon_surumu",
    "sayfa_no",
    "bolum",
    "alan_kodu",
    "ham_deger",
    "norm_deger",
    "son_deger",
    "durum",
    "guven_puani",
    "inceleme_karari",
    "inceleme_gerekcesi",
    "duzelten_kullanici",
    "duzeltme_zamani_utc",
    "kaynak_goruntu",
    "kirpim_referansi",
)

INCELEME_KUYRUGU_SUTUNLARI = ("oncelik",) + KATMAN_A_SUTUNLARI


def _sayfa_no_varsayilan(alan_kodu: str, sayfa1_soru: int = 15) -> int | None:
    if alan_kodu in UST_ALAN_KODLARI:
        return 1
    if alan_kodu in ACIK_ALAN_KODLARI:
        return 2
    if alan_kodu.startswith("OLCEK_"):
        no = int(alan_kodu.split("_")[1])
        return 1 if no <= sayfa1_soru else 2
    return None


def _kirpim_ref(kayit: dict) -> str | None:
    if kayit.get("kirpim_referansi"):
        return str(kayit["kirpim_referansi"])
    kutu = kayit.get("kutu")
    if kutu and len(kutu) == 4:
        return ",".join(str(x) for x in kutu)
    return None


def form_oku(
    pdf: str,
    sablon: olcek_okuyucu.Sablon,
    form_id: str,
    sablon_surumu: str = "mevcut-2026-11",
    motor: MetinMotoru | None = None,
    sayfa_gruplamasi: str | None = None,
    sozlukler: dict[str, list[str]] | None = None,
    kirpim_klasoru: str | None = None,
) -> dict:
    """Bir anket PDF'ini hem ölçek hem el yazısı okuyucusuyla okuyup tek form kaydında birleştir."""
    olcek_sonuc = olcek_okuyucu.oku(pdf, sablon, sayfa_gruplamasi=sayfa_gruplamasi)
    el_sonuc = elyazisi_okuyucu.oku(
        pdf,
        motor=motor,
        sayfa_gruplamasi=sayfa_gruplamasi,
        sozlukler=sozlukler,
        kirpim_klasoru=kirpim_klasoru,
    )

    kaynak_ref = os.path.basename(pdf)
    notlar = [f"olcek: {n}" for n in olcek_sonuc.get("notlar", [])] + [
        f"elyazisi: {n}" for n in el_sonuc.get("notlar", [])
    ]

    # Güvenli varsayılan (#15): İki okuyucudan biri formu birleştirmiyorsa tüm form incelemeye gider.
    if olcek_sonuc.get("birlesik_form_sayisi", 0) == 0 or el_sonuc.get("birlesik_form_sayisi", 0) == 0:
        gerekce = (
            olcek_sonuc.get("inceleme_gerekcesi")
            or el_sonuc.get("inceleme_gerekcesi")
            or "belirsiz_eslesme"
        )
        form_satiri = {
            "form_id": form_id,
            "sablon_surumu": sablon_surumu,
            "sayfa_no": None,
            "bolum": "form",
            "alan_kodu": "FORM_ESLESME",
            "ham_deger": None,
            "norm_deger": None,
            "son_deger": None,
            "durum": "belirsiz",
            "guven_puani": None,
            "inceleme_karari": "insan incelemesi gerekli",
            "inceleme_gerekcesi": gerekce,
            "duzelten_kullanici": None,
            "duzeltme_zamani_utc": None,
            "kaynak_goruntu": kaynak_ref,
            "kirpim_referansi": None,
        }
        return {
            "form_id": form_id,
            "girdi": kaynak_ref,
            "sablon_surumu": sablon_surumu,
            "motor": el_sonuc.get("motor"),
            "birlesik_form_sayisi": 0,
            "sayfa_sira_hatasi": False,
            "eksik_sayfalar": [],
            "inceleme_karari": "insan incelemesi gerekli",
            "inceleme_gerekcesi": gerekce,
            "notlar": notlar,
            "katman_a": [form_satiri],
        }

    olcek_harita = {a["alan_kodu"]: a for a in olcek_sonuc.get("alanlar", [])}
    el_harita = {a["alan_kodu"]: a for a in el_sonuc.get("alanlar", [])}

    olcek_inceleme_kodlari = {
        kod
        for kod, a in olcek_harita.items()
        if a["inceleme_karari"] != KABUL and a["durum"] != "görüntü eksik"
    }
    olcek_kirpimlari = olcek_satir_kirpimlari_uret(
        pdf,
        sablon,
        hedef_alanlar=olcek_inceleme_kodlari,
        sayfa_gruplamasi=sayfa_gruplamasi,
        kirpim_klasoru=kirpim_klasoru,
        form_id=form_id,
    )

    satirlar: list[dict] = []
    for kod in TUM_ALAN_SIRASI:
        if kod in olcek_harita:
            a = olcek_harita[kod]
            karar = a["inceleme_karari"]
            ham = a.get("deger")
            son = ham if karar == KABUL else None
            olcek_kirpim = olcek_kirpimlari.get(kod)
            kirpim_ref = None
            if olcek_kirpim is not None:
                kirpim_ref = olcek_kirpim.kirpim_referansi or ",".join(
                    str(x) for x in olcek_kirpim.kutu
                )
            satirlar.append({
                "form_id": form_id,
                "sablon_surumu": sablon_surumu,
                "sayfa_no": _sayfa_no_varsayilan(kod, sablon.sayfa1_soru),
                "bolum": "olcek",
                "alan_kodu": kod,
                "ham_deger": ham,
                "norm_deger": None,
                "son_deger": son,
                "durum": a["durum"],
                "guven_puani": None,
                "inceleme_karari": karar,
                "inceleme_gerekcesi": a.get("inceleme_gerekcesi"),
                "duzelten_kullanici": None,
                "duzeltme_zamani_utc": None,
                "kaynak_goruntu": kaynak_ref,
                "kirpim_referansi": kirpim_ref,
            })
        elif kod in el_harita:
            a = el_harita[kod]
            karar = a["inceleme_karari"]
            son = a.get("deger") if karar == KABUL else None
            satirlar.append({
                "form_id": form_id,
                "sablon_surumu": sablon_surumu,
                "sayfa_no": a.get("sayfa_no") or _sayfa_no_varsayilan(kod, sablon.sayfa1_soru),
                "bolum": a["bolum"],
                "alan_kodu": kod,
                "ham_deger": a.get("ham_deger"),
                "norm_deger": a.get("norm_deger"),
                "son_deger": son,
                "durum": a["durum"],
                "guven_puani": a.get("guven_puani"),
                "inceleme_karari": karar,
                "inceleme_gerekcesi": a.get("inceleme_gerekcesi"),
                "duzelten_kullanici": None,
                "duzeltme_zamani_utc": None,
                "kaynak_goruntu": kaynak_ref,
                "kirpim_referansi": _kirpim_ref(a),
                **({"supheli_kelimeler": a["supheli_kelimeler"]} if a.get("supheli_kelimeler") else {}),
            })

    sayfa_sira_hatasi = bool(
        olcek_sonuc.get("sayfa_sira_hatasi") or el_sonuc.get("sayfa_sira_hatasi")
    )
    eksik_sayfalar = sorted(
        set(olcek_sonuc.get("eksik_sayfalar", [])) | set(el_sonuc.get("eksik_sayfalar", []))
    )

    return {
        "form_id": form_id,
        "girdi": kaynak_ref,
        "sablon_surumu": sablon_surumu,
        "motor": el_sonuc.get("motor"),
        "birlesik_form_sayisi": 1,
        "sayfa_sira_hatasi": sayfa_sira_hatasi,
        "eksik_sayfalar": eksik_sayfalar,
        "notlar": notlar,
        "katman_a": satirlar,
    }


def _bolum_belirle(soru_turu: str) -> str:
    if soru_turu in {"olcek", "tek_secim", "evet_hayir", "coklu_secim"}:
        return "olcek"
    if soru_turu in {"kisa_yazi", "kutucuklu_sayi"}:
        return "ust_bilgi"
    if soru_turu == "acik_uclu":
        return "acik_uclu"
    return soru_turu


def sozlesme_form_oku(
    pdf: str | Path,
    sozlesme: sozlesme_okuyucu.Sozlesme,
    form_id: str,
    sayfa_gruplamasi: str | None = None,
    kirpim_klasoru: str | Path | None = None,
    motor: MetinMotoru | None = None,
    sozlukler: dict[str, list[str]] | None = None,
    pdf_kilidi=None,
    okuma_sonucu: dict | None = None,
) -> dict:
    """Bir anket PDF'ini `geometri.json` sözleşmesi ve sözleşme okuyucusu ile okuyup Katman A üret.

    `okuma_sonucu` verilirse sözleşme okuyucusu yeniden çalıştırılmaz; ör. `toplu_oku`'nun nüsha
    numarasına göre ayırdığı bir form (`hizali_sayfalari_ekle=True` ile) doğrudan Katman A'ya
    çevrilir (#106). `pdf` bu durumda yalnız kaynak adı için kullanılır.
    """
    if okuma_sonucu is not None:
        sonuc = okuma_sonucu
    else:
        with (pdf_kilidi if pdf_kilidi is not None else nullcontext()):
            sonuc = sozlesme_okuyucu.oku(
                pdf,
                sozlesme,
                sayfa_gruplamasi=sayfa_gruplamasi,
                hizali_sayfalari_ekle=True,
            )
    sablon_surumu = str(sozlesme.geometri.get("sablon_surumu") or "sozlesme")
    kaynak_ref = Path(pdf).name
    notlar = [f"sozlesme: {n}" for n in sonuc.get("notlar", [])]
    motor_etiketi = f"sozlesme+{motor.ad}" if motor is not None else "sozlesme"

    if sonuc.get("birlesik_form_sayisi", 0) == 0:
        gerekce = sonuc.get("inceleme_gerekcesi") or "belirsiz_eslesme"
        form_satiri = {
            "form_id": form_id,
            "sablon_surumu": sablon_surumu,
            "sayfa_no": None,
            "bolum": "form",
            "alan_kodu": "FORM_ESLESME",
            "ham_deger": None,
            "norm_deger": None,
            "son_deger": None,
            "durum": "belirsiz",
            "guven_puani": None,
            "inceleme_karari": "insan incelemesi gerekli",
            "inceleme_gerekcesi": gerekce,
            "duzelten_kullanici": None,
            "duzeltme_zamani_utc": None,
            "kaynak_goruntu": kaynak_ref,
            "kirpim_referansi": None,
        }
        return {
            "form_id": form_id,
            "girdi": kaynak_ref,
            "sablon_surumu": sablon_surumu,
            "motor": motor_etiketi,
            "birlesik_form_sayisi": 0,
            "sayfa_sira_hatasi": False,
            "eksik_sayfalar": [],
            "inceleme_karari": "insan incelemesi gerekli",
            "inceleme_gerekcesi": gerekce,
            "notlar": notlar,
            "katman_a": [form_satiri],
        }

    alan_meta = sozlesme_alan_haritasi(sozlesme.geometri)
    okunan_harita = {a["alan_kodu"]: a for a in sonuc.get("alanlar", [])}
    hizali_sayfalar = sonuc.get("hizali_sayfalar") or {}
    eksik_sayfalar = sorted(set(sonuc.get("eksik_sayfalar", [])))
    eksik_sayfa_kumesi = set(eksik_sayfalar)

    el_harita: dict[str, dict] = {}
    if motor is not None:
        el_sonuc = elyazisi_okuyucu.oku_sozlesme(
            pdf,
            sozlesme,
            motor=motor,
            sayfa_gruplamasi="doğrulanmış",
            sozlukler=sozlukler,
            kirpim_klasoru=None,
            hizali_sayfalar=hizali_sayfalar,
        )
        notlar.extend(f"elyazisi: {n}" for n in el_sonuc.get("notlar", []))
        el_harita = {a["alan_kodu"]: a for a in el_sonuc.get("alanlar", [])}

    sirali_kodlar = list(alan_meta.keys()) + [
        kod for kod in okunan_harita if kod not in alan_meta
    ]

    kirpim_adaylari: set[str] = set()
    for kod in sirali_kodlar:
        meta = alan_meta.get(kod, {})
        sayfa_no = meta.get("sayfa")
        if sayfa_no not in hizali_sayfalar:
            continue
        kaynak_kayit = okunan_harita.get(kod) or el_harita.get(kod)
        if kaynak_kayit is not None:
            if (
                kaynak_kayit.get("inceleme_karari") != KABUL
                and kaynak_kayit.get("durum") != "görüntü eksik"
                and kaynak_kayit.get("inceleme_gerekcesi") != "eksik_sayfa"
            ):
                kirpim_adaylari.add(kod)
        elif sayfa_no not in eksik_sayfa_kumesi:
            kirpim_adaylari.add(kod)

    kirpimlar: dict[str, str] = {}
    if kirpim_klasoru is not None and kirpim_adaylari:
        kirpimlar = sozlesme_alan_kirpimlari_uret(
            hizali_sayfalar,
            sozlesme.geometri,
            kirpim_klasoru=kirpim_klasoru,
            form_id=form_id,
            alan_kodlari=kirpim_adaylari,
        )

    satirlar: list[dict] = []
    for kod in sirali_kodlar:
        meta = alan_meta.get(kod, {})
        sayfa_no = meta.get("sayfa")
        tur = str(meta.get("soru_turu") or (okunan_harita.get(kod, {}).get("tur") or "olcek"))
        bolum = _bolum_belirle(tur)

        supheli = []
        if kod in okunan_harita:
            a = okunan_harita[kod]
            karar = a["inceleme_karari"]
            ham = a.get("deger")
            norm = None
            son = ham if karar == KABUL else None
            gerekce = a.get("inceleme_gerekcesi")
            durum = "görüntü eksik" if gerekce == "eksik_sayfa" else a["durum"]
            guven = None
        elif kod in el_harita:
            a = el_harita[kod]
            karar = a["inceleme_karari"]
            ham = a.get("ham_deger")
            norm = a.get("norm_deger")
            son = a.get("deger") if karar == KABUL else None
            gerekce = a.get("inceleme_gerekcesi")
            durum = "görüntü eksik" if gerekce == "eksik_sayfa" else a["durum"]
            guven = a.get("guven_puani")
            supheli = a.get("supheli_kelimeler")
        else:
            karar = "insan incelemesi gerekli"
            ham = None
            norm = None
            son = None
            guven = None
            if sayfa_no in eksik_sayfa_kumesi:
                durum = "görüntü eksik"
                gerekce = "eksik_sayfa"
            else:
                durum = "belirsiz"
                gerekce = "otomatik_okuyucu_yok"

        satirlar.append({
            "form_id": form_id,
            "sablon_surumu": sablon_surumu,
            "sayfa_no": sayfa_no,
            "bolum": bolum,
            "alan_kodu": kod,
            "ham_deger": ham,
            "norm_deger": norm,
            "son_deger": son,
            "durum": durum,
            "guven_puani": guven,
            "inceleme_karari": karar,
            "inceleme_gerekcesi": gerekce,
            "duzelten_kullanici": None,
            "duzeltme_zamani_utc": None,
            "kaynak_goruntu": kaynak_ref,
            "kirpim_referansi": kirpimlar.get(kod),
            **({"supheli_kelimeler": supheli} if supheli else {}),
        })

    return {
        "form_id": form_id,
        "girdi": kaynak_ref,
        "sablon_surumu": sablon_surumu,
        "motor": motor_etiketi,
        "birlesik_form_sayisi": 1,
        "sayfa_sira_hatasi": bool(sonuc.get("sayfa_sira_hatasi")),
        "eksik_sayfalar": eksik_sayfalar,
        "notlar": notlar,
        "katman_a": satirlar,
    }


def _katman_b_alan_sirasi(form_sonuclari: list[dict]) -> list[str]:
    gozlenen: list[str] = []
    gorulen: set[str] = set()
    for form in form_sonuclari:
        for s in form.get("katman_a", []):
            kod = s.get("alan_kodu")
            if not kod or kod == "FORM_ESLESME" or s.get("bolum") == "form":
                continue
            if kod not in gorulen:
                gorulen.add(kod)
                gozlenen.append(kod)
    if not gozlenen or gorulen.issubset(set(TUM_ALAN_SIRASI)):
        return list(TUM_ALAN_SIRASI)
    return gozlenen


def katman_a_satirlari(form_sonuclari: list[dict]) -> list[dict]:
    """Birden çok form sonucundan tüm Katman A satırlarını düz liste olarak topla."""
    return [satir for form in form_sonuclari for satir in form.get("katman_a", [])]


def katman_b_satiri(
    form_sonucu: dict,
    alan_sirasi: tuple[str, ...] | list[str] | None = None,
) -> dict:
    """Bir form sonucundan #17 Katman B (form bazlı geniş analiz satırı) üret."""
    satir: dict = {
        "form_id": form_sonucu["form_id"],
        "sablon_surumu": form_sonucu["sablon_surumu"],
        "birlesik_form_sayisi": form_sonucu.get("birlesik_form_sayisi", 0),
    }
    kullanilacak_alanlar = (
        list(alan_sirasi)
        if alan_sirasi is not None
        else _katman_b_alan_sirasi([form_sonucu])
    )
    alan_haritasi = {s["alan_kodu"]: s for s in form_sonucu.get("katman_a", [])}
    for kod in kullanilacak_alanlar:
        kayit = alan_haritasi.get(kod)
        satir[kod] = kayit["son_deger"] if (kayit and kayit["inceleme_karari"] == KABUL) else None

    satir["otomatik_kabul_sayisi"] = sum(
        1 for s in form_sonucu.get("katman_a", [])
        if s["bolum"] != "form" and s["inceleme_karari"] == KABUL
    )
    satir["inceleme_sayisi"] = sum(
        1 for s in form_sonucu.get("katman_a", []) if s["inceleme_karari"] != KABUL
    )
    satir["eksik_alan_sayisi"] = sum(
        1 for s in form_sonucu.get("katman_a", []) if s["durum"] == "görüntü eksik"
    )
    satir["sayfa_sira_hatasi"] = bool(form_sonucu.get("sayfa_sira_hatasi"))
    satir["kaynak_girdi"] = form_sonucu["girdi"]
    return satir


def _oncelik(satir: dict) -> int:
    """#18 inceleme önceliği: 1=sayfa/form, 2=ölçek, 3=kısa alan, 4=açık uçlu."""
    if satir["bolum"] == "form" or satir.get("inceleme_gerekcesi") in ONCELIK_1_GEREKCELERI:
        return 1
    if satir["bolum"] == "olcek":
        return 2
    if satir["bolum"] == "ust_bilgi":
        return 3
    return 4


def inceleme_kuyrugu(satirlar: list[dict]) -> list[dict]:
    """Katman A satırlarından #18 4 aşamalı öncelikli insan incelemesi kuyruğu üret."""
    kuyruk = []
    for s in satirlar:
        if s["inceleme_karari"] == KABUL:
            continue
        kopya = {"oncelik": _oncelik(s)}
        kopya.update(s)
        kuyruk.append(kopya)
    kuyruk.sort(key=lambda r: (r["oncelik"], r["form_id"], r["alan_kodu"]))
    return kuyruk


def _csv_yaz(yol: str, sutunlar: tuple[str, ...] | list[str], satirlar: list[dict]) -> None:
    with open(yol, "w", encoding="utf-8-sig", newline="") as f:
        yazici = csv.DictWriter(f, fieldnames=sutunlar, extrasaction="ignore")
        yazici.writeheader()
        for s in satirlar:
            yazici.writerow({k: ("" if s.get(k) is None else s.get(k)) for k in sutunlar})


def disa_aktar(form_sonuclari: list[dict], cikti_klasoru: str) -> dict[str, str]:
    """Katman A (CSV + JSONL), Katman B (CSV) ve İnceleme Kuyruğu (CSV) dosyalarını yaz."""
    os.makedirs(cikti_klasoru, exist_ok=True)
    katman_a = katman_a_satirlari(form_sonuclari)
    alan_sirasi = _katman_b_alan_sirasi(form_sonuclari)
    katman_b = [katman_b_satiri(f, alan_sirasi=alan_sirasi) for f in form_sonuclari]
    kuyruk = inceleme_kuyrugu(katman_a)

    katman_b_sutunlari = (
        ["form_id", "sablon_surumu", "birlesik_form_sayisi"]
        + alan_sirasi
        + ["otomatik_kabul_sayisi", "inceleme_sayisi", "eksik_alan_sayisi",
           "sayfa_sira_hatasi", "kaynak_girdi"]
    )

    yollar = {
        "katman_a_csv": os.path.join(cikti_klasoru, "katman_a.csv"),
        "katman_a_jsonl": os.path.join(cikti_klasoru, "katman_a.jsonl"),
        "katman_b_csv": os.path.join(cikti_klasoru, "katman_b.csv"),
        "inceleme_kuyrugu_csv": os.path.join(cikti_klasoru, "inceleme_kuyrugu.csv"),
    }
    _csv_yaz(yollar["katman_a_csv"], KATMAN_A_SUTUNLARI, katman_a)
    with open(yollar["katman_a_jsonl"], "w", encoding="utf-8") as f:
        for s in katman_a:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    _csv_yaz(yollar["katman_b_csv"], katman_b_sutunlari, katman_b)
    _csv_yaz(yollar["inceleme_kuyrugu_csv"], INCELEME_KUYRUGU_SUTUNLARI, kuyruk)
    return yollar
