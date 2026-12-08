"""Okuma Önizleme ve Şablon Stüdyosu API uçları (#76).

Karar ve çizim kodu yoktur; `prototip/birlesik/onizleme.py` ve `prototip/sablon/studyo.py` çağrılır.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path
import re
import shutil
import tempfile
from typing import Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from prototip.birlesik.onizleme import onizleme_uret
from prototip.inceleme.depo import KABUL_KARARLARI
from prototip.sablon import studyo
from prototip.sozlesme import okuyucu

from .oturum import PDF_KILIDI, OturumYoneticisi

SAYFA_DOSYASI = re.compile(r"sayfa-[0-9]{1,3}\.png")
SABLON_DOSYALARI = {
    "sablon.pdf": "application/pdf",
    "geometri.json": "application/json",
    "tanim.json": "application/json",
}


def _onizleme_klasoru(yonetici: OturumYoneticisi, oturum_id: str) -> Path:
    """Oturumun önizleme dosyalarını ilk istekte üret, sonra diskten kullan."""
    oturum = yonetici.oturum_getir(oturum_id)
    dizin = yonetici.kok_dizin / oturum_id
    hedef = dizin / "onizleme"
    with PDF_KILIDI:
        if not (hedef / "onizleme.json").is_file():
            gecici = Path(tempfile.mkdtemp(prefix=".onizleme-", dir=dizin))
            try:
                onizleme_uret(
                    dizin / "girdi" / oturum["girdi_dosyasi"],
                    okuyucu.sozlesme_yukle(dizin / "sablon" / "geometri.json", dizin / "sablon" / "bos.pdf"),
                    gecici,
                    oturum.get("sayfa_gruplamasi"),
                )
                gecici.rename(hedef)
            finally:
                shutil.rmtree(gecici, ignore_errors=True)
    return hedef


def _guncel_kararlari_isle(veri: dict, satirlar: list[dict]) -> None:
    """İnceleme deposundaki güncel kararları alanlara yansıt; ölçülen değerler değişmez."""
    harita = {s["alan_kodu"]: s for s in satirlar}
    for sayfa in veri["sayfalar"]:
        for alan in sayfa["alanlar"]:
            satir = harita.get(alan["alan_kodu"])
            alan["operator_karari"] = False
            if satir is None:
                continue
            kabul = satir["inceleme_karari"] in KABUL_KARARLARI
            alan["operator_karari"] = bool(satir.get("duzelten_kullanici"))
            alan["durum"] = satir["durum"]
            alan["inceleme_karari"] = satir["inceleme_karari"]
            alan["inceleme_gerekcesi"] = satir.get("inceleme_gerekcesi")
            if satir.get("ham_deger") is not None:
                alan["ham_deger"] = satir.get("ham_deger")
            if satir.get("norm_deger") is not None:
                alan["norm_deger"] = satir.get("norm_deger")
            if kabul:
                alan["sinif"] = "kabul"
                alan["deger"] = satir.get("son_deger")
                if alan.get("soru_turu") == "kutucuklu_sayi" and satir.get("son_deger"):
                    secili = {
                        f"h{idx}_{ch}"
                        for idx, ch in enumerate(str(satir["son_deger"]).strip(), start=1)
                        if ch.isdigit()
                    }
                else:
                    secili = {p for p in str(satir.get("son_deger") or "").split(";") if p}
                for kutu in alan["kutular"]:
                    kutu["secili"] = kutu["secenek"] in secili
    siniflar = [a["sinif"] for s in veri["sayfalar"] for a in s["alanlar"]]
    veri["ozet"] = {sinif: siniflar.count(sinif) for sinif in veri["ozet"]}


def gorsel_yonlendirici(yonetici: OturumYoneticisi) -> APIRouter:
    """#76 uçlarını verilen oturum yöneticisine bağlar."""
    r = APIRouter(prefix="/api")
    sablon_koku = yonetici.sablon_koku

    @r.get("/oturumlar/{oturum_id}/onizleme")
    def onizleme(oturum_id: str):
        try:
            depo = yonetici.depo_getir(oturum_id)  # okuması bitmemiş oturumda 409 (#106)
            klasor = _onizleme_klasoru(yonetici, oturum_id)
            veri = json.loads((klasor / "onizleme.json").read_text(encoding="utf-8"))
            _guncel_kararlari_isle(veri, depo.satirlar)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        for sayfa in veri["sayfalar"]:
            sayfa["goruntu_url"] = f"/api/oturumlar/{oturum_id}/onizleme/{sayfa['goruntu']}"
        return veri

    @r.get("/oturumlar/{oturum_id}/onizleme/{dosya}")
    def onizleme_goruntusu(oturum_id: str, dosya: str):
        if not SAYFA_DOSYASI.fullmatch(dosya):
            raise HTTPException(status_code=400, detail="Geçersiz sayfa görüntüsü adı.")
        try:
            yol = _onizleme_klasoru(yonetici, oturum_id) / dosya
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not yol.is_file():
            raise HTTPException(status_code=404, detail="Sayfa görüntüsü bulunamadı.")
        return FileResponse(str(yol), media_type="image/png")

    @r.get("/studyo")
    def studyo_baslangic():
        return {
            "soru_turleri": studyo.soru_turleri(),
            "yerlesik_tanimlar": studyo.yerlesik_tanimlar(),
            "kayitli_sablonlar": [
                {k: v for k, v in s.items() if k != "klasor"}
                for s in studyo.kayitli_sablonlar(sablon_koku)
            ],
            "bos_sablon_kodu": studyo.bos_sablon_kodu(sablon_koku),
        }

    @r.post("/studyo/onizle")
    def studyo_onizle(tanim: Any = Body(...)):
        with PDF_KILIDI, tempfile.TemporaryDirectory() as tmp:
            sonuc = studyo.onizle(tanim, tmp, sablon_koku, taslak_onizleme=True)
            for sayfa in sonuc["sayfalar"]:
                veri = base64.b64encode((Path(tmp) / sayfa["goruntu"]).read_bytes()).decode("ascii")
                sayfa["goruntu_url"] = f"data:image/png;base64,{veri}"
        return sonuc

    @r.post("/studyo/kaydet", status_code=201)
    def studyo_kaydet(tanim: Any = Body(...)):
        try:
            with PDF_KILIDI:
                kayit = studyo.kaydet(tanim, sablon_koku)
        except studyo.SablonHatasi as exc:
            return JSONResponse(status_code=422, content={"detail": "Form kaydedilmedi.", "sorunlar": exc.sorunlar})
        return {k: kayit[k] for k in ("sablon_surumu", "sablon_kodu", "toplam_sayfa")}

    @r.get("/studyo/sablonlar/{surum}/{dosya}")
    def studyo_dosyasi(surum: str, dosya: str):
        if not studyo.SURUM.fullmatch(surum) or dosya not in SABLON_DOSYALARI:
            raise HTTPException(status_code=400, detail="Geçersiz şablon ya da dosya adı.")
        yol = sablon_koku / surum / dosya
        if not yol.is_file():
            raise HTTPException(status_code=404, detail="Kayıtlı şablon bulunamadı.")
        return FileResponse(str(yol), media_type=SABLON_DOSYALARI[dosya], filename=f"{surum}-{dosya}")

    return r
