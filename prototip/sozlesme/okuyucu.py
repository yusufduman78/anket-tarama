"""Geometri sözleşmesine dayalı okuyucu, Aşama 1: beşli ölçek (karar 0003, #68).

Okuyucu formu yalnızca sözleşmeden (`geometri.json`) ve o sözleşmeyle üretilmiş boş baskıdan tanır:

1. Sayfa hizalama: 4 köşe karesi bulunur, dört köşenin dikdörtgen ve beklenen boyutta olduğu
   denetlenir, tek bir perspektif dönüşümüyle sayfa şablon boyutuna düzleştirilir. Sayfa ve
   şablon 16 bitlik optik koddan tanınır; 180° ters taramada kod ancak ters eşlemeyle tutar.
   Kod eşiği sayfanın kendi bitlerinden hesaplanır (gerçek baskıda kod kareleri yarım ton gri
   basılıyor; sabit eşik onları boş sayıyordu, #68).
2. Kutu başına yerel eşleme: Her kutunun basılı çerçevesi şablonla ±1 mm içinde yeniden
   eşlenir. Tarayıcının sayfa boyunca değişen küçük ölçek farkı (gerçek taramada 0,5–0,6 mm)
   kutu kenarını ölçüme sızdırmaz. Çerçeve bulunamazsa satır incelemeye gider.
3. İşaret: Kutunun iç kısmında şablon farkı ölçülür (doluluk oranı). Ayrıca kutuda küçük ama
   koyu bir iz (kalem noktası, kısa dokunuş) aranır; işaret sayılmayan bir kutuda böyle bir iz
   varsa satır otomatik "boş" ya da "tek seçim" sayılmaz, incelemeye gider.

Kodla ilgili olmayan her belirsizlik (hizalanamayan sayfa, okunamayan kod, eksik ya da tekrarlanan
sayfa, gruplanmamış çok sayfalı girdi) formu ya da ilgili satırları incelemeye gönderir.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import pymupdf

DPI = 300                    # şablonun ve ölçümün çözünürlüğü
A4_MM = (210.0, 297.0)

# Köşe kareleri
KOSE_ARAMA_MM = 16.0         # beklenen köşe merkezinin çevresinde arama yarıçapı
KOSE_KARSITLIK = 60          # arama bölgesinde en az bu kadar gri düzeyi fark olmalı
KOSE_KENAR_TOLERANS = 0.015  # dört kenarın ölçekleri birbirinden en çok bu kadar ayrılabilir
KOSE_OLCEK_ARALIGI = (0.90, 1.10)  # sayfanın beklenen boyuta göre ölçeği

# Optik kod
KOD_KARSITLIK = 60           # dolu ve boş bit ortalamaları arasında en az bu kadar fark

# Kutu ölçümü
YEREL_ARAMA_MM = 1.0         # kutu çerçevesinin yeniden eşlendiği en büyük kayma
YEREL_CERCEVE_PAY_MM = 1.5   # eşlemede kutunun çevresinden alınan bant
YEREL_ESLESME_EN_AZ = 0.35   # çerçeve eşlemesinin en düşük normalleştirilmiş benzerliği
KUTU_IC_PAY_MM = 0.6         # ölçümde kutu kenarından içeri bırakılan pay
FARK_ESIK = 40               # şablon farkında işaret pikseli
ISARET_ESIK = 0.035          # bu oranın üstü işaretli
BELIRSIZ_ESIK = 0.015        # bu oranla ISARET_ESIK arası belirsiz

# İz denetimi: işaret sayılmayan kutuda küçük ama koyu iz
IZ_FARK = 25                 # iz bileşenini oluşturan en düşük şablon farkı
IZ_KOYU = 150                # bileşenin en koyu pikselinde en az bu kadar fark
IZ_EN_AZ_MM2 = 0.04          # bileşenin en az alanı (300 dpi'de ~6 piksel)

INCELEME = "insan incelemesi gerekli"
KABUL = "otomatik kabul"


@dataclass
class Sozlesme:
    geometri: dict
    sablonlar: dict[int, np.ndarray]  # sayfa no -> boş baskının DPI'deki gri görüntüsü
    px_mm: float = DPI / 25.4
    kaynak: str = ""

    @property
    def boyut(self) -> tuple[int, int]:
        h, w = self.sablonlar[1].shape
        return w, h

    def mm_px(self, x_mm: float, y_mm: float) -> tuple[float, float]:
        w, h = self.boyut
        sw, sh = self.geometri.get("sayfa_boyutu_mm", {}).get("w", A4_MM[0]), \
            self.geometri.get("sayfa_boyutu_mm", {}).get("h", A4_MM[1])
        return x_mm * w / sw, y_mm * h / sh

    def kutu_px(self, k: dict, pay_mm: float = 0.0) -> tuple[int, int, int, int]:
        x0, y0 = self.mm_px(k["x_mm"] + pay_mm, k["y_mm"] + pay_mm)
        x1, y1 = self.mm_px(k["x_mm"] + k["w_mm"] - pay_mm, k["y_mm"] + k["h_mm"] - pay_mm)
        return int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))


def sozlesme_yukle(geometri_json: str | Path, bos_pdf: str | Path) -> Sozlesme:
    """Sözleşmeyi ve onunla üretilmiş boş baskıyı yükle."""
    geometri = json.loads(Path(geometri_json).read_text(encoding="utf-8"))
    sablonlar = {}
    with pymupdf.open(bos_pdf) as doc:
        if len(doc) != geometri["toplam_sayfa"]:
            raise ValueError(f"boş baskı {len(doc)} sayfa, sözleşme {geometri['toplam_sayfa']} sayfa diyor")
        for no, sayfa in enumerate(doc, start=1):
            pix = sayfa.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY, alpha=False)
            sablonlar[no] = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()
    return Sozlesme(geometri, sablonlar, kaynak=str(geometri_json))


# --------------------------------------------------------------------------- girdi

def pdf_sayfalari(yol: str | Path) -> list[np.ndarray]:
    """Taranmış PDF'te gömülü sayfa görüntüsünü, vektör PDF'te DPI'de çizilmiş sayfayı döndür."""
    sayfalar = []
    with pymupdf.open(yol) as doc:
        for sayfa in doc:
            resimler = sayfa.get_images(full=True)
            gri = None
            if len(resimler) == 1 and not sayfa.get_text("text").strip():
                bilgi = doc.extract_image(resimler[0][0])
                gri = cv2.imdecode(np.frombuffer(bilgi["image"], np.uint8), cv2.IMREAD_GRAYSCALE)
            if gri is None:
                pix = sayfa.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY, alpha=False)
                gri = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()
            sayfalar.append(gri)
    return sayfalar


