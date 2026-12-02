"""Geometri sözleşmesine (`geometri.json`) dayalı alan metadatası ve kırpım üretici (#69, Karar 0003).

Kırpımlar okuyucunun kullandığı hizalanmış sayfa görüntülerinden ve sözleşmedeki
mm konumlarından doğrudan kesilir; ayrı bir yerleşim hesabı yapılmaz.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import cv2
import numpy as np

A4_MM = (210.0, 297.0)
SOL_METIN_KENAR_MM = 14.0
SAG_KUTU_PAY_MM = 4.0


def _guvenli_dosya_adi(ad: str) -> str:
    temiz = re.sub(r"[^A-Za-z0-9._-]+", "_", str(ad)).strip("._")
    return temiz or "alan"


def _geometri_yukle(geometri: dict | str | Path) -> dict:
    if isinstance(geometri, dict):
        return geometri
    return json.loads(Path(geometri).read_text(encoding="utf-8"))


def _secenekleri_normla(alan: dict, soru_turu: str) -> list[dict[str, str]]:
    kutular = alan.get("kutular") or []
    ham_secenekler = alan.get("secenekler")
    if ham_secenekler:
        sonuc: list[dict[str, str]] = []
        for idx, oge in enumerate(ham_secenekler, start=1):
            if isinstance(oge, dict):
                kod = str(oge.get("kod", oge.get("secenek", idx))).strip()
                etiket = str(oge.get("etiket") or oge.get("metin") or kod).strip()
            else:
                kod = (
                    str(kutular[idx - 1]["secenek"]).strip()
                    if len(kutular) == len(ham_secenekler) and "secenek" in kutular[idx - 1]
                    else str(idx)
                )
                etiket = str(oge).strip()
            if kod:
                sonuc.append({"kod": kod, "etiket": etiket or kod})
        return sonuc

    if kutular:
        return [
            {
                "kod": str(k.get("secenek", i)).strip(),
                "etiket": str(k.get("etiket") or k.get("secenek", i)).strip(),
            }
            for i, k in enumerate(kutular, start=1)
        ]

    if soru_turu == "evet_hayir":
        return [{"kod": "1", "etiket": "Evet"}, {"kod": "2", "etiket": "Hayır"}]

    return []


def _kutu_mm_hesapla(alan: dict) -> tuple[float, float, float, float] | None:
    kutular = alan.get("kutular") or []
    if kutular and "satir_y0_mm" in alan and "satir_h_mm" in alan:
        min_kutu_x = min(float(k["x_mm"]) for k in kutular)
        max_kutu_x = max(float(k["x_mm"]) + float(k["w_mm"]) for k in kutular)
        x0 = float(alan.get("satir_x0_mm", min(SOL_METIN_KENAR_MM, max(0.0, min_kutu_x - 2.0))))
        y0 = float(alan["satir_y0_mm"])
        x1 = float(alan.get("satir_x1_mm", max_kutu_x + SAG_KUTU_PAY_MM))
        y1 = y0 + float(alan["satir_h_mm"])
        return (x0, y0, x1, y1)

    if kutular:
        min_x = min(float(k["x_mm"]) for k in kutular)
        min_y = min(float(k["y_mm"]) for k in kutular)
        max_x = max(float(k["x_mm"]) + float(k["w_mm"]) for k in kutular)
        max_y = max(float(k["y_mm"]) + float(k["h_mm"]) for k in kutular)
        x0 = float(alan.get("x_mm", min(SOL_METIN_KENAR_MM, max(0.0, min_x - 2.0))))
        y0 = float(alan.get("y_mm", max(0.0, min_y - 2.0)))
        x1 = (
            float(alan["x_mm"]) + float(alan["w_mm"])
            if ("x_mm" in alan and "w_mm" in alan)
            else max_x + SAG_KUTU_PAY_MM
        )
        y1 = (
            float(alan["y_mm"]) + float(alan["h_mm"])
            if ("y_mm" in alan and "h_mm" in alan)
            else max_y + 2.0
        )
        return (x0, y0, x1, y1)

    if all(k in alan for k in ("x_mm", "y_mm", "w_mm", "h_mm")):
        x0 = float(alan["x_mm"])
        y0 = float(alan["y_mm"])
        return (x0, y0, x0 + float(alan["w_mm"]), y0 + float(alan["h_mm"]))

    return None


def sozlesme_alan_haritasi(geometri: dict | str | Path) -> dict[str, dict]:
    """`geometri.json` içindeki tüm alanları `alan_kodu` anahtarlı tek sözlükte toplar."""
    veri = _geometri_yukle(geometri)
    gruplar: list[tuple[str, str | None]] = [
        ("ust_alanlar", "kisa_yazi"),
        ("olcek_satirlari", "olcek"),
        ("acik_uclu_alanlar", "acik_uclu"),
        ("alanlar", None),
    ]
    harita: dict[str, dict] = {}
    for anahtar, varsayilan_tur in gruplar:
        for alan in veri.get(anahtar, []):
            kod = alan.get("alan_kodu")
            if not kod:
                continue
            tur = alan.get("soru_turu") or varsayilan_tur or (
                "tek_secim" if alan.get("kutular") else "kisa_yazi"
            )
            harita[kod] = {
                "alan_kodu": kod,
                "sayfa": int(alan.get("sayfa", 1)),
                "soru_turu": str(tur),
                "soru_metni": str(alan.get("metin") or alan.get("etiket") or "").strip(),
                "secenekler": _secenekleri_normla(alan, str(tur)),
                "kutu_mm": _kutu_mm_hesapla(alan),
            }
    return harita


def sozlesme_alan_kirpimlari_uret(
    hizali_sayfalar: dict[int, np.ndarray],
    geometri: dict | str | Path,
    kirpim_klasoru: str | Path,
    form_id: str,
    alan_kodlari: list[str] | set[str] | None = None,
    dikey_pay_mm: float = 2.0,
) -> dict[str, str]:
    """Hizalanmış sayfa görüntülerinden sözleşme konumlarına göre PNG kırpımları üretir."""
    veri = _geometri_yukle(geometri)
    alanlar = sozlesme_alan_haritasi(veri)
    sayfa_boyutu = veri.get("sayfa_boyutu_mm") or {}
    sw = float(sayfa_boyutu.get("w", A4_MM[0]))
    sh = float(sayfa_boyutu.get("h", A4_MM[1]))

    hedef_klasor = Path(kirpim_klasoru)
    hedef_klasor.mkdir(parents=True, exist_ok=True)
    form_oneki = _guvenli_dosya_adi(form_id)
    secili = set(alan_kodlari) if alan_kodlari is not None else None

    kirpimlar: dict[str, str] = {}
    for kod, meta in alanlar.items():
        if secili is not None and kod not in secili:
            continue
        kutu_mm = meta.get("kutu_mm")
        sayfa_goruntu = hizali_sayfalar.get(meta["sayfa"])
        if kutu_mm is None or sayfa_goruntu is None:
            continue

        img_h, img_w = sayfa_goruntu.shape[:2]
        x0_mm, y0_mm, x1_mm, y1_mm = kutu_mm
        x0 = max(0, int(round(x0_mm * img_w / sw)))
        x1 = min(img_w, int(round(x1_mm * img_w / sw)))
        y0 = max(0, int(round((y0_mm - dikey_pay_mm) * img_h / sh)))
        y1 = min(img_h, int(round((y1_mm + dikey_pay_mm) * img_h / sh)))
        if x1 <= x0 or y1 <= y0:
            continue

        parca = sayfa_goruntu[y0:y1, x0:x1]
        dosya_yolu = hedef_klasor / f"{form_oneki}_{_guvenli_dosya_adi(kod)}.png"
        ok, tampon = cv2.imencode(".png", parca)
        if not ok:
            raise OSError(f"PNG kodlanamadı: {dosya_yolu}")
        dosya_yolu.write_bytes(tampon.tobytes())
        kirpimlar[kod] = str(dosya_yolu)

    return kirpimlar
