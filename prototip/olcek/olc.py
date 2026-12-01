"""Ölçek okuyucusunu sentetik pilot örnekleriyle ölç.

Kullanım:
    python -m prototip.olcek.olc docs/arastirma/pilot-ornekleri [--json sonuc.json]

Her senaryo için okuyucunun çıktısını beklenen.json ile karşılaştırır ve
#4'teki ölçütlere göre bir Markdown rapor yazdırır.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import sys
import tempfile

import cv2
import numpy as np

from . import fotograf_uret, hizalama, okuyucu, sablon_hazirla, soru_metni

KABUL = "otomatik kabul"

# Soru metni doğrulayıcısı main() içinde bir kez kurulur; _oku çağrılarında kullanılır.
_metin_dogrulayici = None


def _oku(*args, **kwargs):
    return okuyucu.oku(*args, metin_dogrulayici=_metin_dogrulayici, **kwargs)


def _ref_olcek(referans: dict) -> dict:
    return {k: v for k, v in referans.items() if k.startswith("OLCEK_")}


OCR_KAYBI_SINIRI = 2  # sentetik regresyon ölçütü: fotoğrafta yalnız OCR yüzünden incelemeye giden satır
                      # sayısının form başına sınırı. Gerçek fotoğraflar için hedef değildir.


def senaryo_degerlendir(senaryo: dict, cikti: dict, referans: dict, serbest_gerekceler=()) -> dict:
    """Bir senaryonun sonucunu beklentiyle karşılaştır.

    serbest_gerekceler: Bu gerekçelerle incelemeye giden alanlar zorunlu otomatik kabul kontrolünden
    muaftır (yanlış otomatik kabul kontrolü yine geçerlidir). Fotoğraf senaryolarında yalnızca
    "soru_metni_dogrulanamadi" için kullanılır; sayısı ayrıca sınırlanır."""
    b = senaryo["beklenen"]
    ref = _ref_olcek(referans)
    kayitlar_listesi = cikti.get("alanlar", [])
    alanlar = {a["alan_kodu"]: a for a in kayitlar_listesi}
    kontroller: list[tuple[str, bool, str]] = []

    def kontrol(ad, basarili, ayrinti=""):
        kontroller.append((ad, bool(basarili), ayrinti))

    if "birlesik_form_sayisi" in b:
        kontrol("birleşik form sayısı", cikti.get("birlesik_form_sayisi") == b["birlesik_form_sayisi"],
                f"beklenen {b['birlesik_form_sayisi']}, bulunan {cikti.get('birlesik_form_sayisi')}")
    if b.get("birlesik_form_sayisi") == 0:
        kontrol("form incelemeye gidiyor", cikti.get("inceleme_karari") == b.get("inceleme_karari"),
                f"gerekçe {cikti.get('inceleme_gerekcesi')}")
        otomatik = [a for a in alanlar.values() if a["inceleme_karari"] == KABUL]
        kontrol("otomatik kabul yok", not otomatik, f"{len(otomatik)} alan otomatik kabul edildi")
        return {"kontroller": kontroller, "otomatik_kabul": 0, "otomatik_kabul_hatasi": 0,
                "inceleme": "tüm form"}

    if b.get("sayfa_sira_hatasi"):
        kontrol("sayfa sıra hatası yakalandı", cikti.get("sayfa_sira_hatasi") is True)

    eksik = set(b.get("görüntü_eksik_alanlar", []))
    for kod in sorted(k for k in eksik if k.startswith("OLCEK_")):
        a = alanlar.get(kod, {})
        if a.get("durum") != "görüntü eksik":
            kontrol(f"{kod} görüntü eksik", False, f"bulunan {a.get('durum')}")
    if eksik:
        olcek_eksik = [k for k in eksik if k.startswith("OLCEK_")]
        kontrol("eksik sayfa alanları görüntü eksik",
                all(alanlar.get(k, {}).get("durum") == "görüntü eksik" for k in olcek_eksik),
                f"{len(olcek_eksik)} ölçek alanı")

    for kod in b.get("incelemeye_gidecek_alanlar", []):
        a = alanlar.get(kod)
        kontrol(f"{kod} incelemeye gidiyor", a and a["inceleme_karari"] != KABUL,
                f"bulunan {a and a['durum']}, {a and a.get('inceleme_gerekcesi')}")

    for kod in b.get("dogru_eslesmesi_beklenen_alanlar", []):
        a = alanlar.get(kod)
        r = ref.get(kod, {})
        kontrol(f"{kod} doğru ve otomatik kabul",
                a and a["inceleme_karari"] == KABUL and a["deger"] == r.get("deger"),
                f"beklenen {r.get('deger')}, bulunan {a and a['deger']}")

    for kod in b.get("dogru_okunursa_kabul_edilebilir_alanlar", []):
        a = alanlar.get(kod)
        r = ref.get(kod, {})
        uygun = a and (a["inceleme_karari"] != KABUL or a["deger"] == r.get("deger"))
        kontrol(f"{kod} doğru ya da incelemede", uygun,
                f"{a and a['inceleme_karari']}, değer {a and a['deger']}")

    if "bolunen_alan" in b:
        kod = b["bolunen_alan"]
        kayitlar = [a for a in cikti.get("alanlar", []) if a["alan_kodu"] == kod]
        kontrol(f"{kod} tek kayıt", len(kayitlar) == b.get("bolunen_alan_kayit_sayisi", 1),
                f"{len(kayitlar)} kayıt")
        if kayitlar:
            kontrol(f"{kod} doğru değer", kayitlar[0]["deger"] == ref.get(kod, {}).get("deger"),
                    f"beklenen {ref.get(kod, {}).get('deger')}, bulunan {kayitlar[0]['deger']}")

    # Genel ölçütler: otomatik kabul edilen alanlarda hata (yanlış değer ya da yanlış soru).
    otomatik = [a for a in alanlar.values() if a["inceleme_karari"] == KABUL]
    hatali = [a["alan_kodu"] for a in otomatik
              if a["alan_kodu"] in ref and (a["deger"] != ref[a["alan_kodu"]]["deger"]
                                            or a["durum"] != ref[a["alan_kodu"]]["durum"])]
    beklenen_hata = (b.get("yanlis_soru_eslesmesi_sayisi") if "yanlis_soru_eslesmesi_sayisi" in b else 0)
    kontrol("otomatik kabullerde hata yok", len(hatali) == beklenen_hata,
            f"hatalı: {', '.join(hatali) or 'yok'}")

    # Soru metni: hizalamanın atadığı soruyla çelişen satır olmamalı.
    if cikti.get("soru_metni"):
        m = cikti["soru_metni"]
        kontrol("soru metni çelişkisi yok", m["çelişki"] == 0,
                f"doğrulanan {m['doğrulandı']}, çelişki {m['çelişki']}, doğrulanamayan {m['doğrulanamadı']}")

    # Kimlik kümesi: her ölçek alanı tam bir kez, başka kod yok.
    beklenen_kodlar = {okuyucu.alan_kodu(i) for i in range(okuyucu.SORU_SAYISI)}
    kodlar = [a["alan_kodu"] for a in kayitlar_listesi]
    fazla = sorted(set(kodlar) - beklenen_kodlar)
    eksik_kod = sorted(beklenen_kodlar - set(kodlar))
    tekrar = sorted({k for k in kodlar if kodlar.count(k) > 1})
    kontrol("26 ölçek alanı birer kez kayıtlı", not (fazla or eksik_kod or tekrar),
            f"eksik: {eksik_kod or 'yok'}, fazla: {fazla or 'yok'}, tekrar: {tekrar or 'yok'}")

    # Zorunlu doğru okuma: inceleme, görüntü eksik veya esnek listede olmayan her referans alanı
    # doğru değer ve durumla otomatik kabul edilmeli. Hiç okumayan çıktı burada başarısız olur.
    serbest = (set(b.get("incelemeye_gidecek_alanlar", [])) | eksik
               | set(b.get("dogru_okunursa_kabul_edilebilir_alanlar", []))
               | {k for k, a in alanlar.items() if a.get("inceleme_gerekcesi") in serbest_gerekceler})
    zorunlu = sorted(k for k in ref if k not in serbest)
    yanlis = [k for k in zorunlu
              if not (alanlar.get(k, {}).get("inceleme_karari") == KABUL
                      and alanlar[k]["deger"] == ref[k]["deger"]
                      and alanlar[k]["durum"] == ref[k]["durum"])]
    kontrol(f"beklenen alanlar doğru okundu ve otomatik kabul edildi ({len(zorunlu) - len(yanlis)}/{len(zorunlu)})",
            not yanlis, f"sorunlu: {', '.join(yanlis) or 'yok'}")

    return {"kontroller": kontroller, "otomatik_kabul": len(otomatik),
            "otomatik_kabul_hatasi": len(hatali),
            "inceleme": sum(1 for a in alanlar.values() if a["inceleme_karari"] != KABUL)}


HIZALAMA_HATA_SINIRI = okuyucu.HUCRE_PAYI / 2  # piksel; hücre kenar payının yarısı

# Fotoğrafı çekilecek senaryolar. bolunen-satir.pdf, Word–PDF dönüşümünün farklı sayfa düzenidir;
# basılı formun fotoğrafı bu düzende olmadığı için hizalama ölçümüne alınmaz.
FOTOGRAF_DISI = {"bolunen-satir.pdf"}


def _hizalama_hatasi(H: list | None, M: np.ndarray, sayfa: np.ndarray) -> float | None:
    """Gerçek dönüşüm (sayfa -> fotoğraf) ile bulunan homografinin (fotoğraf -> şablon)
    bileşkesinin, sayfanın basılı bölgesindeki ızgarada en büyük kayması (piksel).
    Basılı bölge dışındaki boş kenarlar okunmadığı için ölçülmez."""
    if H is None:
        return None
    ys, xs = np.where(sayfa < 200)
    ys, xs = np.mgrid[ys.min():ys.max() + 1:25, xs.min():xs.max() + 1:25]
    p = np.float32(np.stack([xs.ravel(), ys.ravel()], 1)).reshape(-1, 1, 2)
    q = cv2.perspectiveTransform(cv2.perspectiveTransform(p, M), np.array(H, np.float64))
    return float(np.abs(q - p).max())


def _fotograflari_yaz(pdf: str, profil, tohum: int, klasor: str, ad: str):
    yollar, donusumler = [], []
    sayfalar = okuyucu.pdf_sayfalari(pdf)
    for i, sayfa in enumerate(sayfalar):
        f = fotograf_uret.fotografla(sayfa, profil, tohum + i)
        yol = os.path.join(klasor, f"{ad}-{i + 1}.jpg")
        cv2.imencode(".jpg", f.goruntu)[1].tofile(yol)
        yollar.append(yol)
        donusumler.append(f.donusum)
    return yollar, donusumler, sayfalar


def fotograf_olcumu(klasor: str, beklenen: dict, sablon, hizalayici, gecici: str) -> list[dict]:
    """Pilot PDF'lerinin sentetik fotoğraflarını hizalayıp aynı beklentilerle değerlendir."""
    formlar = beklenen["referans_formlar"]
    sonuclar = []
    for p_no, (p_ad, profil) in enumerate(fotograf_uret.PROFILLER.items()):
        for s_no, senaryo in enumerate(beklenen["senaryolar"]):
            if senaryo["girdi"] in FOTOGRAF_DISI:
                continue
            yollar, donusumler, sayfalar = _fotograflari_yaz(
                os.path.join(klasor, senaryo["girdi"]), profil, 1000 * p_no + 10 * s_no, gecici,
                f"p{p_no}-s{s_no}")
            gruplama = senaryo.get("girdi_baglami", {}).get("sayfa_gruplamasi")
            cikti = _oku(yollar, sablon, gruplama, hizalayici)
            referans = formlar[senaryo["beklenen"].get("referans", "PILOT-A")]
            d = senaryo_degerlendir(senaryo, cikti, referans, ("soru_metni_dogrulanamadi",))
            ocr_kaybi = sorted(a["alan_kodu"] for a in cikti.get("alanlar", [])
                               if a.get("inceleme_gerekcesi") == "soru_metni_dogrulanamadi")
            d["kontroller"].append((f"yalnız OCR yüzünden incelemeye giden satır ≤ {OCR_KAYBI_SINIRI} (sentetik regresyon ölçütü)",
                                    len(ocr_kaybi) <= OCR_KAYBI_SINIRI, f"{', '.join(ocr_kaybi) or 'yok'}"))
            hatalar = [_hizalama_hatasi(h.get("homografi"), M, sp)
                       for h, M, sp in zip(cikti.get("hizalama", []), donusumler, sayfalar)]
            en = max((x for x in hatalar if x is not None), default=None)
            d["kontroller"].append((
                f"hizalama hatası ≤ {HIZALAMA_HATA_SINIRI:g} px",
                None not in hatalar and en <= HIZALAMA_HATA_SINIRI,
                "sayfa başına " + ", ".join("hizalanamadı" if x is None else f"{x:.1f}" for x in hatalar)))
            sonuclar.append({"girdi": f"fotoğraf ({p_ad}): {senaryo['girdi']}", "cikti": cikti,
                             "degerlendirme": d, "ozet": True})
    return sonuclar


