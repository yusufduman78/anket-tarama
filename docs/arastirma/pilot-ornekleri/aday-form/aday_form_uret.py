"""Issue #16 ve #67 için modüler anket şablonu üretici servisi (tanim.json -> PDF + geometri.json)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import pymupdf

ADAY_DIR = Path(__file__).resolve().parent
KOK = ADAY_DIR.parents[3]
for _yol in (KOK, ADAY_DIR):
    if str(_yol) not in sys.path:
        sys.path.insert(0, str(_yol))

from prototip.olcek import okuyucu  # noqa: E402
from prototip.sozlesme.nusha_kodu import (  # noqa: E402
    MAX_NUSHA_NO,
    nusha_kodu_ciz,
    nusha_kodu_etiketi,
    nusha_kodu_sozlesmesi,
    nusha_kodu_sozlesmesini_dogrula,
)
from soru_turleri import (  # noqa: E402
    DESTEKLENEN_TURLER,
    EK_SORU_DOGRULAYICILAR,
    SENTETIK_DOLDURUCULAR,
    ek_sorulari_ciz,
)
from soru_turleri.acik_uclu import (  # noqa: E402
    ACIK_KUTU_BOSLUK_MM,
    ACIK_KUTU_GEN_MM,
    ACIK_KUTU_X0_MM,
    ACIK_SORU_X1_MM,
    MIN_ACIK_KUTU_YUK_MM,
    VARSAYILAN_BASLIK,
    acik_uclu_bolumu_ciz,
)
from soru_turleri.kisa_yazi import (  # noqa: E402
    UST_KUTU_GEN_MM,
    UST_KUTU_YUK_MM,
    UST_SATIR_ADIM_MM,
    UST_SUTUN_X_MM,
    ust_alanlari_ciz,
    ust_secim_dogrula,
    ust_secim_mi,
)
from soru_turleri.olcek import (  # noqa: E402
    BASLIK_YUK_MM,
    MIN_SATIR_YUK_MM,
    SECENEK_BAND_GEN_MM,
    SECENEK_X0_MM,
    SORU_METIN_GEN_MM,
    SORU_SUTUN_GEN_MM,
    ciz_olcek_basligi as _ciz_olcek_basligi,
    kapat_olcek_cercevesi as _kapat_olcek_cercevesi,
    olcek_tablosu_ciz,
)
from soru_turleri.ortak import (  # noqa: E402
    A4_H_MM,
    A4_H_PT,
    A4_W_MM,
    A4_W_PT,
    BIT_ADIM_MM,
    BIT_BOYUT_MM,
    BIT_SAYISI,
    BIT_X0_MM,
    BIT_Y0_MM,
    GUVENLI_Y_ALT_MM,
    GUVENLI_Y_UST_MM,
    ICERIK_GEN_MM,
    ICERIK_X0_MM,
    ICERIK_X1_MM,
    KOSE_BOYUT_MM,
    KOSE_KENAR_MM,
    KOSE_MERKEZLERI_MM,
    KUTU_BOYUT_MM,
    MAX_SABLON_KODU,
    MAX_SAYFA_NO,
    MM,
    SABLON_KODU_BIT,
    SAYFA_NO_BIT,
    SEMA_SURUMU,
    SayfaBaglami,
    ciz_carpi_mm as _ciz_carpi_mm,
    ciz_tik_mm as _ciz_tik_mm,
    rect_mm as _rect_mm,
    sarilan_satir_sayisi as _sarilan_satir_sayisi,
    sayfa_ekle as _yeni_sayfa_ac,
    yazi_tipi_bul as _yazi_tipi_bul,
)

# Stres testi tanımları (mevcut-form-zor.pdf ve aday-form-zor.pdf arasında birebir aynı mm)
INCE_TIKLER = [
    ("OLCEK_05", 3, "kısa soru / dar Fikrim yok sütunu"),
    ("OLCEK_06", 5, "4 satırlık uzun soru / geniş sütun"),
    ("OLCEK_18", 3, "kısa soru / dar Fikrim yok sütunu"),
    ("OLCEK_21", 1, "3 satırlık uzun soru / sol sütun"),
]
KAYIK_CARPILAR = [
    ("OLCEK_08", 3, +3.5, 0.0, "dar sütundan sağa (+3.5 mm) kayma"),
    ("OLCEK_10", 3, -3.5, 0.0, "dar sütundan sola (-3.5 mm) kayma"),
    ("OLCEK_12", 2, 0.0, +2.4, "satır içinde aşağı (+2.4 mm) kayma"),
    ("OLCEK_20", 3, +3.5, 0.0, "dar sütundan sağa (+3.5 mm) kayma"),
]


def optik_bitler_uret(sablon_kodu: int, sayfa_no: int) -> list[int]:
    """16 bitlik şablon+sayfa optik kodu: [1,1] + 6-bit sablon + 6-bit sayfa + parite + [0]."""
    if not (1 <= sablon_kodu <= MAX_SABLON_KODU):
        raise ValueError(f"sablon_kodu 1..{MAX_SABLON_KODU} aralığında olmalı: {sablon_kodu}")
    if not (1 <= sayfa_no <= MAX_SAYFA_NO):
        raise ValueError(f"sayfa_no 1..{MAX_SAYFA_NO} aralığında olmalı: {sayfa_no}")
    s_bits = [(sablon_kodu >> i) & 1 for i in range(SABLON_KODU_BIT - 1, -1, -1)]
    p_bits = [(sayfa_no >> i) & 1 for i in range(SAYFA_NO_BIT - 1, -1, -1)]
    veri = s_bits + p_bits
    parite = sum(veri) % 2
    return [1, 1] + veri + [parite, 0]


def _tanimi_dogrula(
    tanim: dict,
) -> tuple[int, list[dict], list[str], list[dict], list[dict], list[dict]]:
    """Bildirimsel anket tanımını üretmeden önce sınır, tür ve benzersizlik açısından doğrula."""
    if "sablon_kodu" not in tanim or tanim["sablon_kodu"] is None:
        raise ValueError(f"sablon_kodu zorunludur (1..{MAX_SABLON_KODU} aralığında tam sayı olmalı)")
    ham_kod = tanim["sablon_kodu"]
    if isinstance(ham_kod, bool) or not isinstance(ham_kod, int):
        raise ValueError(f"sablon_kodu tam sayı olmalı (1..{MAX_SABLON_KODU}): {ham_kod!r}")
    sablon_kodu = ham_kod
    if not (1 <= sablon_kodu <= MAX_SABLON_KODU):
        raise ValueError(f"sablon_kodu 1..{MAX_SABLON_KODU} aralığında olmalı: {sablon_kodu}")

    ust_alanlar = list(tanim.get("ust_alanlar", []))
    olcek_sorulari = list(tanim.get("olcek_sorulari", []))
    acik_uclu_sorular = list(tanim.get("acik_uclu_sorular", []))
    ek_sorular = list(tanim.get("ek_sorular", []))
    secenekler = list(tanim.get("olcek_secenekleri", []))

    if olcek_sorulari and not (2 <= len(secenekler) <= 12):
        raise ValueError(f"olcek_secenekleri sayısı 2..12 aralığında olmalı: {len(secenekler)}")

    gorulen: set[str] = set()
    yinelenenler: list[str] = []
    for bolum in (ust_alanlar, olcek_sorulari, acik_uclu_sorular, ek_sorular):
        for oge in bolum:
            kod = oge.get("alan_kodu")
            if not kod or not isinstance(kod, str):
                raise ValueError(f"Geçersiz veya eksik alan_kodu: {oge}")
            if kod in gorulen:
                yinelenenler.append(kod)
            gorulen.add(kod)
    if yinelenenler:
        raise ValueError(f"Yinelenen alan_kodu değerleri bulundu: {', '.join(yinelenenler)}")

    for ua in ust_alanlar:
        if ua.get("soru_turu") is None or ua.get("soru_turu") == "kisa_yazi":
            continue
        if not ust_secim_mi(ua):
            raise ValueError(
                f"ust_alanlar içinde desteklenmeyen soru_turu ({ua.get('soru_turu')!r}): {ua.get('alan_kodu')}. "
                "Üst bilgide yalnız kisa_yazi ve tek_secim kullanılabilir."
            )
        ust_secim_dogrula(ua)

    for soru in ek_sorular:
        tur = soru.get("soru_turu")
        dogrulayici = EK_SORU_DOGRULAYICILAR.get(str(tur or ""))
        if dogrulayici is None:
            raise ValueError(
                f"ek_sorular içinde bilinmeyen soru_turu ({tur!r}): {soru.get('alan_kodu')}. "
                f"Desteklenen ek türler: {', '.join(sorted(EK_SORU_DOGRULAYICILAR))}"
            )
        dogrulayici(soru)

    return sablon_kodu, ust_alanlar, secenekler, olcek_sorulari, acik_uclu_sorular, ek_sorular


def _ciz_kose_ve_ust_alt(
    page: pymupdf.Page,
    sablon_surumu: str,
    sablon_kodu: int,
    sayfa_no: int,
    toplam_sayfa: int,
    bold_font: pymupdf.Font | None = None,
    nusha_kodlu: bool = False,
) -> list[int]:
    # 4 köşe hizalama karesi
    for cx, cy in KOSE_MERKEZLERI_MM:
        r = _rect_mm(cx - KOSE_BOYUT_MM / 2, cy - KOSE_BOYUT_MM / 2, KOSE_BOYUT_MM, KOSE_BOYUT_MM)
        page.draw_rect(r, color=None, fill=(0, 0, 0))

    # Sol üst: şablon ve sayfa etiketi (optik kod şeridine yaklaşmasın)
    ust_etiket = f"Şablon: {sablon_surumu}  |  Sayfa {sayfa_no} / {toplam_sayfa}"
    etiket_fs = 8.0
    if bold_font is not None and bold_font.text_length(ust_etiket, fontsize=etiket_fs) > 92.0 * MM:
        etiket_fs = 6.8
    page.insert_text(
        pymupdf.Point(22.0 * MM, 13.0 * MM),
        ust_etiket,
        fontname="FBold",
        fontsize=etiket_fs,
        color=(0.15, 0.15, 0.15),
    )

    # Sağ üst: 16 bitlik yüksek kontrastlı optik ikili kod
    bitler = optik_bitler_uret(sablon_kodu, sayfa_no)
    for i, bit in enumerate(bitler):
        bx = BIT_X0_MM + i * BIT_ADIM_MM
        r = _rect_mm(bx, BIT_Y0_MM, BIT_BOYUT_MM, BIT_BOYUT_MM)
        if bit == 1:
            page.draw_rect(r, color=(0, 0, 0), fill=(0, 0, 0), width=0.45)
        else:
            page.draw_rect(r, color=(0.72, 0.72, 0.72), fill=(1, 1, 1), width=0.40)

    # Alt bilgi ve isteğe bağlı nüsha kodu alanı
    page.insert_text(
        pymupdf.Point(22.0 * MM, 286.2 * MM),
        f"Anket Tarama · Aday Baskı Düzeni ({sablon_surumu})",
        fontname="FReg",
        fontsize=7.2,
        color=(0.35, 0.35, 0.35),
    )
    if nusha_kodlu:
        # aday-v2: nüsha kodu şeridi (102–183 mm) ve `N-000037` etiketi her nüshaya
        # `numarali_nushalar_uret` ile basılır; boş şablonda bu bölge boş kalır (#105).
        return bitler
    page.insert_text(
        pymupdf.Point(132.0 * MM, 286.2 * MM),
        "Nüsha Kodu (isteğe bağlı):",
        fontname="FReg",
        fontsize=7.2,
        color=(0.35, 0.35, 0.35),
    )
    page.draw_rect(
        _rect_mm(163.0, 282.5, 25.0, 5.2),
        color=(0.55, 0.55, 0.55),
        fill=(1, 1, 1),
        width=0.5,
    )
    return bitler


def nusha_kodlu_mu(tanim: dict) -> bool:
    """Tanım `"nusha_kodu": true` diyorsa ya da sürümü `aday-v2` ailesindense nüsha kodlu üretilir."""
    surum = str(tanim.get("sablon_surumu") or "").strip().lower()
    return bool(tanim.get("nusha_kodu")) or surum == "aday-v2" or surum.startswith(("aday-v2-", "aday-v2."))


def nusha_araligi_coz(metin: str) -> list[int]:
    """`"1-200"`, `"37"` ya da `"1-3,10"` biçimindeki nüsha numaralarını sıralı listeye çevir."""
    nolar: list[int] = []
    for parca in str(metin).split(","):
        parca = parca.strip()
        if not parca:
            continue
        if "-" in parca:
            bas, son = (int(x) for x in parca.split("-", 1))
            if son < bas:
                raise ValueError(f"Nüsha aralığı ters: {parca}")
            nolar.extend(range(bas, son + 1))
        else:
            nolar.append(int(parca))
    if not nolar:
        raise ValueError("En az bir nüsha numarası verilmeli.")
    if len(set(nolar)) != len(nolar):
        raise ValueError("Aynı nüsha numarası birden çok kez verilmiş; her nüshanın numarası tek olmalı.")
    for no in nolar:
        if not 1 <= no <= MAX_NUSHA_NO:
            raise ValueError(f"Nüsha numarası 1..{MAX_NUSHA_NO} aralığında olmalı: {no}")
    return nolar


def numarali_nushalar_uret(
    bos_pdf: Path,
    geometri: dict,
    nusha_nolari: list[int],
    hedef_pdf: Path,
) -> list[dict]:
    """Boş aday-v2 şablonundan her nüshaya ayrı numara basılmış tek bir baskı PDF'i üretir (#105).

    Nüshalar sırayla arka arkaya gelir: nüsha 1'in bütün sayfaları, sonra nüsha 2'nin...
    Formlar fotokopiyle çoğaltılmamalı; her nüsha bu PDF'ten basılmalıdır, çünkü aynı
    numaralı iki form okuyucuda tekrarlanan sayfa olarak incelemeye düşer.
    """
    nc = nusha_kodu_sozlesmesini_dogrula(geometri)
    if not nc:
        raise ValueError("Geometri nüsha kodlu değil; önce tanımı aday-v2 / nusha_kodu ile üretin.")
    if len(set(nusha_nolari)) != len(nusha_nolari):
        raise ValueError("Nüsha numaraları tekrar etmemeli.")
    hedef = pymupdf.open()
    liste = []
    with pymupdf.open(bos_pdf) as kaynak:
        sayfa_sayisi = len(kaynak)
        if sayfa_sayisi != geometri["toplam_sayfa"]:
            raise ValueError(f"Boş PDF {sayfa_sayisi} sayfa, geometri {geometri['toplam_sayfa']} sayfa diyor.")
        for no in nusha_nolari:
            ilk = len(hedef)
            hedef.insert_pdf(kaynak)
            for i in range(ilk, ilk + sayfa_sayisi):
                nusha_kodu_ciz(hedef[i], no, nc)
            liste.append({"nusha_no": no, "etiket": nusha_kodu_etiketi(no), "ilk_sayfa": ilk + 1,
                          "son_sayfa": ilk + sayfa_sayisi})
    hedef.set_metadata({
        "title": f"{geometri['sablon_surumu']} — {len(nusha_nolari)} numaralı nüsha",
        "subject": "Issue #105: her nüshaya benzersiz nüsha kodu",
    })
    hedef_pdf.parent.mkdir(parents=True, exist_ok=True)
    hedef.save(hedef_pdf, garbage=4, deflate=True)
    hedef.close()
    return liste


def sablon_uret(tanim: dict, hedef_pdf: Path, geometri_json: Path) -> dict:
    """Bildirimsel anket tanımından baskıya hazır PDF ve v2 geometri sözleşmesi üretir."""
    (
        sablon_kodu,
        ust_alanlar,
        secenekler,
        olcek_sorulari,
        acik_uclu_sorular,
        ek_sorular,
    ) = _tanimi_dogrula(tanim)

    reg_font_path, bold_font_path = _yazi_tipi_bul()
    reg_font = pymupdf.Font(fontfile=reg_font_path)
    bold_font = pymupdf.Font(fontfile=bold_font_path)
    sablon_surumu = str(tanim["sablon_surumu"])
    nusha_kodlu = nusha_kodlu_mu(tanim)

    doc = pymupdf.open()
    ilk_sayfa = _yeni_sayfa_ac(doc, reg_font_path, bold_font_path)
    baglam = SayfaBaglami(
        doc=doc,
        reg_font_path=reg_font_path,
        bold_font_path=bold_font_path,
        reg_font=reg_font,
        bold_font=bold_font,
        page=ilk_sayfa,
        sayfa_no=1,
        y_cur=GUVENLI_Y_UST_MM,
    )

    # --- Sayfa 1 Başlık ve Yönerge ---
    baslik_satir = _sarilan_satir_sayisi(bold_font, tanim["baslik"], ICERIK_GEN_MM, 12.5)
    baslik_yuk = max(6.5, round(baslik_satir * 5.2 + 1.3, 2))
    baglam.page.insert_textbox(
        _rect_mm(ICERIK_X0_MM, 20.5, ICERIK_GEN_MM, baslik_yuk),
        tanim["baslik"],
        fontname="FBold",
        fontsize=12.5,
        color=(0.05, 0.05, 0.05),
        align=pymupdf.TEXT_ALIGN_CENTER,
    )
    yonerge_y = 20.5 + baslik_yuk + 1.0
    yonerge_satir = _sarilan_satir_sayisi(reg_font, tanim["yonerge"], 134.0, 8.0)
    yonerge_yuk = max(9.0, round(yonerge_satir * 3.8 + 1.4, 2))
    baglam.page.insert_textbox(
        _rect_mm(ICERIK_X0_MM, yonerge_y, 134.0, yonerge_yuk),
        tanim["yonerge"],
        fontname="FReg",
        fontsize=8.0,
        color=(0.15, 0.15, 0.15),
        align=pymupdf.TEXT_ALIGN_LEFT,
    )
    ornek_y = yonerge_y - 0.2
    baglam.page.draw_rect(
        _rect_mm(154.0, ornek_y, 40.0, 8.2),
        color=(0.78, 0.78, 0.78),
        fill=(0.97, 0.97, 0.98),
        width=0.5,
    )
    baglam.page.draw_rect(
        _rect_mm(157.0, ornek_y + 2.0, 4.2, 4.2),
        color=(0.45, 0.45, 0.45),
        fill=(1, 1, 1),
        width=0.6,
    )
    baglam.page.draw_line(
        pymupdf.Point(157.8 * MM, (ornek_y + 2.8) * MM),
        pymupdf.Point(160.4 * MM, (ornek_y + 5.4) * MM),
        color=(0.05, 0.25, 0.55),
        width=1.1,
    )
    baglam.page.draw_line(
        pymupdf.Point(160.4 * MM, (ornek_y + 2.8) * MM),
        pymupdf.Point(157.8 * MM, (ornek_y + 5.4) * MM),
        color=(0.05, 0.25, 0.55),
        width=1.1,
    )
    baglam.page.insert_text(
        pymupdf.Point(163.0 * MM, (ornek_y + 5.0) * MM),
        "Örnek işaretleme",
        fontname="FBold",
        fontsize=7.3,
        color=(0.2, 0.2, 0.2),
    )

    # --- Dinamik Üst Bilgi Kutuları (`kisa_yazi`) ---
    y_ust_bas = max(44.0, round(yonerge_y + max(yonerge_yuk, 9.0) + 7.0, 2))
    ust_secimler: list[dict] = []
    ust_kutular = ust_alanlari_ciz(baglam, ust_alanlar, y_ust_bas, ust_secimler)

    # 4 üst alanla Sayfa 1'de ölçek tablosunun tam y=75.0 mm'de başlamasını koru
    y_olcek_bas = (
        75.0
        if len(ust_alanlar) == 4 and baglam.sayfa_no == 1 and y_ust_bas == 44.0
        else baglam.y_cur + 4.5
    )

    # --- Dinamik Ölçek Tablosu (`olcek`) ---
    olcek_satirlari, kutu_boyut_mm = olcek_tablosu_ciz(
        baglam,
        olcek_sorulari,
        secenekler,
        str(tanim.get("olcek_basligi", "Önem Ölçeği")),
        y_olcek_bas,
    )

    # --- Dinamik Açık Uçlu Sorular (`acik_uclu`) ---
    gizlilik_notu = str(tanim.get("acik_uclu_gizlilik_notu", ""))
    acik_kutular = acik_uclu_bolumu_ciz(
        baglam, acik_uclu_sorular, gizlilik_notu=gizlilik_notu,
        bolum_basligi=str(tanim.get("acik_uclu_basligi", VARSAYILAN_BASLIK)).strip(),
    )

    # --- İsteğe Bağlı Ek Soru Türleri (`ek_sorular` -> `geometri["alanlar"]`) ---
    ek_bolum_basligi = str(tanim.get("ek_sorular_basligi", "Ek Sorular"))
    ek_alanlar = ek_sorulari_ciz(baglam, ek_sorular, bolum_basligi=ek_bolum_basligi)

    # --- İkinci Geçiş: Her Sayfaya Köşe İşaretleri, 16-Bit Optik Kod ve Alt Bilgi Bas ---
    toplam_sayfa = len(doc)
    if toplam_sayfa > MAX_SAYFA_NO:
        raise ValueError(f"Üretilen sayfa sayısı {MAX_SAYFA_NO} sınırını aştı: {toplam_sayfa}")
    sayfa_bitleri = {}
    for s_no, p in enumerate(doc, start=1):
        sayfa_bitleri[str(s_no)] = _ciz_kose_ve_ust_alt(
            p, sablon_surumu, sablon_kodu, s_no, toplam_sayfa, bold_font=bold_font, nusha_kodlu=nusha_kodlu
        )

    hedef_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.set_metadata({
        "title": f"{tanim['baslik']} — Aday Baskı Düzeni ({sablon_surumu})",
        "subject": "Issue #16 / #67 dinamik makine okuma şablonu",
    })
    doc.subset_fonts()
    doc.save(hedef_pdf, garbage=4, deflate=True)
    doc.close()

    kanonik = json.dumps(tanim, ensure_ascii=False, sort_keys=True).encode("utf-8")
    tanim_ozeti = hashlib.sha256(kanonik).hexdigest()[:12]

    geometri = {
        "sema_surumu": SEMA_SURUMU,
        "sablon_surumu": sablon_surumu,
        "sablon_kodu": sablon_kodu,
        "tanim_ozeti": tanim_ozeti,
        "toplam_sayfa": toplam_sayfa,
        "olcek_secenek_sayisi": len(secenekler),
        "olcek_kutu_boyut_mm": kutu_boyut_mm,
        "sayfa_boyutu_mm": {"w": A4_W_MM, "h": A4_H_MM},
        "guvenli_icerik_y_mm": {"ust": GUVENLI_Y_UST_MM, "alt": GUVENLI_Y_ALT_MM},
        "kose_isaretleri": {
            "boyut_mm": KOSE_BOYUT_MM,
            "merkezler_mm": [
                {"ad": ad, "x_mm": cx, "y_mm": cy}
                for ad, (cx, cy) in zip(["sol_ust", "sag_ust", "sag_alt", "sol_alt"], KOSE_MERKEZLERI_MM)
            ],
        },
        "optik_kod": {
            "x0_mm": BIT_X0_MM,
            "y0_mm": BIT_Y0_MM,
            "boyut_mm": BIT_BOYUT_MM,
            "adim_mm": BIT_ADIM_MM,
            "bit_sayisi": BIT_SAYISI,
            "baslangic_bitler": [1, 1],
            "bitis_bitler": [0],
            "sablon_kodu_bit_sayisi": SABLON_KODU_BIT,
            "sayfa_bit_sayisi": SAYFA_NO_BIT,
            "max_sablon_kodu": MAX_SABLON_KODU,
            "max_sayfa": MAX_SAYFA_NO,
            "sayfalar": sayfa_bitleri,
        },
        "ust_alanlar": ust_kutular,
        "olcek_satirlari": olcek_satirlari,
        "acik_uclu_alanlar": acik_kutular,
        "alanlar": [*ust_secimler, *ek_alanlar],
    }
    if nusha_kodlu:
        geometri["nusha_kodu"] = nusha_kodu_sozlesmesi()
        nusha_kodu_sozlesmesini_dogrula(geometri)
    geometri_json.parent.mkdir(parents=True, exist_ok=True)
    geometri_json.write_text(json.dumps(geometri, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return geometri


def formu_sentetik_doldur(doc: pymupdf.Document, geometri: dict, referans: dict) -> None:
    """Boş aday PDF'yi verilen geometri sözleşmesi ve sentetik referans sözlüğüyle doldur."""
    reg_font, _ = _yazi_tipi_bul()
    for p in doc:
        p.insert_font(fontname="FPen", fontfile=reg_font)

    gruplar: list[tuple[str, str]] = [
        ("ust_alanlar", "kisa_yazi"),
        ("olcek_satirlari", "olcek"),
        ("acik_uclu_alanlar", "acik_uclu"),
        ("alanlar", ""),
    ]
    for grup_adi, varsayilan_tur in gruplar:
        for alan in geometri.get(grup_adi, []):
            kayit = referans.get(alan["alan_kodu"])
            if not kayit:
                continue
            tur = str(alan.get("soru_turu") or varsayilan_tur)
            doldurucu = SENTETIK_DOLDURUCULAR.get(tur)
            if doldurucu is None:
                raise ValueError(f"Sentetik doldurma desteklenmeyen soru_turu: {tur!r}")
            doldurucu(doc, alan, kayit)


