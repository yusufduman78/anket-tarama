"""Yalnızca `127.0.0.1` üzerinde çalışan yerel FastAPI sunucusu (#75, #19).

Çalıştırma:
    python -m uygulama.api.sunucu
"""
from __future__ import annotations

import argparse
import getpass
import mimetypes
import os
from pathlib import Path
import sys
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
import uvicorn

from prototip.elyazisi.motor import (
    VARSAYILAN_ACIK_MODEL,
    VARSAYILAN_KISA_MODEL,
    ollama_modellerini_listele,
)
from prototip.elyazisi.okuyucu import alan_sozlugu, yakin_adaylar

from .ayarlar import AYAR_MOTORLARI, AyarDeposu, AyarHatasi
from .baski import BaskiDefteri, BaskiHatasi
from .model_hazirlik import OLLAMA_BASLATILIYOR, SURUYOR as HAZIRLIK_SURUYOR, ModelHazirlayici
from .ollama_baslatici import OllamaBaslatici
from .gorsel import gorsel_yonlendirici
from .oturum import (
    DEPO_KOKU,
    EL_YAZISI_MOTORLARI,
    PDF_KILIDI,
    SOZLUKLER,
    VARSAYILAN_EL_YAZISI_MOTORU,
    OkumaHazirDegil,
    OturumYoneticisi,
)

YEREL_HOSTLAR = {"127.0.0.1", "localhost", "::1"}
VARSAYILAN_WEB_DIST = DEPO_KOKU / "uygulama" / "web" / "dist"

# Python dosya türünü Windows kayıt defterinden de okur; başka bir program `.css` kaydını bozmuşsa
# tarayıcı tasarımı uygulamaz, `.js` kaydı bozuksa sayfa boş kalır. Arayüz türleri burada sabitlenir.
WEB_DOSYA_TURLERI = {
    ".css": "text/css",
    ".html": "text/html",
    ".js": "text/javascript",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
}

EKLENTI_SOZLESMESI = [
    {
        "id": "sablon-studyosu",
        "baslik": "Şablon Stüdyosu",
        "issue": 76,
        "durum": "hazir",
        "aciklama": "aday-v1 ve 7 soru türü ile canlı PDF + geometri.json oluşturma alanı.",
    },
    {
        "id": "okuma-onizleme",
        "baslik": "Okuma Önizleme",
        "issue": 76,
        "durum": "hazir",
        "aciklama": "Hizalanmış form görüntüsü üzerinde renkli kutu ve ölçüm inceleme katmanı.",
    },
]


def _hesap_adi() -> str:
    """Sürecin gerçek hesap adı (macOS/Linux); Windows'ta boş döner."""
    try:
        import pwd

        return pwd.getpwuid(os.getuid()).pw_name
    except Exception:  # noqa: BLE001 - Windows'ta pwd yok
        return ""


def bilgisayar_kullanicisi() -> str:
    """Kararı veren kişi: ekranda sorulmaz, bilgisayardaki oturum açmış kullanıcı yazılır (#103)."""
    # Ortam değişkenleri (USER/LOGNAME) başka süreçlerden devralınmış olabilir; önce gerçek hesap.
    ad = _hesap_adi()
    if not ad:
        try:
            ad = getpass.getuser()
        except Exception:  # noqa: BLE001 - bazı ortamlarda kullanıcı adı alınamaz
            ad = ""
    return ad.strip() or "yerel_operator"


class KararIstegi(BaseModel):
    form_id: str
    alan_kodu: str
    islem: str
    operator: str = Field(default_factory=bilgisayar_kullanicisi)
    son_deger: str | None = None
    acilis_utc: str | None = None


class TopluYanit(BaseModel):
    alan_kodu: str
    beklenen_oneri: str
    son_deger: str


class TopluElYazisiIstegi(BaseModel):
    form_id: str
    yanitlar: list[TopluYanit] = Field(min_length=1)
    operator: str = Field(default_factory=bilgisayar_kullanicisi)
    acilis_utc: str | None = None


class BaskiIstegi(BaseModel):
    sablon_id: str
    adet: int


