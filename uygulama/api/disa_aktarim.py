"""Sonuçların insan okuyabilir dışa aktarımı: soru adlı tablo ve Excel (.xlsx) dosyası (#103).

Katman A/B dosyaları analiz için aynen kalır. Bu modül Sonuçlar ekranındaki tablo ve "Excel olarak
indir" için soru kodlarını (OLCEK_01) okunur adlara ("Soru 1") çevirir. Excel dosyası ek kütüphane
gerektirmeden, standart kütüphaneyle yazılır.
"""

from __future__ import annotations

import codecs
import csv
import io
import json
import re
from xml.sax.saxutils import escape
import zipfile

# Katman B'nin analizde gerekmeyen teknik sütunları; Excel'e ve ekran tablosuna alınmaz.
TEKNIK_SUTUNLAR = {
    "sablon_surumu",
    "birlesik_form_sayisi",
    "otomatik_kabul_sayisi",
    "inceleme_sayisi",
    "eksik_alan_sayisi",
    "sayfa_sira_hatasi",
    "kaynak_girdi",
}
# Bu türlerde Excel'e seçenek kodu yerine seçeneğin adı yazılır (ör. Cinsiyet: "Kadın").
ETIKETLE_YAZILAN_TURLER = {"tek_secim", "evet_hayir"}


def _secenekler(alan: dict) -> dict[str, str]:
    ham = alan.get("secenekler") or []
    if isinstance(ham, str):
        try:
            ham = json.loads(ham)
        except ValueError:
            ham = []
    return {str(s.get("kod")): str(s.get("etiket", "")) for s in ham if isinstance(s, dict) and s.get("kod") is not None}


def soru_sozlugu(geometri: dict) -> dict[str, dict]:
    """Alan kodu → {ad, metin, tur, secenekler}. Ölçek soruları sırayla "Soru 1", "Soru 2"…"""
    sozluk: dict[str, dict] = {}
    olcek_no = acik_no = 0
    gruplar = [
        geometri.get("ust_alanlar") or [],
        geometri.get("alanlar") or [],
        geometri.get("olcek_satirlari") or [],
        geometri.get("acik_uclu_alanlar") or [],
    ]
    for grup in gruplar:
        for alan in grup:
            kod = alan.get("alan_kodu")
            if not kod or kod in sozluk:
                continue
            tur = alan.get("soru_turu", "")
            metin = str(alan.get("metin") or alan.get("etiket") or kod)
            if tur == "olcek":
                olcek_no += 1
                ad = f"Soru {olcek_no}"
            elif tur == "acik_uclu":
                acik_no += 1
                ad = f"Açık uçlu {acik_no}"
            else:
                ad = str(alan.get("etiket") or alan.get("metin") or kod)
            sozluk[kod] = {"ad": ad, "metin": metin, "tur": tur, "secenekler": _secenekler(alan)}
    return sozluk


