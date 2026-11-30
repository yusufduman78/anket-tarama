"""#53 tarama_taklidi.py profilleriyle mevcut ve aday anket düzenlerini karşılaştır."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import pymupdf

KOK = Path(__file__).resolve().parents[4]
if str(KOK) not in sys.path:
    sys.path.insert(0, str(KOK))

from prototip.elyazisi import kirpici
from prototip.olcek import okuyucu
from aday_form_uret import formu_sentetik_doldur, sablon_uret

MM = 72.0 / 25.4
A4_W_MM = 210.0
A4_H_MM = 297.0

# #53 tarama_taklidi.py profilleri
PROFILLER = [
    ("300dpi", 300, 0.7, (1.5, 2.0), 85),
    ("200dpi", 200, 1.25, (2.0, 3.0), 60),
]

# Aday okuyucu eşikleri (300 dpi hizalanmış şablon farkı üzerinde, kutu içi 0.6 mm pay ile)
ADAY_KUTU_IC_PAY_MM = 0.6
ADAY_FARK_ESIK = 40
ADAY_ISARET_ESIK = 0.035
ADAY_BELIRSIZ_ESIK = 0.015
ADAY_ORB_CEVIRI_DPI = 300


def _tarama_taklidi_yukle():
    yol = KOK / "docs/arastirma/pilot-ornekleri/tarama_taklidi.py"
    spec = importlib.util.spec_from_file_location("tarama_taklidi", yol)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _bilinen_tarama_matrisi(
    sayfa_rect: pymupdf.Rect,
    dpi: int,
    aci: float,
    kayma_mm: tuple[float, float],
    sayfa_indeksi: int,
    sablon_w: int,
    sablon_h: int,
) -> tuple[np.ndarray, int, int]:
    """tarama_taklidi.ornek_uret'in uyguladığı gerçek ileri dönüşüm (şablon px -> tarama px)."""
    pix_w = int(round(sayfa_rect.width * dpi / 72.0))
    pix_h = int(round(sayfa_rect.height * dpi / 72.0))
    yon = 1 if sayfa_indeksi % 2 == 0 else -1
    merkez = ((pix_w - 1) / 2.0, (pix_h - 1) / 2.0)
    m2 = cv2.getRotationMatrix2D(merkez, yon * aci, 1.0)
    m2[0, 2] += yon * kayma_mm[0] * dpi / 25.4
    m2[1, 2] += yon * kayma_mm[1] * dpi / 25.4
    m3 = np.vstack([m2, [0.0, 0.0, 1.0]])
    olcek = np.diag([pix_w / sablon_w, pix_h / sablon_h, 1.0])
    return m3 @ olcek, pix_w, pix_h


def _isik_dengele(gri: np.ndarray) -> np.ndarray:
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))
    zemin = cv2.morphologyEx(gri, cv2.MORPH_CLOSE, k)
    zemin = cv2.GaussianBlur(zemin, (0, 0), 31 / 3)
    return cv2.divide(gri, np.maximum(zemin, 1), scale=255)


def _goruntulerden_pdf_yaz(goruntuler: list[np.ndarray], hedef: Path, ref_pdf: Path) -> None:
    with pymupdf.open(ref_pdf) as ref, pymupdf.open() as dst:
        for i, gri in enumerate(goruntuler):
            r = ref[min(i, len(ref) - 1)].rect
            ok, buf = cv2.imencode(".png", gri)
            if not ok:
                raise RuntimeError("PNG kodlanamadı")
            p = dst.new_page(width=r.width, height=r.height)
            p.insert_image(p.rect, stream=buf.tobytes())
        dst.save(hedef, garbage=4, deflate=True)


def _pdf_180_dondur(kaynak_pdf: Path, hedef_pdf: Path) -> None:
    with pymupdf.open(kaynak_pdf) as src, pymupdf.open() as dst:
        for s in src:
            pix = s.get_pixmap(dpi=200, colorspace=pymupdf.csRGB, alpha=False)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
            rot = cv2.rotate(arr, cv2.ROTATE_180)
            ok, buf = cv2.imencode(".png", cv2.cvtColor(rot, cv2.COLOR_RGB2BGR))
            if not ok:
                raise RuntimeError("PNG kodlanamadı")
            p = dst.new_page(width=s.rect.width, height=s.rect.height)
            p.insert_image(p.rect, stream=buf.tobytes())
        dst.save(hedef_pdf, garbage=4, deflate=True)


def _kose_kapat(kaynak_pdf: Path, hedef_pdf: Path, oran: float = 0.12) -> None:
    """Sağ alt köşe işaretini beyaz dikdörtgenle kapat (sınır testi)."""
    with pymupdf.open(kaynak_pdf) as doc:
        for p in doc:
            w, h = p.rect.width, p.rect.height
            r = pymupdf.Rect(w * (1 - oran), h * (1 - oran), w, h)
            p.draw_rect(r, color=None, fill=(1, 1, 1))
        doc.save(hedef_pdf, garbage=4, deflate=True)


# --------------------------------------------------------------------------- Mevcut form ORB hizalayıcı (PR #48 parametreleri)

class MevcutORBHizalayici:
    def __init__(self, temiz_pdf: Path):
        self.sablon_gors = okuyucu.pdf_sayfalari(str(temiz_pdf))
        cv2.setRNGSeed(0)
        self.orb_sablon = cv2.ORB_create(6000)
        self.orb_girdi = cv2.ORB_create(12000)
        self.eslestirici = cv2.BFMatcher(cv2.NORM_HAMMING)
        self.sayfalar = []
        for idx, gri in enumerate(self.sablon_gors):
            yapi = okuyucu.sayfa_yapisi(idx, gri)
            maske = np.full(gri.shape, 255, np.uint8)
            if yapi.sutunlar:
                x0, x1 = yapi.sutunlar[0][0], yapi.sutunlar[-1][1]
                for ry0, ry1 in yapi.satirlar:
                    maske[ry0 + 2:ry1 - 1, x0:x1] = 0
            if yapi.tip == 2 and yapi.satirlar:
                maske[yapi.satirlar[-1][1] + 3:, 493:1168] = 0
            kp, des = self.orb_sablon.detectAndCompute(gri, maske)
            self.sayfalar.append((idx + 1, gri, kp, des))

    def hizala(self, gri: np.ndarray) -> dict:
        t0 = time.perf_counter()
        en_uzun = 2600
        olcek = min(1.0, en_uzun / max(gri.shape))
        kucuk = cv2.resize(gri, None, fx=olcek, fy=olcek, interpolation=cv2.INTER_AREA) if olcek < 1 else gri
        kp, des = self.orb_girdi.detectAndCompute(kucuk, None)
        en_iyi = None
        ikinci = 0
        for tip, sgri, skp, sdes in self.sayfalar:
            matches = self.eslestirici.knnMatch(des, sdes, k=2)
            iyi = [m for m, *n in matches if n and m.distance < 0.75 * n[0].distance]
            if len(iyi) < 8:
                n_tutarli, H = 0, None
            else:
                src = np.float32([kp[m.queryIdx].pt for m in iyi])
                dst = np.float32([skp[m.trainIdx].pt for m in iyi])
                cv2.setRNGSeed(0)
                H, ic = cv2.findHomography(src, dst, cv2.RANSAC, 4.0, maxIters=5000, confidence=0.999)
                n_tutarli = int(ic.ravel().sum()) if H is not None else 0
            if en_iyi is None or n_tutarli > en_iyi[0]:
                if en_iyi is not None:
                    ikinci = max(ikinci, en_iyi[0])
                en_iyi = (n_tutarli, tip, sgri, H)
            else:
                ikinci = max(ikinci, n_tutarli)
        sure_ms = (time.perf_counter() - t0) * 1000.0
        n_tutarli, tip, sgri, H = en_iyi
        if H is None or n_tutarli < 120 or n_tutarli < 1.5 * max(1, ikinci):
            return {"basarili": False, "sure_ms": sure_ms, "tutarli": n_tutarli, "tip": None}
        S = np.diag([olcek, olcek, 1.0])
        H_tam = H @ S
        sh, sw = sgri.shape
        duz = cv2.warpPerspective(gri, H_tam, (sw, sh), flags=cv2.INTER_LINEAR, borderValue=255)
        duz = _isik_dengele(duz)
        return {"basarili": True, "sure_ms": sure_ms, "tutarli": n_tutarli, "tip": tip, "goruntu": duz, "H": H_tam}