def girdi_goruntuleri(girdi) -> list[np.ndarray]:
    if isinstance(girdi, np.ndarray):
        return [girdi]
    if isinstance(girdi, (list, tuple)):
        return [g for parca in girdi for g in girdi_goruntuleri(parca)]
    if str(girdi).lower().endswith(".pdf"):
        return pdf_sayfalari(girdi)
    gri = cv2.imdecode(np.fromfile(str(girdi), np.uint8), cv2.IMREAD_GRAYSCALE)
    if gri is None:
        raise ValueError(f"görüntü okunamadı: {girdi}")
    return [gri]


# --------------------------------------------------------------------------- sayfa hizalama

def isik_dengele(gri: np.ndarray) -> np.ndarray:
    """Kâğıt zeminini düzleştir (gölge, tarayıcı ışık farkı)."""
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))
    zemin = cv2.GaussianBlur(cv2.morphologyEx(gri, cv2.MORPH_CLOSE, k), (0, 0), 31 / 3)
    return cv2.divide(gri, np.maximum(zemin, 1), scale=255)


def kose_bul(gri: np.ndarray, s: Sozlesme) -> list[tuple[float, float]] | None:
    """Sözleşmedeki sırayla dört köşe karesinin merkezini bul; bulunamazsa None."""
    gh, gw = gri.shape
    px_mm = gw / A4_MM[0]
    ki = s.geometri["kose_isaretleri"]
    bek_alan = (ki["boyut_mm"] * px_mm) ** 2
    r = KOSE_ARAMA_MM * px_mm
    bulunan = []
    for m in ki["merkezler_mm"]:
        cx, cy = m["x_mm"] * gw / A4_MM[0], m["y_mm"] * gh / A4_MM[1]
        x0, x1 = max(0, int(cx - r)), min(gw, int(cx + r))
        y0, y1 = max(0, int(cy - r)), min(gh, int(cy + r))
        roi = gri[y0:y1, x0:x1]
        if roi.size == 0 or int(roi.max()) - int(roi.min()) < KOSE_KARSITLIK:
            return None
        _, bw = cv2.threshold(roi, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        n, _, st, mer = cv2.connectedComponentsWithStats(bw)
        en_iyi = None
        for i in range(1, n):
            w, h, alan = st[i, cv2.CC_STAT_WIDTH], st[i, cv2.CC_STAT_HEIGHT], st[i, cv2.CC_STAT_AREA]
            if not (0.40 * bek_alan <= alan <= 2.4 * bek_alan) or not (0.65 <= w / max(1, h) <= 1.55):
                continue
            doluluk = alan / max(1, w * h)
            if doluluk < 0.70:
                continue
            gx, gy = x0 + float(mer[i][0]), y0 + float(mer[i][1])
            skor = np.hypot(gx - cx, gy - cy) - doluluk * 5.0
            if en_iyi is None or skor < en_iyi[0]:
                en_iyi = (skor, gx, gy)
        if en_iyi is None:
            return None
        bulunan.append((en_iyi[1], en_iyi[2]))
    return bulunan


def kose_tutarliligi(kose: list[tuple[float, float]], gri_genislik: int, s: Sozlesme) -> str | None:
    """Dört köşe beklenen dikdörtgeni oluşturmuyorsa gerekçe döndür (yanlış kare seçimi, kıvrık kâğıt)."""
    m = s.geometri["kose_isaretleri"]["merkezler_mm"]
    px_mm = gri_genislik / A4_MM[0]
    k = np.array(kose)
    beklenen = np.array([(p["x_mm"], p["y_mm"]) for p in m])
    olcekler = []
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0), (0, 2), (1, 3)):
        olcekler.append(np.linalg.norm(k[a] - k[b]) / px_mm / np.linalg.norm(beklenen[a] - beklenen[b]))
    olcekler = np.array(olcekler)
    if not (KOSE_OLCEK_ARALIGI[0] <= olcekler.mean() <= KOSE_OLCEK_ARALIGI[1]):
        return f"sayfa ölçeği {olcekler.mean():.3f}"
    if olcekler.max() - olcekler.min() > KOSE_KENAR_TOLERANS * 2:
        return f"köşeler dikdörtgen değil (kenar ölçekleri {olcekler.min():.3f}–{olcekler.max():.3f})"
    return None