def _okuma_ozeti(c: dict, ref: dict) -> tuple[int, list[str]]:
    """Otomatik kabul sayısı ve referanstan farklı otomatik kabul edilen alanlar."""
    alanlar = c.get("alanlar", [])
    hatali = [a["alan_kodu"] for a in alanlar if a["inceleme_karari"] == KABUL
              and (a["deger"], a["durum"]) != (ref[a["alan_kodu"]]["deger"], ref[a["alan_kodu"]]["durum"])]
    return sum(1 for a in alanlar if a["inceleme_karari"] == KABUL), hatali


def fotograf_negatifleri(klasor: str, beklenen: dict, sablon, hizalayici, gecici: str) -> dict:
    """Sınır durumları: kenarsız ve kenar payı kırpılmış sayfa okunmalı; basılı alanı kırpılmış ve
    formsuz sayfa okunmamalı; kıvrık kâğıtta yanlış otomatik kabul olmamalı, güçlü kıvrım yakalanmalı."""
    temiz = os.path.join(klasor, "temiz.pdf")
    ref = _ref_olcek(beklenen["referans_formlar"]["PILOT-A"])
    kontroller = []

    # Şablonun kendi sayfaları, hiç kenar payı olmadan (tam kadraj). PR #48 incelemesindeki regresyon.
    yollar = []
    for i, g in enumerate(okuyucu.pdf_sayfalari(temiz)):
        yollar.append(os.path.join(gecici, f"kenarsiz-{i + 1}.png"))
        cv2.imwrite(yollar[-1], g)
    c = _oku(yollar, sablon, "doğrulanmış", hizalayici)
    otomatik, hatali = _okuma_ozeti(c, ref)
    kontroller.append(("kenarsız (tam kadraj) sayfalar hizalandı ve okundu",
                       c.get("birlesik_form_sayisi") == 1 and otomatik == 25 and not hatali,
                       f"gerekçe {c.get('inceleme_gerekcesi')}, otomatik kabul {otomatik}/26, hatalı: {hatali or 'yok'}"))

    yollar, _, _ = _fotograflari_yaz(temiz, fotograf_uret.KENARI_KIRPILMIS, 7000, gecici, "kenari-kirpilmis")
    c = _oku(yollar, sablon, "doğrulanmış", hizalayici)
    otomatik, hatali = _okuma_ozeti(c, ref)
    kontroller.append(("yalnız boş kenar payı kırpılmış sayfalar okundu",
                       c.get("birlesik_form_sayisi") == 1 and otomatik == 25 and not hatali,
                       f"gerekçe {c.get('inceleme_gerekcesi')}, otomatik kabul {otomatik}/26, hatalı: {hatali or 'yok'}"))

    yollar, _, _ = _fotograflari_yaz(temiz, fotograf_uret.ICERIGI_KIRPILMIS, 7050, gecici, "icerigi-kirpilmis")
    c = _oku(yollar, sablon, "doğrulanmış", hizalayici)
    kontroller.append(("basılı tablosu kırpılmış sayfalar okunmadı",
                       c.get("birlesik_form_sayisi") == 0 and c.get("inceleme_gerekcesi") == "sayfa_kismen_gorunur",
                       f"gerekçe {c.get('inceleme_gerekcesi')}"))

    yol = os.path.join(gecici, "bos-kagit.jpg")
    cv2.imencode(".jpg", fotograf_uret.bos_kagit(7100))[1].tofile(yol)
    c = _oku(yol, sablon, "doğrulanmış", hizalayici)
    kontroller.append(("formsuz kâğıt fotoğrafı reddedildi",
                       c.get("birlesik_form_sayisi") == 0 and not c.get("alanlar"),
                       f"gerekçe {c.get('inceleme_gerekcesi')}"))

    for p_no, (p_ad, profil) in enumerate(fotograf_uret.KIVRIK.items()):
        guclu = profil.kivrim >= 8
        for tohum in range(7200 + 100 * p_no, 7205 + 100 * p_no):
            yollar, _, _ = _fotograflari_yaz(temiz, profil, tohum, gecici, f"kivrik-{tohum}")
            c = _oku(yollar, sablon, "doğrulanmış", hizalayici)
            alanlar = c.get("alanlar", [])
            hatali = [a["alan_kodu"] for a in alanlar if a["inceleme_karari"] == KABUL
                      and (a["deger"], a["durum"]) != (ref[a["alan_kodu"]]["deger"], ref[a["alan_kodu"]]["durum"])]
            otomatik = sum(1 for a in alanlar if a["inceleme_karari"] == KABUL)
            yakalandi = c.get("birlesik_form_sayisi") == 0 or any(
                a.get("inceleme_gerekcesi") in ("sayfa_bukuk", "yerlesim_belirsiz") for a in alanlar)
            ad = f"{p_ad}, tohum {tohum}: yanlış otomatik kabul yok" + (" ve bozulma yakalandı" if guclu else "")
            kontroller.append((ad, not hatali and (yakalandi or not guclu),
                               f"otomatik kabul {otomatik}/26, hatalı: {', '.join(hatali) or 'yok'}; "
                               f"çizgi sapması {c.get('cizgi_sapmasi')}; form gerekçesi {c.get('inceleme_gerekcesi')}"))
    return {"girdi": "fotoğraf: kenarsız, kırpılmış, formsuz ve kıvrık kâğıt", "cikti": {"notlar": []},
            "degerlendirme": {"kontroller": kontroller, "otomatik_kabul": "-", "otomatik_kabul_hatasi": 0,
                              "inceleme": "-"}}