def sonuc_tablosu(sutunlar: list[str], satirlar: list[dict], sozluk: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """Ekran ve Excel için sütunlar ([{kod, ad, metin}]) ve satırlar (kod → görünen değer)."""
    goster = [s for s in sutunlar if s not in TEKNIK_SUTUNLAR]
    # Formdaki sıra: üst bilgi, ölçek, açık uçlu; sözlükte olmayanlar (form_id) başta kalır.
    sira = {kod: i for i, kod in enumerate(sozluk)}
    goster.sort(key=lambda kod: (kod in sira, sira.get(kod, 0)))
    basliklar = []
    for kod in goster:
        if kod == "form_id":
            basliklar.append({"kod": kod, "ad": "Form", "metin": "Formun nüsha numarası ya da dosya adı"})
        else:
            bilgi = sozluk.get(kod, {})
            basliklar.append({
                "kod": kod,
                "ad": bilgi.get("ad", kod),
                "metin": bilgi.get("metin", kod),
                # Ekrandaki özet grafikleri için: soru türü ve formdaki sırasıyla şıklar.
                "tur": bilgi.get("tur", ""),
                "secenekler": [{"kod": k, "etiket": e} for k, e in (bilgi.get("secenekler") or {}).items()],
            })
    yeni_satirlar = []
    for satir in satirlar:
        # Hiç okunamamış formun (eşleşmeyen sayfa, köşe bulunamadı) bütün cevapları boştur; Excel'de
        # boş bırakılmış bir formdan ayırt edilemeyip örneklem sayısını şişirmesin diye alınmaz.
        if str(satir.get("birlesik_form_sayisi", "")).strip() == "0":
            continue
        yeni = {}
        for kod in goster:
            deger = satir.get(kod) or ""
            bilgi = sozluk.get(kod)
            if deger and bilgi and bilgi["tur"] in ETIKETLE_YAZILAN_TURLER:
                deger = ";".join(bilgi["secenekler"].get(p, p) for p in deger.split(";"))
            yeni[kod] = deger
        yeni_satirlar.append(yeni)
    return basliklar, yeni_satirlar


# --- İndirilen dosyalarda kişisel bilgi -------------------------------------------------------------

# Kararı veren bilgisayar hesabı denetim kaydında kalır (geri alma ve kararların yeniden yüklenmesi
# buna dayanır), ama paylaşılan çıktılara girmez (#137 incelemesi, repo herkese açık).
KISISEL_SUTUNLAR = ("duzelten_kullanici",)
# Tam dosya yolu bilgisayar hesabını içerir (/Users/<ad>/…, C:\\Users\\<ad>\\…); yalnız dosya adı kalır.
YOL_SUTUNLARI = ("kirpim_referansi", "kaynak_goruntu", "kaynak_girdi")


def _dosya_adi(deger):
    return re.split(r"[\\/]", deger)[-1] if isinstance(deger, str) and deger else deger


def kisisel_sutunsuz(icerik: bytes, ad: str) -> bytes:
    """CSV ya da JSONL içeriğinden kişisel sütunları çıkarır; biçimi (BOM, satır sonu) korur."""
    if ad.endswith(".jsonl"):
        satirlar = []
        # JSONL kayıtlarını LF ayırır. Yanıtın içindeki Unicode ayırıcılar veriye aittir.
        for satir in icerik.decode("utf-8").split("\n"):
            if not satir.strip():
                continue
            kayit = json.loads(satir)
            for k in KISISEL_SUTUNLAR:
                kayit.pop(k, None)
            for k in YOL_SUTUNLARI:
                if k in kayit:
                    kayit[k] = _dosya_adi(kayit[k])
            satirlar.append(json.dumps(kayit, ensure_ascii=False))
        return ("\n".join(satirlar) + ("\n" if satirlar else "")).encode("utf-8")
    if ad.endswith(".csv"):
        bom = icerik.startswith(codecs.BOM_UTF8)
        metin = icerik.decode("utf-8-sig")
        okuyucu = list(csv.reader(io.StringIO(metin, newline="")))
        if not okuyucu:
            return icerik
        atilacak = {i for i, b in enumerate(okuyucu[0]) if b in KISISEL_SUTUNLAR}
        yollar = {i for i, b in enumerate(okuyucu[0]) if b in YOL_SUTUNLARI}
        if not atilacak and not yollar:
            return icerik
        cikti = io.StringIO(newline="")
        yazici = csv.writer(cikti, lineterminator="\r\n" if "\r\n" in metin else "\n")
        yazici.writerow([h for i, h in enumerate(okuyucu[0]) if i not in atilacak])
        for satir in okuyucu[1:]:
            yazici.writerow([_dosya_adi(h) if i in yollar else h for i, h in enumerate(satir) if i not in atilacak])
        return (codecs.BOM_UTF8 if bom else b"") + cikti.getvalue().encode("utf-8")
    return icerik


# --- En küçük geçerli .xlsx yazıcısı -------------------------------------------------------------

_YASAK_KARAKTER = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
_OLCEK_SAYISI = re.compile(r"[1-9][0-9]{0,13}")


def _sutun_harfi(i: int) -> str:
    harf = ""
    i += 1
    while i:
        i, kalan = divmod(i - 1, 26)
        harf = chr(65 + kalan) + harf
    return harf


def _hucre(ref: str, deger, kalin: bool) -> str:
    stil = ' s="1"' if kalin else ""
    if isinstance(deger, (int, float)):
        return f'<c r="{ref}"{stil}><v>{deger}</v></c>'
    metin = escape(_YASAK_KARAKTER.sub("", str(deger)))
    return f'<c r="{ref}" t="inlineStr"{stil}><is><t xml:space="preserve">{metin}</t></is></c>'


def _sayfa_xml(satirlar: list[list]) -> str:
    govde = []
    for r, satir in enumerate(satirlar, start=1):
        hucreler = "".join(
            _hucre(f"{_sutun_harfi(c)}{r}", d, r == 1) for c, d in enumerate(satir) if d not in (None, "")
        )
        govde.append(f'<row r="{r}">{hucreler}</row>')
    # Sütun genişliği içeriğe göre (en az 8, en çok 60 karakter).
    sutun_sayisi = max((len(s) for s in satirlar), default=0)
    genislikler = [
        min(60, max(8, *(len(str(s[c])) + 2 for s in satirlar if c < len(s) and s[c] not in (None, ""))))
        if any(c < len(s) and s[c] not in (None, "") for s in satirlar) else 8
        for c in range(sutun_sayisi)
    ]
    cols = "".join(
        f'<col min="{c + 1}" max="{c + 1}" width="{g}" customWidth="1"/>' for c, g in enumerate(genislikler)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        "</sheetView></sheetViews>"
        + (f"<cols>{cols}</cols>" if cols else "")
        + f'<sheetData>{"".join(govde)}</sheetData></worksheet>'
    )


def xlsx_yaz(sayfalar: list[tuple[str, list[list]]]) -> bytes:
    """[(sayfa adı, satırlar)] → .xlsx baytları. İlk satır kalın başlık olarak dondurulur."""
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            + "".join(
                f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                for i in range(1, len(sayfalar) + 1)
            )
            + "</Types>",
        )
        z.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>",
        )
        z.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
            + "".join(
                f'<sheet name="{escape(ad[:31])}" sheetId="{i}" r:id="rId{i}"/>'
                for i, (ad, _) in enumerate(sayfalar, start=1)
            )
            + "</sheets></workbook>",
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(
                f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                f'Target="worksheets/sheet{i}.xml"/>'
                for i in range(1, len(sayfalar) + 1)
            )
            + f'<Relationship Id="rId{len(sayfalar) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            "</Relationships>",
        )
        z.writestr(
            "xl/styles.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
            "</styleSheet>",
        )
        for i, (_, satirlar) in enumerate(sayfalar, start=1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", _sayfa_xml(satirlar))
    return tampon.getvalue()


def sonuc_excel(basliklar: list[dict], satirlar: list[dict], sozluk: dict[str, dict]) -> bytes:
    """İki sayfa: "Yanıtlar" (form başına bir satır) ve "Sorular" (sütun adı → soru metni, seçenekler)."""
    olcek_kodlari = {kod for kod, bilgi in sozluk.items() if bilgi["tur"] == "olcek"}
    yanitlar: list[list[str | int]] = [[b["ad"] for b in basliklar]]
    for satir in satirlar:
        hucreler: list[str | int] = []
        for baslik in basliklar:
            kod = baslik["kod"]
            deger = satir.get(kod, "")
            if kod in olcek_kodlari and isinstance(deger, str) and _OLCEK_SAYISI.fullmatch(deger):
                deger = int(deger)
            hucreler.append(deger)
        yanitlar.append(hucreler)
    sorular = [["Sütun", "Soru", "Seçenekler", "Kod"]]
    for b in basliklar:
        if b["kod"] == "form_id":
            continue
        bilgi = sozluk.get(b["kod"], {})
        secenek = bilgi.get("secenekler") or {}
        sorular.append([b["ad"], b["metin"], ", ".join(f"{k} = {v}" for k, v in secenek.items()), b["kod"]])
    return xlsx_yaz([("Yanıtlar", yanitlar), ("Sorular", sorular)])