def optik_kod_coz(duz: np.ndarray, s: Sozlesme) -> tuple[int | None, list[int], str | None]:
    """Düzleştirilmiş sayfadaki optik kodu çöz: (sayfa no, bitler, hata gerekçesi)."""
    oc = s.geometri["optik_kod"]
    pay = min(0.8, round(oc["boyut_mm"] * 0.2, 2))
    ortalamalar = []
    for i in range(oc["bit_sayisi"]):
        k = {"x_mm": oc["x0_mm"] + i * oc["adim_mm"], "y_mm": oc["y0_mm"],
             "w_mm": oc["boyut_mm"], "h_mm": oc["boyut_mm"]}
        x0, y0, x1, y1 = s.kutu_px(k, pay_mm=pay)
        ortalamalar.append(float(duz[y0:y1, x0:x1].mean()))
    if max(ortalamalar) - min(ortalamalar) < KOD_KARSITLIK:
        return None, [], "optik kod karşıtlığı yetersiz"
    esik = (max(ortalamalar) + min(ortalamalar)) / 2
    bitler = [1 if o < esik else 0 for o in ortalamalar]
    bas, son = oc["baslangic_bitler"], oc["bitis_bitler"]
    sb, pb = int(oc["sablon_kodu_bit_sayisi"]), int(oc["sayfa_bit_sayisi"])
    if bitler[:len(bas)] != bas or bitler[-len(son):] != son:
        return None, bitler, "optik kod çerçevesi tutmuyor"
    veri = bitler[len(bas):len(bas) + sb + pb]
    if sum(veri) % 2 != bitler[len(bas) + sb + pb]:
        return None, bitler, "optik kod paritesi tutmuyor"
    sablon_kodu = int("".join(map(str, veri[:sb])), 2)
    sayfa_no = int("".join(map(str, veri[sb:])), 2)
    if sablon_kodu != s.geometri["sablon_kodu"]:
        return None, bitler, f"başka şablonun kodu ({sablon_kodu})"
    if oc["sayfalar"].get(str(sayfa_no)) != bitler:
        return None, bitler, f"sözleşmede olmayan sayfa ({sayfa_no})"
    return sayfa_no, bitler, None