def satir_degisimi(klasor: str, beklenen: dict, sablon, gecici: str) -> dict:
    """Aynı yükseklikteki iki soru satırı (1 ve 4) işaretleriyle yer değiştirmiş bir baskı.

    Satır yükseklikleri değişmediği için hizalama bunu göremez; yanlış otomatik kabulü yalnızca
    soru metni doğrulaması önleyebilir."""
    ref = _ref_olcek(beklenen["referans_formlar"]["PILOT-A"])
    sayfalar = okuyucu.pdf_sayfalari(os.path.join(klasor, "temiz.pdf"))
    yapi = okuyucu.sayfa_yapisi(0, sayfalar[0])
    (a0, a1), (b0, b1) = yapi.satirlar[0], yapi.satirlar[3]
    sayfa = sayfalar[0].copy()
    sayfa[a0 + 2:a1 - 1, 140:1180] = sayfalar[0][b0 + 2:b1 - 1, 140:1180]
    sayfa[b0 + 2:b1 - 1, 140:1180] = sayfalar[0][a0 + 2:a1 - 1, 140:1180]
    yollar = [os.path.join(gecici, "degisim-1.png"), os.path.join(gecici, "degisim-2.png")]
    cv2.imwrite(yollar[0], sayfa)
    cv2.imwrite(yollar[1], sayfalar[1])
    c = _oku(yollar, sablon, "doğrulanmış")
    alanlar = {a["alan_kodu"]: a for a in c.get("alanlar", [])}
    hatali = [k for k, a in alanlar.items() if a["inceleme_karari"] == KABUL
              and (a["deger"], a["durum"]) != (ref[k]["deger"], ref[k]["durum"])]
    kontroller = [
        ("eşit yükseklikteki satırlar aynı boyda", a1 - a0 == b1 - b0, f"{a1 - a0} ve {b1 - b0} piksel"),
        ("OLCEK_01 ve OLCEK_04 incelemeye gidiyor",
         all(alanlar.get(k, {}).get("inceleme_karari") not in (None, KABUL) for k in ("OLCEK_01", "OLCEK_04")),
         ", ".join(f"{k}: {alanlar.get(k, {}).get('inceleme_gerekcesi')}" for k in ("OLCEK_01", "OLCEK_04"))),
        ("otomatik kabullerde hata yok", not hatali, f"hatalı: {', '.join(hatali) or 'yok'}"),
    ]
    if _metin_dogrulayici is not None:
        kontroller.append(("soru metni çelişkisi yakalandı", (c.get("soru_metni") or {}).get("çelişki", 0) > 0,
                           str(c.get("soru_metni"))))
    otomatik = sum(1 for a in alanlar.values() if a["inceleme_karari"] == KABUL)
    return {"girdi": "satır değişimi (1 ↔ 4, programatik)", "cikti": c,
            "degerlendirme": {"kontroller": kontroller, "otomatik_kabul": otomatik,
                              "otomatik_kabul_hatasi": len(hatali),
                              "inceleme": sum(1 for a in alanlar.values() if a["inceleme_karari"] != KABUL)}}


