"""Ölçek tablosu okuyucu (karar kaydı 0001, A yöntemi, temel sürüm).

Akış:
1. PDF sayfalarını gri görüntüye çevir.
2. Her sayfada ölçek tablosunun başlığını, satır ayırıcılarını ve seçenek sütunlarını
   tablo çizgilerinden bul. Sayfa tipini (1 veya 2) sayfadaki diğer bölümlerden tanı.
3. Sayfaları sıraya koy; üstte başlığı olmayan ikinci sayfanın ilk satırını önceki
   sayfanın son satırına ekle (bölünen satır).
4. Bulunan satırları şablondaki 26 sorunun beklenen satır yükseklikleriyle hizala.
   Bir satır iki şablon satırını kapsıyorsa (eksik çizgi) o sorular incelemeye gider.
5. Her hücrede doluluk oranını ölç ve satır durumunu belirle.

Fotoğraf ve taramalar için oku() bir hizalama.Hizalayici ile çağrılır; her sayfa önce
şablon boyutuna hizalanır. Hizalayıcı verilmezse görüntülerin şablonla aynı çözünürlükte
ve düz olduğu varsayılır (sentetik PDF'ler).

Basılı soru metni doğrulaması için oku() bir soru_metni.MetinDogrulayici ile çağrılır.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np
import pymupdf

SORU_SAYISI = 26
SECENEK_SAYISI = 5

# Eşikler (150 dpi sentetik örneklerde ayarlandı; gerçek taramada yeniden ayarlanmalı)
KOYU = 160            # düz çizgi tespiti için gri eşik
NOKTALI_KOYU = 200    # noktalı açık gri çizgi için gri eşik (gerçek baskı)
NOKTALI_KARSITLIK = 25  # noktalı yolda pikselin yerel zeminden en az bu kadar koyu olması
CIZGI_BOSLUK = 5      # çizgi yönünde kapatılan en büyük nokta aralığı (piksel)
CIZGI_KALINLIK = 7    # bundan kalın bileşen çizgi sayılmaz (piksel)
# Yatay çizgi, aranan bölge genişliğinin bu oranından fazlasını kaplamalı. Gerçek taramada noktalı
# çizgilerin seçenek bölgesindeki kapsaması 0.42–0.77; 0.5 sınırda kalıyordu (macOS/OpenCV 5.1'de
# form-05/06 yerleşimi bozuldu). Çizgi dışı satırlar en çok ~0.3 (yazı, kalınlık süzgecinden sonra).
CIZGI_KAPSAMA = 0.35
IS_KOYU = 140         # işaret pikseli için gri eşik
CIZGI_UZUNLUK = 60    # morfolojik çizgi çekirdeği (piksel)
HUCRE_PAYI = 8        # hücre kenarından içeri bırakılan pay (piksel)
ISARET_ESIK = 0.020   # bu oranın üstü işaretli
# Bu oran ile ISARET_ESIK arası belirsiz. Gerçek taramada (tarama-2026-11-30) kalemle atılmış ince
# işaretler 0.0019–0.008 arasında ölçüldü, boş hücreler en çok 0.0012. 0.008 bu işaretleri "boş"
# otomatik kabul ediyordu; alt sınır güvenli yönde düşürüldü (fazlası incelemeye gider).
# İşaret eşiklerinin kendisi #50'de belirlenecek.
BELIRSIZ_ESIK = 0.0015
# İz: yerel zeminden IZ_KARSITLIK kadar koyu (gri < IZ_KOYU), IZ_EN_AZ pikselden büyük bileşenler.
# IS_KOYU'ya göre çok daha duyarlı; yalnız "işaret yok" kararını korumak için kullanılır. Gerçek
# taramalarda (#60 anahtarı) boş hücrelerde en çok 0.0007, işaretli hücrelerde en az 0.013 ölçüldü.
# İşaretli sayılmayan bir hücrede iz IZ_ESIK'i aşarsa satır otomatik kabul edilmez (belirsiz_isaret).
IZ_KARSITLIK = 30
IZ_KOYU = 220
IZ_EN_AZ = 6
IZ_ESIK = 0.004
HIZALAMA_TOLERANS = 0.20  # satır yüksekliğinde kabul edilen göreli fark
BUKULME_ESIK = 4.0    # bir tablo çizgisinin sütunlar arasındaki en büyük dikey sapması (piksel);
                      # HUCRE_PAYI'nın yarısı. Üstü, kâğıt kıvrımı gibi düzeltilemeyen bozulma.


# --------------------------------------------------------------------------- görüntü

def pdf_sayfalari(yol: str) -> list[np.ndarray]:
    """PDF'in her sayfasını gri görüntü olarak döndür."""
    doc = pymupdf.open(yol)
    sayfalar = []
    for page in doc:
        imgs = page.get_images(full=True)
        if imgs:
            info = doc.extract_image(imgs[0][0])
            gri = cv2.imdecode(np.frombuffer(info["image"], np.uint8), cv2.IMREAD_GRAYSCALE)
        else:  # görüntü gömülü değilse sayfayı 150 dpi'de çiz
            pix = page.get_pixmap(dpi=150, colorspace=pymupdf.csGRAY)
            gri = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
        sayfalar.append(gri)
    return sayfalar


def girdi_goruntuleri(girdi) -> list[np.ndarray]:
    """PDF yolu, tek görüntü yolu ya da sıralı görüntü yolları listesinden gri sayfalar."""
    if isinstance(girdi, (list, tuple)):
        return [g for yol in girdi for g in girdi_goruntuleri(yol)]
    if str(girdi).lower().endswith(".pdf"):
        return pdf_sayfalari(girdi)
    gri = cv2.imdecode(np.fromfile(girdi, np.uint8), cv2.IMREAD_GRAYSCALE)
    if gri is None:
        raise ValueError(f"görüntü okunamadı: {girdi}")
    return [gri]


def _cizgi_maskesi(gri: np.ndarray, yon: str, uzunluk: int = CIZGI_UZUNLUK) -> np.ndarray:
    """Yatay ya da dikey uzun çizgilerin maskesi; iki yolun birleşimi.

    1. Düz çizgi: KOYU altındaki pikseller, CIZGI_UZUNLUK'luk açma ile yalnızca uzun çizgiler.
    2. Noktalı açık çizgi (gerçek baskı, tarama-2026-11-30): çizgiler açık gri ve noktalı; noktalar
       arasında çoğunlukla 1–2, en çok ~5 piksel boşluk var. NOKTALI_KOYU altındaki piksellerden
       çizgiye dik yönde CIZGI_KALINLIK'tan kalın bileşenler (yazı gövdesi, işaret) çıkarılır, sonra
       çizgi yönünde CIZGI_BOSLUK'luk kapatma ve aynı açma uygulanır. Kalınlık süzgeci olmadan
       açık eşik ve kapatma yazı satırlarını sahte çizgiye çevirir. Süzgeç yalnız bu yolda: düz
       çizgiye yazı ya da işaret değdiğinde birinci yol çizgiyi yine bulur."""
    cekirdek = (uzunluk, 1) if yon == "yatay" else (1, uzunluk)
    uzun = cv2.getStructuringElement(cv2.MORPH_RECT, cekirdek)
    duz = cv2.morphologyEx((gri < KOYU).astype(np.uint8) * 255, cv2.MORPH_OPEN, uzun)
    # Yalnız yerel zeminden belirgin koyu pikseller: gölge geçişleri çizgi sayılmaz.
    zemin = cv2.dilate(gri, np.ones((15, 15), np.uint8))
    bw = ((gri < NOKTALI_KOYU) & (gri.astype(np.int16) < zemin.astype(np.int16) - NOKTALI_KARSITLIK)
          ).astype(np.uint8) * 255
    dik = (1, CIZGI_KALINLIK) if yon == "yatay" else (CIZGI_KALINLIK, 1)
    bw &= ~cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, dik))
    kapat = (CIZGI_BOSLUK, 1) if yon == "yatay" else (1, CIZGI_BOSLUK)
    bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, kapat))
    noktali = cv2.morphologyEx(bw, cv2.MORPH_OPEN, uzun)
    return (duz > 0) | (noktali > 0)