class GeriAlIstegi(BaseModel):
    form_id: str
    alan_kodu: str
    operator: str = Field(default_factory=bilgisayar_kullanicisi)


def yerel_host_dogrula(host: str) -> str:
    """#19 gereği sunucunun yalnızca yerel loopback arayüzüne bağlanmasını zorunlu kılar."""
    if host not in YEREL_HOSTLAR:
        raise ValueError(
            f"Güvenlik kuralı (#19): sunucu yalnızca yerel host üzerinde çalışabilir ({', '.join(sorted(YEREL_HOSTLAR))}); verilen: {host}"
        )
    return host


def _kart_zenginlestir(oturum_id: str, kart: dict) -> dict:
    zengin = dict(kart)
    ref = kart.get("kirpim_referansi")
    zengin["kirpim_url"] = (
        f"/api/oturumlar/{oturum_id}/kirpim?yol={quote(str(ref), safe='')}"
        if ref
        else None
    )
    # Kayda yazılmaz; liste değişince açık oturumlarda da güncel kalır (#184).
    adaylar = None
    if kart.get("soru_turu") in (None, "kisa_yazi"):
        adaylar = alan_sozlugu(SOZLUKLER, kart.get("alan_kodu", ""), kart.get("soru_metni"))
    zengin["yakin_adaylar"] = yakin_adaylar(kart.get("ham_deger"), adaylar)
    return zengin


