"""Yerel tarama oturumları ve `prototip/` modülleri arası köprü katmanı (#75)."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import sys
import threading
import time
import uuid

import pymupdf

from prototip.birlesik.akisi import disa_aktar, sozlesme_form_oku
from prototip.elyazisi.motor import MetinMotoru, motor_olustur, ollama_modellerini_listele
from prototip.inceleme.depo import KABUL_KARARLARI, IncelemeDeposu
from prototip.sozlesme import okuyucu as sozlesme_okuyucu
from prototip.sozlesme.nusha_kodu import nusha_kodu_sozlesmesini_dogrula

from .disa_aktarim import kisisel_sutunsuz, soru_sozlugu, sonuc_excel, sonuc_tablosu

# PyMuPDF aynı anda birden çok iş parçacığından kullanılamaz; yalnızca PDF açan/çizen adımlar bu kilidi alır
# (el yazısı modeli beklenirken kilit serbest bırakılır).
PDF_KILIDI = threading.RLock()
EL_YAZISI_MOTORLARI = ("kapali", "kirpma", "ollama", "hibrit", "tesseract")
OLLAMA_MOTORLARI = ("ollama", "hibrit")


def _ollama_erisilebilir(deneme: int = 3, zaman_asimi: float = 5.0, bekleme_sn: float = 1.0) -> bool:
    """Ollama'yı birkaç kez dene; model yüklenirken gelen tek bir geç yanıt hibriti kapatmasın."""
    for sira in range(deneme):
        if ollama_modellerini_listele(zaman_asimi=zaman_asimi)[0]:
            return True
        if sira + 1 < deneme:
            time.sleep(bekleme_sn)
    return False
VARSAYILAN_EL_YAZISI_MOTORU = "hibrit"

DEPO_KOKU = Path(__file__).resolve().parents[2]
ADAY_FORM_KLASORU = DEPO_KOKU / "docs" / "arastirma" / "pilot-ornekleri" / "aday-form"
INDIRILEBILIR_DOSYALAR = {
    "katman_a.csv": "text/csv; charset=utf-8",
    "katman_a.jsonl": "application/x-ndjson; charset=utf-8",
    "katman_b.csv": "text/csv; charset=utf-8",
    "inceleme_kuyrugu.csv": "text/csv; charset=utf-8",
}


def varsayilan_oturum_koku() -> Path:
    """Bulut eşitlemesi dışında işletim sistemine uygun yerel oturum klasörü (#19)."""
    if sys.platform == "win32":
        taban = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        taban = Path.home() / "Library" / "Application Support"
    else:
        taban = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    return taban / "anket-tarama" / "oturumlar"

YERLESIK_SABLON_TANIMLARI = (
    {
        "id": "aday-v1",
        "ad": "Aday Form v1 (26 Ölçek + Üst/Açık)",
        "aciklama": "Standart aday anket şablonu (aday-form-geometri.json + aday-form-bos.pdf)",
        "geometri": ADAY_FORM_KLASORU / "aday-form-geometri.json",
        "sablon_pdf": ADAY_FORM_KLASORU / "aday-form-bos.pdf",
    },
    {
        "id": "aday-v2",
        "ad": "Aday Form v2 (nüsha numaralı)",
        "aciklama": "aday-v1 ile aynı form; her nüshanın altında benzersiz nüsha kodu var (#105)",
        "geometri": ADAY_FORM_KLASORU / "aday-form-v2-geometri.json",
        "sablon_pdf": ADAY_FORM_KLASORU / "aday-form-v2-bos.pdf",
    },
    {
        "id": "turler-ornek-v1",
        "ad": "Soru Türleri Örneği v1 (7 Tür)",
        "aciklama": "7 soru türünü gösteren örnek sözleşme (turler-ornek-geometri.json + turler-ornek-bos.pdf)",
        "geometri": ADAY_FORM_KLASORU / "turler-ornek-geometri.json",
        "sablon_pdf": ADAY_FORM_KLASORU / "turler-ornek-bos.pdf",
    },
)


def _guvenli_dosya_adi(ad: str, varsayilan: str = "dosya.bin") -> str:
    sadece_ad = Path(ad or varsayilan).name
    temiz = re.sub(r"[^A-Za-z0-9._-]+", "_", sadece_ad).strip("._")
    return temiz or varsayilan


def _oturum_id_dogrula(oturum_id: str) -> str:
    if not oturum_id or ".." in oturum_id or not re.fullmatch(r"[A-Za-z0-9_-]+", oturum_id):
        raise ValueError(f"Geçersiz oturum kimliği: {oturum_id!r}")
    return oturum_id


# Okuma durumu (#106): eski oturumlarda alan yoktur ve "tamam" sayılır.
OKUMA_SURUYOR = "okunuyor"
OKUMA_TAMAM = "tamam"
OKUMA_HATA = "hata"
OKUMA_YARIDA = "yarida_kaldi"  # okuma sürerken sunucu kapandı


EN_COK_GIRDI = 500  # bir oturumda en çok PDF (200 formluk pilot için pay bırakır)
OTOMATIK_SABLON = "otomatik"  # şablon taramadaki optik koddan bulunur (#103)
SABLON_TANIMA_SAYFASI = 6  # şablonu tanımak için en çok bakılan sayfa


def _benzersiz(ad: str, kullanilan: set[str], ayirac: str = "-") -> str:
    """`ad` kullanılmışsa sonuna -2, -3 ... ekle (dosya uzantısı korunur).

    Karşılaştırma büyük/küçük harfe duyarsızdır: Windows ve macOS dosya sistemlerinde
    `anket.pdf` ile `ANKET.pdf` aynı dosyadır, biri ötekinin üstüne yazılmamalı (#118).
    `kullanilan` kümesi `casefold()` edilmiş adları tutar.
    """
    if ad.casefold() not in kullanilan:
        kullanilan.add(ad.casefold())
        return ad
    kok, nokta, uzanti = ad.rpartition(".") if "." in ad else (ad, "", "")
    i = 2
    while True:
        aday = f"{kok}{ayirac}{i}{nokta}{uzanti}"
        if aday.casefold() not in kullanilan:
            kullanilan.add(aday.casefold())
            return aday
        i += 1


def oturum_formlari(meta: dict) -> list[dict]:
    """Oturumdaki formlar; çok form desteğinden (#106) önceki oturumlarda tek form üst alanlardadır."""
    if meta.get("formlar"):
        return meta["formlar"]
    return [{
        "form_id": meta.get("form_id"),
        "girdi_dosyasi": meta.get("girdi_dosyasi"),
        "birlesik_form_sayisi": meta.get("birlesik_form_sayisi", 0),
        "inceleme_gerekcesi": meta.get("inceleme_gerekcesi"),
        "sayfa_sira_hatasi": bool(meta.get("sayfa_sira_hatasi")),
        "eksik_sayfalar": meta.get("eksik_sayfalar", []),
        "notlar": meta.get("notlar", []),
    }]