def _grupla(degerler, bosluk=2) -> list[tuple[int, int]]:
    gruplar: list[list[int]] = []
    for v in degerler:
        if gruplar and v - gruplar[-1][-1] <= bosluk:
            gruplar[-1].append(int(v))
        else:
            gruplar.append([int(v)])
    return [(g[0], g[-1]) for g in gruplar]


def _yatay_cizgiler(yatay: np.ndarray, x0: int, x1: int) -> list[int]:
    kapsama = yatay[:, x0:x1].sum(axis=1) / max(1, x1 - x0)
    return [a for a, _ in _grupla(np.where(kapsama > CIZGI_KAPSAMA)[0])]


# --------------------------------------------------------------------------- sayfa yapısı

@dataclass
class Satir:
    sayfa: int          # girdideki sayfa sırası (0'dan)
    parcalar: list      # [(sayfa_idx, y0, y1)]
    yukseklik: int = 0

    def __post_init__(self):
        self.yukseklik = sum(y1 - y0 for _, y0, y1 in self.parcalar)


@dataclass
class SayfaYapisi:
    indeks: int
    tip: int | None                      # 1, 2 veya tanınamadı
    sutunlar: list[tuple[int, int]]      # beş seçenek sütunu (x0, x1)
    satirlar: list[tuple[int, int]]      # başlık dışı ölçek satırları (y0, y1)
    ustte_baslik: bool                   # ölçek tablosu sayfada başlıkla mı başlıyor
    altta_yarim: bool                    # son satır tekrar eden başlıktan sonra mı (bölünen)
    notlar: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Geometri:
    """Şablon baskısının tablo geometrisi (şablon pikseli, yaklaşık 150 dpi).

    Okuyucu bu değerleri sayfadaki çizgileri aramak için kullanır; hücre sınırları yine her
    sayfada çizgilerden bulunur. Değerler şablonun kendisinden çıkarılır (geometri_cikar)."""
    sol: int                       # ölçek tablosunun sol dış çerçevesi (x)
    secenek: tuple[int, ...]       # 6 dikey sınır: soru|1|2|3|4|5|sağ çerçeve (x)
    acik_uclu: int                 # açık uçlu tablonun soru/yanıt ayracı (x, sayfa 2)
    baslik_ust: int                # tablo başlığı bu y'den yukarıda başlıyorsa "sayfa üstünde"

    def ozet(self) -> dict:
        return {"sol": self.sol, "secenek": list(self.secenek), "acik_uclu": self.acik_uclu,
                "baslik_ust": self.baslik_ust}


# temiz.pdf'ten (Word kaynağının PDF dönüşümü) çıkarılan geometri; şablon verilmezse kullanılır.
VARSAYILAN_GEOMETRI = Geometri(sol=151, secenek=(430, 582, 735, 827, 997, 1170), acik_uclu=489, baslik_ust=365)
GEOMETRI_TOLERANS = 15  # sayfadaki çizginin şablon konumundan en fazla sapması (piksel)


def _dikey_konumlar(dikey: np.ndarray, en_az: int) -> list[int]:
    return [a for a, _ in _grupla(np.where(dikey.sum(axis=0) > en_az)[0], bosluk=6)]


def _sutunlar(dikey: np.ndarray, geo: Geometri) -> tuple[list[tuple[int, int]], bool]:
    """Seçenek sütun sınırlarını ve açık uçlu tablo varlığını dikey çizgilerden bul."""
    xs = _dikey_konumlar(dikey, 30)

    def acik(x):  # açık uçlu tablonun soru/yanıt ayracı
        return abs(x - geo.acik_uclu) <= GEOMETRI_TOLERANS

    acik_uclu = any(acik(x) for x in xs)
    adaylar = [x for x in xs if not acik(x)]
    # Dış çerçeve dahil sınırlar (soru|1|2|3|4|5|çerçeve): her biri şablondaki konumuna en yakın
    # çizgi. Sırayla ilk altı çizgi alınmaz: fazladan bir çizgi (gölge kenarı, işaret) sütunları
    # kaydırırdı. Bir sınır tolerans içinde yoksa sütunlar bulunamamış sayılır.
    sinirlar = []
    for beklenen in geo.secenek:
        yakin = [x for x in adaylar if abs(x - beklenen) <= GEOMETRI_TOLERANS]
        if not yakin:
            return [], acik_uclu
        sinirlar.append(min(yakin, key=lambda x: abs(x - beklenen)))
    sutunlar = [(sinirlar[i] + 3, sinirlar[i + 1]) for i in range(SECENEK_SAYISI)]
    return sutunlar, acik_uclu