def uygulama_olustur(
    oturum_koku: str | Path | None = None,
    web_dist: str | Path | None = None,
    ollama_otomatik_baslat: bool = False,
    model_hazirlayici: ModelHazirlayici | None = None,
) -> FastAPI:
    """FastAPI uygulama örneğini oluşturur.

    `ollama_otomatik_baslat`: el yazısı durumu sorulduğunda kapalı Ollama'yı başlat (başlatıcı açar;
    testlerde kapalı kalır ki gerçek Ollama süreci açılmasın).
    `model_hazirlayici`: başlatıcının arka planda yürüttüğü Ollama kurulumu ve model indirmesi;
    durumu `/api/elyazisi/durum` içinde `hazirlik` olarak döner (#163).
    """
    for uzanti, tur in WEB_DOSYA_TURLERI.items():
        mimetypes.add_type(tur, uzanti)

    app = FastAPI(
        title="Anket Tarama Yerel Uygulaması",
        version="0.1.0",
        description="Yerel (`127.0.0.1`) ve çevrimdışı anket tarama, insan incelemesi ve Katman A/B dışa aktarım API'si (#75).",
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "::1"])
    yonetici = OturumYoneticisi(oturum_koku)
    app.state.yonetici = yonetici

    @app.exception_handler(OkumaHazirDegil)
    def okuma_hazir_degil(_istek: Request, exc: OkumaHazirDegil):
        # Okuması süren veya başarısız oturumun inceleme/sonuç uçları (#106)
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    # Basılan nüsha numaraları oturumların yanında, depo dışında tutulur (#105).
    defter = BaskiDefteri(yonetici.kok_dizin.parent)
    yonetici.baski_defteri = defter  # eksik nüshalar baskı kaydından hesaplanır (#103)
    # El yazısı okuma tercihleri tek yerde; okuma isteği belirtmezse buradan alınır (#103).
    ayar_deposu = AyarDeposu(yonetici.kok_dizin.parent)
    app.state.ayar_deposu = ayar_deposu
    ollama_baslatici = OllamaBaslatici(etkin=ollama_otomatik_baslat)
    app.state.ollama_baslatici = ollama_baslatici
    app.state.model_hazirlayici = model_hazirlayici
    dist_dizini = Path(web_dist) if web_dist is not None else VARSAYILAN_WEB_DIST

    @app.get("/api/saglik")
    def saglik():
        return {
            "durum": "hazir",
            "yerel_ag": "127.0.0.1",
            "cevrimdisi": True,
            "moduller": ["prototip.sozlesme", "prototip.birlesik", "prototip.inceleme", "prototip.elyazisi"],
            "web_arayuz_hazir": (dist_dizini / "index.html").is_file(),
            "eklentiler": EKLENTI_SOZLESMESI,
        }

    @app.get("/api/elyazisi/durum")
    def elyazisi_durum():
        ok, modeller = ollama_modellerini_listele()
        hazirlik = model_hazirlayici.durum() if model_hazirlayici else None
        # Kapalıysa kullanıcı uğraşmasın: uygulama Ollama'yı kendisi açar, ekran birkaç saniye sonra yeniden sorar.
        # Arka plan hazırlığı sürüyorsa Ollama'yı o kurar/başlatır; burada ikinci `serve` açılmasın.
        if ok:
            baslatiliyor = False
        elif hazirlik and hazirlik["asama"] in HAZIRLIK_SURUYOR:
            baslatiliyor = hazirlik["asama"] == OLLAMA_BASLATILIYOR
        else:
            baslatiliyor = ollama_baslatici.baslat()
        return {
            "ollama_erisilebilir": ok,
            "ollama_kurulu": ok or ollama_baslatici.kurulu_mu(),
            "ollama_baslatiliyor": baslatiliyor,
            "kurulu_modeller": modeller,
            "varsayilan_kisa_model": VARSAYILAN_KISA_MODEL,
            "varsayilan_acik_model": VARSAYILAN_ACIK_MODEL,
            "motorlar": list(EL_YAZISI_MOTORLARI),
            "varsayilan_motor": VARSAYILAN_EL_YAZISI_MOTORU,
            "ayarlar": ayar_deposu.oku(),
            "hazirlik": hazirlik,
        }

    @app.post("/api/elyazisi/hazirla")
    def elyazisi_hazirla():
        """Yarım kalan Ollama kurulumunu ya da model indirmesini yeniden dene."""
        if model_hazirlayici is None:
            raise HTTPException(status_code=409, detail="Bu açılışta otomatik hazırlık kapalı.")
        model_hazirlayici.baslat()
        return {"hazirlik": model_hazirlayici.durum()}

    @app.get("/api/ayarlar")
    def ayarlar_getir():
        return {"ayarlar": ayar_deposu.oku(), "motorlar": list(AYAR_MOTORLARI)}

    @app.put("/api/ayarlar")
    def ayarlar_guncelle(degisiklik: dict):
        try:
            return {"ayarlar": ayar_deposu.guncelle(degisiklik), "motorlar": list(AYAR_MOTORLARI)}
        except AyarHatasi as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/sablonlar")
    def sablonlar():
        return {"sablonlar": yonetici.yerlesik_sablonlar()}

    @app.get("/api/baskilar")
    def baskilar():
        return {"sonraki_no": defter.sonraki_no(), "baskilar": defter.listele()}

    @app.post("/api/baskilar", status_code=201)
    async def baski_olustur(istek: BaskiIstegi):
        try:
            tanim = yonetici._yerlesik_sablon_bul(istek.sablon_id)
        except (FileNotFoundError, ValueError) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        try:
            kayit = await run_in_threadpool(
                defter.bas, istek.sablon_id, tanim["geometri"], tanim["sablon_pdf"], istek.adet, PDF_KILIDI
            )
        except BaskiHatasi as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"baski": kayit, "sonraki_no": defter.sonraki_no()}

    @app.get("/api/baskilar/{baski_id}/pdf")
    def baski_pdf(baski_id: int):
        kayit = defter.getir(baski_id)
        if kayit is None:
            raise HTTPException(status_code=404, detail="Baskı bulunamadı.")
        yol = defter.pdf_yolu(kayit)
        if not yol.is_file():
            raise HTTPException(status_code=404, detail="Baskı dosyası silinmiş; numaralar yine de kullanılmış sayılır.")
        return FileResponse(str(yol), media_type="application/pdf", filename=kayit["dosya"])

    @app.get("/api/oturumlar")
    def oturumlar():
        return {"oturumlar": yonetici.oturumlari_listele()}

    @app.post("/api/oturumlar/oku")
    async def oturum_oku(
        pdf: list[UploadFile] = File(...),
        form_id: str = Form("FORM-0001"),
        sayfa_gruplamasi: str | None = Form(None),
        yerlesik_sablon: str | None = Form(None),  # boşsa şablon taramadan tanınır (#103)
        geometri: UploadFile | None = File(None),
        sablon_pdf: UploadFile | None = File(None),
        el_yazisi_motoru: str | None = Form(None),
        el_yazisi_model: str | None = Form(None),
        el_yazisi_acik_model: str | None = Form(None),
        el_yazisi_son_duzeltme: bool | None = Form(None),
        arka_planda: bool = Form(False),
        beklenen_nusha_araligi: str | None = Form(None),
        ayarlari_kullan: bool = Form(False),
    ):
        # Tara ekranı motor sormaz; verilmeyen tercihler Ayarlar'dan gelir (#103).
        # Bayraksız API çağrılarında eski davranış kalır: motor verilmezse el yazısı okunmaz.
        if ayarlari_kullan:
            ayar = ayar_deposu.oku()
            if el_yazisi_motoru is None:
                el_yazisi_motoru = ayar["el_yazisi_motoru"]
            if el_yazisi_motoru in ("ollama", "hibrit"):  # modeller yalnız Ollama'lı okumada anlamlı
                if el_yazisi_model is None:
                    el_yazisi_model = ayar["kisa_model"]
                if el_yazisi_acik_model is None and el_yazisi_motoru == "hibrit":
                    el_yazisi_acik_model = ayar["acik_model"]
                if el_yazisi_son_duzeltme is None:
                    el_yazisi_son_duzeltme = ayar["turkce_duzeltme"]
        # Birden çok dosya aynı `pdf` alanıyla gönderilir; her dosya bir form olarak okunur (#106).
        girdiler = [(dosya.filename or "tarama.pdf", await dosya.read()) for dosya in pdf]
        geom_bayt = await geometri.read() if geometri is not None else None
        sablon_bayt = await sablon_pdf.read() if sablon_pdf is not None else None

        def oku():
            return yonetici.oturum_olustur_ve_oku(
                girdiler=girdiler,
                form_id=form_id,
                sayfa_gruplamasi=sayfa_gruplamasi,
                yerlesik_sablon=yerlesik_sablon,
                geometri_bayt=geom_bayt,
                sablon_pdf_bayt=sablon_bayt,
                el_yazisi_motoru=el_yazisi_motoru,
                el_yazisi_model=el_yazisi_model,
                el_yazisi_acik_model=el_yazisi_acik_model,
                el_yazisi_son_duzeltme=bool(el_yazisi_son_duzeltme),
                arka_planda=arka_planda,
                beklenen_nusha_araligi=beklenen_nusha_araligi,
            )

        try:
            return await run_in_threadpool(oku)
        except (ValueError, UnicodeDecodeError, KeyError, TypeError, RuntimeError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/oturumlar/{oturum_id}/durum")
    def oturum_durum(oturum_id: str):
        """Arka plandaki okumanın aşaması ve ilerlemesi; bittiğinde inceleme özeti (#106)."""
        try:
            return yonetici.okuma_durumu(oturum_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/oturumlar/{oturum_id}/tek-kisi-olarak-oku")
    def tek_kisi_olarak_oku(oturum_id: str):
        try:
            return yonetici.tek_kisi_olarak_yeniden_oku(oturum_id)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (ValueError, KeyError, RuntimeError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/oturumlar/{oturum_id}")
    def oturum_sil(oturum_id: str):
        try:
            yonetici.oturum_sil(oturum_id)
            return {"silindi": oturum_id}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/oturumlar/{oturum_id}/ozet")
    def oturum_ozet(oturum_id: str):
        try:
            meta = yonetici.oturum_getir(oturum_id)
            depo = yonetici.depo_getir(oturum_id)
            return {"oturum": meta, "ozet": depo.ozet()}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/oturumlar/{oturum_id}/kuyruk")
    def oturum_kuyruk(oturum_id: str, oncelik: int | None = Query(None, ge=1, le=4)):
        try:
            depo = yonetici.depo_getir(oturum_id)
            kartlar = [_kart_zenginlestir(oturum_id, k) for k in depo.kuyruk(oncelik=oncelik)]
            return {"kuyruk": kartlar, "ozet": depo.ozet()}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/oturumlar/{oturum_id}/karar")
    def oturum_karar(oturum_id: str, istek: KararIstegi):
        try:
            depo = yonetici.depo_getir(oturum_id)
            satir = depo.karar_kaydet(
                form_id=istek.form_id,
                alan_kodu=istek.alan_kodu,
                islem=istek.islem,
                operator=istek.operator,
                son_deger=istek.son_deger,
                acilis_utc=istek.acilis_utc,
            )
            return {"satir": satir, "ozet": depo.ozet()}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/oturumlar/{oturum_id}/karar/toplu-el-yazisi")
    def oturum_toplu_el_yazisi(oturum_id: str, istek: TopluElYazisiIstegi):
        try:
            depo = yonetici.depo_getir(oturum_id)
            adet = depo.el_yazisi_toplu_kaydet(
                istek.form_id,
                [(y.alan_kodu, y.beklenen_oneri, y.son_deger) for y in istek.yanitlar],
                istek.operator,
                lambda yol: yonetici.kirpim_yolu_coz(oturum_id, yol),
                istek.acilis_utc,
            )
            return {"adet": adet, "ozet": depo.ozet()}
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except OSError as exc:
            raise HTTPException(status_code=503, detail="Toplu kararlar kaydedilemedi. Çıktı klasörünü kontrol edin.") from exc

    @app.post("/api/oturumlar/{oturum_id}/karar/geri-al")
    def oturum_karar_geri_al(oturum_id: str, istek: GeriAlIstegi):
        try:
            depo = yonetici.depo_getir(oturum_id)
            satir = depo.karar_geri_al(istek.form_id, istek.alan_kodu, istek.operator)
            return {"satir": satir, "ozet": depo.ozet()}
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/oturumlar/{oturum_id}/kirpim")
    def oturum_kirpim(oturum_id: str, yol: str = Query(...)):
        try:
            hedef = yonetici.kirpim_yolu_coz(oturum_id, yol)
            return FileResponse(str(hedef), media_type="image/png")
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/oturumlar/{oturum_id}/sonuclar")
    def oturum_sonuclar(oturum_id: str):
        try:
            return yonetici.sonuclari_getir(oturum_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/oturumlar/{oturum_id}/excel")
    def oturum_excel(oturum_id: str):
        """Kesinleşen yanıtlar, soru adlı sütunlarla Excel dosyası olarak (#103)."""
        try:
            veri = yonetici.sonuc_excel(oturum_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        ad = f"anket-sonuclari-{oturum_id}.xlsx"
        return Response(
            content=veri,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{ad}"'},
        )

    @app.get("/api/oturumlar/{oturum_id}/indir/{dosya}")
    def oturum_indir(oturum_id: str, dosya: str):
        try:
            icerik, media_type = yonetici.indirilecek_icerik(oturum_id, dosya)
            return Response(
                content=icerik,
                media_type=media_type,
                headers={"Content-Disposition": f'attachment; filename="{dosya}"'},
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    app.include_router(gorsel_yonlendirici(yonetici))

    assets_dizini = dist_dizini / "assets"
    if assets_dizini.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dizini)), name="assets")

    if (dist_dizini / "index.html").is_file():
        dist_cozulmus = dist_dizini.resolve()

        @app.get("/{tam_yol:path}", include_in_schema=False)
        def web_spa(tam_yol: str):
            if tam_yol.startswith("api/") or tam_yol == "api":
                raise HTTPException(status_code=404, detail="Uç nokta bulunamadı.")
            if tam_yol:
                aday = (dist_dizini / tam_yol).resolve()
                if aday.is_relative_to(dist_cozulmus) and aday.is_file():
                    return FileResponse(str(aday))
            return FileResponse(str(dist_dizini / "index.html"))

    return app


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="127.0.0.1", help="yalnızca yerel host (varsayılan: 127.0.0.1)")
    ap.add_argument("--port", type=int, default=8000, help="yerel port (varsayılan: 8000)")
    ap.add_argument("--oturum-klasoru", default=None, help="oturumların saklanacağı klasör")
    args = ap.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    yerel_host_dogrula(args.host)
    app = uygulama_olustur(oturum_koku=args.oturum_klasoru)
    print(f"Yerel Anket Tarama sunucusu başlatılıyor: http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    sys.exit(main())