def _metin_ozeti(cikti: dict) -> str:
    m = cikti.get("soru_metni")
    return f"{m['doğrulandı']} / {m['çelişki']} / {m['doğrulanamadı']}" if m else "-"


YERLESIM_GEREKCELERI = {"satir_siniri_dogrulanamadi", "yerlesim_belirsiz", "sayfa_bukuk", "eksik_sayfa",
                        "soru_metni_celiskisi"}


def _sablonla_oku(sayfalar: list, sablon_fotolari: list, koseler, ref: dict, gecici: str, etiket: str):
    """Fotoğraflardan şablon hazırla; aynı baskının açılı ve gölgeli fotoğraflarını bu şablonla oku.

    Dönen: (yollar ya da hata metni, geometri, [(profil, otomatik kabul, hatalı, yerleşim kaynaklı inceleme)])."""
    try:
        duz, geo, yollar = sablon_hazirla.sablon_hazirla(sablon_fotolari, koseler)
    except ValueError as e:
        return str(e), None, []
    dosyalar = []
    for i, g in enumerate(duz):
        dosyalar.append(os.path.join(gecici, f"{etiket}-sablon-{i + 1}.png"))
        cv2.imwrite(dosyalar[-1], g)
    sablon = okuyucu.sablon_yukle(dosyalar)
    hizalayici = hizalama.Hizalayici(sablon)
    sonuc = []
    for p_no, p_ad in enumerate(("açılı", "gölgeli")):
        yollar_ = []
        for i, g in enumerate(sayfalar):
            yollar_.append(os.path.join(gecici, f"{etiket}-{p_no}-{i + 1}.jpg"))
            foto = fotograf_uret.fotografla(g, fotograf_uret.PROFILLER[p_ad], 8400 + 10 * p_no + i)
            cv2.imencode(".jpg", foto.goruntu)[1].tofile(yollar_[-1])
        c = _oku(yollar_, sablon, "doğrulanmış", hizalayici)
        otomatik, hatali = _okuma_ozeti(c, ref)
        yerlesim = sorted(a["alan_kodu"] for a in c.get("alanlar", [])
                          if a.get("inceleme_gerekcesi") in YERLESIM_GEREKCELERI)
        if c.get("birlesik_form_sayisi") != 1:
            yerlesim = [f"form okunmadı: {c.get('inceleme_gerekcesi')}"]
        sonuc.append((p_ad, otomatik, hatali, yerlesim))
    return yollar, geo, sonuc


def sablon_hazirlama_olcumu(klasor: str, beklenen: dict, gecici: str) -> dict:
    """Boş baskının fotoğrafından şablon hazırlama (sablon_hazirla) ve o şablonla okuma.

    İki baskı denenir: temiz.pdf ve fotograf_uret.farkli_baski ile sütunları kaydırılmış, satır
    aralıkları doğrusal olmayan biçimde değişmiş bir baskı. Şablon fotoğrafında 2. sayfa ters
    çekilmiştir. Çekim koşulları:
    - daraltılmış kadraj: kâğıdın köşeleri ve kenarları görünmez (PR #48 incelemesindeki durum),
    - açık zemin: kâğıt zeminden ayrılmaz,
    - ikisi birden ve güçlü perspektifle daraltılmış kadraj,
    - elle verilen kâğıt köşeleri (köşeler kadrajın dışında).
    Her koşulda şablon hazırlanmalı; aynı baskının açılı ve gölgeli fotoğrafları bu şablonla
    yanlış otomatik kabul olmadan okunmalı ve hiçbir alan yerleşim kaynaklı incelemeye gitmemeli.
    İşaret eşiğine takılan alanlar (belirsiz_isaret, #50) ayrıca sayılmaz."""
    ref = _ref_olcek(beklenen["referans_formlar"]["PILOT-A"])
    temiz = okuyucu.pdf_sayfalari(os.path.join(klasor, "temiz.pdf"))
    baskilar = {"temiz baskı": temiz, "farklı baskı": [fotograf_uret.farkli_baski(g) for g in temiz]}
    kontroller = []
    toplam_otomatik = 0
    toplam_hatali = 0

    varsayilan = [okuyucu.sayfa_yapisi(i, g) for i, g in enumerate(baskilar["farklı baskı"])]
    kontroller.append(("farklı baskı varsayılan (temiz.pdf) geometrisiyle okunamıyor",
                       [y.tip for y in varsayilan] != [1, 2]
                       or sum(len(y.satirlar) for y in varsayilan) != okuyucu.SORU_SAYISI,
                       f"sayfa tipleri {[y.tip for y in varsayilan]}, satırlar {[len(y.satirlar) for y in varsayilan]}"))

    acik = dataclasses.replace(fotograf_uret.PROFILLER["düz"], zemin=215)
    kosullar = [
        ("düz çekim", fotograf_uret.PROFILLER["düz"], False, False),
        ("daraltılmış kadraj", fotograf_uret.PROFILLER["düz"], True, False),
        ("açık zemin", acik, False, False),
        ("açık zemin, daraltılmış kadraj", acik, True, False),
        ("güçlü perspektif, daraltılmış kadraj", fotograf_uret.PROFILLER["açılı"], True, False),
        ("elle verilen köşeler, daraltılmış kadraj", fotograf_uret.PROFILLER["açılı"], True, True),
    ]
    for b_ad, sayfalar in baskilar.items():
        for k_no, (k_ad, profil, dar, elle) in enumerate(kosullar):
            fotolar, koseler = [], []
            for i, g in enumerate(sayfalar):
                f = fotograf_uret.fotografla(g, profil, 8300 + i)
                if dar:
                    f = fotograf_uret.kadraji_daralt(f, g)
                h, w = g.shape
                kagit = cv2.perspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]).reshape(-1, 1, 2),
                                                 f.donusum).reshape(4, 2)
                fotolar.append(f.goruntu)
                koseler.append(kagit if elle else None)
            fotolar[1] = cv2.rotate(fotolar[1], cv2.ROTATE_180)
            if elle:  # ters çekilen sayfanın köşeleri de döndürülmüş fotoğrafa taşınır
                fh, fw = fotolar[1].shape
                koseler[1] = np.float32([[fw - 1 - x, fh - 1 - y] for x, y in koseler[1]])
            yollar, geo, okumalar = _sablonla_oku(sayfalar, fotolar, koseler, ref, gecici, f"b{k_no}{len(b_ad)}")
            if geo is None:
                kontroller.append((f"{b_ad}, {k_ad}: şablon hazırlandı", False, yollar))
                continue
            ayrinti = "; ".join(f"{p}: otomatik kabul {o}/26, hatalı {h or 'yok'}, yerleşim kaynaklı inceleme {y or 'yok'}"
                                for p, o, h, y in okumalar)
            basarili = all(not h and not y for _, _, h, y in okumalar)
            toplam_otomatik += sum(o for _, o, _, _ in okumalar)
            toplam_hatali += sum(len(h) for _, _, h, _ in okumalar)
            kontroller.append((f"{b_ad}, {k_ad}: şablon hazırlandı ve okundu", basarili,
                               f"düzleştirme {yollar}; {ayrinti}"))
    return {"girdi": "fotoğraftan şablon hazırlama (iki baskı, altı çekim koşulu)", "cikti": {"notlar": []},
            "degerlendirme": {"kontroller": kontroller, "otomatik_kabul": toplam_otomatik,
                              "otomatik_kabul_hatasi": toplam_hatali, "inceleme": "-"}}