def sayfa_yapisi(indeks: int, gri: np.ndarray, geo: Geometri = VARSAYILAN_GEOMETRI) -> SayfaYapisi:
    yatay = _cizgi_maskesi(gri, "yatay")
    dikey = _cizgi_maskesi(gri, "dikey")
    sutunlar, acik_uclu = _sutunlar(dikey, geo)
    notlar: list[str] = []

    soru_cizgileri = _yatay_cizgiler(yatay, geo.sol + 20, geo.secenek[0] - 30)
    secenek_cizgileri = _yatay_cizgiler(yatay, geo.secenek[0] + 20, geo.secenek[-1] - 20)
    # Yalnızca seçenek bölgesinde görünen çizgi: "Önem Ölçeği" ile seçenek başlıkları arası.
    baslik_ici = [y for y in secenek_cizgileri if all(abs(y - s) > 3 for s in soru_cizgileri)]

    # Ölçek tablosunun alt sınırı: dört iç seçenek çizgisinin (1|2 … 4|5) birleşiminin, seçenek
    # bölgesindeki yatay çizgilerin en çoğunu kapsayan parçasının sonu. İç seçenek çizgileri yalnız ölçek
    # tablosunda var; açık uçlu tablo ve üst bilgi tablosu karışmaz. Gerçek baskıda çizgiler noktalı ve
    # yer yer kopuk; tek bir çizgi erken bitebilir, ama kopukluklar dört çizgide aynı yükseklikte olmaz.
    # Son satır ~45 px; çizgi kesişimde koparsa o parça CIZGI_UZUNLUK'luk süzgeçte kaybolur. Bu yüzden
    # yalnız sınır konumlarında, daha kısa (30 px) çekirdekli maske kullanılır. Kısa çekirdek tablonun
    # üstünde de parça bulabildiği için (gölge kenarı) ilk parça değil, çizgileri kapsayan parça alınır.
    dikey_kisa = _cizgi_maskesi(gri, "dikey", uzunluk=30)
    sol = np.zeros(dikey.shape[0], bool)
    for x in geo.secenek[1:-1]:
        sol |= dikey_kisa[:, max(0, x - 10):x + 10].any(axis=1)
    # Tekrar eden başlığın "Önem Ölçeği" bandında iç çizgi yok (~40 px); bu kesinti birleştirilir.
    # Açık uçlu tabloda iç çizgi olmadığı için geniş tolerans onu tabloya katmaz.
    parcalar = [p for p in _grupla(np.where(sol)[0], bosluk=60) if p[1] - p[0] > 100]
    tablo_alt = gri.shape[0]
    if parcalar:
        tablo = max(parcalar, key=lambda p: (sum(1 for y in secenek_cizgileri if p[0] - 3 <= y <= p[1] + 10), -p[0]))
        tablo_alt = tablo[1]

    # Başlık bantları: her baslik_ici çizgisinin hemen üstündeki ve altındaki ayırıcı.
    tum = sorted(set(secenek_cizgileri))
    basliklar = []
    for b in baslik_ici:
        ust = max((y for y in tum if y < b - 3), default=None)
        alt = min((y for y in tum if y > b + 3), default=None)
        if ust is not None and alt is not None:
            basliklar.append((ust, alt))

    # Gerçek taramada açık gri çerçevenin alt ucu birkaç piksel erken bitebilir (form-05: 6 px);
    # alt çizgi yine sayılır. Açık uçlu tablo ~60 px aşağıda başladığı için 10 px karışmaz.
    ayiricilar = [y for y in tum if y <= tablo_alt + 10]
    ilk_baslik_ust = basliklar[0][0] if basliklar else None
    ustte_baslik = bool(basliklar) and ilk_baslik_ust is not None and ilk_baslik_ust <= geo.baslik_ust
    # Sayfa 1'de ölçek tablosundan önce üst bilgi satırları vardır.
    ust_bilgi = bool(basliklar) and sum(1 for y in ayiricilar if y < basliklar[0][0]) >= 4

    # Satırlar: tablo bölgesindeki ardışık ayırıcılar arası, başlık bantları hariç.
    if basliklar:
        bas = basliklar[0][1]
    else:  # başlıksız sayfa (önceki sayfadan devam): tablo sayfa üstünden başlar
        bas = ayiricilar[0] if ayiricilar else 0
    satirlar = []
    onceki = bas
    for y in ayiricilar:
        if y <= onceki + 3:
            continue
        aralik = (onceki, y)
        if any(b0 - 3 <= aralik[0] and aralik[1] <= b1 + 3 for b0, b1 in basliklar):
            onceki = y
            continue
        satirlar.append(aralik)
        onceki = y
    # Tablo alt sınırına kadar kapanmamış son parça (bölünen satırın üst parçası)
    altta_yarim = False
    if len(basliklar) > 1 and satirlar and satirlar[-1][0] >= basliklar[-1][1] - 3:
        altta_yarim = True

    if ust_bilgi:
        tip = 1
    elif acik_uclu:
        tip = 2
    else:
        tip = None
        notlar.append("sayfa tipi tanınamadı")
    if not sutunlar:
        notlar.append("seçenek sütunları bulunamadı")
    return SayfaYapisi(indeks, tip, sutunlar, satirlar, ustte_baslik, altta_yarim, notlar)


def cizgi_sapmasi(gri: np.ndarray, yapi: SayfaYapisi, geo: Geometri = VARSAYILAN_GEOMETRI) -> float:
    """Ölçek satırı sınır çizgilerinin sütundan sütuna en büyük dikey sapması (piksel).

    Düz bir kâğıtta her yatay çizgi bütün sütunlarda aynı yüksekliktedir. Kâğıt kıvrıksa
    çizgi dalgalanır; homografi bunu düzeltemez ve hücre sınırları güvenilmez olur.
    """
    if not yapi.sutunlar:
        return 0.0
    yatay = _cizgi_maskesi(gri, "yatay")
    araliklar = [(geo.sol, yapi.sutunlar[0][0] - 8)] + list(yapi.sutunlar)
    en = 0.0
    for b in sorted({y for satir in yapi.satirlar for y in satir}):
        ust = max(0, b - 15)
        konumlar = []
        for x0, x1 in araliklar:
            if x1 - x0 <= 10:  # ölçülecek genişlik yok
                continue
            # Çizginin yeri: pencerede kapsaması en az 0.3 olan satır gruplarından b'ye en yakınının
            # ortası. Pencerenin bütün maske satırlarının ortalaması alınmaz: soru metni sütununda
            # çizgiye yakın yazı da maskeye girip sahte sapma verebilir (gerçek tarama).
            kapsama = yatay[ust:b + 16, x0 + 5:x1 - 5].mean(axis=1)
            gruplar = _grupla(np.where(kapsama >= 0.3)[0], bosluk=1)
            if gruplar:
                g0, g1 = min(gruplar, key=lambda g: abs(ust + (g[0] + g[1]) / 2 - b))
                konumlar.append(ust + (g0 + g1) / 2)
        if len(konumlar) > 1:
            en = max(en, max(konumlar) - min(konumlar))
    return float(en)


# --------------------------------------------------------------------------- hizalama

SABLON_GENISLIK = 1241  # şablonlar bu genişliğe (A4, 150 dpi) ölçeklenir; piksel sabitleri buna göre


def _sablon_olcekle(gri: np.ndarray) -> np.ndarray:
    if abs(gri.shape[1] - SABLON_GENISLIK) <= 2:
        return gri
    k = SABLON_GENISLIK / gri.shape[1]
    return cv2.resize(gri, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)


def _dis_cerceve(dikey: np.ndarray, xs: list[int]) -> tuple[int, int] | None:
    """Ölçek tablosunun sol ve sağ dış çerçevesi.

    Uzun dikey çizgi çiftleri arasından şu koşulları sağlayan en geniş çift seçilir:
    - İki çizginin dikey uzantıları (en uzun parçaları) sayfa yüksekliğinin en az %30'u kadar
      örtüşüyor. Uçların eşleşmesi aranmaz: taramada çerçevenin bir ucu kesik algılanabilir,
      sayfa 1'de üst bilgi tablosu sol çerçeveyi yukarı uzatır.
    - Aralarında, uzantısının en az yarısı ya da sayfa yüksekliğinin %15'i kadarı bu ortak bölümde
      kalan tam SECENEK_SAYISI çizgi var
      (soru|1, 1|2 ... 4|5 sınırları). Tablo dışındaki bir çizgi (kadraj ya da kâğıt kenarı) çerçeve
      sayılırsa gerçek sağ çerçeve de iç çizgi olur, sayı fazla gelir ve çift reddedilir; böylece
      seçenek sütunları kaymaz."""
    h = dikey.shape[0]
    # Önce küçük boşluk toleransı: sayfa 2'de ölçek ile açık uçlu tablo arası ~50 piksel; ikisi
    # birleşirse açık uçlu ayraç iç çizgi sayılır. Gerçek baskının noktalı çizgileri 60–220 piksellik
    # kesintilerle algılanabildiği için çift bulunamazsa geniş tolerans denenir.
    for bosluk in (20, int(0.08 * h)):
        cift = _cerceve_cifti(dikey, xs, bosluk)
        if cift is not None:
            return cift
    return None


def _cerceve_cifti(dikey: np.ndarray, xs: list[int], bosluk: int) -> tuple[int, int] | None:
    h = dikey.shape[0]
    uzanti = {}
    for x in xs:
        # Hafif eğik ya da yer yer kesik çizgi için geniş pencere ve boşluk toleransı.
        sutun = dikey[:, max(0, x - 5):x + 6].any(axis=1)
        parcalar = _grupla(np.where(sutun)[0], bosluk=bosluk)
        if parcalar:
            uzanti[x] = max(parcalar, key=lambda p: p[1] - p[0])
    en_iyi = None
    for i, a in enumerate(xs):
        for b in xs[i + 1:]:
            if a not in uzanti or b not in uzanti:
                continue
            ust = max(uzanti[a][0], uzanti[b][0])
            alt = min(uzanti[a][1], uzanti[b][1])
            if alt - ust < 0.3 * h:
                continue
            ic = 0
            for x in xs:
                if a < x < b and x in uzanti:
                    x0, x1 = uzanti[x]
                    ortak = min(x1, alt) - max(x0, ust)
                    if ortak >= 0.5 * (x1 - x0) or ortak >= 0.15 * h:
                        ic += 1
            if ic != SECENEK_SAYISI:
                continue
            if en_iyi is None or b - a > en_iyi[1] - en_iyi[0]:
                en_iyi = (a, b)
    return en_iyi