@dataclass
class Hizalama:
    basarili: bool
    sayfa: int | None = None
    goruntu: np.ndarray | None = None
    dondurme_180: bool = False
    gerekce: str | None = None
    notlar: list[str] = field(default_factory=list)

    def ozet(self) -> dict:
        return {"basarili": self.basarili, "sayfa": self.sayfa, "dondurme_180": self.dondurme_180,
                "gerekce": self.gerekce, "notlar": self.notlar}


def sayfa_hizala(gri: np.ndarray, s: Sozlesme) -> Hizalama:
    kose = kose_bul(gri, s)
    if kose is None:
        return Hizalama(False, gerekce="kose_bulunamadi")
    tutarsiz = kose_tutarliligi(kose, gri.shape[1], s)
    if tutarsiz:
        return Hizalama(False, gerekce="kose_tutarsiz", notlar=[tutarsiz])
    hedef = np.float32([s.mm_px(m["x_mm"], m["y_mm"]) for m in s.geometri["kose_isaretleri"]["merkezler_mm"]])
    w, h = s.boyut
    notlar = []
    for ters, h_noktalar in ((False, hedef), (True, np.roll(hedef, 2, axis=0))):
        H = cv2.getPerspectiveTransform(np.float32(kose), h_noktalar)
        ham = cv2.warpPerspective(gri, H, (w, h), flags=cv2.INTER_LINEAR, borderValue=255)
        # Kod ışık dengelemeden önce okunur: dengeleme, kod karesinden büyük düz gri alanları
        # zemin sayıp beyaza çekebilir.
        sayfa, _, hata = optik_kod_coz(ham, s)
        if sayfa is not None:
            return Hizalama(True, sayfa, isik_dengele(ham), ters, notlar=notlar)
        notlar.append(f"{'180°' if ters else '0°'}: {hata}")
    return Hizalama(False, gerekce="optik_kod_okunamadi", notlar=notlar)


# --------------------------------------------------------------------------- kutu ölçümü

@dataclass
class KutuOlcumu:
    oran: float
    iz: bool
    kayma_px: tuple[int, int]
    eslesme: float