# --------------------------------------------------------------------------- Aday form hizalayıcı ve okuyucu

class AdayOkuyucu:
    def __init__(self, bos_pdf: Path, geometri: dict, dpi: int = ADAY_ORB_CEVIRI_DPI):
        self.geometri = geometri
        self.dpi = dpi
        self.px_per_mm = dpi / 25.4
        self.sablon_gors: dict[int, np.ndarray] = {}
        with pymupdf.open(bos_pdf) as doc:
            for idx, sayfa in enumerate(doc, start=1):
                pix = sayfa.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
                self.sablon_gors[idx] = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                    pix.height, pix.width
                ).copy()
        self.sh, self.sw = self.sablon_gors[1].shape

        # ORB yedeği için maskelenmiş öznitelikler (yalnızca gerektiğinde tembel hesaplanır)
        cv2.setRNGSeed(0)
        self.orb_sablon = cv2.ORB_create(6000)
        self.orb_girdi = cv2.ORB_create(12000)
        self.eslestirici = cv2.BFMatcher(cv2.NORM_HAMMING)
        self.orb_veri: dict[int, tuple] | None = None

    def _orb_hazirla(self) -> None:
        self.orb_veri = {}
        for tip, sgri in self.sablon_gors.items():
            maske = np.full(sgri.shape, 255, np.uint8)
            for ua in self.geometri["ust_alanlar"]:
                if ua["sayfa"] == tip:
                    x0, y0, x1, y1 = self._mm_kutu_px(ua)
                    maske[y0:y1, x0:x1] = 0
            for sr in self.geometri["olcek_satirlari"]:
                if sr["sayfa"] == tip:
                    for k in sr["kutular"]:
                        x0, y0, x1, y1 = self._mm_kutu_px(k, pay_mm=-1.0)
                        maske[max(0, y0):min(self.sh, y1), max(0, x0):min(self.sw, x1)] = 0
            for aa in self.geometri["acik_uclu_alanlar"]:
                if aa["sayfa"] == tip:
                    x0, y0, x1, y1 = self._mm_kutu_px(aa)
                    maske[y0:y1, x0:x1] = 0
            kp, des = self.orb_sablon.detectAndCompute(sgri, maske)
            self.orb_veri[tip] = (kp, des)

    def _mm_to_px(self, x_mm: float, y_mm: float) -> tuple[float, float]:
        return x_mm * self.sw / A4_W_MM, y_mm * self.sh / A4_H_MM

    def _mm_kutu_px(self, k: dict, pay_mm: float = 0.0) -> tuple[int, int, int, int]:
        x0, y0 = self._mm_to_px(k["x_mm"] + pay_mm, k["y_mm"] + pay_mm)
        x1, y1 = self._mm_to_px(k["x_mm"] + k["w_mm"] - pay_mm, k["y_mm"] + k["h_mm"] - pay_mm)
        return int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))

    def _kose_bul(self, gri: np.ndarray) -> list[tuple[float, float]] | None:
        gh, gw = gri.shape
        px_mm = gw / A4_W_MM
        bek_boyut = self.geometri["kose_isaretleri"]["boyut_mm"] * px_mm
        bek_alan = bek_boyut * bek_boyut
        yarim_arama = 16.0 * px_mm

        bulunan = []
        for m in self.geometri["kose_isaretleri"]["merkezler_mm"]:
            cx = m["x_mm"] * gw / A4_W_MM
            cy = m["y_mm"] * gh / A4_H_MM
            x0 = max(0, int(round(cx - yarim_arama)))
            x1 = min(gw, int(round(cx + yarim_arama)))
            y0 = max(0, int(round(cy - yarim_arama)))
            y1 = min(gh, int(round(cy + yarim_arama)))
            roi = gri[y0:y1, x0:x1]
            if roi.size == 0:
                return None
            _, bw = cv2.threshold(roi, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            # Eğer bölge tamamen beyazsa Otsu gürültüyü eşikler; minimum kontrast kontrolü yap
            if int(roi.max()) - int(roi.min()) < 60:
                return None
            n_comp, _, stats, centroids = cv2.connectedComponentsWithStats(bw)
            en_iyi = None
            for i in range(1, n_comp):
                cw, ch, alan = stats[i, cv2.CC_STAT_WIDTH], stats[i, cv2.CC_STAT_HEIGHT], stats[i, cv2.CC_STAT_AREA]
                if not (0.40 * bek_alan <= alan <= 2.4 * bek_alan):
                    continue
                oran = cw / max(1, ch)
                if not (0.65 <= oran <= 1.55):
                    continue
                doluluk = alan / max(1, cw * ch)
                if doluluk < 0.70:
                    continue
                gx = x0 + float(centroids[i][0])
                gy = y0 + float(centroids[i][1])
                uzaklik = np.hypot(gx - cx, gy - cy)
                skor = uzaklik - doluluk * 5.0
                if en_iyi is None or skor < en_iyi[0]:
                    en_iyi = (skor, gx, gy)
            if en_iyi is None:
                return None
            bulunan.append((en_iyi[1], en_iyi[2]))
        return bulunan

    def _optik_kod_coz(self, duz_gri: np.ndarray) -> tuple[int | None, list[int]]:
        ok_cfg = self.geometri["optik_kod"]
        pay_mm = min(0.8, round(ok_cfg["boyut_mm"] * 0.2, 2))
        bitler = []
        for i in range(ok_cfg["bit_sayisi"]):
            bx = ok_cfg["x0_mm"] + i * ok_cfg["adim_mm"]
            k = {"x_mm": bx, "y_mm": ok_cfg["y0_mm"], "w_mm": ok_cfg["boyut_mm"], "h_mm": ok_cfg["boyut_mm"]}
            x0, y0, x1, y1 = self._mm_kutu_px(k, pay_mm=pay_mm)
            ort = float(duz_gri[y0:y1, x0:x1].mean())
            bitler.append(1 if ort < 130 else 0)

        bas_len = len(ok_cfg["baslangic_bitler"])
        bit_len = len(ok_cfg["bitis_bitler"])
        s_bit = int(ok_cfg["sablon_kodu_bit_sayisi"])
        p_bit = int(ok_cfg["sayfa_bit_sayisi"])
        if len(bitler) != bas_len + s_bit + p_bit + 1 + bit_len:
            return None, bitler
        if bitler[:bas_len] != ok_cfg["baslangic_bitler"] or bitler[-bit_len:] != ok_cfg["bitis_bitler"]:
            return None, bitler

        veri = bitler[bas_len:bas_len + s_bit + p_bit]
        parite_bit = bitler[bas_len + s_bit + p_bit]
        if sum(veri) % 2 != parite_bit:
            return None, bitler

        sablon_kodu = sum(b << (s_bit - 1 - idx) for idx, b in enumerate(veri[:s_bit]))
        sayfa_no = sum(b << (p_bit - 1 - idx) for idx, b in enumerate(veri[s_bit:]))
        if sablon_kodu != self.geometri["sablon_kodu"]:
            return None, bitler
        beklenen = ok_cfg["sayfalar"].get(str(sayfa_no))
        if beklenen is not None and bitler == beklenen:
            return sayfa_no, bitler
        return None, bitler

    def _orb_yedek_hizala(self, gri: np.ndarray) -> dict:
        if self.orb_veri is None:
            self._orb_hazirla()
        assert self.orb_veri is not None
        en_uzun = 2600
        olcek = min(1.0, en_uzun / max(gri.shape))
        kucuk = cv2.resize(gri, None, fx=olcek, fy=olcek, interpolation=cv2.INTER_AREA) if olcek < 1 else gri
        kp, des = self.orb_girdi.detectAndCompute(kucuk, None)
        en_iyi = None
        ikinci = 0
        for tip, (skp, sdes) in self.orb_veri.items():
            matches = self.eslestirici.knnMatch(des, sdes, k=2)
            iyi = [m for m, *n in matches if n and m.distance < 0.75 * n[0].distance]
            if len(iyi) < 8:
                n_t, H = 0, None
            else:
                src = np.float32([kp[m.queryIdx].pt for m in iyi])
                dst = np.float32([skp[m.trainIdx].pt for m in iyi])
                cv2.setRNGSeed(0)
                H, ic = cv2.findHomography(src, dst, cv2.RANSAC, 4.0, maxIters=5000, confidence=0.999)
                n_t = int(ic.ravel().sum()) if H is not None else 0
            if en_iyi is None or n_t > en_iyi[0]:
                if en_iyi is not None:
                    ikinci = max(ikinci, en_iyi[0])
                en_iyi = (n_t, tip, H)
            else:
                ikinci = max(ikinci, n_t)
        n_t, tip, H = en_iyi
        if H is None or n_t < 100 or n_t < 1.3 * max(1, ikinci):
            return {"basarili": False, "yontem": "orb_yedek", "tip": None}
        H_tam = H @ np.diag([olcek, olcek, 1.0])
        duz = cv2.warpPerspective(gri, H_tam, (self.sw, self.sh), flags=cv2.INTER_LINEAR, borderValue=255)
        duz = _isik_dengele(duz)
        kod_tip, bitler = self._optik_kod_coz(duz)
        return {
            "basarili": True,
            "yontem": "orb_yedek",
            "tip": kod_tip or tip,
            "goruntu": duz,
            "H": H_tam,
            "dondurme_180": False,
            "bitler": bitler,
        }

    def hizala_sayfa(self, gri: np.ndarray, orb_yedek_kullan: bool = True) -> dict:
        t0 = time.perf_counter()
        kose = self._kose_bul(gri)
        if kose is None:
            if not orb_yedek_kullan:
                return {"basarili": False, "sure_ms": (time.perf_counter() - t0) * 1000.0, "yontem": "kose", "tip": None}
            res = self._orb_yedek_hizala(gri)
            res["sure_ms"] = (time.perf_counter() - t0) * 1000.0
            return res

        ref_noktalar = np.float32([
            self._mm_to_px(m["x_mm"], m["y_mm"]) for m in self.geometri["kose_isaretleri"]["merkezler_mm"]
        ])
        src_pts = np.float32(kose)
        # Önce 0°, olmazsa 180° döndürülmüş köşe eşlemesi dene (optik bit kodu doğrular)
        for don_180, hedef in [(False, ref_noktalar), (True, np.roll(ref_noktalar, 2, axis=0))]:
            H = cv2.getPerspectiveTransform(src_pts, hedef)
            duz = cv2.warpPerspective(gri, H, (self.sw, self.sh), flags=cv2.INTER_LINEAR, borderValue=255)
            duz = _isik_dengele(duz)
            tip, bitler = self._optik_kod_coz(duz)
            if tip is not None:
                return {
                    "basarili": True,
                    "sure_ms": (time.perf_counter() - t0) * 1000.0,
                    "yontem": "kose",
                    "tip": tip,
                    "goruntu": duz,
                    "H": H,
                    "dondurme_180": don_180,
                    "bitler": bitler,
                }
        if orb_yedek_kullan:
            res = self._orb_yedek_hizala(gri)
            res["sure_ms"] = (time.perf_counter() - t0) * 1000.0
            return res
        return {
            "basarili": False,
            "sure_ms": (time.perf_counter() - t0) * 1000.0,
            "yontem": "kose_kod_hatasi",
            "tip": None,
        }

    def olcek_oku(self, duz_gri: np.ndarray, sayfa_tipi: int, sablon_fark_kullan: bool = True) -> list[dict]:
        """Tek hizalanmış aday sayfasındaki ölçek satırlarını oku."""
        if sablon_fark_kullan:
            sablon = self.sablon_gors[sayfa_tipi].astype(np.int16)
            fark = np.clip(sablon - duz_gri.astype(np.int16), 0, 255).astype(np.uint8)
        else:
            # #16 kontrol testi: şablon farkı ve iç pay olmadan basılı kutu kenarı dahil ham eşik
            fark = np.clip(255 - duz_gri.astype(np.int16), 0, 255).astype(np.uint8)

        sonuclar = []
        for sr in self.geometri["olcek_satirlari"]:
            if sr["sayfa"] != sayfa_tipi:
                continue
            oranlar = []
            for k in sr["kutular"]:
                pay = min(ADAY_KUTU_IC_PAY_MM, round(k["w_mm"] * 0.14, 3)) if sablon_fark_kullan else -0.3
                x0, y0, x1, y1 = self._mm_kutu_px(k, pay_mm=pay)
                bolge = fark[y0:y1, x0:x1]
                oranlar.append(round(float((bolge > ADAY_FARK_ESIK).mean()), 4))
            isaretli = [i + 1 for i, o in enumerate(oranlar) if o >= ADAY_ISARET_ESIK]
            belirsiz = [i + 1 for i, o in enumerate(oranlar) if ADAY_BELIRSIZ_ESIK <= o < ADAY_ISARET_ESIK]
            if belirsiz:
                durum, deger, karar = "belirsiz", None, "insan incelemesi gerekli"
            elif len(isaretli) > 1:
                durum, deger, karar = "çoklu", ";".join(map(str, isaretli)), "insan incelemesi gerekli"
            elif len(isaretli) == 1:
                durum, deger, karar = "tek seçim", str(isaretli[0]), "otomatik kabul"
            else:
                durum, deger, karar = "boş", None, "otomatik kabul"
            sonuclar.append({
                "alan_kodu": sr["alan_kodu"],
                "durum": durum,
                "deger": deger,
                "inceleme_karari": karar,
                "doluluk": oranlar,
            })
        return sonuclar

    def alan_kirp(self, duz_gri: np.ndarray, sayfa_tipi: int) -> list[dict]:
        """Hizalanmış aday sayfasındaki üst bilgi ve açık uçlu kutuları 0.8 mm iç payla kırp."""
        alanlar = [u for u in self.geometri["ust_alanlar"] if u["sayfa"] == sayfa_tipi]
        alanlar += [a for a in self.geometri["acik_uclu_alanlar"] if a["sayfa"] == sayfa_tipi]
        cikti = []
        for a in alanlar:
            x0, y0, x1, y1 = self._mm_kutu_px(a, pay_mm=0.8)
            parca = duz_gri[y0:y1, x0:x1].copy()
            cikti.append({
                "alan_kodu": a["alan_kodu"],
                "w_mm": round(a["w_mm"] - 1.6, 2),
                "h_mm": round(a["h_mm"] - 1.6, 2),
                "alan_mm2": round((a["w_mm"] - 1.6) * (a["h_mm"] - 1.6), 1),
                "goruntu": parca,
            })
        return cikti


# --------------------------------------------------------------------------- Yardımcılar

def _p90_kayma_hesapla(
    noktalar_ref: list[tuple[int, float, float]],
    sayfa_rectler: list[pymupdf.Rect],
    hizalama_sonuclari: list[dict],
    dpi: int,
    aci: float,
    kayma_mm: tuple[float, float],
    sablon_w: int,
    sablon_h: int,
) -> dict:
    """130 hücre merkezinin bilinen ileri dönüşüm + tahmin edilen ters homografi ile p90 kayması."""
    hatalar_px = []
    hatalar_mm = []
    for s_idx, rx, ry in noktalar_ref:
        H = hizalama_sonuclari[s_idx].get("H")
        if H is None:
            continue
        M, _, _ = _bilinen_tarama_matrisi(
            sayfa_rectler[s_idx], dpi, aci, kayma_mm, s_idx, sablon_w, sablon_h
        )
        p_tarama = M @ np.array([rx, ry, 1.0])
        p_tarama /= p_tarama[2]
        p_geri = H @ p_tarama
        p_geri /= p_geri[2]
        dx_px = float(p_geri[0] - rx)
        dy_px = float(p_geri[1] - ry)
        dx_mm = dx_px * A4_W_MM / sablon_w
        dy_mm = dy_px * A4_H_MM / sablon_h
        hatalar_px.append(float(np.hypot(dx_px, dy_px)))
        hatalar_mm.append(float(np.hypot(dx_mm, dy_mm)))
    if not hatalar_px:
        return {"p90_px": None, "p90_mm": None, "max_mm": None}
    return {
        "p90_px": round(float(np.percentile(hatalar_px, 90)), 3),
        "p90_mm": round(float(np.percentile(hatalar_mm, 90)), 3),
        "max_mm": round(float(np.max(hatalar_mm)), 3),
    }


def _mevcut_130_merkez(temiz_pdf: Path) -> list[tuple[int, float, float]]:
    gors = okuyucu.pdf_sayfalari(str(temiz_pdf))
    merkezler = []
    for s_idx, g in enumerate(gors):
        sy = okuyucu.sayfa_yapisi(s_idx, g)
        for y0, y1 in sy.satirlar:
            cy = (y0 + y1) / 2.0
            for x0, x1 in sy.sutunlar:
                merkezler.append((s_idx, (x0 + x1) / 2.0, cy))
    return merkezler


def _aday_130_merkez(aday_okuyucu: AdayOkuyucu) -> list[tuple[int, float, float]]:
    merkezler = []
    for sr in aday_okuyucu.geometri["olcek_satirlari"]:
        s_idx = sr["sayfa"] - 1
        for k in sr["kutular"]:
            cx, cy = aday_okuyucu._mm_to_px(k["x_mm"] + k["w_mm"] / 2, k["y_mm"] + k["h_mm"] / 2)
            merkezler.append((s_idx, cx, cy))
    return merkezler


def _pilot_a_karsilastir(alanlar: list[dict], referans: dict) -> dict:
    harita = {a["alan_kodu"]: a for a in alanlar}
    dogru_oto = yanlis_oto = dogru_coklu = gereksiz_inceleme = 0
    hatalar = []
    for kod, ref in referans.items():
        if not kod.startswith("OLCEK_"):
            continue
        ok = harita[kod]
        if ref["durum"] in ("tek seçim", "boş"):
            if ok["inceleme_karari"] == "otomatik kabul":
                if ok["durum"] == ref["durum"] and ok["deger"] == ref["deger"]:
                    dogru_oto += 1
                else:
                    yanlis_oto += 1
                    hatalar.append({"kod": kod, "beklenen": ref, "okunan": ok})
            else:
                gereksiz_inceleme += 1
                hatalar.append({"kod": kod, "beklenen": ref, "okunan": ok})
        elif ref["durum"] == "çoklu":
            if ok["inceleme_karari"] == "insan incelemesi gerekli" and ok["durum"] == "çoklu" and ok["deger"] == ref["deger"]:
                dogru_coklu += 1
            else:
                hatalar.append({"kod": kod, "beklenen": ref, "okunan": ok})
    return {
        "dogru_otomatik_kabul": dogru_oto,
        "yanlis_otomatik_kabul": yanlis_oto,
        "dogru_coklu_inceleme": dogru_coklu,
        "gereksiz_inceleme": gereksiz_inceleme,
        "detay": hatalar,
    }


def _etiketli_gorsel_ekle(gor: np.ndarray, etiket: str, hedef_gen: int = 560) -> np.ndarray:
    if len(gor.shape) == 2:
        bgr = cv2.cvtColor(gor, cv2.COLOR_GRAY2BGR)
    else:
        bgr = gor.copy()
    olcek = hedef_gen / bgr.shape[1]
    yen = cv2.resize(bgr, (hedef_gen, max(24, int(round(bgr.shape[0] * olcek)))), interpolation=cv2.INTER_AREA)
    cv2.rectangle(yen, (0, 0), (hedef_gen - 1, yen.shape[0] - 1), (180, 180, 180), 1)
    serit = np.full((28, hedef_gen, 3), 245, np.uint8)
    cv2.putText(serit, etiket, (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (30, 30, 30), 1, cv2.LINE_AA)
    return np.vstack([serit, yen])


def _kirpim_karsilastirma_ciz(
    mevcut_hizali_gors: list[np.ndarray],
    mevcut_kirpim: dict,
    aday_hizali_gors: dict[int, np.ndarray],
    aday_okuyucu: AdayOkuyucu,
    hedef_png: Path,
) -> None:
    """200 dpi taramadan mevcut vs aday kırpımlarını yan yana karşılaştırma görseline kaydet."""
    mevcut_harita = {}
    for s in mevcut_kirpim["sayfalar"]:
        for k in (s["kirpimlar"] or []):
            mevcut_harita[k.alan_kodu] = k.goruntu

    aday_harita = {}
    for tip in (1, 2):
        for k in aday_okuyucu.alan_kirp(aday_hizali_gors[tip], tip):
            aday_harita[k["alan_kodu"]] = k["goruntu"]

    # Ölçek satırı kırpımları (OLCEK_06 ve OLCEK_15)
    for idx, qno in [(0, 6), (0, 15)]:
        sy = okuyucu.sayfa_yapisi(idx, mevcut_hizali_gors[idx])
        ry0, ry1 = sy.satirlar[qno - 1]
        mevcut_harita[f"OLCEK_{qno:02d}"] = mevcut_hizali_gors[idx][ry0:ry1, sy.sutunlar[0][0]:sy.sutunlar[-1][1]]

        sr = aday_okuyucu.geometri["olcek_satirlari"][qno - 1]
        y0_mm = sr["satir_y0_mm"]
        y1_mm = y0_mm + sr["satir_h_mm"]
        x0_px, y0_px = aday_okuyucu._mm_to_px(104.0, y0_mm)
        x1_px, y1_px = aday_okuyucu._mm_to_px(194.0, y1_mm)
        aday_harita[f"OLCEK_{qno:02d}"] = aday_hizali_gors[1][int(y0_px):int(y1_px), int(x0_px):int(x1_px)]

    satirlar_gors = []
    for kod, acik in [
        ("UST_BOLUM", "UST_BOLUM (Bolumu)"),
        ("UST_CINSIYET", "UST_CINSIYET (Cinsiyet)"),
        ("OLCEK_06", "OLCEK_06 (4 satirlik uzun soru)"),
        ("OLCEK_15", "OLCEK_15 (kisa soru)"),
        ("ACIK_01", "ACIK_01 (acik uclu)"),
    ]:
        sol = _etiketli_gorsel_ekle(mevcut_harita[kod], f"Mevcut Form (200 dpi) - {acik}")
        sag = _etiketli_gorsel_ekle(aday_harita[kod], f"Aday Form (200 dpi) - {acik}")
        h = max(sol.shape[0], sag.shape[0])
        sol_pad = np.full((h, sol.shape[1], 3), 255, np.uint8)
        sag_pad = np.full((h, sag.shape[1], 3), 255, np.uint8)
        sol_pad[:sol.shape[0], :] = sol
        sag_pad[:sag.shape[0], :] = sag
        ara = np.full((h, 16, 3), 255, np.uint8)
        satirlar_gors.append(np.hstack([sol_pad, ara, sag_pad]))
        satirlar_gors.append(np.full((14, sol_pad.shape[1] + 16 + sag_pad.shape[1], 3), 255, np.uint8))

    tuval = np.vstack(satirlar_gors)
    hedef_png.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(hedef_png), tuval)


def karsilastirma_calistir(cikti_json: Path, onizleme_dir: Path) -> dict:
    pilot_dir = KOK / "docs/arastirma/pilot-ornekleri"
    aday_dir = Path(__file__).resolve().parent
    tt = _tarama_taklidi_yukle()

    temiz_pdf = pilot_dir / "temiz.pdf"
    mevcut_zor_pdf = aday_dir / "mevcut-form-zor.pdf"
    aday_bos_pdf = aday_dir / "aday-form-bos.pdf"
    aday_sentetik_pdf = aday_dir / "aday-form-sentetik.pdf"
    aday_150_pdf = aday_dir / "aday-form-sentetik-150dpi.pdf"
    aday_zor_pdf = aday_dir / "aday-form-zor.pdf"

    geometri = json.loads((aday_dir / "aday-form-geometri.json").read_text(encoding="utf-8"))
    pilot_a = json.loads((pilot_dir / "beklenen.json").read_text(encoding="utf-8"))["referans_formlar"]["PILOT-A"]
    zor_veri = json.loads((aday_dir / "zor-beklenen.json").read_text(encoding="utf-8"))

    mevcut_sablon = okuyucu.sablon_yukle(str(temiz_pdf))
    mevcut_orb = MevcutORBHizalayici(temiz_pdf)
    aday_ok = AdayOkuyucu(aday_bos_pdf, geometri)

    mevcut_merkez = _mevcut_130_merkez(temiz_pdf)
    aday_merkez = _aday_130_merkez(aday_ok)
    with pymupdf.open(temiz_pdf) as d:
        temiz_rectler = [p.rect for p in d]
    with pymupdf.open(aday_sentetik_pdf) as d:
        aday_rectler = [p.rect for p in d]

    rapor: dict = {"profiller": {}}

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        # Girdi PDF'leri için tarama taklidi üret
        girdiler = {
            "temiz": temiz_pdf,
            "mevcut_zor": mevcut_zor_pdf,
            "aday_bos": aday_bos_pdf,
            "aday_sentetik": aday_sentetik_pdf,
            "aday_150": aday_150_pdf,
            "aday_zor": aday_zor_pdf,
        }
        # 180° ters ve sağ alt köşe kapatılmış kontroller
        ters_mevcut_pdf = tmp_dir / "temiz-180.pdf"
        ters_aday_pdf = tmp_dir / "aday-180.pdf"
        kirpik_aday_pdf = tmp_dir / "aday-kose-eksik.pdf"
        _pdf_180_dondur(temiz_pdf, ters_mevcut_pdf)
        _pdf_180_dondur(aday_sentetik_pdf, ters_aday_pdf)
        _kose_kapat(aday_sentetik_pdf, kirpik_aday_pdf, oran=0.12)
        girdiler["temiz_180"] = ters_mevcut_pdf
        girdiler["aday_180"] = ters_aday_pdf
        girdiler["aday_kose_eksik"] = kirpik_aday_pdf

        taramalar: dict[str, dict[str, Path]] = {p[0]: {} for p in PROFILLER}
        for ad, kaynak in girdiler.items():
            with pymupdf.open(kaynak) as src:
                for p_ad, dpi, aci, kayma_mm, jpeg in PROFILLER:
                    hedef = tmp_dir / f"{ad}-{p_ad}.pdf"
                    tt.ornek_uret(src, hedef, dpi, aci, kayma_mm, jpeg)
                    taramalar[p_ad][ad] = hedef

        # Her iki tarama profili üzerinde 6 deneyi çalıştır
        for p_ad, dpi, aci, kayma_mm, jpeg in PROFILLER:
            p_sonuc: dict = {}

            # --- DENEY 1 & 3: Mevcut form (hizalamasız vs ORB) ve Aday form (vektör vs 150 dpi kontrol)
            t_pdf = taramalar[p_ad]["temiz"]
            hizalamasiz_sonuc = okuyucu.oku(str(t_pdf), mevcut_sablon, sayfa_gruplamasi="doğrulanmış")

            t_gors = okuyucu.pdf_sayfalari(str(t_pdf))
            orb_sonuclari = [mevcut_orb.hizala(g) for g in t_gors]
            orb_p90 = _p90_kayma_hesapla(
                mevcut_merkez, temiz_rectler, orb_sonuclari, dpi, aci, kayma_mm,
                mevcut_orb.sablon_gors[0].shape[1], mevcut_orb.sablon_gors[0].shape[0],
            )
            mevcut_hizali_pdf = tmp_dir / f"mevcut-hizali-{p_ad}.pdf"
            _goruntulerden_pdf_yaz([r["goruntu"] for r in orb_sonuclari if r["basarili"]], mevcut_hizali_pdf, temiz_pdf)
            orb_okuma = okuyucu.oku(str(mevcut_hizali_pdf), mevcut_sablon, sayfa_gruplamasi="doğrulanmış")

            # Aday sentetik (vektör) ve 150 dpi raster kontrol
            aday_deney_sonuc = {}
            for anahtar in ("aday_sentetik", "aday_150"):
                a_pdf = taramalar[p_ad][anahtar]
                a_gors = okuyucu.pdf_sayfalari(str(a_pdf))
                a_hiz = [aday_ok.hizala_sayfa(g) for g in a_gors]
                a_p90 = _p90_kayma_hesapla(
                    aday_merkez, aday_rectler, a_hiz, dpi, aci, kayma_mm, aday_ok.sw, aday_ok.sh
                )
                a_alanlar = []
                for r in a_hiz:
                    if r["basarili"]:
                        a_alanlar.extend(aday_ok.olcek_oku(r["goruntu"], r["tip"], sablon_fark_kullan=True))
                aday_deney_sonuc[anahtar] = {
                    "hizalanan_sayfa": f"{sum(r['basarili'] for r in a_hiz)}/2",
                    "sayfa_tipleri": [r["tip"] for r in a_hiz],
                    "ortalama_sure_ms": round(sum(r["sure_ms"] for r in a_hiz) / 2.0, 2),
                    "kayma": a_p90,
                    "pilot_a": _pilot_a_karsilastir(a_alanlar, pilot_a),
                    "hiz_detay": a_hiz,
                }

            p_sonuc["deney1_hizalama"] = {
                "mevcut_hizalamasiz_notlar": hizalamasiz_sonuc["notlar"],
                "mevcut_orb": {
                    "hizalanan_sayfa": f"{sum(r['basarili'] for r in orb_sonuclari)}/2",
                    "sayfa_tipleri": [r["tip"] for r in orb_sonuclari],
                    "ortalama_sure_ms": round(sum(r["sure_ms"] for r in orb_sonuclari) / 2.0, 2),
                    "kayma": orb_p90,
                },
                "aday_vektor": {k: v for k, v in aday_deney_sonuc["aday_sentetik"].items() if k not in ("pilot_a", "hiz_detay")},
                "aday_150dpi_kontrol": {k: v for k, v in aday_deney_sonuc["aday_150"].items() if k not in ("pilot_a", "hiz_detay")},
            }
            p_sonuc["deney3_pilot_a"] = {
                "mevcut_hizalamasiz": _pilot_a_karsilastir(hizalamasiz_sonuc["alanlar"], pilot_a) if hizalamasiz_sonuc["alanlar"] else "okuma_yok_sayfa_taninamadi",
                "mevcut_orb": _pilot_a_karsilastir(orb_okuma["alanlar"], pilot_a),
                "aday_vektor": aday_deney_sonuc["aday_sentetik"]["pilot_a"],
                "aday_150dpi_kontrol": aday_deney_sonuc["aday_150"]["pilot_a"],
            }

            # --- DENEY 2: Boş form kontrolü (#16 basılı kutu kenarı testi)
            bos_gors = okuyucu.pdf_sayfalari(str(taramalar[p_ad]["aday_bos"]))
            bos_hiz = [aday_ok.hizala_sayfa(g) for g in bos_gors]
            bos_fark = []
            bos_ham = []
            for r in bos_hiz:
                bos_fark.extend(aday_ok.olcek_oku(r["goruntu"], r["tip"], sablon_fark_kullan=True))
                bos_ham.extend(aday_ok.olcek_oku(r["goruntu"], r["tip"], sablon_fark_kullan=False))
            p_sonuc["deney2_bos_kontrol"] = {
                "sablon_farki_ile": {
                    "yanlis_pozitif_satir": sum(1 for s in bos_fark if s["durum"] != "boş"),
                    "max_doluluk": max(max(s["doluluk"]) for s in bos_fark),
                },
                "ham_esik_kontrolsuz": {
                    "yanlis_isaretli_veya_coklu_satir": sum(1 for s in bos_ham if s["durum"] != "boş"),
                    "yanlis_isaretli_hucre": sum(1 for s in bos_ham for o in s["doluluk"] if o >= ADAY_ISARET_ESIK),
                    "min_max_doluluk": [min(min(s["doluluk"]) for s in bos_ham), max(max(s["doluluk"]) for s in bos_ham)],
                },
            }

            # --- DENEY 4: Stres testi (ince/soluk tik tutarlılığı + kayık çarpılar)
            mz_gors = okuyucu.pdf_sayfalari(str(taramalar[p_ad]["mevcut_zor"]))
            mz_hiz = [mevcut_orb.hizala(g) for g in mz_gors]
            mz_pdf = tmp_dir / f"mevcut-zor-hiz-{p_ad}.pdf"
            _goruntulerden_pdf_yaz([r["goruntu"] for r in mz_hiz], mz_pdf, temiz_pdf)
            mz_oku = okuyucu.oku(str(mz_pdf), mevcut_sablon, sayfa_gruplamasi="doğrulanmış")
            mz_harita = {a["alan_kodu"]: a for a in mz_oku["alanlar"]}

            az_gors = okuyucu.pdf_sayfalari(str(taramalar[p_ad]["aday_zor"]))
            az_hiz = [aday_ok.hizala_sayfa(g) for g in az_gors]
            az_alanlar = []
            for r in az_hiz:
                az_alanlar.extend(aday_ok.olcek_oku(r["goruntu"], r["tip"], sablon_fark_kullan=True))
            az_harita = {a["alan_kodu"]: a for a in az_alanlar}

            ince_kodlar = [k for k, v in zor_veri["zorluklar"].items() if v["tur"] == "ince_tik"]
            kayik_kodlar = [k for k, v in zor_veri["zorluklar"].items() if v["tur"] == "kayik_carpi"]

            def _stres_ozet(harita: dict) -> dict:
                tik_oranlari = {}
                tik_dogru = 0
                for k in ince_kodlar:
                    sec = int(zor_veri["referans"][k]["deger"])
                    o = harita[k]["doluluk"][sec - 1]
                    tik_oranlari[k] = o
                    if harita[k]["durum"] == "tek seçim" and harita[k]["deger"] == str(sec) and harita[k]["inceleme_karari"] == "otomatik kabul":
                        tik_dogru += 1
                vals = list(tik_oranlari.values())
                kayik_sonuc = {}
                kayik_dogru = 0
                for k in kayik_kodlar:
                    sec = zor_veri["referans"][k]["deger"]
                    kayik_sonuc[k] = {
                        "durum": harita[k]["durum"],
                        "deger": harita[k]["deger"],
                        "karar": harita[k]["inceleme_karari"],
                        "doluluk": harita[k]["doluluk"],
                    }
                    if harita[k]["durum"] == "tek seçim" and harita[k]["deger"] == sec and harita[k]["inceleme_karari"] == "otomatik kabul":
                        kayik_dogru += 1
                return {
                    "ince_tik_dogru_otomatik": f"{tik_dogru}/{len(ince_kodlar)}",
                    "ince_tik_doluluklar": tik_oranlari,
                    "ince_tik_min_max_orani": round(max(vals) / max(1e-6, min(vals)), 2),
                    "kayik_carpi_dogru_otomatik": f"{kayik_dogru}/{len(kayik_kodlar)}",
                    "kayik_carpi_detay": kayik_sonuc,
                }

            p_sonuc["deney4_stres"] = {
                "mevcut_form": _stres_ozet(mz_harita),
                "aday_form": _stres_ozet(az_harita),
            }

            # --- DENEY 5: 180° baş aşağı tarama ve sağ alt köşe kapatma sınır testi
            m180_gors = okuyucu.pdf_sayfalari(str(taramalar[p_ad]["temiz_180"]))
            m180_hiz = [mevcut_orb.hizala(g) for g in m180_gors]
            m180_basarili = sum(r["basarili"] for r in m180_hiz)
            m180_ok = None
            if m180_basarili == 2:
                m180_pdf = tmp_dir / f"m180-{p_ad}.pdf"
                _goruntulerden_pdf_yaz([r["goruntu"] for r in m180_hiz], m180_pdf, temiz_pdf)
                m180_oku = okuyucu.oku(str(m180_pdf), mevcut_sablon, sayfa_gruplamasi="doğrulanmış")
                m180_ok = _pilot_a_karsilastir(m180_oku["alanlar"], pilot_a)

            a180_gors = okuyucu.pdf_sayfalari(str(taramalar[p_ad]["aday_180"]))
            a180_hiz = [aday_ok.hizala_sayfa(g) for g in a180_gors]
            a180_alanlar = []
            for r in a180_hiz:
                if r["basarili"]:
                    a180_alanlar.extend(aday_ok.olcek_oku(r["goruntu"], r["tip"], sablon_fark_kullan=True))

            ke_gors = okuyucu.pdf_sayfalari(str(taramalar[p_ad]["aday_kose_eksik"]))
            ke_yalniz_kose = [aday_ok.hizala_sayfa(g, orb_yedek_kullan=False) for g in ke_gors]
            ke_hibrit = [aday_ok.hizala_sayfa(g, orb_yedek_kullan=True) for g in ke_gors]
            ke_alanlar = []
            for r in ke_hibrit:
                if r["basarili"]:
                    ke_alanlar.extend(aday_ok.olcek_oku(r["goruntu"], r["tip"], sablon_fark_kullan=True))

            p_sonuc["deney5_sinir_testleri"] = {
                "ters_180_mevcut_orb": {
                    "hizalanan_sayfa": f"{m180_basarili}/2",
                    "pilot_a": m180_ok,
                },
                "ters_180_aday_kose_ve_kod": {
                    "hizalanan_sayfa": f"{sum(r['basarili'] for r in a180_hiz)}/2",
                    "tespit_180_bayrak": [r.get("dondurme_180") for r in a180_hiz],
                    "sayfa_tipleri": [r.get("tip") for r in a180_hiz],
                    "pilot_a": _pilot_a_karsilastir(a180_alanlar, pilot_a),
                },
                "sag_alt_kose_kapali_aday": {
                    "yalniz_kose_hizalanan": f"{sum(r['basarili'] for r in ke_yalniz_kose)}/2",
                    "orb_yedek_ile_hizalanan": f"{sum(r['basarili'] for r in ke_hibrit)}/2",
                    "yontemler": [r.get("yontem") for r in ke_hibrit],
                    "pilot_a": _pilot_a_karsilastir(ke_alanlar, pilot_a),
                },
            }

            # --- DENEY 6: El yazısı kırpımları karşılaştırması
            mevcut_kirp_hizalamasiz = kirpici.kirp(str(t_pdf))
            mevcut_kirp_orb = kirpici.kirp(str(mevcut_hizali_pdf))
            say_hizalamasiz = sum(len(s["kirpimlar"] or []) for s in mevcut_kirp_hizalamasiz["sayfalar"])
            mevcut_boyutlar = {}
            for s in mevcut_kirp_orb["sayfalar"]:
                for k in (s["kirpimlar"] or []):
                    x0, y0, x1, y1 = k.kutu
                    w_mm = round((x1 - x0) * A4_W_MM / 1241, 2)
                    h_mm = round((y1 - y0) * A4_H_MM / 1754, 2)
                    mevcut_boyutlar[k.alan_kodu] = {"w_mm": w_mm, "h_mm": h_mm, "alan_mm2": round(w_mm * h_mm, 1)}

            aday_hiz_gors = {r["tip"]: r["goruntu"] for r in aday_deney_sonuc["aday_sentetik"]["hiz_detay"] if r["basarili"]}
            aday_kirp_boyutlar = {}
            for tip in (1, 2):
                for k in aday_ok.alan_kirp(aday_hiz_gors[tip], tip):
                    aday_kirp_boyutlar[k["alan_kodu"]] = {"w_mm": k["w_mm"], "h_mm": k["h_mm"], "alan_mm2": k["alan_mm2"]}

            p_sonuc["deney6_el_yazisi_kirpim"] = {
                "mevcut_hizalamasiz_basarili_alan": f"{say_hizalamasiz}/9",
                "mevcut_orb_basarili_alan": f"{len(mevcut_boyutlar)}/9",
                "mevcut_boyutlar": mevcut_boyutlar,
                "aday_basarili_alan": f"{len(aday_kirp_boyutlar)}/9",
                "aday_boyutlar": aday_kirp_boyutlar,
            }

            if p_ad == "200dpi":
                _kirpim_karsilastirma_ciz(
                    [r["goruntu"] for r in orb_sonuclari],
                    mevcut_kirp_orb,
                    aday_hiz_gors,
                    aday_ok,
                    onizleme_dir / "kirpim-karsilastirma.png",
                )

            rapor["profiller"][p_ad] = p_sonuc

        rapor["deney7_dinamik_dayaniklilik"] = _deney7_dinamik_dayaniklilik(aday_dir, tt, tmp_dir, pilot_a)
        rapor["deney8_yuksek_olcek"] = _deney8_yuksek_olcek(aday_dir, tt, tmp_dir, pilot_a, onizleme_dir)

    cikti_json.write_text(json.dumps(rapor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rapor


def _sinir_tasimi_say(geometri: dict) -> int:
    """Üst alanlar, ölçek satırları ve açık uçlu kutular için [16..194] x [20..276] mm taşma sayısını döndür."""
    tasim = 0
    for ua in geometri["ust_alanlar"]:
        if ua["x_mm"] < 16.0 or ua["x_mm"] + ua["w_mm"] > 194.0 or ua["y_mm"] < 20.0 or ua["y_mm"] + ua["h_mm"] > 276.0:
            tasim += 1
    for sr in geometri["olcek_satirlari"]:
        if sr["satir_y0_mm"] < 20.0 or sr["satir_y0_mm"] + sr["satir_h_mm"] > 276.0:
            tasim += 1
        for k in sr["kutular"]:
            if k["x_mm"] < 104.0 or k["x_mm"] + k["w_mm"] > 194.0 or k["y_mm"] < 20.0 or k["y_mm"] + k["h_mm"] > 276.0:
                tasim += 1
    for aa in geometri["acik_uclu_alanlar"]:
        if aa["x_mm"] < 16.0 or aa["x_mm"] + aa["w_mm"] > 194.0 or aa["y_mm"] < 20.0 or aa["y_mm"] + aa["h_mm"] > 276.0:
            tasim += 1
    return tasim


def _sayfa_png_kaydet(pdf_yol: Path, sayfa_1indeks: int, hedef_png: Path, dpi: int = 160) -> None:
    hedef_png.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(pdf_yol) as doc:
        pix = doc[sayfa_1indeks - 1].get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
        pix.save(str(hedef_png))


def _dinamik_test_kos(tanim: dict, referans: dict, tt, calisma_dir: Path, etiket: str) -> tuple[dict, dict, Path, Path]:
    """Tanımdan PDF + geometri üret, sentetik doldur, 200 dpi taramadan geçir ve doğrula."""
    bos_pdf = calisma_dir / f"{etiket}-bos.pdf"
    geo_yol = calisma_dir / f"{etiket}-geometri.json"
    geo = sablon_uret(tanim, bos_pdf, geo_yol)

    sentetik_pdf = calisma_dir / f"{etiket}-sentetik.pdf"
    doc = pymupdf.open(bos_pdf)
    formu_sentetik_doldur(doc, geo, referans)
    doc.subset_fonts()
    doc.save(sentetik_pdf, garbage=4, deflate=True)
    doc.close()

    tarama_pdf = calisma_dir / f"{etiket}-tarama-200dpi.pdf"
    with pymupdf.open(sentetik_pdf) as src:
        tt.ornek_uret(src, tarama_pdf, 200, 1.25, (2.0, 3.0), 60)

    ok_obj = AdayOkuyucu(bos_pdf, geo)
    gors = okuyucu.pdf_sayfalari(str(tarama_pdf))
    hiz = [ok_obj.hizala_sayfa(g) for g in gors]

    okunan_olcek: dict[str, dict] = {}
    kirpilan_alanlar: list[str] = []
    for r in hiz:
        if r["basarili"]:
            for item in ok_obj.olcek_oku(r["goruntu"], r["tip"], sablon_fark_kullan=True):
                okunan_olcek[item["alan_kodu"]] = item
            for kirp in ok_obj.alan_kirp(r["goruntu"], r["tip"]):
                kirpilan_alanlar.append(kirp["alan_kodu"])

    dogru_olcek = 0
    for sr in geo["olcek_satirlari"]:
        kod = sr["alan_kodu"]
        ref = referans[kod]
        ok = okunan_olcek.get(kod)
        if ok and ok["durum"] == ref["durum"] and ok["deger"] == ref["deger"]:
            dogru_olcek += 1

    beklenen_el_yazisi = len(geo["ust_alanlar"]) + len(geo["acik_uclu_alanlar"])
    olcek_sayisi = len(geo["olcek_satirlari"])
    ozet = {
        "sablon_surumu": geo["sablon_surumu"],
        "sablon_kodu": geo["sablon_kodu"],
        "toplam_sayfa": geo["toplam_sayfa"],
        "olcek_secenek_sayisi": geo["olcek_secenek_sayisi"],
        "olcek_kutu_boyut_mm": geo["olcek_kutu_boyut_mm"],
        "olcek_sayfa_dagilimi": {
            str(s_no): sum(1 for sr in geo["olcek_satirlari"] if sr["sayfa"] == s_no)
            for s_no in range(1, geo["toplam_sayfa"] + 1)
        },
        "acik_uclu_sayfa_dagilimi": {
            str(s_no): sum(1 for aa in geo["acik_uclu_alanlar"] if aa["sayfa"] == s_no)
            for s_no in range(1, geo["toplam_sayfa"] + 1)
        },
        "sinir_tasimi": _sinir_tasimi_say(geo),
        "tarama_profili": "200dpi",
        "ortalama_sure_ms": round(sum(r["sure_ms"] for r in hiz) / max(1, len(hiz)), 2),
        "hizalanan_sayfa": f"{sum(r['basarili'] for r in hiz)}/{geo['toplam_sayfa']}",
        "sayfa_tipleri": [r["tip"] for r in hiz],
        "dogru_olcek_okuma": f"{dogru_olcek}/{olcek_sayisi}",
        "kirpilan_el_yazisi_alani": f"{len(kirpilan_alanlar)}/{beklenen_el_yazisi}",
    }
    return ozet, geo, sentetik_pdf, ok_obj


def _deney7_dinamik_dayaniklilik(aday_dir: Path, tt, tmp_dir: Path, pilot_a: dict) -> dict:
    """Deney 7: 32 ölçek sorusu (uzun 4 satırlı soru dahil) + 7 açık uçlu soruyla 3 sayfalık dinamik akış."""
    tanim_v2 = json.loads((aday_dir / "aday-form-tanim.json").read_text(encoding="utf-8"))
    tanim_v2["sablon_surumu"] = "aday-v2-test"
    tanim_v2["sablon_kodu"] = 2
    ek_sorular = [
        {
            "alan_kodu": "OLCEK_27",
            "metin": (
                "Bilişim Enstitüsü bünyesinde yürütülen lisansüstü ders, seminer, laboratuvar ve tez "
                "danışmanlığı süreçlerinde sunulan akademik rehberlik, teknik altyapı desteği ve iletişim "
                "kanallarının genel etkinliği beklentilerinizi karşılamaktadır."
            ),
        },
        {"alan_kodu": "OLCEK_28", "metin": "Laboratuvar ve ortak çalışma alanlarının donanımı yeterlidir."},
        {"alan_kodu": "OLCEK_29", "metin": "Kütüphane ve çevrimiçi veri tabanı erişimi yeterlidir."},
        {"alan_kodu": "OLCEK_30", "metin": "Seminer ve bilimsel etkinlik duyuruları zamanında yapılmaktadır."},
        {"alan_kodu": "OLCEK_31", "metin": "Ders kayıt ve dönem içi yönlendirme süreçleri anlaşılırdır."},
        {"alan_kodu": "OLCEK_32", "metin": "Genel öğrenci destek hizmetlerinden memnunum."},
    ]
    tanim_v2["olcek_sorulari"].extend(ek_sorular)
    tanim_v2["acik_uclu_sorular"].extend([
        {"alan_kodu": "ACIK_06", "metin": "Laboratuvar ve teknik altyapı konusunda eklemek istediğiniz öneri var mı?"},
        {"alan_kodu": "ACIK_07", "metin": "Tez veya proje danışmanlığı sürecine dair ek görüşünüz nedir?"},
    ])

    ref_v2 = json.loads(json.dumps(pilot_a))
    for q_no in range(27, 33):
        ref_v2[f"OLCEK_{q_no:02d}"] = {"durum": "tek seçim", "deger": str(((q_no - 1) % 5) + 1)}
    ref_v2["ACIK_06"] = {"durum": "okunabilir", "deger": "GPU erişimi artırılabilir."}
    ref_v2["ACIK_07"] = {"durum": "okunabilir", "deger": "Haftalık toplantılar faydalı."}

    ozet, geo, _, _ = _dinamik_test_kos(tanim_v2, ref_v2, tt, tmp_dir, "aday-v2")
    ozet["uzun_soru_satir_yuk_mm"] = next(
        s["satir_h_mm"] for s in geo["olcek_satirlari"] if s["alan_kodu"] == "OLCEK_27"
    )
    return ozet


def _deney8_yuksek_olcek(aday_dir: Path, tt, tmp_dir: Path, pilot_a: dict, onizleme_dir: Path) -> dict:
    """Deney 8: 130 soruluk (9+ sayfa, 3 basamaklı numaralar) ve 7 seçenek / 30 üst alanlı stres testleri."""
    temel = json.loads((aday_dir / "aday-form-tanim.json").read_text(encoding="utf-8"))

    # --- 8a: 130 ölçek sorusu + 6 üst alan + 10 açık uçlu soru ---
    tanim_130 = json.loads(json.dumps(temel))
    tanim_130["sablon_surumu"] = "aday-v3-130soru"
    tanim_130["sablon_kodu"] = 37
    tanim_130["ust_alanlar"].extend([
        {"alan_kodu": "UST_DONEM", "etiket": "Dönem"},
        {"alan_kodu": "UST_KAMPUS", "etiket": "Yerleşke"},
    ])
    for i in range(27, 131):
        if i % 25 == 0:
            metin = (
                "Enstitü bünyesinde verilen danışmanlık, laboratuvar altyapısı, burs ve araştırma "
                "olanaklarının çok satırlı soru sarma ve dinamik yükseklik akışı altındaki tutarlılığı "
                f"beklentileri karşılamaktadır (madde {i})."
            )
        elif i == 112:
            metin = "Birinci satır kısa başlık.\nİkinci satırda açık uçlu ek değerlendirme ölçütü yer almaktadır."
        else:
            metin = f"Ölçek maddesi {i}: dönem içi eğitim ve rehberlik süreçlerinden memnunum."
        tanim_130["olcek_sorulari"].append({"alan_kodu": f"OLCEK_{i:03d}", "metin": metin})

    for i in range(6, 11):
        tanim_130["acik_uclu_sorular"].append({
            "alan_kodu": f"ACIK_{i:02d}",
            "metin": f"Ek görüş ve öneri alanı {i}: değerlendirmenizi yazınız.",
        })

    ref_130 = json.loads(json.dumps(pilot_a))
    ref_130["UST_DONEM"] = {"durum": "okunabilir", "deger": "2026-2027 Güz"}
    ref_130["UST_KAMPUS"] = {"durum": "okunabilir", "deger": "Ayazağa"}
    for i in range(27, 131):
        kod = f"OLCEK_{i:03d}"
        if i in (60, 120):
            ref_130[kod] = {"durum": "boş", "deger": None}
        elif i == 105:
            ref_130[kod] = {"durum": "çoklu", "deger": "2;4"}
        else:
            ref_130[kod] = {"durum": "tek seçim", "deger": str(((i - 1) % 5) + 1)}
    for i in range(6, 11):
        ref_130[f"ACIK_{i:02d}"] = {"durum": "okunabilir", "deger": f"Sentetik açık yanıt {i}."}

    ozet_130, geo_130, sentetik_130, ok_130 = _dinamik_test_kos(tanim_130, ref_130, tt, tmp_dir, "aday-v3-130")

    # Son ölçek sayfasının (100.+ soru numaralı) PNG önizlemesini ve son sayfa 180° ters tarama kontrolünü al
    son_olcek_sayfa = geo_130["olcek_satirlari"][-1]["sayfa"]
    _sayfa_png_kaydet(sentetik_130, son_olcek_sayfa, onizleme_dir / "aday-130soru-son-sayfa.png")

    son_sayfa_no = geo_130["toplam_sayfa"]
    ters_tek_pdf = tmp_dir / "aday-v3-son-180.pdf"
    ters_tarama_pdf = tmp_dir / "aday-v3-son-180-tarama.pdf"
    with pymupdf.open(sentetik_130) as src, pymupdf.open() as dst:
        s = src[son_sayfa_no - 1]
        pix = s.get_pixmap(dpi=200, colorspace=pymupdf.csRGB, alpha=False)
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
        rot = cv2.rotate(arr, cv2.ROTATE_180)
        ok, buf = cv2.imencode(".png", cv2.cvtColor(rot, cv2.COLOR_RGB2BGR))
        if not ok:
            raise RuntimeError("PNG kodlanamadı")
        p = dst.new_page(width=s.rect.width, height=s.rect.height)
        p.insert_image(p.rect, stream=buf.tobytes())
        dst.save(ters_tek_pdf, garbage=4, deflate=True)
    with pymupdf.open(ters_tek_pdf) as src:
        tt.ornek_uret(src, ters_tarama_pdf, 200, 1.25, (2.0, 3.0), 60)
    son_gri = okuyucu.pdf_sayfalari(str(ters_tarama_pdf))[0]
    son_hiz = ok_130.hizala_sayfa(son_gri, orb_yedek_kullan=False)
    ozet_130["son_sayfa_180_dogru"] = bool(
        son_hiz["basarili"] and son_hiz["tip"] == son_sayfa_no and son_hiz.get("dondurme_180") is True
    )
    ozet_130["uc_basamakli_ornek_sayfa"] = son_olcek_sayfa

    # --- 8b: 7 seçenekli ölçek + 30 üst alan (çok sayfalı üst alan testi) ---
    tanim_7 = json.loads(json.dumps(temel))
    tanim_7["sablon_surumu"] = "aday-v4-7secenek"
    tanim_7["sablon_kodu"] = 63
    tanim_7["ust_alanlar"] = [
        {"alan_kodu": f"UST_EK_{i:02d}", "etiket": f"Bilgi Alanı {i:02d}"}
        for i in range(1, 31)
    ]
    tanim_7["olcek_secenekleri"] = [
        "Hiç", "Çok Az", "Az", "Orta", "Oldukça", "Çok", "Tamamen"
    ]
    tanim_7["olcek_sorulari"] = tanim_7["olcek_sorulari"][:20]
    tanim_7["acik_uclu_sorular"] = tanim_7["acik_uclu_sorular"][:3]

    ref_7 = {}
    for i in range(1, 31):
        ref_7[f"UST_EK_{i:02d}"] = {"durum": "okunabilir", "deger": f"Değer {i:02d}"}
    for i, sr in enumerate(tanim_7["olcek_sorulari"], start=1):
        ref_7[sr["alan_kodu"]] = {"durum": "tek seçim", "deger": str(((i - 1) % 7) + 1)}
    for i, aa in enumerate(tanim_7["acik_uclu_sorular"], start=1):
        ref_7[aa["alan_kodu"]] = {"durum": "okunabilir", "deger": f"Açık yanıt {i}."}

    ozet_7, geo_7, sentetik_7, _ = _dinamik_test_kos(tanim_7, ref_7, tt, tmp_dir, "aday-v4-7sec")
    ozet_7["ust_alan_sayfa_sayisi"] = len({u["sayfa"] for u in geo_7["ust_alanlar"]})
    ilk_olcek_sayfa_7 = geo_7["olcek_satirlari"][0]["sayfa"]
    _sayfa_png_kaydet(sentetik_7, ilk_olcek_sayfa_7, onizleme_dir / "aday-7secenek-ornek.png")

    return {
        "yuksek_soru_sayisi_130": ozet_130,
        "yedi_secenek_ve_cok_sayfali_ust": ozet_7,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cikti", type=Path, default=Path("olcum-aday-karsilastirma.json"))
    parser.add_argument("--onizleme", type=Path, default=Path("onizleme"))
    args = parser.parse_args()
    rapor = karsilastirma_calistir(args.cikti, args.onizleme)
    print(json.dumps(rapor, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