EGIM_SINIRI = 5.0  # derece; şablon normalleştirmede düzeltilecek en büyük eğim


def egim(gri: np.ndarray) -> float:
    """Görüntüdeki uzun çizgilerin baskın eğimi (derece, yataya göre; ±45° içinde)."""
    kenar = cv2.Canny(gri, 50, 150)
    cizgiler = cv2.HoughLinesP(kenar, 1, np.pi / 720, threshold=100,
                               minLineLength=max(gri.shape) // 8, maxLineGap=5)
    if cizgiler is None:
        return 0.0
    acilar = []
    for x1, y1, x2, y2 in cizgiler.reshape(-1, 4):
        a = np.degrees(np.arctan2(y2 - y1, x2 - x1))
        acilar.append((a + 45) % 90 - 45)  # yatay ve dikey çizgiler aynı eğimi verir
    return float(np.median(acilar))


def _kaydir_dondur(gri: np.ndarray, aci: float, dx: float) -> np.ndarray:
    M = cv2.getRotationMatrix2D((gri.shape[1] / 2, gri.shape[0] / 2), aci, 1.0)
    M[0, 2] += dx
    return cv2.warpAffine(gri, M, (gri.shape[1], gri.shape[0]), flags=cv2.INTER_LINEAR, borderValue=255)


def sablon_normallestir(sayfalar: list[np.ndarray]) -> list[np.ndarray]:
    """Şablon sayfalarını aynı düzleme getir (taranmış boş form için).

    1. Her sayfanın küçük eğimi (en çok EGIM_SINIRI) düzeltilir: tarayıcı besleyicisi sayfayı
       1–2° döndürebilir ve bu, dikey çizgi tespitini bozar.
    2. Tarayıcı iki sayfayı farklı yönlere kaydırabilir. Her sayfa, ölçek tablosunun sol dış
       çerçevesi ilk sayfanınkiyle aynı x'e gelecek biçimde yatayda kaydırılır; böylece iki
       sayfa ortak bir geometriyle okunur.
    Düz bir PDF şablonunda (temiz.pdf) eğim ve kayma sıfırdır; görüntü değişmez."""
    duz = []
    for g in sayfalar:
        a = egim(g)
        duz.append(_kaydir_dondur(g, a, 0) if 0.05 < abs(a) <= EGIM_SINIRI else g)
    cerceveler = []
    for g in duz:
        dikey = _cizgi_maskesi(g, "dikey")
        cerceveler.append(_dis_cerceve(dikey, _dikey_konumlar(dikey, int(0.08 * g.shape[0]))))
    if cerceveler[0] is None:
        return duz
    sonuc = [duz[0]]
    for g, c in zip(duz[1:], cerceveler[1:]):
        dx = cerceveler[0][0] - c[0] if c is not None else 0
        sonuc.append(_kaydir_dondur(g, 0, dx) if abs(dx) > 2 else g)  # 1–2 piksellik fark çizgi kalınlığı
    return sonuc


def geometri_cikar(sayfalar: list[np.ndarray]) -> Geometri:
    """Şablonun iki düz sayfasından tablo geometrisini çıkar.

    - Sayfa 1'deki tablonun dış çerçevesi: aynı yükseklikte başlayıp biten (dikey uzantıları
      örtüşen) ve en geniş aralığı veren uzun dikey çizgi çifti. Seçenek sınırları yalnızca bu iki
      çerçevenin arasındaki çizgilerden alınır (soru|1|2|3|4|5 ve sağ çerçeve). Tablo dışındaki
      çizgiler (kâğıt kenarı, kadraj kenarı) böylece sütun sayılmaz.
    - Sayfa 2'de sayfa 1'de olmayan uzun dikey çizgi: açık uçlu tablonun ayracı.
    - Başlık sınırı: iki sayfadaki ilk ölçek satırının ortası (sayfa 2'de tablo başlığı üstte).
    Çıkan geometri şablonun kendisinde doğrulanır: sayfa tipleri 1 ve 2, toplam 26 satır.
    Sayfa sırası bilinmiyorsa iki sıra da denenir."""
    if len(sayfalar) != 2:
        raise ValueError(f"şablon iki sayfa olmalı, {len(sayfalar)} sayfa verildi")
    hatalar = []
    for s1, s2 in (sayfalar, sayfalar[::-1]):
        h = s1.shape[0]
        dikey1 = _cizgi_maskesi(s1, "dikey")
        x1 = _dikey_konumlar(dikey1, int(0.08 * h))
        x2 = _dikey_konumlar(_cizgi_maskesi(s2, "dikey"), int(0.08 * h))
        cerceve = _dis_cerceve(dikey1, x1)
        if cerceve is None:
            hatalar.append(f"sayfa 1'de tablo çerçevesi bulunamadı ({len(x1)} uzun dikey çizgi)")
            continue
        sol, sag = cerceve
        ic = [x for x in x1 if sol + GEOMETRI_TOLERANS < x < sag - GEOMETRI_TOLERANS]
        if len(ic) < SECENEK_SAYISI:
            hatalar.append(f"çerçeve içinde {len(ic)} dikey çizgi, {SECENEK_SAYISI} bekleniyordu")
            continue
        secenek = tuple(int(x) for x in ic[-SECENEK_SAYISI:]) + (int(sag),)
        if min(np.diff(secenek)) < 40 or secenek[0] - sol < 100:
            hatalar.append(f"sütun sınırları olağan dışı: {secenek}")
            continue
        x1 = [x for x in x1 if sol - GEOMETRI_TOLERANS <= x <= sag + GEOMETRI_TOLERANS]
        ayrac = [x for x in x2 if all(abs(x - y) > GEOMETRI_TOLERANS for y in x1) and sol < x < secenek[-1]]
        if len(ayrac) != 1:
            hatalar.append(f"açık uçlu ayraç bulunamadı ({ayrac})")
            continue
        taslak = Geometri(int(sol), secenek, int(ayrac[0]), h)
        y1, y2 = sayfa_yapisi(0, s1, taslak), sayfa_yapisi(1, s2, taslak)
        if not (y1.satirlar and y2.satirlar):
            hatalar.append("ölçek satırları bulunamadı")
            continue
        geo = Geometri(int(sol), secenek, int(ayrac[0]), (y1.satirlar[0][0] + y2.satirlar[0][0]) // 2)
        y1, y2 = sayfa_yapisi(0, s1, geo), sayfa_yapisi(1, s2, geo)
        sayi = len(y1.satirlar) + len(y2.satirlar)
        if (y1.tip, y2.tip) == (1, 2) and sayi == SORU_SAYISI:
            return geo
        hatalar.append(f"doğrulama: sayfa tipleri {y1.tip}/{y2.tip}, {sayi} satır")
    raise ValueError("şablon geometrisi çıkarılamadı: " + "; ".join(hatalar))


@dataclass
class Sablon:
    yukseklikler: list[int]   # 26 sorunun beklenen satır yükseklikleri
    sayfa1_soru: int          # şablonda 1. sayfadaki soru sayısı (ör. 15)
    geometri: Geometri = VARSAYILAN_GEOMETRI
    sayfalar: dict = field(default_factory=dict)   # {tip: gri görüntü}
    kaynak: str = ""


def sablon_yukle(kaynak) -> Sablon:
    """Şablonu yükle: PDF yolu ya da iki sayfa görüntüsünün yolları (liste).

    Şablon, okunacak formların basıldığı baskının düz (hizalanmış) boş ya da referans
    görüntüsü olmalıdır (taranmış boş form ya da sablon_hazirla çıktısı). Sayfalar SABLON_GENISLIK'e
    ölçeklenir, küçük eğim ve sayfalar arası kayma düzeltilir (sablon_normallestir); tablo
    geometrisi ve 26 sorunun satır yükseklikleri çıkarılır."""
    sayfalar = sablon_normallestir([_sablon_olcekle(g) for g in girdi_goruntuleri(kaynak)])
    geo = geometri_cikar(sayfalar)
    yapilar = [sayfa_yapisi(i, g, geo) for i, g in enumerate(sayfalar)]
    yapilar.sort(key=lambda y: y.tip or 9)
    if [y.tip for y in yapilar] != [1, 2]:
        raise ValueError("şablonda sayfa 1 ve sayfa 2 tanınamadı")
    yukseklikler = [y1 - y0 for y in yapilar for y0, y1 in y.satirlar]
    if len(yukseklikler) != SORU_SAYISI:
        raise ValueError(f"şablonda {len(yukseklikler)} satır bulundu, {SORU_SAYISI} bekleniyordu")
    return Sablon(yukseklikler, len(yapilar[0].satirlar), geo,
                  {y.tip: sayfalar[y.indeks] for y in yapilar}, str(kaynak))


def hizala(bulunan: list[int], sablon: list[int], sablon_bas: int = 0, sablon_son: int | None = None):
    """Bulunan satır yüksekliklerini şablon satırlarına hizala.

    Dönen liste her bulunan satır için (ilk_soru_indeksi, kapsanan_soru_sayisi, maliyet).
    Bir bulunan satır 1–3 şablon satırını kapsayabilir; 1'den fazlası eksik çizgi demektir.
    """
    t = sablon[sablon_bas:sablon_son]
    n, m = len(bulunan), len(t)
    INF = float("inf")
    dp = [[INF] * (m + 1) for _ in range(n + 1)]
    geri = [[None] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0.0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            for k in (1, 2, 3):
                if j - k < 0 or dp[i - 1][j - k] == INF:
                    continue
                hedef = sum(t[j - k:j])
                fark = abs(bulunan[i - 1] - hedef) / hedef
                maliyet = dp[i - 1][j - k] + fark + (0.05 if k > 1 else 0.0)
                if maliyet < dp[i][j]:
                    dp[i][j] = maliyet
                    geri[i][j] = k
    if dp[n][m] == INF:
        return None
    sonuc = []
    i, j = n, m
    while i > 0:
        k = geri[i][j]
        hedef = sum(t[j - k:j])
        sonuc.append((sablon_bas + j - k, k, abs(bulunan[i - 1] - hedef) / hedef))
        i, j = i - 1, j - k
    return list(reversed(sonuc))


# --------------------------------------------------------------------------- işaret

KENAR_BANDI = 12  # doluluktan çıkarılan çizgi pikselleri, bulunan tablo kenarına en çok bu kadar uzak (piksel)


def tablo_cizgileri(gri: np.ndarray, yapi: SayfaYapisi | None = None) -> np.ndarray:
    """Sayfadaki yatay ve dikey tablo çizgisi pikselleri (2 piksel genişletilmiş).

    Hücre doluluğu ölçülürken bu pikseller sayılmaz. Kâğıt kıvrımı veya küçük hizalama
    hatasıyla hücre içine giren çizgi parçası böylece işaret sayılmaz.
    yapi verilirse yalnız bulunan satır ayırıcılarına ve sütun sınırlarına KENAR_BANDI içinde
    kalan çizgiler çıkarılır. Hücrenin ortasındaki uzun, ince bir kalem izi (kısa yatay
    çizgiler, alt çizgi) çizgi maskesine girse de işaret olarak sayılmaya devam eder (PR #48).
    """
    cizgi = (_cizgi_maskesi(gri, "yatay") | _cizgi_maskesi(gri, "dikey")).astype(np.uint8)
    cizgi = cv2.dilate(cizgi, np.ones((5, 5), np.uint8)) > 0
    if yapi is None:
        return cizgi
    bant = np.zeros_like(cizgi)
    h, w = cizgi.shape
    for y in {v for satir in yapi.satirlar for v in satir}:
        bant[max(0, y - KENAR_BANDI):min(h, y + KENAR_BANDI + 1), :] = True
    for x in {v for sutun in yapi.sutunlar for v in sutun}:
        bant[:, max(0, x - KENAR_BANDI):min(w, x + KENAR_BANDI + 1)] = True
    return cizgi & bant


def doluluk(gri: np.ndarray, parcalar, sutun: tuple[int, int], cizgi: np.ndarray | None = None) -> float:
    x0, x1 = sutun[0] + HUCRE_PAYI, sutun[1] - HUCRE_PAYI
    koyu = alan = 0
    for _, y0, y1 in parcalar:
        a0, a1 = y0 + HUCRE_PAYI, y1 - HUCRE_PAYI
        if a1 <= a0:
            continue
        bolge = gri[a0:a1, x0:x1] < IS_KOYU
        if cizgi is not None:
            bolge &= ~cizgi[a0:a1, x0:x1]
        koyu += int(bolge.sum())
        alan += bolge.size
    return koyu / alan if alan else 0.0


def yerel_zemin(gri: np.ndarray) -> np.ndarray:
    """Her pikselin çevresindeki kâğıt parlaklığı (15×15 en açık değer)."""
    return cv2.dilate(gri, np.ones((15, 15), np.uint8))


def iz_orani(gri: np.ndarray, zemin: np.ndarray, parcalar, sutun: tuple[int, int],
             cizgi: np.ndarray | None = None) -> float:
    """Hücrede yerel zeminden belirgin koyu kalem izi oranı (açık kalem ve bulanıklığa duyarlı)."""
    x0, x1 = sutun[0] + HUCRE_PAYI, sutun[1] - HUCRE_PAYI
    iz = alan = 0
    for _, y0, y1 in parcalar:
        a0, a1 = y0 + HUCRE_PAYI, y1 - HUCRE_PAYI
        if a1 <= a0 or x1 <= x0:
            continue
        g = gri[a0:a1, x0:x1].astype(np.int16)
        m = (g < IZ_KOYU) & (g < zemin[a0:a1, x0:x1].astype(np.int16) - IZ_KARSITLIK)
        if cizgi is not None:
            m &= ~cizgi[a0:a1, x0:x1]
        n, _, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
        iz += int(sum(st[i, cv2.CC_STAT_AREA] for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= IZ_EN_AZ))
        alan += m.size
    return iz / alan if alan else 0.0


KENAR_IZ_SATIR = 0.15   # kenar şeridinde bir satırın hücre genişliğinin bu oranından fazlası koyuysa iz satırı
KENAR_KOMSU_BOS = 0.10  # öteki hücrelerde ya da şablonda aynı satır (±1) bu oranı aşıyorsa basılı çizgi
KENAR_IZ_EN_AZ = 15     # hücreye özgü satırlarda en az bu kadar koyu piksel varsa kenar izi


def _kenar_maskesi(gri: np.ndarray, zemin: np.ndarray, a: int, b: int, c0: int, c1: int) -> np.ndarray:
    g = gri[a:b, c0:c1].astype(np.int16)
    return (g < IZ_KOYU) & (g < zemin[a:b, c0:c1].astype(np.int16) - IZ_KARSITLIK)


def _yay(profil: np.ndarray, pay: int = 1) -> np.ndarray:
    """Satır profilini ±pay satır en büyük değerle genişlet (küçük eğim ve hizalama farkı)."""
    sonuc = profil.copy()
    for k in range(1, pay + 1):
        sonuc[k:] = np.maximum(sonuc[k:], profil[:-k])
        sonuc[:-k] = np.maximum(sonuc[:-k], profil[k:])
    return sonuc


def kenar_izleri(gri: np.ndarray, zemin: np.ndarray, parcalar, sutunlar,
                 sablon_gri: np.ndarray | None = None, sablon_zemin: np.ndarray | None = None) -> list[bool]:
    """Her seçenek hücresinin üst ya da alt kenarına yakın kalem izi.

    Doluluk ve iz ölçümü tablo kenarına yakın çizgi piksellerini (KENAR_BANDI) ve hücre payını
    (HUCRE_PAYI) saymaz; kenara 9 piksel yakın çizilmiş kısa yatay iz bu yüzden görünmüyordu
    (PR #48 incelemesi). Kenardan hücre içine HUCRE_PAYI + 4 piksellik şeritte koyu satırlar
    (iz ölçütü) bulunur ve iki dayanakla karşılaştırılır:
    - Komşu hücreler: basılı çizgi (tek ya da çift) iki yandaki hücrelerde de aynı satırlarda (±1)
      görünür; çizgiye yapışık iz çizgiyi yalnız kendi hücresinde kalınlaştırır.
    - Çoğunluk: basılı çizgi öteki hücrelerin dörtte en az üçünde (±2) görünür. İki komşu hücredeki
      izler birbirini basılı çizgi gibi göstermez.
    - Hizalanmış boş şablon (verilirse): basılı çizgi şablonun aynı şeridinde de vardır; kalem izi yoktur.
      Bu, aynı yükseklikte birçok hücreye düşen izi de yakalar (karar 0002, 3. adım).
    Dayanaklardan birinde karşılığı olmayan koyu satırlarda yeterli piksel olan hücre işaretlenir.
    Çizgiye yapışık iz de çizgiyi kalınlaştırdığı için böyle yakalanır."""
    sonuc = [False] * len(sutunlar)
    h = gri.shape[0]
    for _, y0, y1 in parcalar:
        for y_kenar, asagi in ((y0, True), (y1, False)):
            a, b = (y_kenar - 4, y_kenar + HUCRE_PAYI + 5) if asagi else (y_kenar - HUCRE_PAYI - 4, y_kenar + 5)
            a, b = max(0, a), min(h, b)
            if b <= a:
                continue
            araliklar = [(x0 + HUCRE_PAYI, x1 - HUCRE_PAYI) for x0, x1 in sutunlar]
            seritler = [_kenar_maskesi(gri, zemin, a, b, c0, c1) if c1 > c0 else None for c0, c1 in araliklar]
            ham = [m.mean(axis=1) if m is not None and m.size else np.zeros(b - a) for m in seritler]
            yakin = [_yay(p, 1) for p in ham]   # komşu hücre, ±1 satır: çizgiye yapışık iz
            genis = [_yay(p, 2) for p in ham]   # uzak hücreler, ±2 satır: satır boyunca küçük eğim
            for j, m in enumerate(seritler):
                if m is None or not m.size:
                    continue
                koyu = m.mean(axis=1) > KENAR_IZ_SATIR
                # 1) İki yanındaki hücrelerde (±1) karşılığı olmayan satır.
                komsular = [yakin[k] for k in (j - 1, j + 1) if 0 <= k < len(seritler)]
                if komsular:
                    basili = np.max(komsular, axis=0) >= KENAR_KOMSU_BOS
                    if int(m[koyu & ~basili].sum()) >= KENAR_IZ_EN_AZ:
                        sonuc[j] = True
                        continue
                # 2) Öteki hücrelerin çoğunda (dörtte en az üç, ±2) karşılığı olmayan satır: iki komşu
                # hücredeki izler birbirini basılı çizgi gibi göstermez.
                digerleri = [genis[k] >= KENAR_KOMSU_BOS for k in range(len(seritler)) if k != j]
                if len(digerleri) >= 2:
                    basili = np.sum(digerleri, axis=0) >= len(digerleri) - 1
                    if int(m[koyu & ~basili].sum()) >= KENAR_IZ_EN_AZ:
                        sonuc[j] = True
                        continue
            # 3) Hizalanmış boş şablon (verilirse): şablon şeridi ±4 piksel kaydırılarak girdiyle en iyi
            # örtüşen konuma getirilir (hizalamanın sayfa kenarlarındaki 2–3 piksellik artık hatası). Şablonda
            # çizgi bulunan satırlarla (±1) hiç örtüşmeyen, hücrenin kendi tarafındaki ayrık koyu satır
            # grupları iz sayılır. Aynı yükseklikte birçok hücreye düşen ayrık izi de yakalar (karar 0002,
            # 3. adım). Çizgiye değen iz burada sayılmaz: bulanık, eğik ya da soluk basılmış çizgi de şablondan
            # kalın görünür ve ikisi satır profilinden ayrılamaz.
            if sablon_gri is None or sablon_zemin is None or sablon_gri.shape != gri.shape:
                continue
            satir_y = np.arange(a, b)
            kendi = satir_y > y_kenar if asagi else satir_y < y_kenar
            for j, m in enumerate(seritler):
                if m is None or not m.size or sonuc[j]:
                    continue
                c0, c1 = araliklar[j]
                aa, bb = max(0, a - 4), min(h, b + 4)
                sablon_profil = _kenar_maskesi(sablon_gri, sablon_zemin, aa, bb, c0, c1).mean(axis=1) >= KENAR_KOMSU_BOS
                girdi_profil = m.mean(axis=1) >= KENAR_KOMSU_BOS
                en_iyi = None
                for kay in range(-4, 5):
                    bas = a - aa + kay
                    if bas < 0 or bas + (b - a) > len(sablon_profil):
                        continue
                    aday = sablon_profil[bas:bas + (b - a)]
                    ortusme = int((aday & girdi_profil).sum())
                    if en_iyi is None or ortusme > en_iyi[0] or (ortusme == en_iyi[0] and abs(kay) < abs(en_iyi[1])):
                        en_iyi = (ortusme, kay, aday)
                if en_iyi is None:
                    continue
                sablonda = _yay(en_iyi[2].astype(float), 1) > 0
                koyu = m.mean(axis=1) > KENAR_IZ_SATIR
                ayrik = sum(int(m[g0:g1 + 1][koyu[g0:g1 + 1] & kendi[g0:g1 + 1]].sum())
                            for g0, g1 in _grupla(np.where(girdi_profil)[0], bosluk=1)
                            if not sablonda[g0:g1 + 1].any())
                if ayrik >= KENAR_IZ_EN_AZ:
                    sonuc[j] = True
    return sonuc


# --------------------------------------------------------------------------- ana okuma

def alan_kodu(i: int) -> str:
    return f"OLCEK_{i + 1:02d}"


def kayit(kod, durum, deger, karar, gerekce=None, **ek):
    k = {"alan_kodu": kod, "durum": durum, "deger": deger, "inceleme_karari": karar}
    if gerekce:
        k["inceleme_gerekcesi"] = gerekce
    k.update(ek)
    return k


def oku(girdi, sablon: Sablon, sayfa_gruplamasi: str | None = None, hizalayici=None,
        metin_dogrulayici=None) -> dict:
    """Bir girdideki ölçek yanıtlarını oku. Dönen sözlük form ve alan kayıtlarını içerir.

    girdi: PDF yolu, görüntü yolu ya da aynı nüshanın sayfalarına ait görüntü yolları listesi.
    sayfa_gruplamasi: Birden çok sayfanın aynı nüshaya ait olduğu dışarıdan doğrulanmışsa
    "doğrulanmış" verilir. Verilmezse çok sayfalı girdiler birleştirilmez ve incelemeye gider;
    sayfaların aynı forma ait olduğu varsayılmaz.
    hizalayici: Verilirse (hizalama.Hizalayici) her sayfa önce şablona hizalanır. Fotoğraf ve
    taramalar için gerekir. Bir sayfa hizalanamazsa form okunmaz ve incelemeye gider.
    metin_dogrulayici: Verilirse (soru_metni.MetinDogrulayici) her satırın basılı soru metni
    OCR ile okunup atanan soruyla karşılaştırılır. Doğrulanamayan satır otomatik kabul edilmez.
    """
    goruntuler = girdi_goruntuleri(girdi)
    sonuc = {"girdi": girdi, "sayfa_sayisi": len(goruntuler), "notlar": [], "alanlar": []}
    hizalama_tipleri = None
    if hizalayici is not None:
        sonuclar = [hizalayici.hizala(g) for g in goruntuler]
        sonuc["hizalama"] = [r.ozet() for r in sonuclar]
        basarisiz = [(i, r) for i, r in enumerate(sonuclar) if not r.basarili]
        if basarisiz:
            for i, r in basarisiz:
                sonuc["notlar"].append(f"sayfa {i + 1}: hizalanamadı ({r.gerekce}; {'; '.join(r.notlar)})")
            sonuc.update(birlesik_form_sayisi=0, inceleme_karari="insan incelemesi gerekli",
                         inceleme_gerekcesi=basarisiz[0][1].gerekce)
            return sonuc
        goruntuler = [r.goruntu for r in sonuclar]
        hizalama_tipleri = [r.tip for r in sonuclar]
    yapilar = [sayfa_yapisi(i, g, sablon.geometri) for i, g in enumerate(goruntuler)]
    if hizalama_tipleri is not None:
        for s, t in zip(yapilar, hizalama_tipleri):
            if s.tip != t:  # hizalamanın seçtiği sayfa ile tablo yapısı çelişiyor
                s.notlar.append(f"hizalama sayfa {t} dedi, yapı sayfa {s.tip}")
                s.tip = None
    for s in yapilar:
        sonuc["notlar"] += [f"sayfa {s.indeks + 1}: {n}" for n in s.notlar]

    tipler = [s.tip for s in yapilar]
    if len(yapilar) > 1 and sayfa_gruplamasi != "doğrulanmış":
        # Sayfaların aynı nüshaya ait olduğu bilinmiyor: birleştirme yok, form incelemeye.
        sonuc.update(birlesik_form_sayisi=0, inceleme_karari="insan incelemesi gerekli",
                     inceleme_gerekcesi="belirsiz_eslesme")
        return sonuc
    if None in tipler or len(set(tipler)) != len(tipler):
        sonuc.update(birlesik_form_sayisi=0, inceleme_karari="insan incelemesi gerekli",
                     inceleme_gerekcesi="sayfa_tipi_belirsiz")
        return sonuc

    sonuc["birlesik_form_sayisi"] = 1
    sonuc["sayfa_sira_hatasi"] = tipler != sorted(tipler)
    yapilar.sort(key=lambda s: s.tip)
    eksik_sayfalar = [t for t in (1, 2) if t not in tipler]
    sonuc["eksik_sayfalar"] = eksik_sayfalar

    # Satırları sayfa sırasıyla topla; başlıksız ikinci sayfanın ilk satırı bölünen satırdır.
    satirlar: list[Satir] = []
    for s in yapilar:
        for n, (y0, y1) in enumerate(s.satirlar):
            parca = (s.indeks, y0, y1)
            devam = (n == 0 and not s.ustte_baslik and satirlar
                      and yapilar[0].altta_yarim and s.tip == 2)
            if devam:
                onceki = satirlar.pop()
                satirlar.append(Satir(onceki.sayfa, onceki.parcalar + [parca]))
                sonuc["bolunen_satir"] = True
            else:
                satirlar.append(Satir(s.indeks, [parca]))

    # Şablonla hizala. Eksik sayfa varsa mevcut sayfayı şablondaki kendi soru aralığına
    # hizala; aralık bulunan satır sayısından çıkarılmaz (eksik çizgi satır sayısını azaltır).
    s1 = sablon.sayfa1_soru
    if eksik_sayfalar == [2]:
        # Sayfa 1 yarım bir satırla bitiyorsa (bölünen düzen) bir sonraki soru da görünür.
        sablon_bas, sablon_son = 0, s1 + (1 if yapilar[0].altta_yarim else 0)
    elif eksik_sayfalar == [1]:
        sablon_bas, sablon_son = s1, SORU_SAYISI
    else:
        sablon_bas, sablon_son = 0, SORU_SAYISI
    hizalama = hizala([s.yukseklik for s in satirlar], sablon.yukseklikler, sablon_bas, sablon_son)

    kapsanan = set()
    yapi_sayfasi = {s.indeks: s for s in yapilar}
    zeminler = [yerel_zemin(g) for g in goruntuler]
    # Hizalanmış girdide kenar izi boş şablonla da karşılaştırılır (aynı koordinatlar).
    sablon_seridi = {}
    if hizalama_tipleri is not None:
        for s_ in yapilar:
            sg = sablon.sayfalar.get(s_.tip)
            if sg is not None and sg.shape == goruntuler[s_.indeks].shape:
                sablon_seridi[s_.indeks] = (sg, yerel_zemin(sg))
    cizgiler = [tablo_cizgileri(g, yapi_sayfasi.get(i)) for i, g in enumerate(goruntuler)]
    sapmalar = {s.indeks: round(cizgi_sapmasi(goruntuler[s.indeks], s, sablon.geometri), 2) for s in yapilar}
    sonuc["cizgi_sapmasi"] = [sapmalar[i] for i in sorted(sapmalar)]
    bukuk = {i for i, v in sapmalar.items() if v > BUKULME_ESIK}
    for i in sorted(bukuk):
        sonuc["notlar"].append(f"sayfa {i + 1}: tablo çizgileri {sapmalar[i]} piksel sapıyor (kâğıt kıvrık)")
    # Her satır kendi sayfasının seçenek sütunlarıyla ölçülür. Sütunları bulunamayan sayfanın
    # satırları otomatik kabul edilmez: boş sütun listesiyle hiçbir işaret görülmez ve satır
    # yanlışlıkla "boş" sayılırdı (PR #48 incelemesi).
    sayfa_sutunlari = {s.indeks: s.sutunlar for s in yapilar}  # eksikse sayfa_yapisi notu zaten yazılı
    sutunsuz_sayfalar = {i for i, sutunlar in sayfa_sutunlari.items() if len(sutunlar) != SECENEK_SAYISI}
    satirsiz = [s.indeks for s in yapilar if not s.satirlar]
    if satirsiz:
        # Tanınan bir sayfada hiç ölçek satırı bulunamadı. Hizalama öteki sayfanın satırlarını bu
        # sayfanın sorularına yayabilir (yanlış soruya bağlama); bu yüzden yerleşim incelemeye gider.
        for i in satirsiz:
            sonuc["notlar"].append(f"sayfa {i + 1}: ölçek satırı bulunamadı")
        hizalama = None
    if hizalama is None:
        # Görünen sayfanın yerleşimi beklenen soru aralığıyla eşleşmiyor: o aralık incelemeye.
        sonuc["notlar"].append("satırlar şablonla hizalanamadı")
        for i in range(SORU_SAYISI):
            if sablon_bas <= i < sablon_son:
                sonuc["alanlar"].append(kayit(alan_kodu(i), "belirsiz", None, "insan incelemesi gerekli",
                                              "yerlesim_belirsiz"))
            else:
                sonuc["alanlar"].append(kayit(alan_kodu(i), "görüntü eksik", None,
                                              "insan incelemesi gerekli", "eksik_sayfa"))
        return sonuc

    # Soru metni doğrulaması: her satırın basılı metni hizalamanın atadığı soruyla karşılaştırılır.
    # Bir sayfada metin kesin olarak başka bir soruyu gösteriyorsa (çelişki) hizalama o sayfada
    # kaymış olabilir; sayfanın bütün satırları incelemeye gider.
    dogrulamalar: list = [None] * len(satirlar)
    celiskili: set[int] = set()
    if metin_dogrulayici is not None:
        hucre_metni = {}
        for s in yapilar:
            if s.indeks not in sutunsuz_sayfalar:
                gri = goruntuler[s.indeks]
                # OCR kırpımında tüm tablo çizgileri temizlenir. İşaret ölçümünde ise
                # kalem izini korumak için yalnız hücre kenarlarına yakın çizgiler çıkarılır.
                metinler = metin_dogrulayici.satir_metinleri(gri, s.sutunlar[0][0] - 4, s.satirlar,
                                                             tablo_cizgileri(gri), sablon.geometri.sol)
                hucre_metni.update({(s.indeks, y0, y1): m for (y0, y1), m in zip(s.satirlar, metinler)})
        for n, (satir, (ilk, adet, _)) in enumerate(zip(satirlar, hizalama)):
            # Eksik bir soru parçasından üretilen OCR sonucu diğer sayfaya taşınmamalı.
            if any(p[0] in sutunsuz_sayfalar for p in satir.parcalar):
                continue
            # Bölünen satırda iki sayfadaki parçaların metni sırayla birleştirilir.
            metin = " ".join(hucre_metni.get(p, "") for p in satir.parcalar)
            d = metin_dogrulayici.karar(metin, [alan_kodu(i) for i in range(ilk, ilk + adet)])
            dogrulamalar[n] = d
            if d.karar == "çelişki":
                celiskili |= {p[0] for p in satir.parcalar}
                sonuc["notlar"].append(f"sayfa {satir.parcalar[0][0] + 1}: {alan_kodu(ilk)} satırındaki metin "
                                       f"{d.en_iyi} sorusuna ait ({d.en_iyi_benzerlik:.2f})")
        kararlar = [d.karar for d in dogrulamalar if d is not None]
        sonuc["soru_metni"] = {karar: kararlar.count(karar)
                               for karar in ("doğrulandı", "çelişki", "doğrulanamadı")}

    for n, (satir, (ilk, adet, fark)) in enumerate(zip(satirlar, hizalama)):
        kodlar = [alan_kodu(i) for i in range(ilk, ilk + adet)]
        kapsanan.update(range(ilk, ilk + adet))
        sayfalari = {p[0] for p in satir.parcalar}
        if sayfalari & sutunsuz_sayfalar:
            for kod in kodlar:
                sonuc["alanlar"].append(kayit(kod, "belirsiz", None, "insan incelemesi gerekli",
                                              "sutun_siniri_bulunamadi"))
            continue
        # Bölünen satırda her parça kendi sayfasının sütunlarıyla ölçülür; sütun başına en yüksek oran.
        oranlar = [round(max(doluluk(goruntuler[p[0]], [p], sayfa_sutunlari[p[0]][j], cizgiler[p[0]])
                             for p in satir.parcalar), 4)
                   for j in range(SECENEK_SAYISI)]
        if len(oranlar) != SECENEK_SAYISI:  # savunma: eksik ölçümle karar verilmez
            for kod in kodlar:
                sonuc["alanlar"].append(kayit(kod, "belirsiz", None, "insan incelemesi gerekli",
                                              "sutun_siniri_bulunamadi", doluluk=oranlar))
            continue
        ek = {"doluluk": oranlar}
        if dogrulamalar[n] is not None:
            ek["soru_metni"] = dogrulamalar[n].ozet()
        if sayfalari & bukuk:
            for kod in kodlar:
                sonuc["alanlar"].append(kayit(kod, "belirsiz", None, "insan incelemesi gerekli",
                                              "sayfa_bukuk", **ek))
            continue
        if adet > 1 or fark > HIZALAMA_TOLERANS:
            for kod in kodlar:
                sonuc["alanlar"].append(kayit(kod, "belirsiz", None, "insan incelemesi gerekli",
                                              "satir_siniri_dogrulanamadi", **ek))
            continue
        if sayfalari & celiskili or (dogrulamalar[n] is not None and dogrulamalar[n].karar != "doğrulandı"):
            gerekce = "soru_metni_celiskisi" if sayfalari & celiskili else "soru_metni_dogrulanamadi"
            sonuc["alanlar"].append(kayit(kodlar[0], "belirsiz", None, "insan incelemesi gerekli", gerekce, **ek))
            continue
        isaretli = [i + 1 for i, o in enumerate(oranlar) if o >= ISARET_ESIK]
        belirsiz = [i + 1 for i, o in enumerate(oranlar) if BELIRSIZ_ESIK <= o < ISARET_ESIK]
        # Doluluk eşiğine takılmayan açık kalem izi: işaretli sayılmayan bir hücrede iz varsa
        # satır "boş" ya da tek seçim olarak otomatik kabul edilmez.
        izler = [round(max(iz_orani(goruntuler[p[0]], zeminler[p[0]], [p], sayfa_sutunlari[p[0]][j],
                                    cizgiler[p[0]]) for p in satir.parcalar), 4)
                 for j in range(SECENEK_SAYISI)]
        izli = [i + 1 for i, v in enumerate(izler) if v >= IZ_ESIK and i + 1 not in isaretli]
        # Kenara yakın, basılı çizgiden ayrılamayan iz: işaretli sayılmayan hücrede varsa incelemeye.
        kenarli = set()
        for p in satir.parcalar:
            sg, sz = sablon_seridi.get(p[0], (None, None))
            for j, var in enumerate(kenar_izleri(goruntuler[p[0]], zeminler[p[0]], [p], sayfa_sutunlari[p[0]], sg, sz)):
                if var and j + 1 not in isaretli:
                    kenarli.add(j + 1)
        izli += sorted(kenarli - set(izli))
        kod = kodlar[0]
        if belirsiz or izli:
            sonuc["alanlar"].append(kayit(kod, "belirsiz", None, "insan incelemesi gerekli",
                                          "belirsiz_isaret", iz=izler, **ek))
        elif len(isaretli) > 1:
            sonuc["alanlar"].append(kayit(kod, "çoklu", ";".join(map(str, isaretli)),
                                          "insan incelemesi gerekli", "coklu_isaret", **ek))
        elif len(isaretli) == 1:
            sonuc["alanlar"].append(kayit(kod, "tek seçim", str(isaretli[0]), "otomatik kabul", **ek))
        else:
            sonuc["alanlar"].append(kayit(kod, "boş", None, "otomatik kabul", **ek))

    for i in range(SORU_SAYISI):
        if i not in kapsanan:
            sonuc["alanlar"].append(kayit(alan_kodu(i), "görüntü eksik", None,
                                          "insan incelemesi gerekli", "eksik_sayfa"))
    sonuc["alanlar"].sort(key=lambda k: k["alan_kodu"])
    return sonuc