def kutu_olc(duz: np.ndarray, sablon: np.ndarray, k: dict, s: Sozlesme) -> KutuOlcumu:
    """Kutuyu çerçevesiyle yerel olarak eşle, iç kısmında doluluk ve koyu iz ölç."""
    r = int(round(YEREL_ARAMA_MM * s.px_mm))
    X0, Y0, X1, Y1 = s.kutu_px(k, pay_mm=-YEREL_CERCEVE_PAY_MM)
    H, W = duz.shape
    if X0 - r < 0 or Y0 - r < 0 or X1 + r > W or Y1 + r > H:
        return KutuOlcumu(0.0, False, (0, 0), 0.0)
    # Eşleme yalnız basılı çerçevenin çevresindeki şeritle yapılır; kutu içindeki işaret
    # (büyük X, dolu daire) eşlemeyi kendine çekmesin.
    maske = np.zeros((Y1 - Y0, X1 - X0), np.float32)
    ic = int(round((YEREL_CERCEVE_PAY_MM + KUTU_IC_PAY_MM + YEREL_ARAMA_MM) * s.px_mm))
    maske[:, :] = 1.0
    if ic * 2 < min(maske.shape):
        maske[ic:-ic, ic:-ic] = 0.0
    sonuc = cv2.matchTemplate(255 - duz[Y0 - r:Y1 + r, X0 - r:X1 + r].astype(np.float32),
                              255 - sablon[Y0:Y1, X0:X1].astype(np.float32), cv2.TM_CCORR_NORMED, mask=maske)
    sonuc = np.nan_to_num(sonuc, nan=0.0, posinf=0.0, neginf=0.0)
    _, eslesme, _, yer = cv2.minMaxLoc(sonuc)
    dx, dy = yer[0] - r, yer[1] - r
    x0, y0, x1, y1 = s.kutu_px(k, pay_mm=KUTU_IC_PAY_MM)
    tarama = duz[y0 + dy:y1 + dy, x0 + dx:x1 + dx].astype(np.int16)
    fark = np.clip(sablon[y0:y1, x0:x1].astype(np.int16) - tarama, 0, 255).astype(np.uint8)
    oran = float((fark > FARK_ESIK).mean())
    n, etiket, st, _ = cv2.connectedComponentsWithStats((fark > IZ_FARK).astype(np.uint8), connectivity=8)
    en_az = IZ_EN_AZ_MM2 * s.px_mm ** 2
    iz = any(st[i, cv2.CC_STAT_AREA] >= en_az and int(fark[etiket == i].max()) >= IZ_KOYU for i in range(1, n))
    return KutuOlcumu(round(oran, 4), iz, (dx, dy), round(float(eslesme), 3))


def kayit(kod, durum, deger, karar, gerekce=None, **ek) -> dict:
    k = {"alan_kodu": kod, "durum": durum, "deger": deger, "inceleme_karari": karar}
    if gerekce:
        k["inceleme_gerekcesi"] = gerekce
    k.update(ek)
    return k


def olcek_satiri_oku(duz: np.ndarray, sablon: np.ndarray, satir: dict, s: Sozlesme) -> dict:
    """Tek seçimli ölçek satırı: tek işaret otomatik kabul; belirsiz, iz, çoklu incelemeye."""
    olcumler = [kutu_olc(duz, sablon, k, s) for k in satir["kutular"]]
    ek = {"doluluk": [o.oran for o in olcumler],
          "iz": [k["secenek"] for k, o in zip(satir["kutular"], olcumler) if o.iz and o.oran < ISARET_ESIK],
          "kayma_px": [list(o.kayma_px) for o in olcumler]}
    kod = satir["alan_kodu"]
    r = int(round(YEREL_ARAMA_MM * s.px_mm))
    if any(o.eslesme < YEREL_ESLESME_EN_AZ or max(map(abs, o.kayma_px)) >= r for o in olcumler):
        return kayit(kod, "belirsiz", None, INCELEME, "yerel_hizalama_belirsiz",
                     eslesme=[o.eslesme for o in olcumler], **ek)
    secenek = [k["secenek"] for k in satir["kutular"]]
    isaretli = [n for n, o in zip(secenek, olcumler) if o.oran >= ISARET_ESIK]
    belirsiz = [n for n, o in zip(secenek, olcumler) if BELIRSIZ_ESIK <= o.oran < ISARET_ESIK]
    if belirsiz:
        return kayit(kod, "belirsiz", None, INCELEME, "belirsiz_isaret", **ek)
    if ek["iz"]:
        return kayit(kod, "belirsiz", None, INCELEME, "kutuda_iz", **ek)
    if len(isaretli) > 1:
        return kayit(kod, "çoklu", ";".join(map(str, isaretli)), INCELEME, "coklu_isaret", **ek)
    if len(isaretli) == 1:
        return kayit(kod, "tek seçim", str(isaretli[0]), KABUL, **ek)
    return kayit(kod, "boş", None, KABUL, **ek)