def _raster_kopya(kaynak_pdf: Path, hedef_pdf: Path, dpi: int = 150) -> None:
    """Kaynak çözünürlüğünü mevcut temiz.pdf (150 dpi) ile eşitleyen raster ara kopya üret."""
    with pymupdf.open(kaynak_pdf) as src, pymupdf.open() as dst:
        for sayfa in src:
            pix = sayfa.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
            yeni = dst.new_page(width=sayfa.rect.width, height=sayfa.rect.height)
            yeni.insert_image(yeni.rect, stream=pix.tobytes("png"))
        dst.set_metadata({"title": f"{kaynak_pdf.stem} ({dpi} dpi kontrol)"})
        dst.save(hedef_pdf, garbage=4, deflate=True)


def _mevcut_form_hucre_merkezleri(temiz_pdf: Path) -> dict[str, list[tuple[int, float, float]]]:
    """temiz.pdf içindeki her sorunun 5 hücresinin fiziksel mm merkezini döndür."""
    goruntuler = okuyucu.pdf_sayfalari(str(temiz_pdf))
    merkezler: dict[str, list[tuple[int, float, float]]] = {}
    q_idx = 0
    for s_idx, gri in enumerate(goruntuler):
        gh, gw = gri.shape
        sy = okuyucu.sayfa_yapisi(s_idx, gri)
        for y0, y1 in sy.satirlar:
            q_idx += 1
            kod = f"OLCEK_{q_idx:02d}"
            cy_mm = ((y0 + y1) / 2.0) * A4_H_MM / gh
            merkezler[kod] = [
                (s_idx, ((x0 + x1) / 2.0) * A4_W_MM / gw, cy_mm)
                for x0, x1 in sy.sutunlar
            ]
    return merkezler


