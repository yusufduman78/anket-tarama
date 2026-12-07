"""Üst kısa alanlar (Sayfa 1) ve açık uçlu yanıt alanları (Sayfa 2) için bölge kırpıcı.

Akış:
1. Çizgi tabanlı yol (`kirp`): 150 dpi mevcut form PDF/görüntülerinde sayfa tipini
   tablo çizgilerinden belirler, üst bilgi ve açık uçlu alanları kırpar.
2. Hizalı yol (`kirp_hizali`): Gerçek taramaları (`#48`) boş şablona hizalar; kutuları
   şablondan tek seferde çıkarıp taşma payıyla keser ve şablon farkıyla boş kontrolü yapar.
3. Sözleşme yolu (`kirp_sozlesme`): `geometri.json` v2 + boş baskı üzerinden 300 dpi
   köşe/optik-kod hizalamasıyla `kisa_yazi` ve `acik_uclu` alanlarını taşma payıyla kırpar.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from prototip.olcek.okuyucu import (
    _cizgi_maskesi,
    _grupla,
    _yatay_cizgiler,
    pdf_sayfalari,
    sayfa_yapisi,
)
from prototip.sozlesme import okuyucu as sozlesme_okuyucu

UST_ALAN_KODLARI = ("UST_BOLUM", "UST_PROGRAM", "UST_UYRUK", "UST_CINSIYET")
ACIK_ALAN_KODLARI = ("ACIK_01", "ACIK_02", "ACIK_03", "ACIK_04", "ACIK_05")

# Kırpma ve boş kutu eşikleri (150 dpi temel; yüksek DPI'da alan olcek**2 ile ölçeklenir)
KENAR_PAYI = 6          # açık uçlu tablo çift çizgisini dışarıda bırakmak için iç pay (piksel)
UST_DIKEY_PAY = 3       # dar üst bilgi satırlarında ş/ç/ğ/y uzantılarını kesmemek için dikey pay
UST_ETIKET_ORANI = 0.11 # üst bilgi tablosunda en geniş basılı etiket ('Programı:') payı
MUREKKEP_ESIK = 180     # bu gri değerin altı ham mürekkep/yazı pikseli sayılır
SAB_FARK_ESIK = 38      # şablon farkında basılı çizgiler dışında mürekkep sayılan gri düşüşü
BOS_PIKSEL_ESIK = 25         # 150 dpi'de bu sayıdan az koyu piksel varsa boş kabul edilir
SUPHELI_IZ_PIKSEL_ESIK = 8   # 150 dpi taban (300 dpi'de 32 px): gürültü üstü ama boş sayılan zayıf iz bandı
BOS_ORAN_ESIK = 0.0005       # çok geniş kutularda kısa kelimeleri kaçırmamak için düşük oran eşiği


@dataclass
class AlanKirpimi:
    alan_kodu: str
    bolum: str                       # "ust_bilgi" veya "acik_uclu"
    sayfa_tipi: int                  # 1, 2, ... sayfa numarası
    sayfa_indeksi: int               # girdideki 0-tabanlı sayfa sırası
    kutu: tuple[int, int, int, int]  # (x0, y0, x1, y1)
    goruntu: np.ndarray
    koyu_piksel: int
    doluluk_orani: float
    bos_mu: bool
    soru_turu: str = ""
    soru_metni: str = ""
    supheli_iz: bool = False


def _supheli_iz_mi(koyu: int, bos_mu: bool, olcek: float = 1.0) -> bool:
    """Boş eşiğinin altında kalsa da tarama gürültüsünü aşan zayıf/kısa izleri yakala (#81)."""
    if not bos_mu:
        return False
    taban = max(12, int(round(SUPHELI_IZ_PIKSEL_ESIK * (olcek ** 2))))
    return koyu >= taban


def on_isle_el_yazisi(
    goruntu: np.ndarray,
    ust_bilgi: bool = True,
    max_kenar: int = 1024,
) -> np.ndarray:
    """VLM öncesi sıkı mürekkep kırpması, gamma/kontrast güçlendirme, büyütme ve beyaz çerçeve (#81)."""
    if goruntu.size == 0:
        return goruntu
    g = cv2.cvtColor(goruntu, cv2.COLOR_BGR2GRAY) if goruntu.ndim == 3 else goruntu.copy()
    h, w = g.shape[:2]

    # Dış tablo çizgilerini kırpma kutusu hesabının dışında tut; çok ince/uzun kalıntı çizgileri ele.
    if ust_bilgi:
        y_ic0 = min(h - 1, max(6, int(round(h * 0.20))))
        y_ic1 = max(y_ic0 + 1, min(h - 6, int(round(h * 0.82))))
    else:
        y_ic0 = min(10, h // 5)
        y_ic1 = max(y_ic0 + 1, max(h - 10, h // 5 + 1))
    x_ic0 = min(8, w // 10)
    x_ic1 = max(x_ic0 + 1, max(w - 8, w // 10 + 1))

    ic = g[y_ic0:y_ic1, x_ic0:x_ic1]
    arka = float(np.percentile(ic, 85)) if ic.size else 255.0
    fark = np.clip((arka if arka > 100 else 255.0) - ic.astype(np.float32), 0, 255)

    mask = (fark >= SAB_FARK_ESIK).astype(np.uint8)
    n_ham, ham_lbl, ham_stats, _ = cv2.connectedComponentsWithStats(mask)
    temiz_mask = np.zeros_like(mask)
    for idx in range(1, n_ham):
        area_ham = int(ham_stats[idx, cv2.CC_STAT_AREA])
        lw = int(ham_stats[idx, cv2.CC_STAT_WIDTH])
        lh = int(ham_stats[idx, cv2.CC_STAT_HEIGHT])
        if area_ham >= 4 and not (lh <= 3 and lw > w * 0.25):
            temiz_mask[ham_lbl == idx] = 1

    k = cv2.getStructuringElement(cv2.MORPH_RECT, (13, 5))
    genis = cv2.dilate(temiz_mask, k, iterations=1)
    n_lbl, lbl_genis, stats, _ = cv2.connectedComponentsWithStats(genis)

    kutular = []
    for idx in range(1, n_lbl):
        ham_ic_alan = int(temiz_mask[lbl_genis == idx].sum())
        lw = int(stats[idx, cv2.CC_STAT_WIDTH])
        lh = int(stats[idx, cv2.CC_STAT_HEIGHT])
        if ham_ic_alan >= 10 and not (lh <= 4 and lw > w * 0.35):
            lx = int(stats[idx, cv2.CC_STAT_LEFT])
            ly = int(stats[idx, cv2.CC_STAT_TOP])
            kutular.append((lx, ly, lx + lw, ly + lh))

    if kutular:
        bx0 = min(b[0] for b in kutular) + x_ic0
        bx1 = max(b[2] for b in kutular) + x_ic0
        cx0 = max(0, bx0 - 16)
        cx1 = min(w, bx1 + 22)
        if ust_bilgi:
            cy0, cy1 = 0, h
        else:
            by0 = min(b[1] for b in kutular) + y_ic0
            by1 = max(b[3] for b in kutular) + y_ic0
            cy0 = max(0, by0 - 14)
            cy1 = min(h, by1 + 14)
        kirpik = g[cy0:cy1, cx0:cx1]
    else:
        kirpik = g

    p_bg = float(np.percentile(kirpik, 88)) if kirpik.size else 255.0
    p_bg = max(160.0, p_bg)
    norm_01 = np.clip(kirpik.astype(np.float32) / p_bg, 0.0, 1.0)
    norm = np.clip(np.power(norm_01, 1.65) * 255.0, 0, 255).astype(np.uint8)

    kh, kw = norm.shape[:2]
    hedef_h = 112 if ust_bilgi else 170
    olcek = max(1.0, min(3.0, hedef_h / max(1, kh)))
    if olcek > 1.05:
        yeni_w = min(max(64, max_kenar - 48), max(1, int(round(kw * olcek))))
        yeni_h = max(1, int(round(kh * (yeni_w / max(1, kw)))))
        norm = cv2.resize(norm, (yeni_w, yeni_h), interpolation=cv2.INTER_CUBIC)

    return cv2.copyMakeBorder(norm, 18, 18, 22, 22, cv2.BORDER_CONSTANT, value=255)


def _bos_kontrol(goruntu: np.ndarray) -> tuple[int, float, bool]:
    if goruntu.size == 0:
        return 0, 0.0, True
    koyu = int((goruntu < MUREKKEP_ESIK).sum())
    oran = koyu / goruntu.size
    bos_mu = koyu < BOS_PIKSEL_ESIK or oran < BOS_ORAN_ESIK
    return koyu, round(oran, 5), bos_mu


def _sablon_fark_bos_kontrol(
    tarama_ic: np.ndarray,
    sablon_ic: np.ndarray,
    olcek: float = 1.0,
) -> tuple[int, float, bool]:
    """Basılı tablo/kutu çizgilerinden bağımsız şablon farkı ile boş kutu ön filtresi."""
    if tarama_ic.size == 0 or tarama_ic.shape != sablon_ic.shape:
        return 0, 0.0, True
    # Tarayıcı pozlama/parlaklık farkını kâğıt medyanıyla hizala; yalnız koyu yazıyı ölç.
    ofset = int(round(float(np.median(tarama_ic)) - float(np.median(sablon_ic))))
    beklenen = np.clip(sablon_ic.astype(np.int16) + ofset, 0, 255)
    fark = np.clip(beklenen - tarama_ic.astype(np.int16), 0, 255)
    koyu = int((fark >= SAB_FARK_ESIK).sum())
    oran = koyu / tarama_ic.size
    min_px = max(1, int(round(BOS_PIKSEL_ESIK * (olcek ** 2))))
    bos_mu = koyu < min_px or oran < BOS_ORAN_ESIK
    return koyu, round(oran, 5), bos_mu


def _dis_yatay_sinirlar(dikey: np.ndarray, y0: int, y1: int) -> tuple[int, int] | None:
    """Belirtilen dikey aralıkta tablonun sol ve sağ dış çerçeve x koordinatlarını bul."""
    aralik = dikey[max(0, y0):min(dikey.shape[0], y1), :]
    if aralik.size == 0:
        return None
    esik = max(20, int(aralik.shape[0] * 0.25))
    xs = [a for a, _ in _grupla(np.where(aralik.sum(axis=0) > esik)[0], bosluk=6)]
    if len(xs) < 2:
        return None
    return xs[0], xs[-1]


def ust_alanlari_bul(
    gri: np.ndarray,
    sayfa_indeksi: int,
    x_sinir: tuple[int, int] | None = None,
) -> tuple[list[AlanKirpimi] | None, list[str]]:
    """Sayfa 1'deki 4 üst bilgi yanıt bölgesini tablo çizgilerinden kırp."""
    notlar: list[str] = []
    yatay = _cizgi_maskesi(gri, "yatay")
    dikey = _cizgi_maskesi(gri, "dikey")

    # Ölçek tablosu başlığının üstündeki tüm tam genişlikli yatay ayırıcıları bul.
    soru_cizgileri = _yatay_cizgiler(yatay, 170, 400)
    secenek_cizgileri = _yatay_cizgiler(yatay, 450, 1150)
    baslik_ici = [y for y in secenek_cizgileri if all(abs(y - s) > 3 for s in soru_cizgileri)]
    if not baslik_ici:
        notlar.append("üst bilgi sınırları için ölçek başlığı bulunamadı")
        return None, notlar

    tum = sorted(set(secenek_cizgileri))
    olcek_baslik_ust = max((y for y in tum if y < baslik_ici[0] - 3), default=None)
    if olcek_baslik_ust is None:
        notlar.append("ölçek başlığı üst çizgisi bulunamadı")
        return None, notlar

    # Başlık + 4 üst alan + yönerge paragrafı ayırıcıları:
    # Beklenen sıra: [tablo_ust, baslik_alt, alan1_alt, alan2_alt, alan3_alt, alan4_alt, yonerge_alt]
    ust_cizgiler = [y for y in _yatay_cizgiler(yatay[:olcek_baslik_ust + 5, :], 170, 1100)
                    if y <= olcek_baslik_ust + 2]
    if len(ust_cizgiler) < 6:
        notlar.append(f"üst bilgi ayırıcı sayısı yetersiz ({len(ust_cizgiler)})")
        return None, notlar

    # İlk aralık başlık (ÖĞRENCİ MEMNUNİYET...), sonraki 4 aralık 4 üst bilgi alanıdır.
    satir_araliklari = list(zip(ust_cizgiler[1:5], ust_cizgiler[2:6]))
    if len(satir_araliklari) != len(UST_ALAN_KODLARI):
        notlar.append("4 üst bilgi satırı doğrulanamadı")
        return None, notlar

    yatay_sinir = x_sinir or _dis_yatay_sinirlar(dikey, ust_cizgiler[0], ust_cizgiler[5])
    if yatay_sinir is None:
        # Soluk noktalı fiziksel taramalarda üst bölüm dikey kenarı silik olabilir; ölçek tablosu dış kenarına düş.
        yatay_sinir = _dis_yatay_sinirlar(dikey, olcek_baslik_ust, gri.shape[0] - 50)
    if yatay_sinir is None:
        notlar.append("üst bilgi dış çerçevesi bulunamadı")
        return None, notlar

    x_sol, x_sag = yatay_sinir
    tablo_genislik = x_sag - x_sol
    x0 = x_sol + int(tablo_genislik * UST_ETIKET_ORANI)
    x1 = x_sag - KENAR_PAYI
    if x1 <= x0:
        notlar.append("üst bilgi kırpma genişliği geçersiz")
        return None, notlar

    kirpimlar: list[AlanKirpimi] = []
    for kod, (y0, y1) in zip(UST_ALAN_KODLARI, satir_araliklari):
        ky0, ky1 = y0 + UST_DIKEY_PAY, y1 - UST_DIKEY_PAY
        if ky1 <= ky0:
            notlar.append(f"{kod} satır yüksekliği geçersiz")
            return None, notlar
        parca = gri[ky0:ky1, x0:x1].copy()
        koyu, oran, bos_mu = _bos_kontrol(parca)
        kirpimlar.append(AlanKirpimi(
            alan_kodu=kod,
            bolum="ust_bilgi",
            sayfa_tipi=1,
            sayfa_indeksi=sayfa_indeksi,
            kutu=(x0, ky0, x1, ky1),
            goruntu=parca,
            koyu_piksel=koyu,
            doluluk_orani=oran,
            bos_mu=bos_mu,
            soru_turu="kisa_yazi",
            soru_metni=kod,
            supheli_iz=_supheli_iz_mi(koyu, bos_mu, olcek=1.0),
        ))
    return kirpimlar, notlar


def acik_uclu_alanlari_bul(gri: np.ndarray, sayfa_indeksi: int) -> tuple[list[AlanKirpimi] | None, list[str]]:
    """Sayfa 2'deki 5 açık uçlu yanıt hücresini tablo çizgilerinden kırp."""
    notlar: list[str] = []
    yatay = _cizgi_maskesi(gri, "yatay")
    dikey = _cizgi_maskesi(gri, "dikey")

    # Sol dış çerçevenin ikinci kesintisiz parçası açık uçlu tablodur.
    sol = dikey[:, 140:165].any(axis=1)
    parcalar = [p for p in _grupla(np.where(sol)[0], bosluk=3) if p[1] - p[0] > 50]
    if len(parcalar) < 2:
        notlar.append("açık uçlu tablo çerçevesi bulunamadı")
        return None, notlar

    ay0, ay1 = parcalar[1]
    dikey_bolge = dikey[ay0:ay1 + 5, :]
    dikey_esik = max(30, int((ay1 - ay0) * 0.4))
    xs = [a for a, _ in _grupla(np.where(dikey_bolge.sum(axis=0) > dikey_esik)[0], bosluk=6)]
    if len(xs) != 3:
        notlar.append(f"açık uçlu dikey ayraç sayısı beklenenden farklı ({len(xs)})")
        return None, notlar

    _, x_ayrac, x_sag = xs
    ust_offset = max(0, ay0 - 5)
    alt_sinir = min(gri.shape[0], ay1 + 5)
    # Sağ sütunda (yanıt hücresinde) satır ayırıcılarını bul.
    ys_goreli = _yatay_cizgiler(yatay[ust_offset:alt_sinir, :], x_ayrac + 15, x_sag - 15)
    ys = [y + ust_offset for y in ys_goreli]
    if len(ys) != len(ACIK_ALAN_KODLARI) + 1:
        notlar.append(f"açık uçlu satır sayısı doğrulanamadı ({max(0, len(ys) - 1)} satır)")
        return None, notlar

    x0, x1 = x_ayrac + KENAR_PAYI, x_sag - KENAR_PAYI
    if x1 <= x0:
        notlar.append("açık uçlu kırpma genişliği geçersiz")
        return None, notlar

    kirpimlar: list[AlanKirpimi] = []
    for kod, (y0, y1) in zip(ACIK_ALAN_KODLARI, zip(ys, ys[1:])):
        ky0, ky1 = y0 + KENAR_PAYI, y1 - KENAR_PAYI
        if ky1 <= ky0:
            notlar.append(f"{kod} satır yüksekliği geçersiz")
            return None, notlar
        parca = gri[ky0:ky1, x0:x1].copy()
        koyu, oran, bos_mu = _bos_kontrol(parca)
        kirpimlar.append(AlanKirpimi(
            alan_kodu=kod,
            bolum="acik_uclu",
            sayfa_tipi=2,
            sayfa_indeksi=sayfa_indeksi,
            kutu=(x0, ky0, x1, ky1),
            goruntu=parca,
            koyu_piksel=koyu,
            doluluk_orani=oran,
            bos_mu=bos_mu,
            soru_turu="acik_uclu",
            soru_metni=kod,
            supheli_iz=_supheli_iz_mi(koyu, bos_mu, olcek=1.0),
        ))
    return kirpimlar, notlar


def kirp(pdf: str) -> dict:
    """Bir PDF'teki tüm sayfaları inceleyip el yazısı kırpımlarını döndür."""
    goruntuler = pdf_sayfalari(pdf)
    sayfalar = []
    for i, gri in enumerate(goruntuler):
        sy = sayfa_yapisi(i, gri)
        kirpimlar: list[AlanKirpimi] | None = None
        notlar = list(sy.notlar)
        if sy.tip == 1:
            kirpimlar, ek = ust_alanlari_bul(gri, i)
            notlar.extend(ek)
        elif sy.tip == 2:
            kirpimlar, ek = acik_uclu_alanlari_bul(gri, i)
            notlar.extend(ek)
        sayfalar.append({
            "indeks": i,
            "tip": sy.tip,
            "kirpimlar": kirpimlar,
            "notlar": notlar,
        })
    return {"girdi": pdf, "sayfa_sayisi": len(goruntuler), "sayfalar": sayfalar}


def _sablon_kirpim_kutulari(sablon) -> tuple[dict[int, list[AlanKirpimi]], list[str]]:
    notlar: list[str] = []
    kutular: dict[int, list[AlanKirpimi]] = {}
    geo = sablon.geometri
    x_sinir = (geo.sol, geo.secenek[-1]) if getattr(geo, "secenek", None) else None

    if 1 in sablon.sayfalar:
        sab1 = sablon.sayfalar[1]
        k1, n1 = ust_alanlari_bul(sab1, 0, x_sinir=x_sinir)
        notlar.extend(n1)
        if k1 and x_sinir is not None:
            # Boş şablonda her satırın basılı etiketinin ('Bölümü:', 'Programı:' vb.) bittiği
            # gerçek x sütununu bul; böylece etiketin hemen sağından başlayan el yazısı kesilmez.
            x_sol, x_sag = x_sinir
            ara_x0 = x_sol + 8
            ara_x1 = min(x_sag, x_sol + int((x_sag - x_sol) * 0.14))
            ayarlanmis: list[AlanKirpimi] = []
            for ak in k1:
                kx0, ky0, kx1, ky1 = ak.kutu
                bant = sab1[ky0 + 2:max(ky0 + 3, ky1 - 2), ara_x0:ara_x1]
                koyu_sutunlar = np.where((bant < MUREKKEP_ESIK).sum(axis=0) > 0)[0]
                if koyu_sutunlar.size:
                    gercek_x0 = min(kx0, ara_x0 + int(koyu_sutunlar.max()) + 4)
                    ak = AlanKirpimi(
                        alan_kodu=ak.alan_kodu,
                        bolum=ak.bolum,
                        sayfa_tipi=ak.sayfa_tipi,
                        sayfa_indeksi=ak.sayfa_indeksi,
                        kutu=(gercek_x0, ky0, kx1, ky1),
                        goruntu=ak.goruntu,
                        koyu_piksel=ak.koyu_piksel,
                        doluluk_orani=ak.doluluk_orani,
                        bos_mu=ak.bos_mu,
                        soru_turu=ak.soru_turu,
                        soru_metni=ak.soru_metni,
                    )
                ayarlanmis.append(ak)
            k1 = ayarlanmis
        if k1:
            kutular[1] = k1
    if 2 in sablon.sayfalar:
        k2, n2 = acik_uclu_alanlari_bul(sablon.sayfalar[2], 1)
        notlar.extend(n2)
        if k2:
            kutular[2] = k2
    return kutular, notlar


def kirp_hizali(pdf: str, sablon, hizalayici, dis_pay_px: int = 4) -> dict:
    """Gerçek/eğri taranmış mevcut formu `#48` hizalayıcısıyla düzleştirip el yazısı kutularını kırp."""
    goruntuler = pdf_sayfalari(pdf)
    sablon_kutulari, sab_notlar = _sablon_kirpim_kutulari(sablon)
    sayfalar = []

    for i, gri in enumerate(goruntuler):
        hz = hizalayici.hizala(gri)
        if not hz.basarili or hz.goruntu is None or hz.tip not in (1, 2):
            sayfalar.append({
                "indeks": i,
                "tip": None,
                "kirpimlar": None,
                "notlar": list(sab_notlar) + [f"hizalama başarısız: {hz.gerekce or 'bilinmeyen'}"],
                "hizalama_gerekcesi": hz.gerekce or "hizalama_basarisiz",
            })
            continue

        tip = hz.tip
        duz = hz.goruntu
        sab_gri = sablon.sayfalar[tip]
        ref_list = sablon_kutulari.get(tip)
        if not ref_list:
            sayfalar.append({
                "indeks": i,
                "tip": tip,
                "kirpimlar": None,
                "notlar": list(sab_notlar),
            })
            continue

        H, W = duz.shape[:2]
        ic_pay = 3
        sayfa_kirpimlari: list[AlanKirpimi] = []
        for ref in ref_list:
            kx0, ky0, kx1, ky1 = ref.kutu
            # Sola basılı etikete/soru metnine girmemek için sol taşma payı en çok 2 px tutulur.
            x0 = max(0, kx0 - min(2, dis_pay_px))
            y0 = max(0, ky0 - dis_pay_px)
            x1 = min(W, kx1 + dis_pay_px)
            y1 = min(H, ky1 + dis_pay_px)
            parca = duz[y0:y1, x0:x1].copy()

            ix0 = min(kx1, kx0 + ic_pay)
            iy0 = min(ky1, ky0 + ic_pay)
            ix1 = max(ix0 + 1, kx1 - ic_pay)
            iy1 = max(iy0 + 1, ky1 - ic_pay)
            koyu, oran, bos_mu = _sablon_fark_bos_kontrol(duz[iy0:iy1, ix0:ix1], sab_gri[iy0:iy1, ix0:ix1], olcek=1.0)
            sayfa_kirpimlari.append(AlanKirpimi(
                alan_kodu=ref.alan_kodu,
                bolum=ref.bolum,
                sayfa_tipi=tip,
                sayfa_indeksi=i,
                kutu=(x0, y0, x1, y1),
                goruntu=parca,
                koyu_piksel=koyu,
                doluluk_orani=oran,
                bos_mu=bos_mu,
                soru_turu=ref.soru_turu,
                soru_metni=ref.soru_metni,
                supheli_iz=_supheli_iz_mi(koyu, bos_mu, olcek=1.0),
            ))

        sayfalar.append({
            "indeks": i,
            "tip": tip,
            "kirpimlar": sayfa_kirpimlari,
            "notlar": list(hz.notlar),
        })

    return {"girdi": pdf, "sayfa_sayisi": len(goruntuler), "sayfalar": sayfalar}


def _sozlesme_sayfa_kirpimlari(
    sayfa_indeksi: int,
    sayfa_no: int,
    duz: np.ndarray,
    sab_dengeli: np.ndarray,
    sozlesme,
    alanlar: list[dict],
    dis_pay_mm: float,
) -> list[AlanKirpimi]:
    """Hizalanmış tek bir sözleşme sayfasındaki `kisa_yazi` ve `acik_uclu` kutularını kırp."""
    H, W = duz.shape[:2]
    sayfa_kirpimlari: list[AlanKirpimi] = []
    for meta in alanlar:
        kx0_mm, ky0_mm, kx1_mm, ky1_mm = meta["kutu_mm"]
        tur = meta["soru_turu"]
        # Basılı etiket (kisa_yazi'da üstte) ve soru metni (acik_uclu'da solda) kırpıma girmemeli.
        ust_pay = min(0.5, dis_pay_mm) if tur == "kisa_yazi" else dis_pay_mm
        sol_pay = min(1.0, dis_pay_mm)
        x0_f, y0_f = sozlesme.mm_px(kx0_mm - sol_pay, ky0_mm - ust_pay)
        x1_f, y1_f = sozlesme.mm_px(kx1_mm + dis_pay_mm, ky1_mm + dis_pay_mm)
        x0, y0 = max(0, int(round(x0_f))), max(0, int(round(y0_f)))
        x1, y1 = min(W, int(round(x1_f))), min(H, int(round(y1_f)))
        parca = duz[y0:y1, x0:x1].copy()

        # Boş kutu ön filtresi yalnız kutu içindeki (+1.2 mm) temiz bölgede çalışır (basılı çerçeve hariç).
        ic_pay = 1.2
        ix0_f, iy0_f = sozlesme.mm_px(kx0_mm + ic_pay, ky0_mm + ic_pay)
        ix1_f, iy1_f = sozlesme.mm_px(kx1_mm - ic_pay, ky1_mm - ic_pay)
        ix0, iy0 = max(0, int(round(ix0_f))), max(0, int(round(iy0_f)))
        ix1, iy1 = min(W, int(round(ix1_f))), min(H, int(round(iy1_f)))
        koyu, oran, bos_mu = _sablon_fark_bos_kontrol(
            duz[iy0:iy1, ix0:ix1], sab_dengeli[iy0:iy1, ix0:ix1], olcek=2.0
        )
        bolum = "ust_bilgi" if tur == "kisa_yazi" else "acik_uclu"
        sayfa_kirpimlari.append(AlanKirpimi(
            alan_kodu=meta["alan_kodu"],
            bolum=bolum,
            sayfa_tipi=sayfa_no,
            sayfa_indeksi=sayfa_indeksi,
            kutu=(x0, y0, x1, y1),
            goruntu=parca,
            koyu_piksel=koyu,
            doluluk_orani=oran,
            bos_mu=bos_mu,
            soru_turu=tur,
            soru_metni=meta.get("soru_metni", ""),
            supheli_iz=_supheli_iz_mi(koyu, bos_mu, olcek=2.0),
        ))
    return sayfa_kirpimlari


def kirp_sozlesme(
    girdi,
    sozlesme,
    dis_pay_mm: float = 2.0,
    hizali_sayfalar: dict[int, np.ndarray] | None = None,
) -> dict:
    """`geometri.json` v2 sözleşmesi + boş baskı üzerinden 300 dpi el yazısı alanlarını kırp."""
    from prototip.birlesik.sozlesme_kirpici import sozlesme_alan_haritasi

    harita = sozlesme_alan_haritasi(sozlesme.geometri)
    metin_alanlari = [
        meta
        for meta in harita.values()
        if meta.get("soru_turu") in {"kisa_yazi", "acik_uclu"} and meta.get("kutu_mm") is not None
    ]
    sayfa_alanlari: dict[int, list[dict]] = {}
    for meta in metin_alanlari:
        sayfa_alanlari.setdefault(int(meta["sayfa"]), []).append(meta)

    sab_dengeli_onbellek: dict[int, np.ndarray] = {}

    def _sablon_dengeli(sayfa_no: int) -> np.ndarray:
        if sayfa_no not in sab_dengeli_onbellek:
            sab_dengeli_onbellek[sayfa_no] = sozlesme_okuyucu.isik_dengele(sozlesme.sablonlar[sayfa_no])
        return sab_dengeli_onbellek[sayfa_no]

    sayfalar = []
    if hizali_sayfalar is not None:
        sayfa_sayisi = len(hizali_sayfalar)
        for idx, (sayfa_no, duz) in enumerate(sorted(hizali_sayfalar.items())):
            s_no = int(sayfa_no)
            kirpimlar = _sozlesme_sayfa_kirpimlari(
                idx, s_no, duz, _sablon_dengeli(s_no), sozlesme, sayfa_alanlari.get(s_no, []), dis_pay_mm
            )
            sayfalar.append({
                "indeks": idx,
                "tip": s_no,
                "kirpimlar": kirpimlar,
                "notlar": [],
                "dondurme_180": False,
            })
    else:
        goruntuler = sozlesme_okuyucu.girdi_goruntuleri(girdi)
        sayfa_sayisi = len(goruntuler)
        for i, gri in enumerate(goruntuler):
            hz = sozlesme_okuyucu.sayfa_hizala(gri, sozlesme)
            if not hz.basarili or hz.goruntu is None or hz.sayfa is None:
                sayfalar.append({
                    "indeks": i,
                    "tip": None,
                    "kirpimlar": None,
                    "notlar": [f"hizalama başarısız ({hz.gerekce}): {'; '.join(hz.notlar)}"],
                    "hizalama_gerekcesi": hz.gerekce or "hizalama_basarisiz",
                    "dondurme_180": False,
                })
                continue

            sayfa_no = int(hz.sayfa)
            kirpimlar = _sozlesme_sayfa_kirpimlari(
                i, sayfa_no, hz.goruntu, _sablon_dengeli(sayfa_no), sozlesme, sayfa_alanlari.get(sayfa_no, []), dis_pay_mm
            )
            sayfalar.append({
                "indeks": i,
                "tip": sayfa_no,
                "kirpimlar": kirpimlar,
                "notlar": list(hz.notlar),
                "dondurme_180": hz.dondurme_180,
            })

    return {
        "girdi": str(girdi) if isinstance(girdi, (str,)) else None,
        "sayfa_sayisi": sayfa_sayisi,
        "sayfalar": sayfalar,
    }