EN_COK_BEKLENEN_NUSHA = 100_000


def nusha_araligi_coz(metin: str | None) -> list[int] | None:
    """`"1-200, 205"` biçimindeki beklenen nüsha aralığını sayılara çevir; boşsa `None`."""
    if metin is None or not metin.strip():
        return None
    sayilar: set[int] = set()
    for parca in re.split(r"[,;\s]+", metin.strip()):
        if not parca:
            continue
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", parca)
        if not m:
            raise ValueError(f"Beklenen nüsha aralığı anlaşılamadı: {parca!r} (örnek: 1-200, 205)")
        bas = int(m.group(1))
        son = int(m.group(2) or bas)
        if bas < 1 or son < bas:
            raise ValueError(f"Geçersiz nüsha aralığı: {parca!r}")
        if len(sayilar) + (son - bas + 1) > EN_COK_BEKLENEN_NUSHA:
            raise ValueError(f"Beklenen nüsha aralığı en çok {EN_COK_BEKLENEN_NUSHA} numara içerebilir.")
        sayilar.update(range(bas, son + 1))
    return sorted(sayilar) or None


def _kaynak_sayfa_haritasi(girdi_dir: Path, dosyalar: list[str]) -> list[tuple[str, int]]:
    """`toplu_oku`'nun 1'den başlayan birikimli sayfa sırası → (dosya, dosyadaki 0 tabanlı sayfa)."""
    harita: list[tuple[str, int]] = []
    for ad in dosyalar:
        if ad.lower().endswith(".pdf"):
            with pymupdf.open(girdi_dir / ad) as doc:
                harita.extend((ad, i) for i in range(len(doc)))
        else:
            harita.append((ad, 0))
    return harita


def _sayfalardan_pdf(girdi_dir: Path, kaynaklar: list[tuple[str, int]], hedef: Path) -> None:
    """Kaynak sayfaları (yeniden sıkıştırmadan) tek bir PDF'e kopyala; önizleme bu dosyadan üretilir."""
    hedef.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as yeni:
        for ad, sayfa in kaynaklar:
            yol = girdi_dir / ad
            if ad.lower().endswith(".pdf"):
                with pymupdf.open(yol) as kaynak:
                    yeni.insert_pdf(kaynak, from_page=sayfa, to_page=sayfa)
            else:
                with pymupdf.open(yol) as resim:
                    rect = resim[0].rect
                    yeni.new_page(width=rect.width, height=rect.height).insert_image(rect, filename=str(yol))
        yeni.save(hedef)


class OkumaHazirDegil(Exception):
    """Okuması bitmemiş ya da başarısız olmuş oturumun sonuçları istendi (API'de 409)."""


def _el_yazisi_alan_sayisi(sozlesme) -> int:
    from prototip.birlesik.sozlesme_kirpici import sozlesme_alan_haritasi

    return sum(
        1
        for meta in sozlesme_alan_haritasi(sozlesme.geometri).values()
        if meta.get("soru_turu") in {"kisa_yazi", "acik_uclu"}
    )


class _SayacliMotor:
    """El yazısı motorunun her kırpım çağrısını sayar; motorun türü (ör. hibrit iki geçiş) korunur.

    Motoru sarmalamak `toplu_kirpim_oku` içindeki tür denetimini bozacağı için örnek düzeyinde
    `oku_kirpim` geçici olarak değiştirilir ve okuma bitince geri alınır.
    """

    def __init__(self, motor: MetinMotoru | None, sayac) -> None:
        self.motor = motor
        self.sayac = sayac
        self.takildi = False

    def __enter__(self) -> None:
        if self.motor is None:
            return
        asil = self.motor.oku_kirpim

        def sayan(*args, **kwargs):
            try:
                return asil(*args, **kwargs)
            finally:
                self.sayac()

        try:
            self.motor.oku_kirpim = sayan  # type: ignore[method-assign]
            self.takildi = True
        except (AttributeError, TypeError):
            # __slots__ kullanan bir motor: ilerleme alan düzeyinde gösterilemez, okuma etkilenmez.
            self.takildi = False

    def __exit__(self, *exc) -> None:
        if self.takildi:
            try:
                del self.motor.oku_kirpim  # type: ignore[union-attr]
            except AttributeError:
                pass