def stres_ciftleri_uret(
    bos_aday_pdf: Path,
    geometri: dict,
    referans: dict,
    temiz_pdf: Path,
    cikti_dir: Path,
) -> Path:
    """Mevcut ve aday forma birebir aynı fiziksel mm boyutlarında zor işaretler ekle."""
    aday_doc = pymupdf.open(bos_aday_pdf)
    formu_sentetik_doldur(aday_doc, geometri, referans)
    aday_harita = {s["alan_kodu"]: s for s in geometri["olcek_satirlari"]}

    for kod, sec, _ in INCE_TIKLER:
        sr = aday_harita[kod]
        k = sr["kutular"][sec - 1]
        _ciz_tik_mm(aday_doc[sr["sayfa"] - 1], k["x_mm"] + k["w_mm"] / 2, k["y_mm"] + k["h_mm"] / 2)

    for kod, sec, dx, dy, _ in KAYIK_CARPILAR:
        sr = aday_harita[kod]
        k = sr["kutular"][sec - 1]
        _ciz_carpi_mm(
            aday_doc[sr["sayfa"] - 1],
            k["x_mm"] + k["w_mm"] / 2 + dx,
            k["y_mm"] + k["h_mm"] / 2 + dy,
            gen_mm=7.5,
            yuk_mm=5.5,
            renk=(0.08, 0.16, 0.42),
            kalinlik_mm=0.70,
        )
    aday_zor_pdf = cikti_dir / "aday-form-zor.pdf"
    aday_doc.subset_fonts()
    aday_doc.save(aday_zor_pdf, garbage=4, deflate=True)
    aday_doc.close()

    mevcut_merkez = _mevcut_form_hucre_merkezleri(temiz_pdf)
    mevcut_doc = pymupdf.open(temiz_pdf)
    for kod, sec, _ in INCE_TIKLER:
        s_idx, cx_mm, cy_mm = mevcut_merkez[kod][sec - 1]
        _ciz_tik_mm(mevcut_doc[s_idx], cx_mm, cy_mm)

    for kod, sec, dx, dy, _ in KAYIK_CARPILAR:
        s_idx, cx_mm, cy_mm = mevcut_merkez[kod][sec - 1]
        _ciz_carpi_mm(
            mevcut_doc[s_idx],
            cx_mm + dx,
            cy_mm + dy,
            gen_mm=7.5,
            yuk_mm=5.5,
            renk=(0.08, 0.16, 0.42),
            kalinlik_mm=0.70,
        )
    tmp_vec = cikti_dir / "_tmp_mevcut_zor_vec.pdf"
    mevcut_doc.save(tmp_vec)
    mevcut_doc.close()
    mevcut_zor_pdf = cikti_dir / "mevcut-form-zor.pdf"
    _raster_kopya(tmp_vec, mevcut_zor_pdf, dpi=150)
    tmp_vec.unlink()

    zor_beklenen = json.loads(json.dumps(referans))
    zor_aciklama = {}
    for kod, sec, acik in INCE_TIKLER:
        zor_beklenen[kod] = {"durum": "tek seçim", "deger": str(sec)}
        zor_aciklama[kod] = {"tur": "ince_tik", "aciklama": acik}
    for kod, sec, dx, dy, acik in KAYIK_CARPILAR:
        zor_beklenen[kod] = {"durum": "tek seçim", "deger": str(sec)}
        zor_aciklama[kod] = {"tur": "kayik_carpi", "dx_mm": dx, "dy_mm": dy, "aciklama": acik}

    zor_json = cikti_dir / "zor-beklenen.json"
    zor_json.write_text(
        json.dumps({"referans": zor_beklenen, "zorluklar": zor_aciklama}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return zor_json


def _sentetik_pdf_uret(bos_pdf: Path, geometri: dict, referans: dict, hedef_pdf: Path) -> None:
    sdoc = pymupdf.open(bos_pdf)
    try:
        formu_sentetik_doldur(sdoc, geometri, referans)
        sdoc.subset_fonts()
        sdoc.save(hedef_pdf, garbage=4, deflate=True)
    finally:
        sdoc.close()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    aday_dir = Path(__file__).resolve().parent
    pilot_dir = KOK / "docs" / "arastirma" / "pilot-ornekleri"

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tanim", type=Path, default=None, help="Özel anket tanım JSON dosyası")
    parser.add_argument("--cikti-pdf", type=Path, default=None, help="Üretilecek PDF yolu")
    parser.add_argument("--cikti-geometri", type=Path, default=None, help="Üretilecek geometri JSON yolu")
    parser.add_argument(
        "--sentetik-referans",
        type=Path,
        default=None,
        help="Özel tanım için sentetik yanıt referans JSON dosyası",
    )
    parser.add_argument(
        "--cikti-sentetik",
        type=Path,
        default=None,
        help="Sentetik doldurulmuş PDF çıktı yolu",
    )
    parser.add_argument(
        "--nushalar",
        default=None,
        help="aday-v2 tanımı için basılacak nüsha numaraları (ör. 1-200 ya da 1-3,10)",
    )
    parser.add_argument(
        "--cikti-nushalar",
        type=Path,
        default=None,
        help="Numaralı nüsha baskı PDF'inin yolu",
    )
    args = parser.parse_args()

    if args.tanim is not None:
        tanim = json.loads(args.tanim.read_text(encoding="utf-8"))
        hedef_pdf = args.cikti_pdf or args.tanim.with_suffix(".pdf")
        hedef_geo = args.cikti_geometri or args.tanim.with_name(f"{args.tanim.stem}-geometri.json")
        geo = sablon_uret(tanim, hedef_pdf, hedef_geo)
        if args.sentetik_referans is not None:
            ref_veri = json.loads(args.sentetik_referans.read_text(encoding="utf-8"))
            if "referans_formlar" in ref_veri:
                ref_veri = next(iter(ref_veri["referans_formlar"].values()))
            hedef_sen = args.cikti_sentetik or hedef_pdf.with_name(f"{hedef_pdf.stem}-sentetik.pdf")
            _sentetik_pdf_uret(hedef_pdf, geo, ref_veri, hedef_sen)
        print(f"Üretildi ({geo['toplam_sayfa']} sayfa): {hedef_pdf} & {hedef_geo}")
        if args.nushalar is not None:
            nolar = nusha_araligi_coz(args.nushalar)
            hedef_nusha = args.cikti_nushalar or hedef_pdf.with_name(f"{hedef_pdf.stem}-nushalar.pdf")
            liste = numarali_nushalar_uret(hedef_pdf, geo, nolar, hedef_nusha)
            print(f"Numaralı nüshalar ({len(liste)} nüsha, {liste[0]['etiket']}–{liste[-1]['etiket']}): {hedef_nusha}")
        return

    tanim = json.loads((aday_dir / "aday-form-tanim.json").read_text(encoding="utf-8"))
    bos_pdf = aday_dir / "aday-form-bos.pdf"
    geo_json = aday_dir / "aday-form-geometri.json"
    geometri = sablon_uret(tanim, bos_pdf, geo_json)

    beklenen_veri = json.loads((pilot_dir / "beklenen.json").read_text(encoding="utf-8"))
    pilot_a = beklenen_veri["referans_formlar"]["PILOT-A"]

    sentetik_pdf = aday_dir / "aday-form-sentetik.pdf"
    _sentetik_pdf_uret(bos_pdf, geometri, pilot_a, sentetik_pdf)

    sentetik_150_pdf = aday_dir / "aday-form-sentetik-150dpi.pdf"
    _raster_kopya(sentetik_pdf, sentetik_150_pdf, dpi=150)

    stres_ciftleri_uret(bos_pdf, geometri, pilot_a, pilot_dir / "temiz.pdf", aday_dir)

    # aday-v2: aynı form, her nüshaya benzersiz nüsha kodu (#105). Örnek olarak 3 numaralı nüsha.
    v2_tanim_yol = aday_dir / "aday-form-v2-tanim.json"
    if v2_tanim_yol.is_file():
        v2_tanim = json.loads(v2_tanim_yol.read_text(encoding="utf-8"))
        v2_bos_pdf = aday_dir / "aday-form-v2-bos.pdf"
        v2_geo = sablon_uret(v2_tanim, v2_bos_pdf, aday_dir / "aday-form-v2-geometri.json")
        numarali_nushalar_uret(v2_bos_pdf, v2_geo, [1, 2, 3], aday_dir / "aday-form-v2-nushalar-ornek.pdf")

    turler_tanim_yol = aday_dir / "turler-ornek-tanim.json"
    turler_beklenen_yol = aday_dir / "turler-ornek-beklenen.json"
    if turler_tanim_yol.is_file():
        turler_tanim = json.loads(turler_tanim_yol.read_text(encoding="utf-8"))
        turler_bos_pdf = aday_dir / "turler-ornek-bos.pdf"
        turler_geo_json = aday_dir / "turler-ornek-geometri.json"
        turler_geo = sablon_uret(turler_tanim, turler_bos_pdf, turler_geo_json)
        if turler_beklenen_yol.is_file():
            turler_veri = json.loads(turler_beklenen_yol.read_text(encoding="utf-8"))
            turler_ref = turler_veri["referans_formlar"]["TURLER-A"]
            _sentetik_pdf_uret(
                turler_bos_pdf, turler_geo, turler_ref, aday_dir / "turler-ornek-sentetik.pdf"
            )

    print(f"Üretildi ({geometri['toplam_sayfa']} sayfa, türler={len(DESTEKLENEN_TURLER)}): {aday_dir}")


if __name__ == "__main__":
    main()