def taranmis_sablon_olcumu(klasor: str, beklenen: dict, gecici: str) -> dict:
    """Taranmış boş formdan şablon (#53: üretimde toplu tarayıcı daha olası).

    İki baskı (temiz ve farklı) iki tarayıcı profiliyle "taranır". Her baskının bir profildeki
    taraması doğrudan şablon olarak verilir (sablon_yukle: eğim ve sayfalar arası kayma düzeltilir).
    Aynı baskının iki profildeki taramaları bu şablonla hizalanıp okunur. Ayrıca temiz.pdf şablonuyla
    temiz baskının taramaları okunur (#53'teki ölçüm). Yanlış otomatik kabul olmamalı, hiçbir alan
    yerleşim kaynaklı incelemeye gitmemeli."""
    ref = _ref_olcek(beklenen["referans_formlar"]["PILOT-A"])
    temiz_pdf = os.path.join(klasor, "temiz.pdf")
    temiz = okuyucu.pdf_sayfalari(temiz_pdf)
    baskilar = {"temiz baskı": temiz, "farklı baskı": [fotograf_uret.farkli_baski(g) for g in temiz]}
    kontroller, toplam_otomatik, toplam_hatali = [], 0, 0

    def yaz(sayfalar, profil, etiket):
        yollar = []
        for i, g in enumerate(sayfalar):
            yollar.append(os.path.join(gecici, f"{etiket}-{i + 1}.png"))
            cv2.imwrite(yollar[-1], fotograf_uret.tara(g, profil, i))
        return yollar

    denemeler = [("temiz.pdf şablonu", "temiz baskı", None)]
    denemeler += [(f"{b} taraması ({p}) şablonu", b, p) for b in baskilar for p in fotograf_uret.TARAMA_PROFILLERI]
    for d_no, (d_ad, b_ad, sablon_profili) in enumerate(denemeler):
        try:
            if sablon_profili is None:
                sablon = okuyucu.sablon_yukle(temiz_pdf)
            else:
                sablon = okuyucu.sablon_yukle(yaz(baskilar[b_ad], fotograf_uret.TARAMA_PROFILLERI[sablon_profili],
                                                  f"tsablon{d_no}"))
        except ValueError as e:
            kontroller.append((f"{d_ad} yüklendi", False, str(e)))
            continue
        hizalayici = hizalama.Hizalayici(sablon)
        ayrintilar, basarili = [], True
        for p_no, (p_ad, profil) in enumerate(fotograf_uret.TARAMA_PROFILLERI.items()):
            c = _oku(yaz(baskilar[b_ad], profil, f"tara{d_no}{p_no}"), sablon, "doğrulanmış", hizalayici)
            otomatik, hatali = _okuma_ozeti(c, ref)
            yerlesim = sorted(a["alan_kodu"] for a in c.get("alanlar", [])
                              if a.get("inceleme_gerekcesi") in YERLESIM_GEREKCELERI)
            if c.get("birlesik_form_sayisi") != 1:
                yerlesim = [f"form okunmadı: {c.get('inceleme_gerekcesi')}"]
            basarili &= not hatali and not yerlesim
            toplam_otomatik += otomatik
            toplam_hatali += len(hatali)
            ayrintilar.append(f"{p_ad}: otomatik kabul {otomatik}/26, hatalı {hatali or 'yok'}, "
                              f"yerleşim kaynaklı inceleme {yerlesim or 'yok'}")
        kontroller.append((f"{d_ad} ile {b_ad} taramaları okundu", basarili,
                           f"geometri {sablon.geometri.ozet()}; " + "; ".join(ayrintilar)))
    return {"girdi": "taranmış boş formdan şablon (iki baskı, iki tarayıcı profili)", "cikti": {"notlar": []},
            "degerlendirme": {"kontroller": kontroller, "otomatik_kabul": toplam_otomatik,
                              "otomatik_kabul_hatasi": toplam_hatali, "inceleme": "-"}}