class OturumYoneticisi:
    """Her tarama oturumunu disk üzerinde izole tutar ve mevcut `prototip/` kodlarını çağırır."""

    def __init__(self, kok_dizin: str | Path | None = None):
        self.kok_dizin = Path(kok_dizin) if kok_dizin is not None else varsayilan_oturum_koku()
        self.kok_dizin.mkdir(parents=True, exist_ok=True)
        # Şablon Stüdyosu'nda kaydedilen formlar (#76), oturumların yanında ve yine depo dışında
        self.sablon_koku = self.kok_dizin.parent / "sablonlar"
        # Form Bas'ın baskı defteri; sunucu bağlar. Eksik nüshalar buradan hesaplanır (#103).
        self.baski_defteri = None
        self._kilit = threading.Lock()
        self._depolar: dict[str, IncelemeDeposu] = {}
        # Bu süreçte arka planda okunan oturumların anlık ilerlemesi (#106)
        self._ilerlemeler: dict[str, dict] = {}
        self._isler: dict[str, threading.Thread] = {}
        self._ilerleme_kilidi = threading.Lock()
        self._meta_kilidi = threading.Lock()

    def _sablon_tanimlari(self) -> list[dict]:
        """Depodaki hazır şablonlar ile Şablon Stüdyosu'nda kaydedilenler."""
        kayitlilar = [
            {
                "id": yol.parent.name,
                "ad": yol.parent.name,
                "aciklama": "Şablon Stüdyosu'nda kaydedilen form",
                "geometri": yol,
                "sablon_pdf": yol.parent / "sablon.pdf",
            }
            for yol in sorted(self.sablon_koku.glob("*/geometri.json"))
            if not yol.parent.name.startswith(".")
        ]
        return [*YERLESIK_SABLON_TANIMLARI, *kayitlilar]

    def yerlesik_sablonlar(self) -> list[dict]:
        """Depodaki ve stüdyoda kaydedilen `geometri.json` + boş şablon PDF çiftlerini listele."""
        sonuc: list[dict] = []
        for tanim in self._sablon_tanimlari():
            geom_yol: Path = tanim["geometri"]
            pdf_yol: Path = tanim["sablon_pdf"]
            if not geom_yol.is_file() or not pdf_yol.is_file():
                continue
            geom = json.loads(geom_yol.read_text(encoding="utf-8"))
            alan_sayisi = sum(
                len(geom.get(k, []))
                for k in ("ust_alanlar", "olcek_satirlari", "acik_uclu_alanlar", "alanlar")
            )
            sonuc.append({
                "id": tanim["id"],
                "ad": tanim["ad"],
                "aciklama": tanim["aciklama"],
                "sablon_surumu": geom.get("sablon_surumu", tanim["id"]),
                "toplam_sayfa": geom.get("toplam_sayfa"),
                "alan_sayisi": alan_sayisi,
                "nusha_kodlu": bool(geom.get("nusha_kodu")),
            })
        return sonuc

    def _sablonu_tani(self, girdi_yollari: list[Path], en_cok_sayfa: int = SABLON_TANIMA_SAYFASI) -> str:
        """Taramadaki ilk sayfaların optik kodundan hangi şablon olduğunu bul (#103).

        Optik kod şablon kodunu taşır; kullanıcıya şablon sorulmaz. Nüsha kodlu şablonlar önce
        denenir. İlk sayfalardan hiçbiri tanınmazsa anlaşılır bir hata verilir.
        """
        adaylar = []
        for tanim in self._sablon_tanimlari():
            if not Path(tanim["geometri"]).is_file() or not Path(tanim["sablon_pdf"]).is_file():
                continue
            try:
                s = sozlesme_okuyucu.sozlesme_yukle(tanim["geometri"], tanim["sablon_pdf"])
            except Exception:
                continue  # bozuk kayıtlı şablon tanımayı düşürmesin
            adaylar.append((nusha_kodu_sozlesmesini_dogrula(s.geometri) is None, tanim["id"], s))
        adaylar.sort(key=lambda a: a[0])  # nüsha kodlular önce
        yukleyiciler = sozlesme_okuyucu.sayfa_yukleyicileri([str(y) for y in girdi_yollari])
        for yukle in yukleyiciler[:en_cok_sayfa]:
            gri = yukle()
            for _kodsuz, sablon_id, s in adaylar:
                h = sozlesme_okuyucu.sayfa_hizala(gri, s)
                # Nüsha kodu okunamasa da optik kod tuttuysa şablon bellidir.
                if h.basarili or h.sayfa is not None:
                    return sablon_id
        raise ValueError(
            "Taramadaki form tanınmadı. Sayfaların dört köşe işareti ve üstteki kod şeridi "
            "taramada görünür olmalı."
        )

    def _baskidan_eksik_nushalar(self, sablon_id: str, okunan: set[int]) -> tuple[str | None, list[int]]:
        """Taranan nüshaların geldiği baskıları bul; o baskılarda olup taramada olmayanları döndür.

        Kullanıcı aralık girmez: Form Bas her baskıyı kaydeder (#105). Dönen aralık metni
        "1-100" ya da "1-100, 201-250" biçimindedir. Baskı kaydı yoksa (None, []).
        """
        if self.baski_defteri is None or not okunan:
            return None, []
        try:
            baskilar = self.baski_defteri.listele()
        except Exception:
            return None, []
        ilgili = [
            b for b in baskilar
            if b.get("sablon_id") == sablon_id and any(b["ilk_no"] <= n <= b["son_no"] for n in okunan)
        ]
        if not ilgili:
            return None, []
        ilgili.sort(key=lambda b: b["ilk_no"])
        beklenen: set[int] = set()
        for b in ilgili:
            beklenen.update(range(int(b["ilk_no"]), int(b["son_no"]) + 1))
        aralik = ", ".join(f"{b['ilk_no']}-{b['son_no']}" for b in ilgili)
        return aralik, sorted(beklenen - okunan)

    def _yerlesik_sablon_bul(self, sablon_id: str) -> dict:
        for tanim in self._sablon_tanimlari():
            if tanim["id"] == sablon_id:
                geom_yol: Path = tanim["geometri"]
                pdf_yol: Path = tanim["sablon_pdf"]
                if not geom_yol.is_file() or not pdf_yol.is_file():
                    raise FileNotFoundError(f"Yerleşik şablon dosyaları eksik: {sablon_id}")
                return tanim
        raise ValueError(f"Bilinmeyen yerleşik şablon: {sablon_id}")

    def _oturum_dizini(self, oturum_id: str) -> Path:
        temiz = _oturum_id_dogrula(oturum_id)
        dizin = self.kok_dizin / temiz
        if not (dizin / "oturum.json").is_file():
            raise FileNotFoundError(f"Oturum bulunamadı: {oturum_id}")
        return dizin

    def oturum_getir(self, oturum_id: str) -> dict:
        dizin = self._oturum_dizini(oturum_id)
        return self._durumu_isle(self._meta_oku(dizin / "oturum.json"))

    def _meta_oku(self, yol: Path) -> dict:
        # Okuma iş parçacığı aynı dosyayı yazarken okunmasın: Windows'ta açık dosyanın yerine
        # `os.replace` yapılamaz (PermissionError).
        with self._meta_kilidi:
            return json.loads(yol.read_text(encoding="utf-8"))

    def _durumu_isle(self, meta: dict) -> dict:
        """Diskteki kayda bu süreçteki anlık ilerlemeyi ekle; sahipsiz kalmış okumayı işaretle."""
        if meta.get("okuma_durumu") != OKUMA_SURUYOR:
            return meta
        with self._ilerleme_kilidi:
            ilerleme = self._ilerlemeler.get(meta.get("oturum_id"))
            ilerleme = dict(ilerleme) if ilerleme is not None else None
        if ilerleme is None:
            # Kayıt okunduktan hemen sonra iş bitmiş olabilir: okuma işi bitiş kaydını ilerleme
            # silinmeden önce yazar, bu yüzden diskteki güncel kayıt kesin sonucu verir (#115).
            guncel = self._meta_oku(self.kok_dizin / _oturum_id_dogrula(str(meta.get("oturum_id"))) / "oturum.json")
            if guncel.get("okuma_durumu") != OKUMA_SURUYOR:
                return guncel
            # Okuma bu süreçte başlatılmadı: sunucu okuma sırasında kapanmış ya da yeniden başlamış.
            return {
                **meta,
                "okuma_durumu": OKUMA_YARIDA,
                "okuma_hatasi": "Okuma sürerken sunucu kapandı; oturumu silip taramayı yeniden yükleyin.",
            }
        return {**meta, "ilerleme": ilerleme}

    def _meta_yaz(self, oturum_dir: Path, meta: dict) -> None:
        """`oturum.json`'u yarım dosya okunmayacak biçimde (geçici dosya + yer değiştirme) yaz."""
        gecici = oturum_dir / ".oturum.json.tmp"
        with self._meta_kilidi:
            gecici.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
            for deneme in range(20):
                try:
                    os.replace(gecici, oturum_dir / "oturum.json")
                    return
                except PermissionError:
                    # Windows: dosya başka bir süreçte (ör. virüs tarayıcı, yedekleme) kısa süre açık olabilir.
                    if deneme == 19:
                        raise
                    time.sleep(0.05)

    def okuma_durumu(self, oturum_id: str) -> dict:
        """Yükleme ekranının sorguladığı durum: okuma sürüyorsa ilerleme, bittiyse özet."""
        meta = self.oturum_getir(oturum_id)
        durum = meta.get("okuma_durumu", OKUMA_TAMAM)
        ozet = self.depo_getir(oturum_id).ozet() if durum == OKUMA_TAMAM else None
        return {"oturum": meta, "ozet": ozet}

    def oturumlari_listele(self) -> list[dict]:
        kayitlar: list[dict] = []
        for dosya in sorted(self.kok_dizin.glob("*/oturum.json"), reverse=True):
            try:
                meta = self._durumu_isle(self._meta_oku(dosya))
                meta_ozet = dict(meta)
                if meta.get("okuma_durumu", OKUMA_TAMAM) == OKUMA_TAMAM:
                    meta_ozet["ozet"] = self.depo_getir(meta["oturum_id"]).ozet()
                kayitlar.append(meta_ozet)
            except Exception:
                continue
        return kayitlar

    def depo_getir(self, oturum_id: str) -> IncelemeDeposu:
        temiz = _oturum_id_dogrula(oturum_id)
        with self._kilit:
            if temiz in self._depolar:
                return self._depolar[temiz]
            meta = self.oturum_getir(temiz)
            durum = meta.get("okuma_durumu", OKUMA_TAMAM)
            if durum == OKUMA_SURUYOR:
                raise OkumaHazirDegil("Okuma sürüyor; bittiğinde inceleme ve sonuçlar açılacak.")
            if durum != OKUMA_TAMAM:
                raise OkumaHazirDegil(meta.get("okuma_hatasi") or "Bu oturumun okuması tamamlanamadı.")
            dizin = self.kok_dizin / temiz
            geom_yol = dizin / meta["geometri_goreli_yolu"]
            depo = IncelemeDeposu(
                dizin / "cikti",
                geometri_yolu=geom_yol if geom_yol.is_file() else None,
            )
            self._depolar[temiz] = depo
            return depo

    def oturum_sil(self, oturum_id: str) -> None:
        oturum_dir = self._oturum_dizini(oturum_id)
        temiz = oturum_dir.name
        with self._ilerleme_kilidi:
            if temiz in self._isler and self._isler[temiz].is_alive():
                raise ValueError("Okuma sürerken oturum silinemez; okuma bitince yeniden deneyin.")
        with self._kilit:
            self._depolar.pop(temiz, None)
        shutil.rmtree(oturum_dir)

    def tek_kisi_olarak_yeniden_oku(self, oturum_id: str) -> dict:
        """Kullanıcı sayfaların tek kişiye ait olduğunu onayladı: aynı PDF'i doğrulanmış gruplamayla oku.

        Yalnız bu onay eksik olduğu için okunmamış oturumda çalışır; böyle bir oturumda alan kararı
        olamayacağı için yeni okuma başarıyla bitince eskisi silinir.
        """
        oturum = self.oturum_getir(oturum_id)
        if len(oturum_formlari(oturum)) > 1:
            raise ValueError(
                "Çok formlu oturumda sayfa onayı oturum yüklenirken verilir; "
                "taramayı 'Doğrulanmış' gruplamayla yeniden yükleyin."
            )
        if oturum.get("inceleme_gerekcesi") != "belirsiz_eslesme":
            raise ValueError("Bu oturumda eksik olan sayfa onayı değil; yeniden okuma sonucu değiştirmez.")
        dizin = self._oturum_dizini(oturum_id)
        ozel = oturum["sablon_id"] == "ozel"
        sonuc = self.oturum_olustur_ve_oku(
            pdf_adi=oturum["girdi_dosyasi"],
            pdf_bayt=(dizin / "girdi" / oturum["girdi_dosyasi"]).read_bytes(),
            form_id=oturum["form_id"],
            sayfa_gruplamasi="doğrulanmış",
            yerlesik_sablon=None if ozel else oturum["sablon_id"],
            geometri_bayt=(dizin / "sablon" / "geometri.json").read_bytes() if ozel else None,
            sablon_pdf_bayt=(dizin / "sablon" / "bos.pdf").read_bytes() if ozel else None,
            el_yazisi_motoru=oturum.get("el_yazisi_motoru"),
            el_yazisi_model=oturum.get("el_yazisi_model"),
            el_yazisi_acik_model=oturum.get("el_yazisi_acik_model"),
            el_yazisi_son_duzeltme=bool(oturum.get("el_yazisi_son_duzeltme")),
        )
        self.oturum_sil(oturum_id)
        return sonuc

    def oturum_olustur_ve_oku(
        self,
        pdf_adi: str | None = None,
        pdf_bayt: bytes | None = None,
        form_id: str = "FORM-0001",
        sayfa_gruplamasi: str | None = None,
        yerlesik_sablon: str | None = OTOMATIK_SABLON,
        geometri_bayt: bytes | None = None,
        sablon_pdf_bayt: bytes | None = None,
        el_yazisi_motoru: str | None = None,
        el_yazisi_model: str | None = None,
        el_yazisi_acik_model: str | None = None,
        el_yazisi_son_duzeltme: bool = False,
        motor_nesnesi: MetinMotoru | None = None,
        arka_planda: bool = False,
        girdiler: list[tuple[str, bytes]] | None = None,
        beklenen_nusha_araligi: str | None = None,
    ) -> dict:
        """Yüklenen taranmış PDF'i sözleşme akışından geçirip inceleme deposunu hazırla.

        Girdi ve şablon her durumda hemen doğrulanır; hatalı yükleme oturum bırakmadan `ValueError`
        verir. `arka_planda=True` ise okuma ayrı bir iş parçacığında sürer ve oturum
        `okuma_durumu="okunuyor"` ile hemen döner; ilerleme `okuma_durumu()` ile izlenir (#106).

        `girdiler` birden çok `(dosya adı, bayt)` alır; her dosya ayrı bir form olarak okunur ve form
        kimliği dosya adından türetilir. Tek dosyada `form_id` kullanılır.
        """
        if girdiler is None:
            girdiler = [(pdf_adi or "tarama.pdf", pdf_bayt or b"")]
        if not girdiler:
            raise ValueError("En az bir taranmış PDF dosyası yüklenmelidir.")
        if len(girdiler) > EN_COK_GIRDI:
            raise ValueError(f"Bir oturumda en çok {EN_COK_GIRDI} dosya okunabilir.")
        for ad, bayt in girdiler:
            if not bayt:
                raise ValueError(f"Taranmış PDF dosyası boş olamaz: {ad}")
        beklenen_nushalar = nusha_araligi_coz(beklenen_nusha_araligi)

        temiz_motor = (el_yazisi_motoru or "").strip().lower()
        temiz_model = (el_yazisi_model or "").strip() or None
        temiz_acik_model = (el_yazisi_acik_model or "").strip() or None
        son_duzeltme_bayrak = bool(el_yazisi_son_duzeltme)
        motor_notu: str | None = None

        if motor_nesnesi is not None:
            aktif_motor: MetinMotoru | None = motor_nesnesi
            kayit_motoru = temiz_motor if temiz_motor in EL_YAZISI_MOTORLARI else "kapali"
        elif not temiz_motor or temiz_motor == "kapali":
            aktif_motor = None
            kayit_motoru = "kapali"
        else:
            if temiz_motor not in EL_YAZISI_MOTORLARI:
                raise ValueError(f"Desteklenmeyen el yazısı motoru: {el_yazisi_motoru!r}")
            if temiz_motor in OLLAMA_MOTORLARI and not _ollama_erisilebilir():
                # Varsayılan hibrit; Ollama kapalıysa okuma düşmesin, el yazısı kırpılıp incelemeye gitsin.
                motor_notu = "Yerel Ollama kapalı olduğu için el yazısı motorsuz okundu; alanlar incelemeye düştü."
                temiz_motor, temiz_model, temiz_acik_model, son_duzeltme_bayrak = "kirpma", None, None, False
            aktif_motor = motor_olustur(
                temiz_motor,
                model=temiz_model,
                acik_model=temiz_acik_model,
                son_duzeltme=son_duzeltme_bayrak,
            )
            kayit_motoru = temiz_motor

        tek_form = len(girdiler) == 1
        dosya_adlari: set[str] = set()
        form_adlari: set[str] = set()
        formlar: list[dict] = []
        for ad, _bayt in girdiler:
            guvenli = _benzersiz(_guvenli_dosya_adi(ad, "tarama.pdf"), dosya_adlari)
            if tek_form:
                fid = (form_id or "").strip() or "FORM-0001"
            else:
                fid = _benzersiz(_guvenli_dosya_adi(Path(guvenli).stem, "FORM"), form_adlari)
            formlar.append({
                "form_id": fid,
                "girdi_dosyasi": guvenli,
                "okuma_durumu": "bekliyor",
                "birlesik_form_sayisi": 0,
                "inceleme_gerekcesi": None,
                "sayfa_sira_hatasi": False,
                "eksik_sayfalar": [],
                "notlar": [],
            })
        with PDF_KILIDI:
            for (ad, bayt), form in zip(girdiler, formlar):
                if form["girdi_dosyasi"].lower().endswith(".pdf"):
                    try:
                        with pymupdf.open(stream=bayt, filetype="pdf") as pdf_doc:
                            if len(pdf_doc) == 0:
                                raise ValueError(f"Taranmış PDF dosyasında sayfa bulunamadı: {ad}")
                    except ValueError:
                        raise
                    except Exception as exc:
                        raise ValueError(f"PDF açılamadı ({ad}): {exc}") from exc
            if sablon_pdf_bayt is not None:
                if not sablon_pdf_bayt:
                    raise ValueError("Boş şablon PDF dosyası boş olamaz.")
                with pymupdf.open(stream=sablon_pdf_bayt, filetype="pdf") as sablon_doc:
                    if len(sablon_doc) == 0:
                        raise ValueError("Boş şablon PDF dosyasında sayfa bulunamadı.")

        zaman = datetime.now(timezone.utc)
        oturum_id = f"{zaman.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
        oturum_dir = self.kok_dizin / oturum_id
        girdi_dir = oturum_dir / "girdi"
        sablon_dir = oturum_dir / "sablon"
        cikti_dir = oturum_dir / "cikti"
        kirpim_dir = oturum_dir / "kirpimlar"

        try:
            for d in (girdi_dir, sablon_dir, cikti_dir, kirpim_dir):
                d.mkdir(parents=True, exist_ok=True)

            for (_ad, bayt), form in zip(girdiler, formlar):
                (girdi_dir / form["girdi_dosyasi"]).write_bytes(bayt)

            geom_yol = sablon_dir / "geometri.json"
            bos_pdf_yol = sablon_dir / "bos.pdf"

            if geometri_bayt is not None or sablon_pdf_bayt is not None:
                if not geometri_bayt or not sablon_pdf_bayt:
                    raise ValueError("Özel şablon için hem geometri.json hem boş sablon.pdf yüklenmelidir.")
                # Geçerli JSON olduğunu doğrula
                json.loads(geometri_bayt.decode("utf-8"))
                geom_yol.write_bytes(geometri_bayt)
                bos_pdf_yol.write_bytes(sablon_pdf_bayt)
                sablon_etiket = "ozel"
            else:
                secilen = (yerlesik_sablon or "").strip()
                if secilen in ("", OTOMATIK_SABLON):
                    with PDF_KILIDI:
                        secilen = self._sablonu_tani([girdi_dir / f["girdi_dosyasi"] for f in formlar])
                tanim = self._yerlesik_sablon_bul(secilen)
                geom_yol.write_bytes(Path(tanim["geometri"]).read_bytes())
                bos_pdf_yol.write_bytes(Path(tanim["sablon_pdf"]).read_bytes())
                sablon_etiket = tanim["id"]

            temiz_gruplama = sayfa_gruplamasi.strip() if isinstance(sayfa_gruplamasi, str) else sayfa_gruplamasi
            if temiz_gruplama == "":
                temiz_gruplama = None

            with PDF_KILIDI:
                sozlesme = sozlesme_okuyucu.sozlesme_yukle(geom_yol, bos_pdf_yol)
            # Nüsha kodlu (aday-v2) şablonda sayfalar dosyaya değil nüsha numarasına göre formlara ayrılır (#106).
            nusha_modu = nusha_kodu_sozlesmesini_dogrula(sozlesme.geometri) is not None
            girdi_dosyalari = [f["girdi_dosyasi"] for f in formlar]
            if nusha_modu:
                formlar = []
                temiz_gruplama = "doğrulanmış"  # sayfalar nüsha numarasıyla eşleşir
            elif beklenen_nushalar is not None:
                raise ValueError("Beklenen nüsha aralığı yalnız nüsha kodlu (aday-v2) şablonlarda kullanılabilir.")

            meta = {
                "oturum_id": oturum_id,
                "olusturma_zamani_utc": zaman.isoformat(),
                "form_id": formlar[0]["form_id"] if formlar else "Nüsha kodlu tarama",
                "form_sayisi": len(formlar),
                "formlar": formlar,
                "nusha_modu": nusha_modu,
                "girdi_dosyalari": girdi_dosyalari,
                "sablon_id": sablon_etiket,
                "sablon_surumu": sozlesme.geometri.get("sablon_surumu"),
                "motor": None,
                "el_yazisi_motoru": kayit_motoru,
                "el_yazisi_motor_notu": motor_notu,
                "el_yazisi_model": temiz_model,
                "el_yazisi_acik_model": temiz_acik_model,
                "el_yazisi_son_duzeltme": son_duzeltme_bayrak,
                "girdi_dosyasi": girdi_dosyalari[0],
                "sayfa_gruplamasi": temiz_gruplama,
                "birlesik_form_sayisi": 0,
                "inceleme_gerekcesi": None,
                "sayfa_sira_hatasi": False,
                "eksik_sayfalar": [],
                "notlar": [],
                "geometri_goreli_yolu": "sablon/geometri.json",
                "okuma_durumu": OKUMA_SURUYOR,
            }
        except Exception:
            shutil.rmtree(oturum_dir, ignore_errors=True)
            raise

        try:
            el_yazisi_toplam = _el_yazisi_alan_sayisi(sozlesme) if aktif_motor is not None else 0
        except Exception:
            el_yazisi_toplam = 0  # yalnızca ilerleme göstergesi için; okuma etkilenmez
        with self._ilerleme_kilidi:
            self._ilerlemeler[oturum_id] = {
                "asama": "hizalama",
                "el_yazisi_tamamlanan": 0,
                "el_yazisi_toplam": el_yazisi_toplam,
                "form_tamamlanan": 0,
                "form_toplam": len(formlar),
                "form_id": formlar[0]["form_id"] if formlar else None,
                "baslangic_utc": zaman.isoformat(),
            }
        self._meta_yaz(oturum_dir, meta)

        def ilerlet(**degisiklik) -> None:
            with self._ilerleme_kilidi:
                kayit = self._ilerlemeler.get(oturum_id)
                if kayit is not None:
                    kayit.update(degisiklik)

        def alan_okundu() -> None:
            with self._ilerleme_kilidi:
                kayit = self._ilerlemeler.get(oturum_id)
                if kayit is not None:
                    kayit["asama"] = "el_yazisi"
                    kayit["el_yazisi_tamamlanan"] += 1

        def nusha_ile_oku() -> list[dict]:
            """Tüm sayfaları nüsha numarasına göre formlara ayır (`toplu_oku`) ve her formu Katman A'ya çevir."""
            with PDF_KILIDI:
                goruntuler = sozlesme_okuyucu.girdi_goruntuleri([girdi_dir / ad for ad in girdi_dosyalari])
                kaynak_harita = _kaynak_sayfa_haritasi(girdi_dir, girdi_dosyalari)
            toplu = sozlesme_okuyucu.toplu_oku(
                goruntuler,
                sozlesme,
                beklenen_aralik=beklenen_nushalar,
                hizali_sayfalari_ekle=True,
            )
            del goruntuler
            okunacaklar: list[tuple[dict, dict]] = []  # (oturum formu, okuma sonucu)
            adlar: set[str] = set()
            for f in toplu["formlar"]:
                fid = _benzersiz(_guvenli_dosya_adi(str(f["form_id"]), "NUSHA"), adlar)
                okunacaklar.append(({
                    "form_id": fid,
                    "tur": "nusha",
                    "nusha_no": f.get("nusha_no"),
                    "kaynak_sayfalar": f.get("kaynak_sayfalar", []),
                }, f))
            for e in toplu["eslesmeyen_sayfalar"]:
                k = int(e["kaynak_sayfa"])
                fid = _benzersiz(f"ESLESMEYEN-{k:03d}", adlar)
                okunacaklar.append(({
                    "form_id": fid,
                    "tur": "eslesmeyen_sayfa",
                    "nusha_no": None,
                    "kaynak_sayfalar": [k],
                }, {
                    "birlesik_form_sayisi": 0,
                    "inceleme_gerekcesi": e.get("gerekce") or "nusha_kodu_okunamadi",
                    "notlar": list(e.get("notlar", [])),
                }))
            ozet = toplu.get("ozet", {})
            beklenen_aralik_metni = (beklenen_nusha_araligi or "").strip() or None
            eksikler = ozet.get("eksik_nushalar", [])
            aralik_kaynagi = "elle" if beklenen_aralik_metni else None
            if beklenen_nushalar is None:
                # Aralık sorulmaz; taranan nüshaların basıldığı baskılardan çıkarılır (#103).
                okunan = {int(f["nusha_no"]) for f in toplu["formlar"] if f.get("nusha_no") is not None}
                baski_araligi, baski_eksikleri = self._baskidan_eksik_nushalar(sablon_etiket, okunan)
                if baski_araligi:
                    beklenen_aralik_metni, eksikler, aralik_kaynagi = baski_araligi, baski_eksikleri, "baski_kaydi"
            meta["nusha_ozeti"] = {
                "beklenen_aralik": beklenen_aralik_metni,
                "aralik_kaynagi": aralik_kaynagi,
                "eksik_nushalar": eksikler,
                "aralik_disi": ozet.get("aralik_disi", []),
                "tekrarlanan_nushalar": ozet.get("tekrarlanan_nushalar", []),
                "eslesmeyen_sayfalar": [
                    {
                        "kaynak_sayfa": int(e["kaynak_sayfa"]),
                        "dosya": kaynak_harita[int(e["kaynak_sayfa"]) - 1][0],
                        "dosya_sayfasi": kaynak_harita[int(e["kaynak_sayfa"]) - 1][1] + 1,
                        "gerekce": e.get("gerekce"),
                    }
                    for e in toplu["eslesmeyen_sayfalar"]
                ],
            }
            if not okunacaklar:
                raise ValueError("Taramada okunabilir sayfa bulunamadı.")
            ilerlet(form_toplam=len(okunacaklar), form_tamamlanan=0)

            sonuclar: list[dict] = []
            with _SayacliMotor(aktif_motor, alan_okundu):
                for sira, (form, okuma) in enumerate(okunacaklar):
                    ilerlet(asama="hizalama", form_id=form["form_id"], el_yazisi_tamamlanan=0)
                    # Formun sayfaları ayrı bir PDF'e kopyalanır: önizleme ve kaynak bağlantısı içindir.
                    form["girdi_dosyasi"] = f"formlar/{form['form_id']}.pdf"
                    with PDF_KILIDI:
                        _sayfalardan_pdf(
                            girdi_dir,
                            [kaynak_harita[k - 1] for k in form["kaynak_sayfalar"]],
                            girdi_dir / form["girdi_dosyasi"],
                        )
                    try:
                        form_sonucu = sozlesme_form_oku(
                            girdi_dir / form["girdi_dosyasi"],
                            sozlesme,
                            form_id=form["form_id"],
                            kirpim_klasoru=kirpim_dir,
                            motor=aktif_motor,
                            pdf_kilidi=PDF_KILIDI,
                            okuma_sonucu=okuma,
                        )
                    except Exception as exc:
                        # Bir nüshadaki hata diğer nüshaları düşürmez (#118).
                        form.update(okuma_durumu=OKUMA_HATA, okuma_hatasi=f"{type(exc).__name__}: {exc}")
                        formlar.append(form)
                        ilerlet(form_tamamlanan=sira + 1)
                        continue
                    finally:
                        okuma.pop("hizali_sayfalar", None)  # 200 formda bellek birikmesin
                    sonuclar.append(form_sonucu)
                    form.update(
                        okuma_durumu=OKUMA_TAMAM,
                        birlesik_form_sayisi=form_sonucu.get("birlesik_form_sayisi", 0),
                        inceleme_gerekcesi=form_sonucu.get("inceleme_gerekcesi"),
                        sayfa_sira_hatasi=bool(form_sonucu.get("sayfa_sira_hatasi")),
                        eksik_sayfalar=form_sonucu.get("eksik_sayfalar", []),
                        notlar=form_sonucu.get("notlar", []),
                    )
                    formlar.append(form)
                    ilerlet(form_tamamlanan=sira + 1)
            return sonuclar

        def dosyalarla_oku() -> list[dict]:
            """Her yüklenen dosyayı ayrı bir form olarak oku (nüsha kodsuz şablonlar)."""
            sonuclar: list[dict] = []
            with _SayacliMotor(aktif_motor, alan_okundu):
                for sira, form in enumerate(formlar):
                    ilerlet(asama="hizalama", form_id=form["form_id"], el_yazisi_tamamlanan=0)
                    try:
                        form_sonucu = sozlesme_form_oku(
                            girdi_dir / form["girdi_dosyasi"],
                            sozlesme,
                            form_id=form["form_id"],
                            sayfa_gruplamasi=temiz_gruplama,
                            kirpim_klasoru=kirpim_dir,
                            motor=aktif_motor,
                            pdf_kilidi=PDF_KILIDI,
                        )
                    except Exception as exc:
                        if tek_form:
                            raise
                        # Bir formdaki hata önceki ve sonraki formların işini düşürmez (#118);
                        # form hatayla işaretlenir, kuyruğa ve dışa aktarıma girmez.
                        form.update(okuma_durumu=OKUMA_HATA, okuma_hatasi=f"{type(exc).__name__}: {exc}")
                        ilerlet(form_tamamlanan=sira + 1)
                        continue
                    sonuclar.append(form_sonucu)
                    form.update(
                        okuma_durumu=OKUMA_TAMAM,
                        birlesik_form_sayisi=form_sonucu.get("birlesik_form_sayisi", 0),
                        inceleme_gerekcesi=form_sonucu.get("inceleme_gerekcesi"),
                        sayfa_sira_hatasi=bool(form_sonucu.get("sayfa_sira_hatasi")),
                        eksik_sayfalar=form_sonucu.get("eksik_sayfalar", []),
                        notlar=form_sonucu.get("notlar", []),
                    )
                    ilerlet(form_tamamlanan=sira + 1)
            return sonuclar

        def oku() -> dict:
            try:
                if nusha_modu:
                    sonuclar = nusha_ile_oku()
                else:
                    sonuclar = dosyalarla_oku()
                if not sonuclar:
                    hatalar = "; ".join(f"{f['form_id']}: {f.get('okuma_hatasi')}" for f in formlar)
                    raise RuntimeError(f"Hiçbir form okunamadı ({hatalar})")
                ilerlet(asama="kaydetme")
                disa_aktar(sonuclar, str(cikti_dir))
                tek = len(formlar) == 1
                ilk = sonuclar[0]
                meta.update(
                    form_id=formlar[0]["form_id"],
                    form_sayisi=len(formlar),
                    sablon_surumu=ilk.get("sablon_surumu"),
                    motor=ilk.get("motor"),
                    birlesik_form_sayisi=sum(f.get("birlesik_form_sayisi", 0) for f in sonuclar),
                    # Çok formlu oturumda form gerekçeleri `formlar` içindedir; üst alanlar tek form içindir.
                    inceleme_gerekcesi=ilk.get("inceleme_gerekcesi") if tek else None,
                    sayfa_sira_hatasi=any(bool(f.get("sayfa_sira_hatasi")) for f in sonuclar),
                    eksik_sayfalar=ilk.get("eksik_sayfalar", []) if tek else [],
                    notlar=ilk.get("notlar", []) if tek else [
                        f"{f['form_id']}: {n}" for f in sonuclar for n in f.get("notlar", [])
                    ],
                    hatali_form_sayisi=sum(1 for f in formlar if f["okuma_durumu"] == OKUMA_HATA),
                    okuma_durumu=OKUMA_TAMAM,
                    okuma_bitis_utc=datetime.now(timezone.utc).isoformat(),
                )
                self._meta_yaz(oturum_dir, meta)
                return {"oturum": meta, "ozet": self.depo_getir(oturum_id).ozet()}
            except Exception as exc:
                if not arka_planda:
                    shutil.rmtree(oturum_dir, ignore_errors=True)
                    raise
                # Arka plandaki okuma hatası oturumda kalır; yükleme ekranı mesajı gösterir, kullanıcı siler.
                meta.update(
                    okuma_durumu=OKUMA_HATA,
                    okuma_hatasi=f"Okuma tamamlanamadı: {exc}",
                    okuma_bitis_utc=datetime.now(timezone.utc).isoformat(),
                )
                self._meta_yaz(oturum_dir, meta)
                return {"oturum": meta, "ozet": None}
            finally:
                with self._ilerleme_kilidi:
                    self._ilerlemeler.pop(oturum_id, None)
                    self._isler.pop(oturum_id, None)

        if not arka_planda:
            return oku()
        is_parcacigi = threading.Thread(target=oku, name=f"okuma-{oturum_id}", daemon=True)
        with self._ilerleme_kilidi:
            self._isler[oturum_id] = is_parcacigi
        is_parcacigi.start()
        # Okuma bu satıra gelmeden bitmiş olabilir; o zaman özet de dönmeli ki arayüz
        # bekleyen alanları görüp İnceleme'yi açsın (durum sorgusu yalnız "okunuyor"u izler).
        return self.okuma_durumu(oturum_id)

    def okumayi_bekle(self, oturum_id: str, zaman_asimi: float | None = None) -> None:
        """Arka plandaki okumanın bitmesini bekle (testler ve kapanış için)."""
        with self._ilerleme_kilidi:
            is_parcacigi = self._isler.get(oturum_id)
        if is_parcacigi is not None:
            is_parcacigi.join(zaman_asimi)

    def kirpim_yolu_coz(self, oturum_id: str, yol: str) -> Path:
        """Yalnızca oturumun `kirpimlar/` klasörü içindeki mevcut PNG yolunu çöz."""
        oturum_dir = self._oturum_dizini(oturum_id)
        kirpim_koku = (oturum_dir / "kirpimlar").resolve()
        if not yol:
            raise ValueError("Kırpım yolu belirtilmedi.")
        aday = Path(yol)
        # macOS/Linux ve Windows yolları her iki sistemde de mutlak sayılır ("/…", "C:\\…", "\\\\sunucu").
        mutlak = aday.is_absolute() or bool(re.match(r"^([A-Za-z]:)?[\\/]", yol))
        hedef = aday.resolve() if mutlak else (kirpim_koku / aday).resolve()
        if not hedef.is_relative_to(kirpim_koku):
            # Kayıtlarda tam yol tutulur. Oturum klasörü taşınmış ya da başka bilgisayardan
            # (Windows yolu) gelmişse dosya bu oturumun kırpım klasöründe adıyla aranır.
            # Yalnız bu klasördeki dosyalar verilir; göreli "../" kaçışları yine reddedilir.
            ad = re.split(r"[\\/]", yol)[-1]
            yedek = (kirpim_koku / ad).resolve() if mutlak and ad else None
            if yedek is None or yedek.parent != kirpim_koku or not yedek.is_file():
                raise PermissionError("Oturum kırpım klasörü dışındaki dosyalara erişim yasak.")
            hedef = yedek
        if not hedef.is_file():
            raise FileNotFoundError(f"Kırpım dosyası bulunamadı: {yol}")
        return hedef

    def sonuclari_getir(self, oturum_id: str) -> dict:
        oturum = self.oturum_getir(oturum_id)
        oturum_dir = self._oturum_dizini(oturum_id)
        depo = self.depo_getir(oturum_id)
        katman_b_yol = oturum_dir / "cikti" / "katman_b.csv"
        sutunlar: list[str] = []
        satirlar: list[dict] = []
        if katman_b_yol.is_file():
            with open(katman_b_yol, encoding="utf-8-sig", newline="") as f:
                okuyucu_csv = csv.DictReader(f)
                sutunlar = list(okuyucu_csv.fieldnames or [])
                satirlar = [dict(r) for r in okuyucu_csv]
        tablo_sutunlari, tablo_satirlari = sonuc_tablosu(sutunlar, satirlar, self._soru_sozlugu(oturum_dir))
        # Form bazlı özet (#106): Katman A satırları form kimliğine göre sayılır.
        sayac: dict[str, dict] = {}
        # Tabloda boş hücre iki anlama gelir: kesinleşmemiş (incelemede) ya da gerçekten boş.
        # Özet grafikleri ikisini ayırsın diye bekleyen alanlar form başına verilir.
        bekleyen_alanlar: dict[str, list[str]] = {}
        for satir in depo.satirlar:
            kayit = sayac.setdefault(satir.get("form_id"), {"toplam": 0, "kabul": 0, "bekleyen": 0})
            kayit["toplam"] += 1
            if satir.get("inceleme_karari") in KABUL_KARARLARI:
                kayit["kabul"] += 1
            else:
                kayit["bekleyen"] += 1
                bekleyen_alanlar.setdefault(satir.get("form_id"), []).append(satir.get("alan_kodu"))
        form_ozetleri = [
            {
                "form_id": form["form_id"],
                "tur": form.get("tur", "dosya"),
                "nusha_no": form.get("nusha_no"),
                "girdi_dosyasi": form.get("girdi_dosyasi"),
                "birlesik_form_sayisi": form.get("birlesik_form_sayisi", 0),
                "inceleme_gerekcesi": form.get("inceleme_gerekcesi"),
                "okuma_durumu": form.get("okuma_durumu", OKUMA_TAMAM),
                "okuma_hatasi": form.get("okuma_hatasi"),
                **sayac.get(form["form_id"], {"toplam": 0, "kabul": 0, "bekleyen": 0}),
            }
            for form in oturum_formlari(oturum)
        ]
        return {
            "oturum": oturum,
            "ozet": depo.ozet(),
            "form_ozetleri": form_ozetleri,
            "bekleyen_alanlar": bekleyen_alanlar,
            "katman_b_sutunlari": sutunlar,
            "katman_b_satirlari": satirlar,
            # Ekran için soru adlı tablo (#103): teknik sütunlar yok, kodlar yerine "Soru 1", "Cinsiyet".
            "tablo_sutunlari": tablo_sutunlari,
            "tablo_satirlari": tablo_satirlari,
            "dosyalar": [
                ad for ad in INDIRILEBILIR_DOSYALAR if (oturum_dir / "cikti" / ad).is_file()
            ],
        }

    def _soru_sozlugu(self, oturum_dir: Path) -> dict[str, dict]:
        try:
            return soru_sozlugu(json.loads((oturum_dir / "sablon" / "geometri.json").read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return {}  # şablon okunamazsa sütunlar kodlarıyla gösterilir

    def sonuc_excel(self, oturum_id: str) -> bytes:
        """Kesinleşen yanıtlar ve soru sözlüğüyle .xlsx (#103)."""
        veri = self.sonuclari_getir(oturum_id)
        return sonuc_excel(
            veri["tablo_sutunlari"], veri["tablo_satirlari"], self._soru_sozlugu(self._oturum_dizini(oturum_id))
        )

    def indirilebilir_dosya_yolu(self, oturum_id: str, dosya_adi: str) -> tuple[Path, str]:
        if dosya_adi not in INDIRILEBILIR_DOSYALAR:
            raise ValueError(f"İzin verilmeyen indirme dosyası: {dosya_adi}")
        oturum_dir = self._oturum_dizini(oturum_id)
        yol = (oturum_dir / "cikti" / dosya_adi).resolve()
        if not yol.is_file():
            raise FileNotFoundError(f"Dosya bulunamadı: {dosya_adi}")
        return yol, INDIRILEBILIR_DOSYALAR[dosya_adi]

    def indirilecek_icerik(self, oturum_id: str, dosya_adi: str) -> tuple[bytes, str]:
        """İndirilen çıktı; kararı verenin bilgisayar hesabı çıkarılmış olarak (#137)."""
        yol, media_type = self.indirilebilir_dosya_yolu(oturum_id, dosya_adi)
        return kisisel_sutunsuz(yol.read_bytes(), dosya_adi), media_type
