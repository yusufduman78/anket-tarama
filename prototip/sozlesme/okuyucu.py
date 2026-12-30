"""Geometri sözleşmesine dayalı okuyucu: kutulu soru türleri (karar 0003, #68).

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
   koyu bir iz (kalem noktası, kısa dokunuş), seçili kutu içinde dağınık/çoklu parça (ör. "evet"
   gibi kısa kelime) ve kutular arası koridorda taşma olup olmadığı denetlenir. Hiç işaret bulunmayan
   satırda bastırmadan çizilmiş silik iz de aranır; şüpheli satır
   otomatik "boş" ya da "tek seçim" sayılmaz, incelemeye gider.

Kodla ilgili olmayan her belirsizlik (hizalanamayan sayfa, okunamayan kod, eksik ya da tekrarlanan
sayfa, gruplanmamış çok sayfalı girdi) formu ya da ilgili satırları incelemeye gönderir.
"""
from __future__ import annotations

import json
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import pymupdf

from .nusha_kodu import nusha_bitlerini_coz, nusha_kodu_etiketi, nusha_kodu_sozlesmesini_dogrula

DPI = 300                    # şablonun ve ölçümün çözünürlüğü
A4_MM = (210.0, 297.0)

# Köşe kareleri
KOSE_ARAMA_MM = 16.0         # beklenen köşe merkezinin çevresinde arama yarıçapı
KOSE_KARSITLIK = 60          # arama bölgesinde en az bu kadar gri düzeyi fark olmalı
KOSE_KENAR_TOLERANS = 0.015  # dört kenarın ölçekleri birbirinden en çok bu kadar ayrılabilir
KOSE_OLCEK_ARALIGI = (0.90, 1.10)  # sayfanın beklenen boyuta göre ölçeği

# Optik kod
KOD_KARSITLIK = 60           # dolu ve boş bit ortalamaları arasında en az bu kadar fark
KOD_BIT_MARJ_ORANI = 0.10    # bit ortalaması eşiğe karşıtlığın bu oranından yakınsa belirsiz sayılır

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

# Silik iz denetimi: satır "boş" sayılmadan önce, bastırmadan çizilmiş işaret aranır (#50).
# Yumuşatma kâğıt tozunu ve JPEG lekelerini dağıtır, soluk ama sürekli kalem çizgisini korur.
# Gerçek taramada (1 ve 9 Aralık): başka şıkkı işaretli satırların 760 boş kutusunda en büyük
# leke 0,36 mm² ve 0,85 mm; boş sanılan silik çarpı 1,15 mm² ve 2,29 mm.
SILIK_YUMUSATMA_PX = 2.0     # Gauss yumuşatmasının standart sapması
SILIK_FARK = 10              # yumuşatılmış şablon farkında silik iz pikseli
SILIK_EN_AZ_MM2 = 0.6        # izin en az alanı
SILIK_EN_AZ_MM = 1.4         # izin en az eni ya da boyu

# Şablon baskı maskesi (çerçeve ve açık gri tablo çizgilerini koridor/çevre farkından gizlemek için)
SABLON_MASKE_ESIK = 230             # aday-form-bos.pdf iç dikey çizgileri ~199 gri tonunda; < 230 maskelenmeli
SABLON_MASKE_GENISLEME_PX = 11      # tarayıcı hafif kaymalarına karşı şablon çizgisi genişletmesi

# Kutu içi tek/kompakt iz denetimi (0002 uyarlaması: kutuya yazılan kısa kelimeyi yakalar)
KOMPAKT_KAPANIS_PX = 5              # küçük kalem kırıklarını birleştiren eliptik morfoloji çekirdeği
KOMPAKT_IC_EN_AZ_MM2 = 0.04         # kutu içi bileşen en az alanı
KOMPAKT_CEVRE_YATAY_MM = 4.5        # kutu çevresi genişlik ölçüm yarıçapı
KOMPAKT_CEVRE_DIKEY_MM = 3.0        # kutu çevresi dikey pay (satır içi 1,0 mm payla sınırlı)
KOMPAKT_CEVRE_EN_AZ_MM2 = 0.12      # çevre sınırlayıcı kutusu bileşen en az alanı
KOMPAKT_KUTU_ICI_GENISLIK_MM = 5.5  # bu genişlik içinde birden çok parça varsa kelime/dağınık iz sayılır
# Parçalar kutu içinin enine ve boyuna bu oranını birlikte kaplıyorsa yazı değil işarettir
# (kesik çizgili çarpı, karalama, daire). Kutuya yazılan kısa kelime boyuna bu kadar yayılmaz.
KOMPAKT_ISARET_KAPSAMA = 0.6
# Bu istisna yalnız koyu işarete uygulanır. Silinmiş ya da çok silik iz (kutu içi mürekkebin 90.
# yüzdelik şablon farkı bunun altında) eskisi gibi incelemeye gider: boş mu işaretli mi insan karar verir.
# Gerçek taramada: kabul edilen işaretler 105–216, silinmiş iz 61.
KOMPAKT_ISARET_KOYULUK = 90

# Koridor taşması denetimi (#59 B3 uyarlaması: kutular arasına taşan ya da koridora konulan işaret)
KORIDOR_DIKEY_PAY_MM = 1.8          # satır üst/alt tablo çizgilerinden içeride bırakılan pay
KORIDOR_KENAR_PAY_MM = 1.5          # koridor bandının sol/sağ dış uç payı
KORIDOR_SECILI_PAY_MM = 2.0         # seçili kutu çevresinde büyük normal X işaretine tanınan pay
IPTAL_EGIM_UST_SINIR = 0.58          # tan(30°): iptal çizgisi sayılacak en dik eğim; çarpı kolu ~45°
KORIDOR_CERCEVE_DIS_MM = 0.8        # seçili olmayan kutunun yerel çerçeve maskesi dış payı
KORIDOR_BILESEN_EN_AZ_MM2 = 0.25    # tek koridor bileşeni en az alanı (gürültü/leke eleme)
KORIDOR_ALAN_ESIK_MM2 = 0.70        # toplam koridor alanı bu değer ve üstüyse incelemeye gider
# Seçili kutudaki işarete kopmadan bağlı taşma (tikin kuyruğu, çarpının kolu) koridor sayılmaz.
# Basılı kutu çerçevesi maskelendiği için çizgi çerçevede kesilir; bu kapanış o boşluğu kapatır.
KORIDOR_BAGLANTI_KAPANIS_MM = 0.8

INCELEME = "insan incelemesi gerekli"
KABUL = "otomatik kabul"