def sutun_siniri_olcumu(klasor: str, beklenen: dict, sablon, gecici: str) -> dict:
    """Seçenek sütunları bulunamayan sayfa (PR #48 incelemesi, P1).

    temiz.pdf sayfalarında 2. ile 3. seçenek arasındaki dikey çizgi silinir (yalnız 1. sayfa,
    yalnız 2. sayfa, ikisi birden). Etkilenen sayfanın satırları otomatik kabul edilmemeli ve
    sutun_siniri_bulunamadi gerekçesiyle incelemeye gitmeli; diğer sayfa normal okunmalı."""
    ref = _ref_olcek(beklenen["referans_formlar"]["PILOT-A"])
    sayfalar = okuyucu.pdf_sayfalari(os.path.join(klasor, "temiz.pdf"))
    x = sablon.geometri.secenek[2]
    temiz_beklenen = next(s["beklenen"] for s in beklenen["senaryolar"] if s["girdi"] == "temiz.pdf")
    normal_inceleme = set(temiz_beklenen["incelemeye_gidecek_alanlar"])
    kontroller = []
    for ad, silinen in (("1. sayfa", {0}), ("2. sayfa", {1}), ("iki sayfa", {0, 1})):
        yollar = []
        for i, g in enumerate(sayfalar):
            g = g.copy()
            if i in silinen:
                g[:, x - 4:x + 5] = 255
            yollar.append(os.path.join(gecici, f"sutunsuz-{len(yollar)}-{''.join(map(str, sorted(silinen)))}.png"))
            cv2.imwrite(yollar[-1], g)
        c = _oku(yollar, sablon, "doğrulanmış")
        alanlar = c.get("alanlar", [])
        otomatik, hatali = _okuma_ozeti(c, ref)
        sutunsuz = {a["alan_kodu"] for a in alanlar if a.get("inceleme_gerekcesi") == "sutun_siniri_bulunamadi"}
        beklenen_inceleme = {
            okuyucu.alan_kodu(i) for i in range(okuyucu.SORU_SAYISI)
            if (0 if i < sablon.sayfa1_soru else 1) in silinen
        }
        beklenen_otomatik = len(ref.keys() - beklenen_inceleme - normal_inceleme)
        kontroller.append((f"{ad}: sütun çizgisi eksik, o sayfanın satırları incelemeye gitti",
                           not hatali and sutunsuz == beklenen_inceleme and otomatik == beklenen_otomatik,
                           f"sutun_siniri_bulunamadi {len(sutunsuz)}/{len(beklenen_inceleme)}, "
                           f"otomatik kabul {otomatik}/{beklenen_otomatik}, hatalı: {hatali or 'yok'}"))
    # 2. sayfanın ölçek tablosundaki bütün yatay çizgiler silinir; sayfa açık uçlu tablodan yine 2. sayfa
    # tanınır ama hiç ölçek satırı bulunmaz. Hizalama 1. sayfanın satırlarını 2. sayfanın sorularına
    # yaymamalı: yanlış otomatik kabul olmamalı, 2. sayfanın soruları otomatik kabul edilmemeli.
    yollar = []
    for i, g in enumerate(sayfalar):
        g = g.copy()
        if i == 1:
            yatay = okuyucu._cizgi_maskesi(g, "yatay")
            y_alt = okuyucu.sayfa_yapisi(1, sayfalar[1], sablon.geometri).satirlar[-1][1] + 5
            bolge = np.zeros_like(yatay)
            bolge[:y_alt, sablon.geometri.sol - 5:sablon.geometri.secenek[-1] + 6] = True
            g[cv2.dilate((yatay & bolge).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0] = 255
        yollar.append(os.path.join(gecici, f"satirsiz-{i}.png"))
        cv2.imwrite(yollar[-1], g)
    c = _oku(yollar, sablon, "doğrulanmış")
    alanlar = c.get("alanlar", [])
    otomatik, hatali = _okuma_ozeti(c, ref)
    sayfa2_kabul = [a["alan_kodu"] for a in alanlar if a["inceleme_karari"] == KABUL
                    and int(a["alan_kodu"][-2:]) > sablon.sayfa1_soru]
    kontroller.append(("2. sayfada ölçek satırı yok: satırlar başka sayfanın sorularına bağlanmadı",
                       not hatali and not sayfa2_kabul,
                       f"otomatik kabul {otomatik}, hatalı: {hatali or 'yok'}, 2. sayfa sorusu kabul: "
                       f"{sayfa2_kabul or 'yok'}; notlar {c.get('notlar')}"))
    return {"girdi": "seçenek sütunları bulunamayan sayfa", "cikti": {"notlar": []},
            "degerlendirme": {"kontroller": kontroller, "otomatik_kabul": "-", "otomatik_kabul_hatasi": 0,
                              "inceleme": "-"}}


def kalem_izi_olcumu(klasor: str, beklenen: dict, sablon, gecici: str) -> dict:
    """Hücre içindeki ince yatay kalem izi "boş" otomatik kabul edilmemeli (PR #48 incelemesi).

    temiz.pdf 1. sayfasında boş OLCEK_03'e (satır y 594–674) gri 100, 3 piksel kalınlıkta üç kısa
    yatay parça çizilir:
    - 1. şıkta (x 460–484, 491–516, 523–548), hücre ortasında (y=637): noktalı çizgi yolu parçaları
      çizgi sayabilir; doluluk yalnız tablo kenarına yakın çizgileri çıkardığı için iz 1. şık okunmalı.
    - 1. şıkta, satırın üst çizgisinden 9, 12 ve 15 piksel içeride: kenar bandı ve hücre payı nedeniyle
      iz ölçülmeyebilir; basılı çizgiden ayrılamıyorsa satır incelemeye gitmeli.
    - İki komşu şıkta (1. ve 2.) aynı yükseklikte, kenardan 5 ve 9 piksel; ayrıca incelemedeki örnek:
      1. şıkta y=603 (x 470–489, 494–512, 518–540), 2. şıkta y=604 (x 623–642, 647–665, 671–691). İzler
      birbirini basılı çizgi gibi göstermemeli (karar 0002, PR #48 incelemesi).
    - Dört şıkta aynı yükseklikte, kenardan 9 piksel (çizgiden ayrık): komşu karşılaştırması yetmez;
      hizalamalı okumada boş şablonla karşılaştırma yakalamalı. Hizalamasız okumada şablon dayanağı yok,
      ölçülmez. Çizgiye değen (kenardan ~5 px) ve üç ya da daha çok hücreye düşen iz kapsam dışı.
    Satır "boş" ya da 1. şık dışında bir değerle otomatik kabul edilmemeli."""
    sayfalar = okuyucu.pdf_sayfalari(os.path.join(klasor, "temiz.pdf"))
    sutunlar = okuyucu.sayfa_yapisi(0, sayfalar[0], sablon.geometri).sutunlar
    yol2 = os.path.join(gecici, "kalem-izi-2.png")
    cv2.imwrite(yol2, sayfalar[1])
    hizalayici = hizalama.Hizalayici(sablon)

    def parcalar(sutun_sayisi, y):
        if sutun_sayisi == 0:  # PR #48 incelemesindeki örnek: iki şıkta 9 ve 10 px, farklı uzunluklar
            return ([((x0, 603), (x1, 603)) for x0, x1 in ((470, 489), (494, 512), (518, 540))]
                    + [((x0, 604), (x1, 604)) for x0, x1 in ((623, 642), (647, 665), (671, 691))])
        if sutun_sayisi == 1:
            return [((460, y), (484, y)), ((491, y), (516, y)), ((523, y), (548, y))]
        return [((x0 + 25 + k * 32, y), (x0 + 49 + k * 32, y)) for x0, _ in sutunlar[:sutun_sayisi] for k in range(3)]

    durumlar = [("1. şık, hücre ortası", 1, 637, True), ("1. şık, üst kenardan 9 px", 1, 603, True),
                ("1. şık, üst kenardan 12 px", 1, 606, True), ("1. şık, üst kenardan 15 px", 1, 609, True),
                ("1. ve 2. şık, üst kenardan 5 px", 2, 599, True), ("1. ve 2. şık, üst kenardan 9 px", 2, 603, True),
                ("1. ve 2. şık, 9 ve 10 px, farklı uzunluk (inceleme örneği)", 0, 603, True),
                ("1–4. şık, üst kenardan 9 px", 4, 603, False)]
    kontroller = []
    for konum, sayi, y, hizalamasiz_da in durumlar:
        sayfa1 = sayfalar[0].copy()
        for p0, p1 in parcalar(sayi, y):
            cv2.line(sayfa1, p0, p1, 100, 3)
        yol1 = os.path.join(gecici, f"kalem-izi-{sayi}-{y}-1.png")
        cv2.imwrite(yol1, sayfa1)
        for ad, h in (("hizalamasız", None), ("hizalamalı", hizalayici)):
            if h is None and not hizalamasiz_da:
                continue
            c = okuyucu.oku([yol1, yol2], sablon, "doğrulanmış", h)
            alan = next((a for a in c.get("alanlar", []) if a["alan_kodu"] == "OLCEK_03"), {})
            bos_kabul = alan.get("inceleme_karari") == KABUL and alan.get("durum") == "boş"
            yanlis_secenek = alan.get("inceleme_karari") == KABUL and alan.get("deger") not in (None, "1")
            kontroller.append((f"{konum}, {ad}: OLCEK_03 kalem izi boş sayılmadı",
                               bool(alan) and not bos_kabul and not yanlis_secenek,
                               f"{alan.get('durum')} {alan.get('deger')}, {alan.get('inceleme_karari')}, "
                               f"doluluk {alan.get('doluluk')}"))
    return {"girdi": "hücre içindeki ve kenara yakın ince kalem izi", "cikti": {"notlar": []},
            "degerlendirme": {"kontroller": kontroller, "otomatik_kabul": "-", "otomatik_kabul_hatasi": 0,
                              "inceleme": "-"}}


GERCEK_TARAMA = "tarama-2026-11-30"  # #35: fiziksel baskının toplu tarayıcı taramaları (kurgu yanıtlar)


def gercek_tarama_olcumu(klasor: str, gecici: str) -> dict | None:
    """Gerçek taramalar (#35): açık gri, noktalı tablo çizgileri ve kalemle atılmış ince işaretler.

    Ters taranmış boş formdan sablon_hazirla ile şablon hazırlanmalı; doldurulmuş formların her
    sayfası hizalanmalı ve yerleşim kaynaklı incelemeye gitmemeli. Boş taranan form-01'in 26 alanı
    "boş" otomatik kabul edilmeli. form-02'nin her satırında işaret var (taramada gözle doğrulandı):
    hiçbir alanı "boş" otomatik kabul edilmemeli. İşaret eşikleri #50'de; burada yalnız açık
    işaretin boş sayılmaması ölçülür."""
    kok = os.path.join(klasor, GERCEK_TARAMA)
    if not os.path.isdir(kok):
        return None
    kontroller = []
    try:
        duz, geo, yollar = sablon_hazirla.sablon_hazirla(okuyucu.pdf_sayfalari(os.path.join(kok, "bos-form.pdf")))
    except ValueError as e:
        kontroller.append(("boş form taramasından şablon hazırlandı", False, str(e)))
        duz = None
    if duz is not None:
        dosyalar = []
        for i, g in enumerate(duz):
            dosyalar.append(os.path.join(gecici, f"gercek-sablon-{i + 1}.png"))
            cv2.imwrite(dosyalar[-1], g)
        sablon = okuyucu.sablon_yukle(dosyalar)
        kontroller.append(("boş form taramasından şablon hazırlandı", True,
                           f"düzleştirme {yollar}; geometri {sablon.geometri.ozet()}"))
        hizalayici = hizalama.Hizalayici(sablon)
        for ad in sorted(f for f in os.listdir(kok) if f.startswith("form-") and f.endswith(".pdf")):
            c = okuyucu.oku(os.path.join(kok, ad), sablon, "doğrulanmış", hizalayici)
            alanlar = c.get("alanlar", [])
            yerlesim = sorted(a["alan_kodu"] for a in alanlar if a.get("inceleme_gerekcesi") in YERLESIM_GEREKCELERI)
            if c.get("birlesik_form_sayisi") != 1:
                yerlesim = [f"form okunmadı: {c.get('inceleme_gerekcesi')}"]
            bos = sorted(a["alan_kodu"] for a in alanlar if a["inceleme_karari"] == KABUL and a["durum"] == "boş")
            kontroller.append((f"{ad} hizalandı ve yerleşim kaynaklı inceleme yok", not yerlesim,
                               f"yerleşim kaynaklı inceleme {yerlesim or 'yok'}"))
            if ad == "form-01.pdf":
                kontroller.append((f"{ad}: boş form 26 alan 'boş' otomatik kabul", len(bos) == okuyucu.SORU_SAYISI,
                                   f"boş otomatik kabul {len(bos)}/26"))
            elif ad == "form-02.pdf":
                kontroller.append((f"{ad}: işaretli satırlar 'boş' otomatik kabul edilmedi", not bos,
                                   f"boş otomatik kabul: {', '.join(bos) or 'yok'}"))
    return {"girdi": f"gerçek taramalar ({GERCEK_TARAMA})", "cikti": {"notlar": []},
            "degerlendirme": {"kontroller": kontroller, "otomatik_kabul": "-", "otomatik_kabul_hatasi": "-",
                              "inceleme": "-"}}


def rapor(sonuclar: list[dict]) -> str:
    satirlar = ["# Ölçek okuyucu ölçümü", "",
                "| Senaryo | Kontroller | Otomatik kabul | Otomatik kabul hatası | İncelemeye giden "
                "| Soru metni (doğrulanan / çelişki / doğrulanamayan) |",
                "| --- | --- | --- | --- | --- | --- |"]
    for s in sonuclar:
        d = s["degerlendirme"]
        gecen = sum(1 for _, ok, _ in d["kontroller"] if ok)
        satirlar.append(f"| {s['girdi']} | {gecen}/{len(d['kontroller'])} | {d['otomatik_kabul']} | "
                        f"{d['otomatik_kabul_hatasi']} | {d['inceleme']} | {_metin_ozeti(s['cikti'])} |")
    satirlar.append("")
    for s in sonuclar:
        # Fotoğraf senaryolarının ayrıntısı yalnızca başarısız kontrol varsa yazılır.
        if s.get("ozet") and all(ok for _, ok, _ in s["degerlendirme"]["kontroller"]):
            continue
        satirlar.append(f"## {s['girdi']}")
        for ad, ok, ayrinti in s["degerlendirme"]["kontroller"]:
            satirlar.append(f"- {'✅' if ok else '❌'} {ad}" + (f" ({ayrinti})" if ayrinti else ""))
        for n in s["cikti"].get("notlar", []):
            satirlar.append(f"- not: {n}")
        satirlar.append("")
    return "\n".join(satirlar)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("klasor", help="pilot örnekleri klasörü (beklenen.json içerir)")
    ap.add_argument("--sablon", nargs="+", default=None,
                    help="şablon: PDF ya da iki sayfa görüntüsü (varsayılan: klasördeki temiz.pdf). "
                         "Sentetik senaryolar temiz.pdf baskısından üretildiği için varsayılanla ölçülmeli.")
    ap.add_argument("--json", default=None, help="ayrıntılı çıktıyı bu dosyaya yaz")
    ap.add_argument("--ocrsuz", action="store_true",
                    help="soru metni doğrulamasını (Tesseract) kapat")
    ap.add_argument("--fotografsiz", action="store_true",
                    help="sentetik fotoğraf hizalama ölçümünü atla (yalnız PDF senaryoları)")
    args = ap.parse_args(argv)

    global _metin_dogrulayici
    if not args.ocrsuz:
        try:
            _metin_dogrulayici = soru_metni.MetinDogrulayici()
        except FileNotFoundError as e:
            ap.error(str(e))

    with open(os.path.join(args.klasor, "beklenen.json"), encoding="utf-8") as f:
        beklenen = json.load(f)
    kaynak = args.sablon if args.sablon and len(args.sablon) > 1 else (
        args.sablon[0] if args.sablon else os.path.join(args.klasor, "temiz.pdf"))
    sablon = okuyucu.sablon_yukle(kaynak)
    formlar = beklenen["referans_formlar"]

    sonuclar = []
    for senaryo in beklenen["senaryolar"]:
        yol = os.path.join(args.klasor, senaryo["girdi"])
        # Gruplama bilgisi yoksa doğrulanmış sayılmaz; okuyucu çok sayfalı girdiyi birleştirmez.
        gruplama = senaryo.get("girdi_baglami", {}).get("sayfa_gruplamasi")
        cikti = _oku(yol, sablon, gruplama)
        cikti["girdi"] = senaryo["girdi"]
        referans = formlar[senaryo["beklenen"].get("referans", "PILOT-A")]
        sonuclar.append({"girdi": senaryo["girdi"], "cikti": cikti,
                         "degerlendirme": senaryo_degerlendir(senaryo, cikti, referans)})

    # Güvenli varsayılan: çok sayfalı her girdi gruplama bilgisi olmadan da okunur ve
    # hiçbiri tek form olarak birleştirilmemeli, hiçbir alan otomatik kabul edilmemeli.
    varsayilan = {"girdi": "gruplama bilgisi olmadan (tüm çok sayfalı girdiler)",
                  "cikti": {"notlar": []},
                  "degerlendirme": {"kontroller": [], "otomatik_kabul": 0, "otomatik_kabul_hatasi": 0,
                                    "inceleme": "tüm form"}}
    for senaryo in beklenen["senaryolar"]:
        yol = os.path.join(args.klasor, senaryo["girdi"])
        cikti = _oku(yol, sablon)
        if cikti["sayfa_sayisi"] < 2:
            continue
        otomatik = sum(1 for a in cikti.get("alanlar", []) if a["inceleme_karari"] == KABUL)
        varsayilan["degerlendirme"]["kontroller"].append(
            (f"{senaryo['girdi']} birleştirilmedi", cikti.get("birlesik_form_sayisi") == 0 and otomatik == 0,
             f"birleşik form {cikti.get('birlesik_form_sayisi')}, otomatik kabul {otomatik}"))
    sonuclar.append(varsayilan)
    if _metin_dogrulayici is not None:
        with tempfile.TemporaryDirectory(prefix="anket-degisim-") as gecici:
            sonuclar.append(satir_degisimi(args.klasor, beklenen, sablon, gecici))
    else:
        # Satır değişimini yalnızca soru metni doğrulaması yakalayabilir; OCR'sız yöntem bu testi
        # tasarım gereği geçemez (iki yanlış otomatik kabul), bu yüzden atlanır.
        varsayilan["cikti"]["notlar"].append("--ocrsuz: satır değişimi senaryosu atlandı")
    with tempfile.TemporaryDirectory(prefix="anket-sutun-") as gecici:
        sonuclar.append(sutun_siniri_olcumu(args.klasor, beklenen, sablon, gecici))
        sonuclar.append(kalem_izi_olcumu(args.klasor, beklenen, sablon, gecici))

    if not args.fotografsiz:
        hizalayici = hizalama.Hizalayici(sablon)
        with tempfile.TemporaryDirectory(prefix="anket-foto-") as gecici:
            sonuclar += fotograf_olcumu(args.klasor, beklenen, sablon, hizalayici, gecici)
            sonuclar.append(fotograf_negatifleri(args.klasor, beklenen, sablon, hizalayici, gecici))
            sonuclar.append(sablon_hazirlama_olcumu(args.klasor, beklenen, gecici))
            sonuclar.append(taranmis_sablon_olcumu(args.klasor, beklenen, gecici))
            gercek = gercek_tarama_olcumu(args.klasor, gecici)
            if gercek is not None:
                sonuclar.append(gercek)

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump([{"girdi": s["girdi"], "cikti": s["cikti"],
                        "kontroller": s["degerlendirme"]["kontroller"]} for s in sonuclar],
                      f, ensure_ascii=False, indent=2)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(rapor(sonuclar))
    basarisiz = sum(1 for s in sonuclar for _, ok, _ in s["degerlendirme"]["kontroller"] if not ok)
    return 1 if basarisiz else 0


if __name__ == "__main__":
    sys.exit(main())