# Soru türü -> satır okuyucu. Sözleşmede tür alanı gelene kadar (#67) ölçek satırları "olcek" sayılır.
TUR_OKUYUCULARI = {"olcek": olcek_satiri_oku}


# --------------------------------------------------------------------------- form

def oku(girdi, s: Sozlesme, sayfa_gruplamasi: str | None = None) -> dict:
    """Bir nüshanın sayfalarını oku.

    girdi: PDF yolu, görüntü yolu, gri görüntü ya da bunların listesi.
    sayfa_gruplamasi: Birden çok sayfanın aynı nüshaya ait olduğu dışarıdan doğrulanmışsa
    "doğrulanmış"; verilmezse çok sayfalı girdi birleştirilmez ve incelemeye gider.
    """
    goruntuler = girdi_goruntuleri(girdi)
    g = s.geometri
    sonuc = {"girdi": girdi if isinstance(girdi, (str, Path)) else None, "sablon_surumu": g["sablon_surumu"],
             "sayfa_sayisi": len(goruntuler), "notlar": [], "alanlar": []}
    hizalamalar = [sayfa_hizala(gri, s) for gri in goruntuler]
    sonuc["hizalama"] = [h.ozet() for h in hizalamalar]
    for i, h in enumerate(hizalamalar):
        if not h.basarili:
            sonuc["notlar"].append(f"sayfa {i + 1}: hizalanamadı ({h.gerekce}; {'; '.join(h.notlar)})")
    basarisiz = [h for h in hizalamalar if not h.basarili]
    if basarisiz:
        sonuc.update(birlesik_form_sayisi=0, inceleme_karari=INCELEME, inceleme_gerekcesi=basarisiz[0].gerekce)
        return sonuc
    if len(goruntuler) > 1 and sayfa_gruplamasi != "doğrulanmış":
        sonuc.update(birlesik_form_sayisi=0, inceleme_karari=INCELEME, inceleme_gerekcesi="belirsiz_eslesme")
        return sonuc
    sayfalar = [h.sayfa for h in hizalamalar]
    if len(set(sayfalar)) != len(sayfalar):
        sonuc.update(birlesik_form_sayisi=0, inceleme_karari=INCELEME, inceleme_gerekcesi="tekrarlanan_sayfa")
        return sonuc
    sonuc["birlesik_form_sayisi"] = 1
    sonuc["sayfa_sira_hatasi"] = sayfalar != sorted(sayfalar)
    sonuc["ters_sayfalar"] = [i + 1 for i, h in enumerate(hizalamalar) if h.dondurme_180]
    eldeki = {h.sayfa: h.goruntu for h in hizalamalar}
    sonuc["eksik_sayfalar"] = [p for p in range(1, g["toplam_sayfa"] + 1) if p not in eldeki]

    for satir in g["olcek_satirlari"]:
        tur = satir.get("soru_turu", "olcek")
        if satir["sayfa"] not in eldeki:
            sonuc["alanlar"].append(kayit(satir["alan_kodu"], "belirsiz", None, INCELEME, "eksik_sayfa"))
            continue
        okuyucu = TUR_OKUYUCULARI.get(tur)
        if okuyucu is None:
            sonuc["alanlar"].append(kayit(satir["alan_kodu"], "belirsiz", None, INCELEME, "desteklenmeyen_tur", tur=tur))
            continue
        sonuc["alanlar"].append(okuyucu(eldeki[satir["sayfa"]], s.sablonlar[satir["sayfa"]], satir, s))
    return sonuc