@dataclass
class Sozlesme:
    geometri: dict
    sablonlar: dict[int, np.ndarray]  # sayfa no -> boş baskının DPI'deki gri görüntüsü
    px_mm: float = DPI / 25.4
    kaynak: str = ""
    _sablon_dengeli: dict[int, np.ndarray] = field(default_factory=dict, repr=False)
    _sablon_maske: dict[int, np.ndarray] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        nusha_kodu_sozlesmesini_dogrula(self.geometri)

    @property
    def boyut(self) -> tuple[int, int]:
        h, w = self.sablonlar[1].shape
        return w, h

    @property
    def sayfa_mm(self) -> tuple[float, float]:
        sb = self.geometri.get("sayfa_boyutu_mm") or {}
        return float(sb.get("w", A4_MM[0])), float(sb.get("h", A4_MM[1]))

    def mm_px(self, x_mm: float, y_mm: float) -> tuple[float, float]:
        w, h = self.boyut
        sw, sh = self.sayfa_mm
        return x_mm * w / sw, y_mm * h / sh

    def kutu_px(self, k: dict, pay_mm: float = 0.0) -> tuple[int, int, int, int]:
        x0, y0 = self.mm_px(k["x_mm"] + pay_mm, k["y_mm"] + pay_mm)
        x1, y1 = self.mm_px(k["x_mm"] + k["w_mm"] - pay_mm, k["y_mm"] + k["h_mm"] - pay_mm)
        return int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))

    def sablon_yardimcilari(self, sayfa: int, sablon: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Sayfanın ışık dengeli şablonunu ve genişletilmiş baskı maskesini önbellekle."""
        if sayfa not in self._sablon_dengeli or self._sablon_dengeli[sayfa].shape != sablon.shape:
            self._sablon_dengeli[sayfa] = isik_dengele(sablon)
            bw = (sablon < SABLON_MASKE_ESIK).astype(np.uint8)
            cekirdek = np.ones((SABLON_MASKE_GENISLEME_PX, SABLON_MASKE_GENISLEME_PX), np.uint8)
            self._sablon_maske[sayfa] = cv2.dilate(bw, cekirdek) > 0
        return self._sablon_dengeli[sayfa], self._sablon_maske[sayfa]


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
    with pymupdf.open(yol) as doc:
        return [_pdf_sayfa_goruntusu(doc, sayfa) for sayfa in doc]


def _pdf_sayfa_goruntusu(doc, sayfa) -> np.ndarray:
    resimler = sayfa.get_images(full=True)
    gri = None
    if len(resimler) == 1 and not sayfa.get_text("text").strip():
        xref, _, _, _, _, renk_uzayi, _, _, filtre, _ = resimler[0]
        if renk_uzayi == "DeviceGray" and filtre == "DCTDecode":
            gri = _gomulu_goruntu_gri(doc, xref)
        else:
            # Renkli taramalarda ölçek eşiklerinin kullandığı gri tonları koru.
            bilgi = doc.extract_image(xref)
            gri = cv2.imdecode(np.frombuffer(bilgi["image"], np.uint8), cv2.IMREAD_GRAYSCALE)
    if gri is None:
        pix = sayfa.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY, alpha=False)
        gri = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()
    return gri


def _gomulu_goruntu_gri(doc, xref: int) -> np.ndarray | None:
    """Taranmış sayfanın gömülü gri JPEG görüntüsünü çöz.

    MuPDF ile çözülür, OpenCV ile değil. Bazı tarayıcılar (ör. Samsung SCX-6545) JPEG'e başlıkta
    yazdığından bir şerit (8 satır) fazla beyaz satır kodlar. libjpeg başlıktaki satırda durup
    "Corrupt JPEG data: N extraneous bytes before marker 0xd9" uyarısını her sayfa için stderr'e basıyor
    ve sunucu günlüğünü dolduruyordu. Görüntü iki yolda da eksiksizdir; MuPDF uyarı basmaz.
    """
    try:
        pix = pymupdf.Pixmap(doc, xref)
        if pix.n != 1:
            return None
    except (RuntimeError, ValueError):
        return None
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()


def sayfa_yukleyicileri(girdi) -> list:
    """`girdi_goruntuleri` ile aynı sırada, her sayfayı istenince yükleyen fonksiyonlar.

    Büyük destelerde bütün sayfaları aynı anda bellekte tutmamak için (#106): PDF sayfaları
    ve görüntü dosyaları her çağrıda diskten yeniden okunur. Bellekteki görüntüler olduğu gibi döner.
    """
    if isinstance(girdi, np.ndarray):
        return [lambda g=girdi: g]
    if isinstance(girdi, (list, tuple)):
        return [y for parca in girdi for y in sayfa_yukleyicileri(parca)]
    if str(girdi).lower().endswith(".pdf"):
        with pymupdf.open(girdi) as doc:
            sayfa_sayisi = doc.page_count

        def pdf_sayfasi(i: int, yol=girdi) -> np.ndarray:
            with pymupdf.open(yol) as doc:
                gri = _pdf_sayfa_goruntusu(doc, doc[i])
            pymupdf.TOOLS.store_shrink(100)  # MuPDF'in çözülmüş resim önbelleğini boşalt
            return gri

        return [lambda i=i: pdf_sayfasi(i) for i in range(sayfa_sayisi)]

    def goruntu(yol=girdi) -> np.ndarray:
        gri = cv2.imdecode(np.fromfile(str(yol), np.uint8), cv2.IMREAD_GRAYSCALE)
        if gri is None:
            raise ValueError(f"görüntü okunamadı: {yol}")
        return gri

    return [goruntu]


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
    sw, sh = s.sayfa_mm
    px_mm = gw / sw
    ki = s.geometri["kose_isaretleri"]
    bek_alan = (ki["boyut_mm"] * px_mm) ** 2
    r = KOSE_ARAMA_MM * px_mm
    bulunan = []
    for m in ki["merkezler_mm"]:
        cx, cy = m["x_mm"] * gw / sw, m["y_mm"] * gh / sh
        x0, x1 = max(0, int(cx - r)), min(gw, int(cx + r))
        y0, y1 = max(0, int(cy - r)), min(gh, int(cy + r))
        roi = gri[y0:y1, x0:x1]
        if roi.size == 0 or int(roi.max()) - int(roi.min()) < KOSE_KARSITLIK:
            return None
        _, bw = cv2.threshold(roi, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)))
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
    px_mm = gri_genislik / s.sayfa_mm[0]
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


def nusha_kodu_coz(duz: np.ndarray, s: Sozlesme) -> tuple[int | None, list[int], str | None]:
    """Düzleştirilmiş sayfadaki alt nüsha kodunu çöz: (nüsha no, bitler, hata gerekçesi)."""
    nc = nusha_kodu_sozlesmesini_dogrula(s.geometri)
    if not nc:
        return None, [], None
    boyut_mm = float(nc["boyut_mm"])
    adim_mm = float(nc["adim_mm"])
    x0_mm = float(nc["x0_mm"])
    y0_mm = float(nc["y0_mm"])
    pay = min(0.8, round(boyut_mm * 0.2, 2))
    gh, gw = duz.shape
    ortalamalar: list[float] = []
    for i in range(int(nc["bit_sayisi"])):
        k = {"x_mm": x0_mm + i * adim_mm, "y_mm": y0_mm, "w_mm": boyut_mm, "h_mm": boyut_mm}
        x0, y0, x1, y1 = s.kutu_px(k, pay_mm=pay)
        if x0 < 0 or y0 < 0 or x1 > gw or y1 > gh or x1 <= x0 or y1 <= y0:
            return None, [], "nüsha kodu alanı sayfa dışında"
        ortalamalar.append(float(duz[y0:y1, x0:x1].mean()))
    karsitlik = max(ortalamalar) - min(ortalamalar)
    if karsitlik < KOD_KARSITLIK:
        return None, [], "nüsha kodu karşıtlığı yetersiz"
    esik = (max(ortalamalar) + min(ortalamalar)) / 2
    bitler = [1 if o < esik else 0 for o in ortalamalar]
    if any(abs(o - esik) < karsitlik * KOD_BIT_MARJ_ORANI for o in ortalamalar):
        return None, bitler, "nüsha kodu bit karşıtlığı belirsiz"
    nusha_no, hata = nusha_bitlerini_coz(bitler, nc)
    return nusha_no, bitler, hata


@dataclass
class Hizalama:
    basarili: bool
    sayfa: int | None = None
    goruntu: np.ndarray | None = None
    dondurme_180: bool = False
    gerekce: str | None = None
    notlar: list[str] = field(default_factory=list)
    nusha_no: int | None = None
    nusha_kodu: str | None = None

    def ozet(self) -> dict:
        return {"basarili": self.basarili, "sayfa": self.sayfa, "dondurme_180": self.dondurme_180,
                "gerekce": self.gerekce, "notlar": self.notlar,
                "nusha_no": self.nusha_no, "nusha_kodu": self.nusha_kodu}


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
    nc = nusha_kodu_sozlesmesini_dogrula(s.geometri)
    for ters, h_noktalar in ((False, hedef), (True, np.roll(hedef, 2, axis=0))):
        H = cv2.getPerspectiveTransform(np.float32(kose), h_noktalar)
        ham = cv2.warpPerspective(gri, H, (w, h), flags=cv2.INTER_LINEAR, borderValue=255)
        # Kod ışık dengelemeden önce okunur: dengeleme, kod karesinden büyük düz gri alanları
        # zemin sayıp beyaza çekebilir.
        sayfa, _, hata = optik_kod_coz(ham, s)
        if sayfa is not None:
            if nc:
                nusha_no, _, nusha_hata = nusha_kodu_coz(ham, s)
                if nusha_no is None:
                    notlar.append(f"{'180°' if ters else '0°'}: {nusha_hata}")
                    return Hizalama(False, sayfa=sayfa, dondurme_180=ters,
                                    gerekce="nusha_kodu_okunamadi", notlar=notlar)
                etiket = nusha_kodu_etiketi(
                    nusha_no,
                    onek=str(nc.get("etiket_oneki", "N-")),
                    basamak=int(nc.get("etiket_basamak", 6)),
                )
                return Hizalama(True, sayfa, isik_dengele(ham), ters, notlar=notlar,
                                nusha_no=nusha_no, nusha_kodu=etiket)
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
    fark = _kutu_farki(duz, sablon, k, (dx, dy), s)
    oran = float((fark > FARK_ESIK).mean())
    n, etiket, st, _ = cv2.connectedComponentsWithStats((fark > IZ_FARK).astype(np.uint8), connectivity=8)
    en_az = IZ_EN_AZ_MM2 * s.px_mm ** 2
    iz = any(st[i, cv2.CC_STAT_AREA] >= en_az and int(fark[etiket == i].max()) >= IZ_KOYU for i in range(1, n))
    return KutuOlcumu(round(oran, 4), iz, (dx, dy), round(float(eslesme), 3))


def _kutu_farki(duz: np.ndarray, sablon: np.ndarray, k: dict, kayma_px: tuple[int, int], s: Sozlesme) -> np.ndarray:
    """Yerel kaymaya göre eşlenmiş kutu içinin şablondan koyuluk farkı (0–255)."""
    x0, y0, x1, y1 = s.kutu_px(k, pay_mm=KUTU_IC_PAY_MM)
    dx, dy = kayma_px
    tarama = duz[y0 + dy:y1 + dy, x0 + dx:x1 + dx].astype(np.int16)
    return np.clip(sablon[y0:y1, x0:x1].astype(np.int16) - tarama, 0, 255).astype(np.uint8)


def _silik_iz_var(duz: np.ndarray, sablon: np.ndarray, kutular: list[dict], olcumler: list[KutuOlcumu], s: Sozlesme) -> bool:
    """İşaret eşiklerinin altında kalan ama kalem çizgisi kadar uzanan soluk iz taşıyan kutu var mı?"""
    for k, o in zip(kutular, olcumler):
        fark = _kutu_farki(duz, sablon, k, o.kayma_px, s).astype(np.float32)
        maske = (cv2.GaussianBlur(fark, (0, 0), SILIK_YUMUSATMA_PX) > SILIK_FARK).astype(np.uint8)
        n, _, st, _ = cv2.connectedComponentsWithStats(maske, connectivity=8)
        for i in range(1, n):
            uzanim = max(st[i, cv2.CC_STAT_WIDTH], st[i, cv2.CC_STAT_HEIGHT]) / s.px_mm
            if st[i, cv2.CC_STAT_AREA] >= SILIK_EN_AZ_MM2 * s.px_mm ** 2 and uzanim >= SILIK_EN_AZ_MM:
                return True
    return False


def _bos_kaydi(kod: str, duz: np.ndarray, sablon: np.ndarray, kutular: list[dict], olcumler: list[KutuOlcumu],
               s: Sozlesme, ek: dict) -> dict:
    """Hiç işaret bulunmayan alan: silik iz de yoksa boş kabul edilir, varsa incelemeye gider."""
    if _silik_iz_var(duz, sablon, kutular, olcumler, s):
        return kayit(kod, "belirsiz", None, INCELEME, "belirsiz_isaret", **ek)
    return kayit(kod, "boş", None, KABUL, **ek)


def _kutu_ici_tek_iz_degil(
    duz: np.ndarray,
    sablon: np.ndarray,
    sab_dengeli: np.ndarray,
    sab_maske: np.ndarray,
    satir: dict,
    kutu: dict,
    kayma_px: tuple[int, int],
    s: Sozlesme,
    diger_secili: list[tuple[dict, tuple[int, int]]] | None = None,
) -> bool:
    """Seçili kutuda birden çok ayrık parça olup kutu içine sığıyorsa (ör. 'evet') True döndür."""
    H, W = duz.shape
    dx, dy = kayma_px
    x0, y0, x1, y1 = s.kutu_px(kutu, pay_mm=KUTU_IC_PAY_MM)
    if y0 + dy < 0 or y1 + dy > H or x0 + dx < 0 or x1 + dx > W or y1 <= y0 or x1 <= x0:
        return False
    tarama = duz[y0 + dy:y1 + dy, x0 + dx:x1 + dx].astype(np.int16)
    fark_ic = np.clip(sablon[y0:y1, x0:x1].astype(np.int16) - tarama, 0, 255).astype(np.uint8)
    bw_ic = (fark_ic > FARK_ESIK).astype(np.uint8)
    k_elips = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (KOMPAKT_KAPANIS_PX, KOMPAKT_KAPANIS_PX))
    bw_ic_c = cv2.morphologyEx(bw_ic, cv2.MORPH_CLOSE, k_elips)
    mm2_per_px = 1.0 / (s.px_mm ** 2)
    n_ic, _, st_ic, _ = cv2.connectedComponentsWithStats(bw_ic_c, connectivity=8)
    parcalar = [i for i in range(1, n_ic) if st_ic[i, cv2.CC_STAT_AREA] * mm2_per_px >= KOMPAKT_IC_EN_AZ_MM2]
    if len(parcalar) <= 1:
        return False
    # Parçalar kutuyu enine ve boyuna kaplıyorsa kesik çizilmiş bir işarettir (çarpı, karalama, daire).
    px0 = min(int(st_ic[i, cv2.CC_STAT_LEFT]) for i in parcalar)
    px1 = max(int(st_ic[i, cv2.CC_STAT_LEFT] + st_ic[i, cv2.CC_STAT_WIDTH]) for i in parcalar)
    py0 = min(int(st_ic[i, cv2.CC_STAT_TOP]) for i in parcalar)
    py1 = max(int(st_ic[i, cv2.CC_STAT_TOP] + st_ic[i, cv2.CC_STAT_HEIGHT]) for i in parcalar)
    kapliyor = (px1 - px0) >= KOMPAKT_ISARET_KAPSAMA * bw_ic.shape[1] and (py1 - py0) >= KOMPAKT_ISARET_KAPSAMA * bw_ic.shape[0]
    if kapliyor and float(np.percentile(fark_ic[bw_ic > 0], 90)) >= KOMPAKT_ISARET_KOYULUK:
        return False

    # Kutu çerçevesinin dışındaki gerçek kayık çarpı kollarının yanlışlıkla takılmaması için
    # baskı maskeli kutu çevresindeki bileşen genişliğini ölç.
    sat_y0 = float(satir.get("satir_y0_mm", kutu["y_mm"] - KOMPAKT_CEVRE_DIKEY_MM - 1.0))
    sat_y1 = float(satir["satir_y0_mm"] + satir["satir_h_mm"]) if "satir_y0_mm" in satir and "satir_h_mm" in satir \
        else kutu["y_mm"] + kutu["h_mm"] + KOMPAKT_CEVRE_DIKEY_MM + 1.0
    y0_mm = max(sat_y0 + 1.0, kutu["y_mm"] - KOMPAKT_CEVRE_DIKEY_MM)
    y1_mm = min(sat_y1 - 1.0, kutu["y_mm"] + kutu["h_mm"] + KOMPAKT_CEVRE_DIKEY_MM)
    cx0, cy0 = s.mm_px(kutu["x_mm"] - KOMPAKT_CEVRE_YATAY_MM, y0_mm)
    cx1, cy1 = s.mm_px(kutu["x_mm"] + kutu["w_mm"] + KOMPAKT_CEVRE_YATAY_MM, y1_mm)
    ix0, iy0 = max(0, int(round(cx0))), max(0, int(round(cy0)))
    ix1, iy1 = min(W, int(round(cx1))), min(H, int(round(cy1)))
    tx0, tx1 = max(0, ix0 + dx), min(W, ix1 + dx)
    ty0, ty1 = max(0, iy0 + dy), min(H, iy1 + dy)
    sx0, sx1 = tx0 - dx, tx1 - dx
    sy0, sy1 = ty0 - dy, ty1 - dy
    if tx1 <= tx0 or ty1 <= ty0:
        return False

    roi_tar = duz[ty0:ty1, tx0:tx1].astype(np.int16)
    roi_sab = sab_dengeli[sy0:sy1, sx0:sx1].astype(np.int16)
    fark_cev = np.clip(roi_sab - roi_tar, 0, 255).astype(np.uint8)
    fark_cev[sab_maske[sy0:sy1, sx0:sx1]] = 0
    if diger_secili:
        fh, fw = fark_cev.shape
        for dk, (ddx, ddy) in diger_secili:
            dx0, dy0, dx1, dy1 = s.kutu_px(dk, pay_mm=-KORIDOR_SECILI_PAY_MM)
            fark_cev[max(0, dy0 + ddy - ty0):min(fh, dy1 + ddy - ty0),
                     max(0, dx0 + ddx - tx0):min(fw, dx1 + ddx - tx0)] = 0
    bw_cev = (fark_cev > FARK_ESIK).astype(np.uint8)
    nc, _, stc, _ = cv2.connectedComponentsWithStats(bw_cev, connectivity=8)
    gecen = [i for i in range(1, nc) if stc[i, cv2.CC_STAT_AREA] * mm2_per_px >= KOMPAKT_CEVRE_EN_AZ_MM2]
    if not gecen:
        bbox_w_mm = 0.0
    else:
        bxs0 = min(int(stc[i, cv2.CC_STAT_LEFT]) for i in gecen)
        bxs1 = max(int(stc[i, cv2.CC_STAT_LEFT] + stc[i, cv2.CC_STAT_WIDTH]) for i in gecen)
        bbox_w_mm = (bxs1 - bxs0) / s.px_mm
    return bbox_w_mm <= KOMPAKT_KUTU_ICI_GENISLIK_MM


def _bilesen_alani_topla(bant: np.ndarray, s: Sozlesme) -> float:
    bw = (bant >= FARK_ESIK).astype(np.uint8)
    mm2_per_px = 1.0 / (s.px_mm ** 2)
    nb, _, stb, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    return sum(
        float(stb[cid, cv2.CC_STAT_AREA]) * mm2_per_px
        for cid in range(1, nb)
        if float(stb[cid, cv2.CC_STAT_AREA]) * mm2_per_px >= KORIDOR_BILESEN_EN_AZ_MM2
    )


def _kutuyu_banttan_gizle(
    bant: np.ndarray,
    t_bx0: int,
    t_by0: int,
    kutu: dict,
    kayma_px: tuple[int, int],
    secili: bool,
    s: Sozlesme,
) -> None:
    bh, bw_im = bant.shape
    dx_j, dy_j = kayma_px
    if secili:
        kx0, ky0, kx1, ky1 = s.kutu_px(kutu, pay_mm=-KORIDOR_SECILI_PAY_MM)
        bant[max(0, ky0 + dy_j - t_by0):min(bh, ky1 + dy_j - t_by0),
             max(0, kx0 + dx_j - t_bx0):min(bw_im, kx1 + dx_j - t_bx0)] = 0
        return
    # Seçili olmayan kutunun yerel çerçeve kaymasını maskele; kutu iç boşluğu koridor dışı kalır.
    kx0, ky0, kx1, ky1 = s.kutu_px(kutu, pay_mm=-KORIDOR_CERCEVE_DIS_MM)
    ix0_j, iy0_j, ix1_j, iy1_j = s.kutu_px(kutu, pay_mm=KUTU_IC_PAY_MM)
    cer_mask = np.zeros((bh, bw_im), dtype=bool)
    rya, ryb = max(0, ky0 + dy_j - t_by0), min(bh, ky1 + dy_j - t_by0)
    rxa, rxb = max(0, kx0 + dx_j - t_bx0), min(bw_im, kx1 + dx_j - t_bx0)
    if ryb > rya and rxb > rxa:
        cer_mask[rya:ryb, rxa:rxb] = True
    iya, iyb = max(0, iy0_j + dy_j - t_by0), min(bh, iy1_j + dy_j - t_by0)
    ixa, ixb = max(0, ix0_j + dx_j - t_bx0), min(bw_im, ix1_j + dx_j - t_bx0)
    if iyb > iya and ixb > ixa:
        cer_mask[iya:iyb, ixa:ixb] = False
    bant[cer_mask] = 0


def _dikey_kosu_merkezleri(sutun: np.ndarray, bosluk_px: int) -> list[float]:
    """Bir sütundaki mürekkep koşularının (aralarında `bosluk_px`'ten büyük boşluk olan) merkezleri."""
    ys = np.flatnonzero(sutun)
    if ys.size == 0:
        return []
    kopuk = np.flatnonzero(np.diff(ys) > bosluk_px)
    baslar = np.r_[ys[0], ys[kopuk + 1]]
    sonlar = np.r_[ys[kopuk], ys[-1]]
    return [(b + e) / 2 for b, e in zip(baslar, sonlar, strict=True)]


def _egik_iptal_cizgisi_mi(bilesen: np.ndarray, sol: int, sag: int, bosluk_px: int) -> bool:
    """Seçili kutunun iki yanında tek bir izle geçen, en çok IPTAL_EGIM_UST_SINIR eğimli çizgi.

    Payın dışındaki iki sütunda bileşenin tek koşusu varsa iz orada tek çizgidir. Büyük çarpının
    kolları payı aşsa bile o sütunlarda üst ve alt kol iki ayrı koşu verir; tek kolu taşan çarpı
    ise ~45° eğimli olduğu için eğim sınırına takılır.
    """
    sol_y = _dikey_kosu_merkezleri(bilesen[:, sol], bosluk_px)
    sag_y = _dikey_kosu_merkezleri(bilesen[:, sag], bosluk_px)
    if len(sol_y) != 1 or len(sag_y) != 1:
        return False
    return abs(sag_y[0] - sol_y[0]) <= IPTAL_EGIM_UST_SINIR * (sag - sol)


def _secili_isarete_bagli_tasmayi_sil(
    bant: np.ndarray,
    baski_maskesi: np.ndarray,
    t_bx0: int,
    t_by0: int,
    kutular: list[dict],
    olcumler: list[KutuOlcumu],
    secili_kume: set[int],
    s: Sozlesme,
) -> None:
    """Seçili kutuya bağlı normal taşmaları banttan sil, iptal olabilecek çizgileri koru.

    Tikin kuyruğu ya da büyük çarpının kolu koridora uzansa da tek bir işarettir. Başka kutuya giren
    mürekkep zaten kutu ölçümünde (belirsiz işaret / kutuda iz) yakalanır; işarete bağlı olmayan
    ayrı bir çizgi (karalanıp bırakılmış ikinci cevap gibi) koridorda kalır ve incelemeye gider.
    """
    if not secili_kume:
        return
    bh, bw_im = bant.shape
    cekirdek_px = max(3, int(round(KORIDOR_BAGLANTI_KAPANIS_MM * s.px_mm)) | 1)
    cekirdek = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (cekirdek_px, cekirdek_px))
    murekkep = (bant >= FARK_ESIK).astype(np.uint8)
    # Basılı çizgiler (kutu çerçevesi, tablo sütun çizgisi) maskelendiği için üstünden geçen çizgi
    # orada kesilir. Yalnız mürekkebin hemen yanındaki basılı pikseller köprü sayılır; böylece
    # bağlantı çizgi boyunca yayılıp başka bir işarete ulaşmaz.
    kopru = cv2.dilate(murekkep, cekirdek) & baski_maskesi.astype(np.uint8)
    bw = cv2.morphologyEx(murekkep | kopru, cv2.MORPH_CLOSE, cekirdek)
    n, etiket, istatistik, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    if n <= 1:
        return
    bagli: set[int] = set()
    korunacak: set[int] = set()
    dikey = np.ones((cekirdek_px, 1), dtype=np.uint8)
    for j in secili_kume:
        dx_j, dy_j = olcumler[j].kayma_px
        x0, y0, x1, y1 = s.kutu_px(kutular[j], pay_mm=KUTU_IC_PAY_MM)
        ust, alt = max(0, y0 + dy_j - t_by0), min(bh, y1 + dy_j - t_by0)
        ic = etiket[ust:alt, max(0, x0 + dx_j - t_bx0):min(bw_im, x1 + dx_j - t_bx0)]
        bilesenler = {int(v) for v in np.unique(ic) if v}
        bagli.update(bilesenler)

        # İki tarafta da normal çarpı payını aşan, yaklaşık yatay kesintisiz bir iz bırak.
        sol, _, sag, _ = s.kutu_px(kutular[j], pay_mm=-KORIDOR_SECILI_PAY_MM)
        sol, sag = sol + dx_j - t_bx0 - 1, sag + dx_j - t_bx0
        if 0 <= sol < sag < bw_im:
            for bilesen in bilesenler:
                bas = istatistik[bilesen, cv2.CC_STAT_LEFT]
                son = bas + istatistik[bilesen, cv2.CC_STAT_WIDTH]
                if bas <= sol and son > sag:
                    iz = (etiket[ust:alt, sol:sag + 1] == bilesen).astype(np.uint8)
                    if np.all(cv2.dilate(iz, dikey), axis=1).any() or _egik_iptal_cizgisi_mi(
                        etiket == bilesen, sol, sag, cekirdek_px
                    ):
                        korunacak.add(bilesen)
    silinecek = bagli - korunacak
    if silinecek:
        bant[np.isin(etiket, list(silinecek))] = 0


def _yatay_koridor_alani_mm2(
    duz: np.ndarray,
    sab_dengeli: np.ndarray,
    sab_maske: np.ndarray,
    kutular: list[dict],
    olcumler: list[KutuOlcumu],
    secili_kume: set[int],
    y0_mm: float,
    y1_mm: float,
    s: Sozlesme,
) -> float:
    """Tek yatay kutu sırası arasındaki koridorda şablon baskısı dışındaki mürekkep alanını (mm²) ölç."""
    if not kutular or y1_mm <= y0_mm:
        return 0.0
    H, W = duz.shape
    dx_med = int(round(float(np.median([o.kayma_px[0] for o in olcumler]))))
    dy_med = int(round(float(np.median([o.kayma_px[1] for o in olcumler]))))

    sirali = sorted(kutular, key=lambda k: k["x_mm"])
    if len(sirali) >= 2:
        bosluklar = [sirali[i + 1]["x_mm"] - (sirali[i]["x_mm"] + sirali[i]["w_mm"]) for i in range(len(sirali) - 1)]
        yatay_pay = max(2.0, min(bosluklar) / 2.0)
    else:
        yatay_pay = 6.5
    x0_mm = min(k["x_mm"] for k in kutular) - yatay_pay
    x1_mm = max(k["x_mm"] + k["w_mm"] for k in kutular) + yatay_pay
    xb0_f, ry0_f = s.mm_px(x0_mm, y0_mm)
    xb1_f, ry1_f = s.mm_px(x1_mm, y1_mm)
    bx0, by0 = max(0, int(round(xb0_f))), max(0, int(round(ry0_f)))
    bx1, by1 = min(W, int(round(xb1_f))), min(H, int(round(ry1_f)))

    t_bx0, t_bx1 = max(0, bx0 + dx_med), min(W, bx1 + dx_med)
    t_by0, t_by1 = max(0, by0 + dy_med), min(H, by1 + dy_med)
    s_bx0, s_bx1 = t_bx0 - dx_med, t_bx1 - dx_med
    s_by0, s_by1 = t_by0 - dy_med, t_by1 - dy_med
    if t_bx1 <= t_bx0 or t_by1 <= t_by0:
        return 0.0

    bant_tar = duz[t_by0:t_by1, t_bx0:t_bx1].astype(np.int16)
    bant_sab = sab_dengeli[s_by0:s_by1, s_bx0:s_bx1].astype(np.int16)
    bant = np.clip(bant_sab - bant_tar, 0, 255).astype(np.uint8)
    bant[sab_maske[s_by0:s_by1, s_bx0:s_bx1]] = 0
    _secili_isarete_bagli_tasmayi_sil(
        bant, sab_maske[s_by0:s_by1, s_bx0:s_bx1], t_bx0, t_by0, kutular, olcumler, secili_kume, s
    )
    kenar_px = int(round(KORIDOR_KENAR_PAY_MM * s.px_mm))
    bant[:, :kenar_px] = 0
    bant[:, max(0, bant.shape[1] - kenar_px):] = 0

    for j, (kk, olc_j) in enumerate(zip(kutular, olcumler)):
        _kutuyu_banttan_gizle(bant, t_bx0, t_by0, kk, olc_j.kayma_px, j in secili_kume, s)

    return round(_bilesen_alani_topla(bant, s), 3)


def _koridor_alani_mm2(
    duz: np.ndarray,
    sab_dengeli: np.ndarray,
    sab_maske: np.ndarray,
    satir: dict,
    olcumler: list[KutuOlcumu],
    secili_idx: int | None,
    s: Sozlesme,
) -> float:
    """Kutular arasındaki satır koridorunda şablon baskısı dışındaki mürekkep alanını (mm²) ölç."""
    secili_kume = {secili_idx} if secili_idx is not None else set()
    return _yatay_koridor_alani_mm2(
        duz, sab_dengeli, sab_maske, satir.get("kutular", []), olcumler, secili_kume,
        satir["satir_y0_mm"] + KORIDOR_DIKEY_PAY_MM,
        satir["satir_y0_mm"] + satir["satir_h_mm"] - KORIDOR_DIKEY_PAY_MM,
        s,
    )


def _secim_koridor_alani_mm2(
    duz: np.ndarray,
    sab_dengeli: np.ndarray,
    sab_maske: np.ndarray,
    satir: dict,
    olcumler: list[KutuOlcumu],
    secili_kume: set[int],
    s: Sozlesme,
) -> float:
    """Seçim soruları (yatay veya 2B ızgara) için kutular arası koridor taşmasını ölç."""
    kutular = satir.get("kutular", [])
    if not kutular:
        return 0.0
    sat_y0 = float(satir["satir_y0_mm"])
    sat_y1 = sat_y0 + float(satir["satir_h_mm"])
    min_ky = min(float(k["y_mm"]) for k in kutular)
    max_ky = max(float(k["y_mm"]) for k in kutular)
    sirali_x = sorted(kutular, key=lambda k: k["x_mm"])
    max_bosluk = max(
        (sirali_x[i + 1]["x_mm"] - (sirali_x[i]["x_mm"] + sirali_x[i]["w_mm"]) for i in range(len(sirali_x) - 1)),
        default=0.0,
    )
    if max_ky - min_ky < 1.0 and max_bosluk <= 35.0:
        y0_mm = max(sat_y0 + KORIDOR_DIKEY_PAY_MM, min_ky - 2.0)
        y1_mm = min(sat_y1 - KORIDOR_DIKEY_PAY_MM, max(float(k["y_mm"] + k["h_mm"]) for k in kutular) + 2.0)
        return _yatay_koridor_alani_mm2(duz, sab_dengeli, sab_maske, kutular, olcumler, secili_kume, y0_mm, y1_mm, s)

    # 2B ızgara: kutuları x sütunlarına ayır ve her sütunun kutu bandını kendi ortanca kaymasıyla tara.
    sutunlar: list[tuple[float, list[int]]] = []
    for idx, k in enumerate(kutular):
        kx = float(k["x_mm"])
        hedef = next((g for gx, g in sutunlar if abs(kx - gx) <= 2.0), None)
        if hedef is not None:
            hedef.append(idx)
        else:
            sutunlar.append((kx, [idx]))

    H, W = duz.shape
    sat_x0 = float(satir.get("satir_x0_mm", 0.0)) + 1.5
    sat_x1 = float(satir.get("satir_x1_mm", s.sayfa_mm[0])) - 1.5
    toplam = 0.0
    for _, indeksler in sutunlar:
        dx_col = int(round(float(np.median([olcumler[i].kayma_px[0] for i in indeksler]))))
        dy_col = int(round(float(np.median([olcumler[i].kayma_px[1] for i in indeksler]))))
        x0_mm = max(sat_x0, min(float(kutular[i]["x_mm"]) for i in indeksler) - 3.0)
        x1_mm = min(sat_x1, max(float(kutular[i]["x_mm"] + kutular[i]["w_mm"]) for i in indeksler) + 4.5)
        y0_mm = max(sat_y0 + KORIDOR_DIKEY_PAY_MM, min(float(kutular[i]["y_mm"]) for i in indeksler) - 2.5)
        y1_mm = min(sat_y1 - KORIDOR_DIKEY_PAY_MM, max(float(kutular[i]["y_mm"] + kutular[i]["h_mm"]) for i in indeksler) + 2.5)
        if x1_mm <= x0_mm or y1_mm <= y0_mm:
            continue

        xb0_f, ry0_f = s.mm_px(x0_mm, y0_mm)
        xb1_f, ry1_f = s.mm_px(x1_mm, y1_mm)
        bx0, by0 = max(0, int(round(xb0_f))), max(0, int(round(ry0_f)))
        bx1, by1 = min(W, int(round(xb1_f))), min(H, int(round(ry1_f)))
        t_bx0, t_bx1 = max(0, bx0 + dx_col), min(W, bx1 + dx_col)
        t_by0, t_by1 = max(0, by0 + dy_col), min(H, by1 + dy_col)
        s_bx0, s_bx1 = t_bx0 - dx_col, t_bx1 - dx_col
        s_by0, s_by1 = t_by0 - dy_col, t_by1 - dy_col
        if t_bx1 <= t_bx0 or t_by1 <= t_by0:
            continue

        bant = np.clip(
            sab_dengeli[s_by0:s_by1, s_bx0:s_bx1].astype(np.int16) - duz[t_by0:t_by1, t_bx0:t_bx1].astype(np.int16),
            0, 255,
        ).astype(np.uint8)
        bant[sab_maske[s_by0:s_by1, s_bx0:s_bx1]] = 0
        for idx in indeksler:
            _kutuyu_banttan_gizle(bant, t_bx0, t_by0, kutular[idx], olcumler[idx].kayma_px, idx in secili_kume, s)
        toplam += _bilesen_alani_topla(bant, s)
    return round(toplam, 3)


def kayit(kod, durum, deger, karar, gerekce=None, **ek) -> dict:
    k = {"alan_kodu": kod, "durum": durum, "deger": deger, "inceleme_karari": karar}
    if gerekce:
        k["inceleme_gerekcesi"] = gerekce
    k.update(ek)
    return k


def _kutulari_hazirla(duz: np.ndarray, sablon: np.ndarray, satir: dict, s: Sozlesme) -> tuple[list[KutuOlcumu], dict, dict | None]:
    """Kutuları ölç, ortak ek sözlüğünü ve varsa erken inceleme kaydını (hizalama/belirsiz/iz) döndür."""
    olcumler = [kutu_olc(duz, sablon, k, s) for k in satir["kutular"]]
    ek = {"doluluk": [o.oran for o in olcumler],
          "iz": [k["secenek"] for k, o in zip(satir["kutular"], olcumler) if o.iz and o.oran < ISARET_ESIK],
          "kayma_px": [list(o.kayma_px) for o in olcumler]}
    kod = satir["alan_kodu"]
    r = int(round(YEREL_ARAMA_MM * s.px_mm))
    if any(o.eslesme < YEREL_ESLESME_EN_AZ or max(map(abs, o.kayma_px)) >= r for o in olcumler):
        return olcumler, ek, kayit(kod, "belirsiz", None, INCELEME, "yerel_hizalama_belirsiz",
                                     eslesme=[o.eslesme for o in olcumler], **ek)
    if any(BELIRSIZ_ESIK <= o.oran < ISARET_ESIK for o in olcumler):
        return olcumler, ek, kayit(kod, "belirsiz", None, INCELEME, "belirsiz_isaret", **ek)
    if ek["iz"]:
        return olcumler, ek, kayit(kod, "belirsiz", None, INCELEME, "kutuda_iz", **ek)
    return olcumler, ek, None


def _tek_secim_oku_dahili(duz: np.ndarray, sablon: np.ndarray, satir: dict, s: Sozlesme, koridor_fn) -> dict:
    olcumler, ek, erken = _kutulari_hazirla(duz, sablon, satir, s)
    if erken is not None:
        return erken
    kod = satir["alan_kodu"]
    secenek = [k["secenek"] for k in satir["kutular"]]
    isaretli = [n for n, o in zip(secenek, olcumler) if o.oran >= ISARET_ESIK]
    if len(isaretli) > 1:
        return kayit(kod, "çoklu", ";".join(map(str, isaretli)), INCELEME, "coklu_isaret", **ek)
    sab_dengeli, sab_maske = s.sablon_yardimcilari(satir["sayfa"], sablon)
    secili_idx = next((i for i, o in enumerate(olcumler) if o.oran >= ISARET_ESIK), None)
    ek["koridor_mm2"] = koridor_fn(duz, sab_dengeli, sab_maske, satir, olcumler, secili_idx, s)
    if secili_idx is not None and _kutu_ici_tek_iz_degil(
        duz, sablon, sab_dengeli, sab_maske, satir, satir["kutular"][secili_idx], olcumler[secili_idx].kayma_px, s
    ):
        return kayit(kod, "belirsiz", None, INCELEME, "tek_iz_degil", **ek)
    if ek["koridor_mm2"] >= KORIDOR_ALAN_ESIK_MM2:
        return kayit(kod, "belirsiz", None, INCELEME, "koridor_tasma", **ek)
    if len(isaretli) == 1:
        return kayit(kod, "tek seçim", str(isaretli[0]), KABUL, **ek)
    return _bos_kaydi(kod, duz, sablon, satir["kutular"], olcumler, s, ek)


def olcek_satiri_oku(duz: np.ndarray, sablon: np.ndarray, satir: dict, s: Sozlesme) -> dict:
    """Tek seçimli ölçek satırı: tek işaret otomatik kabul; belirsiz, iz, çoklu, yazı ve koridor taşması incelemeye."""
    return _tek_secim_oku_dahili(duz, sablon, satir, s, _koridor_alani_mm2)


def tek_secim_oku(duz: np.ndarray, sablon: np.ndarray, satir: dict, s: Sozlesme) -> dict:
    """Tek seçimli alan (`evet_hayir`, `tek_secim`): tek işaret ya da boş otomatik kabul."""
    return _tek_secim_oku_dahili(
        duz, sablon, satir, s,
        lambda d, sd, sm, st, ol, idx, soz: _secim_koridor_alani_mm2(d, sd, sm, st, ol, {idx} if idx is not None else set(), soz),
    )


def coklu_secim_oku(duz: np.ndarray, sablon: np.ndarray, satir: dict, s: Sozlesme) -> dict:
    """Çoklu seçim alanı (`coklu_secim`): sıfır, bir veya birden çok temiz işaret otomatik kabul."""
    olcumler, ek, erken = _kutulari_hazirla(duz, sablon, satir, s)
    if erken is not None:
        return erken
    kod = satir["alan_kodu"]
    kutular = satir["kutular"]
    secili_indeksler = [i for i, o in enumerate(olcumler) if o.oran >= ISARET_ESIK]
    secili_kume = set(secili_indeksler)
    sab_dengeli, sab_maske = s.sablon_yardimcilari(satir["sayfa"], sablon)
    ek["koridor_mm2"] = _secim_koridor_alani_mm2(duz, sab_dengeli, sab_maske, satir, olcumler, secili_kume, s)
    for idx in secili_indeksler:
        diger = [(kutular[j], olcumler[j].kayma_px) for j in secili_indeksler if j != idx]
        if _kutu_ici_tek_iz_degil(duz, sablon, sab_dengeli, sab_maske, satir, kutular[idx], olcumler[idx].kayma_px, s, diger_secili=diger):
            return kayit(kod, "belirsiz", None, INCELEME, "tek_iz_degil", **ek)
    if ek["koridor_mm2"] >= KORIDOR_ALAN_ESIK_MM2:
        return kayit(kod, "belirsiz", None, INCELEME, "koridor_tasma", **ek)
    secilen = [str(kutular[i]["secenek"]) for i in secili_indeksler]
    if not secilen:
        return _bos_kaydi(kod, duz, sablon, kutular, olcumler, s, ek)
    if len(secilen) == 1:
        return kayit(kod, "tek seçim", secilen[0], KABUL, **ek)
    return kayit(kod, "çoklu", ";".join(secilen), KABUL, **ek)


def kutucuklu_sayi_oku(duz: np.ndarray, sablon: np.ndarray, satir: dict, s: Sozlesme) -> dict:
    """Çok haneli 0–9 kutucuklu sayı alanı: her hanede tek temiz rakam ya da tamamı boş otomatik kabul."""
    olcumler, ek, erken = _kutulari_hazirla(duz, sablon, satir, s)
    if erken is not None:
        return erken
    kod = satir["alan_kodu"]
    kutular = satir["kutular"]
    hane_sirasi: list[int] = []
    hane_gruplari: dict[int, list[tuple[dict, KutuOlcumu]]] = {}
    for k, o in zip(kutular, olcumler):
        hno = int(k.get("hane", 1))
        if hno not in hane_gruplari:
            hane_sirasi.append(hno)
            hane_gruplari[hno] = []
        hane_gruplari[hno].append((k, o))

    sab_dengeli, sab_maske = s.sablon_yardimcilari(satir["sayfa"], sablon)
    hane_koridorlari: list[float] = []
    hane_secimleri: list[list[tuple[dict, KutuOlcumu]]] = []
    for hno in hane_sirasi:
        grup = hane_gruplari[hno]
        hkut = [k for k, _ in grup]
        holc = [o for _, o in grup]
        sec_idx = {i for i, o in enumerate(holc) if o.oran >= ISARET_ESIK}
        ky0 = min(float(k["y_mm"]) for k in hkut) - 1.0
        ky1 = max(float(k["y_mm"] + k["h_mm"]) for k in hkut) + 1.0
        hane_koridorlari.append(_yatay_koridor_alani_mm2(duz, sab_dengeli, sab_maske, hkut, holc, sec_idx, ky0, ky1, s))
        hane_secimleri.append([(k, o) for k, o in grup if o.oran >= ISARET_ESIK])

    ek["koridor_mm2"] = round(max(hane_koridorlari, default=0.0), 3)
    if any(len(s_list) > 1 for s_list in hane_secimleri):
        return kayit(kod, "belirsiz", None, INCELEME, "coklu_isaret", **ek)
    dolu_sayisi = sum(1 for s_list in hane_secimleri if s_list)
    if dolu_sayisi == 0:
        if ek["koridor_mm2"] >= KORIDOR_ALAN_ESIK_MM2:
            return kayit(kod, "belirsiz", None, INCELEME, "koridor_tasma", **ek)
        return _bos_kaydi(kod, duz, sablon, kutular, olcumler, s, ek)
    if dolu_sayisi < len(hane_sirasi):
        return kayit(kod, "belirsiz", None, INCELEME, "eksik_hane", **ek)

    for s_list in hane_secimleri:
        k_sec, o_sec = s_list[0]
        hane_satir = {"satir_y0_mm": float(k_sec["y_mm"]) - 1.7, "satir_h_mm": 8.4}
        if _kutu_ici_tek_iz_degil(duz, sablon, sab_dengeli, sab_maske, hane_satir, k_sec, o_sec.kayma_px, s):
            return kayit(kod, "belirsiz", None, INCELEME, "tek_iz_degil", **ek)
    if ek["koridor_mm2"] >= KORIDOR_ALAN_ESIK_MM2:
        return kayit(kod, "belirsiz", None, INCELEME, "koridor_tasma", **ek)

    deger = "".join(str(s_list[0][0].get("rakam", s_list[0][0]["secenek"])) for s_list in hane_secimleri)
    return kayit(kod, "dolu", deger, KABUL, **ek)


TUR_OKUYUCULARI = {
    "olcek": olcek_satiri_oku,
    "evet_hayir": tek_secim_oku,
    "tek_secim": tek_secim_oku,
    "coklu_secim": coklu_secim_oku,
    "kutucuklu_sayi": kutucuklu_sayi_oku,
}


# --------------------------------------------------------------------------- form

def _hizalamalardan_oku(
    hizalamalar: list[Hizalama],
    s: Sozlesme,
    girdi=None,
    sayfa_gruplamasi: str | None = None,
    hizali_sayfalari_ekle: bool = False,
    tekrar_gerekcesi: str = "tekrarlanan_sayfa",
) -> dict:
    g = s.geometri
    sonuc = {
        "girdi": girdi if isinstance(girdi, (str, Path)) else None,
        "sablon_surumu": g["sablon_surumu"],
        "sayfa_sayisi": len(hizalamalar),
        "notlar": [],
        "alanlar": [],
    }
    sonuc["hizalama"] = [h.ozet() for h in hizalamalar]
    for i, h in enumerate(hizalamalar):
        if not h.basarili:
            sonuc["notlar"].append(f"sayfa {i + 1}: hizalanamadı ({h.gerekce}; {'; '.join(h.notlar)})")
    basarisiz = [h for h in hizalamalar if not h.basarili]
    if basarisiz:
        sonuc.update(birlesik_form_sayisi=0, inceleme_karari=INCELEME, inceleme_gerekcesi=basarisiz[0].gerekce)
        return sonuc
    nusha_eslesti = False
    if nusha_kodu_sozlesmesini_dogrula(g):
        nusha_nolari = [h.nusha_no for h in hizalamalar]
        if len(set(nusha_nolari)) > 1:
            sonuc["notlar"].append(f"farklı nüsha kodları bir arada: {nusha_nolari}")
            sonuc.update(birlesik_form_sayisi=0, inceleme_karari=INCELEME, inceleme_gerekcesi="farkli_nusha_kodlari")
            return sonuc
        nusha_eslesti = bool(nusha_nolari) and all(n is not None for n in nusha_nolari)
    if nusha_eslesti:
        sonuc["nusha_no"] = hizalamalar[0].nusha_no
        sonuc["nusha_kodu"] = hizalamalar[0].nusha_kodu
    if len(hizalamalar) > 1 and sayfa_gruplamasi != "doğrulanmış" and not nusha_eslesti:
        sonuc.update(birlesik_form_sayisi=0, inceleme_karari=INCELEME, inceleme_gerekcesi="belirsiz_eslesme")
        return sonuc
    sayfalar = [h.sayfa for h in hizalamalar]
    if len(set(sayfalar)) != len(sayfalar):
        sonuc.update(birlesik_form_sayisi=0, inceleme_karari=INCELEME, inceleme_gerekcesi=tekrar_gerekcesi)
        return sonuc
    sonuc["birlesik_form_sayisi"] = 1
    sonuc["sayfa_sira_hatasi"] = sayfalar != sorted(sayfalar)
    sonuc["ters_sayfalar"] = [i + 1 for i, h in enumerate(hizalamalar) if h.dondurme_180]
    eldeki = {h.sayfa: h.goruntu for h in hizalamalar}
    if hizali_sayfalari_ekle:
        sonuc["hizali_sayfalar"] = eldeki
    sonuc["eksik_sayfalar"] = [p for p in range(1, g["toplam_sayfa"] + 1) if p not in eldeki]

    for satir in [*g.get("olcek_satirlari", []), *g.get("alanlar", [])]:
        tur = satir.get("soru_turu", "olcek")
        if satir["sayfa"] not in eldeki:
            sonuc["alanlar"].append(kayit(satir["alan_kodu"], "görüntü eksik", None, INCELEME, "eksik_sayfa"))
            continue
        okuyucu = TUR_OKUYUCULARI.get(tur)
        if okuyucu is None:
            sonuc["alanlar"].append(kayit(satir["alan_kodu"], "belirsiz", None, INCELEME, "desteklenmeyen_tur", tur=tur))
            continue
        sonuc["alanlar"].append(okuyucu(eldeki[satir["sayfa"]], s.sablonlar[satir["sayfa"]], satir, s))
    return sonuc


def oku(
    girdi,
    s: Sozlesme,
    sayfa_gruplamasi: str | None = None,
    hizali_sayfalari_ekle: bool = False,
) -> dict:
    """Bir nüshanın sayfalarını oku.

    girdi: PDF yolu, görüntü yolu, gri görüntü ya da bunların listesi.
    sayfa_gruplamasi: Birden çok sayfanın aynı nüshaya ait olduğu dışarıdan doğrulanmışsa
    "doğrulanmış"; verilmezse çok sayfalı girdi birleştirilmez ve incelemeye gider.
    hizali_sayfalari_ekle: True ise hizalanmış sayfa görüntülerini ({sayfa_no: np.ndarray})
    `hizali_sayfalar` anahtarıyla sonuca ekler.
    """
    goruntuler = girdi_goruntuleri(girdi)
    hizalamalar = [sayfa_hizala(gri, s) for gri in goruntuler]
    return _hizalamalardan_oku(
        hizalamalar,
        s,
        girdi=girdi,
        sayfa_gruplamasi=sayfa_gruplamasi,
        hizali_sayfalari_ekle=hizali_sayfalari_ekle,
        tekrar_gerekcesi="tekrarlanan_sayfa",
    )


def toplu_oku(
    girdiler,
    s: Sozlesme,
    beklenen_aralik=None,
    sayfa_gruplamasi: str | None = None,
    hizali_sayfalari_ekle: bool = False,
    form_isleyici=None,
    pdf_kilidi=None,
    gruplama_tamamlandi=None,
) -> dict:
    """Bir veya birden çok PDF/görüntüdeki sayfaları `aday-v2` nüsha numarasına göre formlara böl ve oku (#106).

    Bellek: sayfalar iki geçişte okunur. İlk geçişte her sayfa yüklenip hizalanır, yalnız nüsha
    numarası ve sayfa bilgisi tutulur; görüntü bırakılır. İkinci geçişte her nüshanın sayfaları
    yeniden yüklenip okunur. Böylece 200 nüshalık destede de aynı anda yalnız bir formun sayfaları
    bellekte kalır (hizalama iki kez yapılır).

    form_isleyici: Verilirse her form okunur okunmaz bu fonksiyona geçirilir; ardından
    `hizali_sayfalar` sonuçtan çıkarılır. Hizalanmış görüntüleri kullanan çağıran (ör. kırpım
    ve önizleme yazan web akışı) bunları bu fonksiyonda işlemeli; yoksa `hizali_sayfalari_ekle=True`
    bütün formların görüntülerini sonuçta biriktirir.

    gruplama_tamamlandi: İlk geçişten sonra nüshaların ve eşleşmeyen sayfaların toplamını
    bildirir. Böylece form işlemesine geçmeden ilerleme göstergesi güncellenebilir.

    pdf_kilidi: Verilirse PDF sayfası yüklenirken alınır (PyMuPDF iş parçacığı güvenli değil);
    `form_isleyici` çalışırken kilit tutulmaz.

    `kaynak_sayfalar` ve `eslesmeyen_sayfalar[].kaynak_sayfa` girdideki 1 tabanlı sayfa sırasıdır;
    formun `ters_sayfalar` alanı ise form içindeki sıradır.

    `aday-v1` (nüsha kodsuz) sözleşmelerde geriye dönük uyum için tüm girdiyi tek nüsha olarak
    `oku()`'ya iletir.
    """
    g = s.geometri
    nc = nusha_kodu_sozlesmesini_dogrula(g)
    if nc is None:
        tek = oku(
            girdiler,
            s,
            sayfa_gruplamasi=sayfa_gruplamasi,
            hizali_sayfalari_ekle=hizali_sayfalari_ekle,
        )
        form = {
            **tek,
            "form_id": "FORM-0001",
            "nusha_no": None,
            "kaynak_sayfalar": list(range(1, tek["sayfa_sayisi"] + 1)),
        }
        if form_isleyici is not None:
            form_isleyici(form)
            form.pop("hizali_sayfalar", None)
        return {
            "sablon_surumu": g["sablon_surumu"],
            "formlar": [form],
            "eslesmeyen_sayfalar": [],
            "ozet": {
                "form_sayisi": 1 if tek.get("birlesik_form_sayisi") == 1 else 0,
                "eksik_nushalar": [],
                "aralik_disi": [],
                "tekrarlanan_nushalar": [],
                "eksik_sayfali_formlar": _eksik_sayfali_formlar([form]),
            },
        }

    beklenen: set[int] | None = None
    if beklenen_aralik is not None:
        beklenen = set()
        for no in beklenen_aralik:
            if isinstance(no, bool) or not isinstance(no, int):
                raise ValueError(f"beklenen_aralik tam sayılar içermeli: {no!r}")
            beklenen.add(no)

    kilit = pdf_kilidi if pdf_kilidi is not None else nullcontext()
    with kilit:
        yukleyiciler = sayfa_yukleyicileri(girdiler)

    def yukle_kilitli(i: int) -> np.ndarray:
        with kilit:
            return yukleyiciler[i]()
    eslesmeyen_sayfalar: list[dict] = []
    # 1. geçiş: yalnız eşleştirme bilgisi tutulur, görüntü bırakılır.
    gruplar: dict[int, list[tuple[int, int | None]]] = {}
    for kaynak_sayfa in range(1, len(yukleyiciler) + 1):
        h = sayfa_hizala(yukle_kilitli(kaynak_sayfa - 1), s)
        if not h.basarili or h.nusha_no is None:
            eslesmeyen_sayfalar.append({
                "kaynak_sayfa": kaynak_sayfa,
                "gerekce": h.gerekce,
                "notlar": list(h.notlar),
                "sayfa": h.sayfa,
                "dondurme_180": h.dondurme_180,
            })
        else:
            gruplar.setdefault(h.nusha_no, []).append((kaynak_sayfa, h.sayfa))
        del h

    if gruplama_tamamlandi is not None:
        gruplama_tamamlandi(len(gruplar) + len(eslesmeyen_sayfalar))

    # 2. geçiş: her nüshanın sayfaları yeniden yüklenip okunur.
    formlar: list[dict] = []
    tekrarlanan_nushalar: list[int] = []
    for nusha_no in sorted(gruplar):
        sirali = sorted(gruplar[nusha_no], key=lambda item: (item[1] or 0, item[0]))
        kaynak_sayfalar = [k for k, _ in sirali]
        grup_hizalamalar = [sayfa_hizala(yukle_kilitli(k - 1), s) for k in kaynak_sayfalar]
        if any(h.nusha_no != nusha_no for h in grup_hizalamalar if h.basarili):
            # Aynı sayfa iki geçişte farklı okunmamalı; olursa formu kendiliğinden kabul etme.
            form = {
                "girdi": None, "sablon_surumu": g["sablon_surumu"], "sayfa_sayisi": len(grup_hizalamalar),
                "notlar": ["nüsha kodu iki okumada farklı çıktı"], "alanlar": [],
                "hizalama": [h.ozet() for h in grup_hizalamalar],
                "birlesik_form_sayisi": 0, "inceleme_karari": INCELEME, "inceleme_gerekcesi": "farkli_nusha_kodlari",
            }
        else:
            form = _hizalamalardan_oku(
                grup_hizalamalar,
                s,
                girdi=None,
                sayfa_gruplamasi="doğrulanmış",
                hizali_sayfalari_ekle=hizali_sayfalari_ekle,
                tekrar_gerekcesi="tekrarlanan_nusha",
            )
        etiket = grup_hizalamalar[0].nusha_kodu or nusha_kodu_etiketi(
            nusha_no,
            onek=str(nc.get("etiket_oneki", "N-")),
            basamak=int(nc.get("etiket_basamak", 6)),
        )
        del grup_hizalamalar
        form["nusha_no"] = nusha_no
        form["nusha_kodu"] = etiket
        form["form_id"] = etiket
        form["kaynak_sayfalar"] = kaynak_sayfalar
        if form.get("inceleme_gerekcesi") == "tekrarlanan_nusha":
            tekrarlanan_nushalar.append(nusha_no)
        if form_isleyici is not None:
            form_isleyici(form)
            form.pop("hizali_sayfalar", None)
        formlar.append(form)

    gorulen = set(gruplar.keys())
    eksik_nushalar = sorted(beklenen - gorulen) if beklenen is not None else []
    aralik_disi = sorted(gorulen - beklenen) if beklenen is not None else []

    return {
        "sablon_surumu": g["sablon_surumu"],
        "formlar": formlar,
        "eslesmeyen_sayfalar": eslesmeyen_sayfalar,
        "ozet": {
            "form_sayisi": sum(1 for f in formlar if f.get("birlesik_form_sayisi") == 1),
            "eksik_nushalar": eksik_nushalar,
            "aralik_disi": aralik_disi,
            "tekrarlanan_nushalar": tekrarlanan_nushalar,
            "eksik_sayfali_formlar": _eksik_sayfali_formlar(formlar),
        },
    }


def _eksik_sayfali_formlar(formlar: list[dict]) -> list[dict]:
    """Birleştirilmiş ama bazı sayfaları gelmemiş formlar; alanları incelemeye düşer."""
    return [
        {"form_id": f.get("form_id"), "nusha_no": f.get("nusha_no"), "eksik_sayfalar": list(f["eksik_sayfalar"])}
        for f in formlar
        if f.get("birlesik_form_sayisi") == 1 and f.get("eksik_sayfalar")
    ]
