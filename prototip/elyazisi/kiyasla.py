"""Gerçek ve sentetik taramalarda yerel el yazısı okuma motorlarını kıyaslar (#74, #3, #4).

Kullanım:
    python -m prototip.elyazisi.kiyasla --hedef hepsi --motor kirpma --motor ollama:qwen3.5:4b

`--klasor <yol>` ile `beklenen.json` taşıyan herhangi bir tarama klasörü (ör. yeni ölçüm kümesi) kod
değiştirmeden ölçülür; biçim için `docs/arastirma/el-yazisi-olcum-kumesi.md`.
`--uygulama-sozlugu` ile uygulamanın kısa alan sözlüğü ölçüme dahil edilir (#160).

`--kaydet` ile her alanın model çıktısı (ham ve öneri metni) ve ölçüm ortamı (Ollama sürümü,
model SHA-256 özetleri, commit) `docs/arastirma/olcum-ciktilari/` altına JSON olarak yazılır.
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import cv2

from prototip.olcek import hizalama, sablon_hazirla
from prototip.olcek import okuyucu as olcek_okuyucu
from prototip.sozlesme import okuyucu as sozlesme_okuyucu
from prototip.yerel_ag import yerel_ac

from . import okuyucu
from .kirpici import ACIK_ALAN_KODLARI, UST_ALAN_KODLARI
from .motor import HibritMetinMotoru, MetinMotoru, OllamaMotoru, SadeceKirpmaMotoru, TesseractMotoru, VLM_MAX_KENAR
from .sozluk import varsayilan_sozlukler

KOK = Path(__file__).resolve().parents[2]
VARSAYILAN_PILOT = KOK / "docs" / "arastirma" / "pilot-ornekleri"
METIN_KODLARI = tuple(UST_ALAN_KODLARI) + tuple(ACIK_ALAN_KODLARI)
VARSAYILAN_CIKTI_KLASORU = KOK / "docs" / "arastirma" / "olcum-ciktilari"
ADAY_FORM_KLASORU = VARSAYILAN_PILOT / "aday-form"
# `beklenen.json` içindeki `sablon_surumu` → (geometri, boş baskı)
SABLONLAR = {
    "aday-v1": ("aday-form-geometri.json", "aday-form-bos.pdf"),
    "aday-v2": ("aday-form-v2-geometri.json", "aday-form-v2-bos.pdf"),
}


def klasor_hazirla(klasor: Path) -> dict:
    """`beklenen.json` taşıyan bir tarama klasörünü ölçüme hazırla.

    Beklenen biçim: `sablon_surumu`, `dosyalar` (form adı → PDF) ve `referans_formlar`
    (form adı → alan kodu → `{"durum", "deger"}`; kısa alanlarda isteğe bağlı `norm`).
    El yazısı alanları şablonun geometrisinden alınır; v2'de işaretlemeye taşınan
    Cinsiyet bu yüzden ölçüme girmez.
    """
    bek = json.loads((klasor / "beklenen.json").read_text(encoding="utf-8"))
    surum = bek.get("sablon_surumu")
    if surum not in SABLONLAR:
        raise ValueError(f"{klasor}: desteklenmeyen sablon_surumu {surum!r} (beklenen: {', '.join(SABLONLAR)})")
    geometri_adi, bos_adi = SABLONLAR[surum]
    sozlesme = sozlesme_okuyucu.sozlesme_yukle(ADAY_FORM_KLASORU / geometri_adi, ADAY_FORM_KLASORU / bos_adi)
    kisa: list[str] = []
    acik: list[str] = []
    geo = sozlesme.geometri
    for alan in [*geo.get("ust_alanlar", []), *geo.get("acik_uclu_alanlar", []), *geo.get("alanlar", [])]:
        if alan.get("soru_turu") == "kisa_yazi":
            kisa.append(alan["alan_kodu"])
        elif alan.get("soru_turu") == "acik_uclu":
            acik.append(alan["alan_kodu"])
    kisa, acik = list(dict.fromkeys(kisa)), list(dict.fromkeys(acik))
    eksik = [ad for ad in bek["dosyalar"] if ad not in bek["referans_formlar"]]
    if eksik:
        raise ValueError(f"{klasor}: cevap anahtarı olmayan formlar: {', '.join(eksik)}")
    formlar = [(klasor / dosya, bek["referans_formlar"][ad], ad) for ad, dosya in bek["dosyalar"].items()]
    return {"ad": klasor.name, "sozlesme": sozlesme, "formlar": formlar, "kisa": tuple(kisa), "acik": tuple(acik)}


def _ollama_json(url: str, yol: str) -> dict | None:
    try:
        with yerel_ac(url.rstrip("/") + yol, timeout=3) as yanit:
            return json.loads(yanit.read().decode("utf-8"))
    except Exception:
        return None


def ortam_bilgisi(motor_specleri: list[str], ollama_url: str = "http://127.0.0.1:11434") -> dict:
    """Ölçümün tekrar üretilebilmesi için ortamı kaydeder: platform, commit, Ollama sürümü ve model özetleri."""
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(KOK), capture_output=True, text=True, timeout=5
        ).stdout.strip() or None
    except Exception:
        commit = None
    bilgi: dict = {
        "tarih_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "commit": commit,
        "motorlar": list(motor_specleri),
        "ollama_surumu": None,
        "modeller": {},
    }
    if any("ollama:" in spec for spec in motor_specleri):
        surum = _ollama_json(ollama_url, "/api/version")
        bilgi["ollama_surumu"] = surum.get("version") if surum else None
        etiketler = _ollama_json(ollama_url, "/api/tags") or {}
        for m in etiketler.get("models", []):
            ad = m.get("name") or m.get("model")
            if ad and any(ad in spec for spec in motor_specleri):
                bilgi["modeller"][ad] = {"sha256": m.get("digest"), "bayt": m.get("size")}
    return bilgi


def cikti_kaydet(sonuclar: list[dict], ortam: dict, hedef: str, klasor: Path = VARSAYILAN_CIKTI_KLASORU) -> Path:
    """Ölçüm sonucunu ve alan bazlı model çıktılarını tarihli bir JSON dosyasına yazar."""
    klasor.mkdir(parents=True, exist_ok=True)
    zaman = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    yol = klasor / f"{zaman}-{hedef}.json"
    yol.write_text(
        json.dumps({"ortam": ortam, "sonuclar": sonuclar}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return yol


def motor_olustur(
    spec: str,
    ollama_url: str = "http://127.0.0.1:11434",
    dil: str = "tur",
    on_isle: bool = True,
    alan_baglami: bool = True,
    son_duzeltme: bool = False,
    duzeltme_model: str | None = None,
    kisa_kenar_px: int = 0,
) -> MetinMotoru:
    if spec == "kirpma":
        return SadeceKirpmaMotoru()
    if spec == "tesseract":
        return TesseractMotoru(dil=dil)
    if spec.startswith("hibrit:"):
        govde = spec.split(":", 1)[1].strip()
        if "+" not in govde:
            raise ValueError("Hibrit motor tanımı 'hibrit:<kisa_motor>+<acik_motor>' biçiminde olmalı")
        kisa_spec, acik_spec = [p.strip() for p in govde.split("+", 1)]
        kisa_motor = motor_olustur(
            kisa_spec,
            ollama_url=ollama_url,
            dil=dil,
            on_isle=on_isle,
            alan_baglami=alan_baglami,
            son_duzeltme=son_duzeltme,
            duzeltme_model=duzeltme_model,
            kisa_kenar_px=kisa_kenar_px,
        )
        acik_motor = motor_olustur(
            acik_spec,
            ollama_url=ollama_url,
            dil=dil,
            on_isle=on_isle,
            alan_baglami=alan_baglami,
            son_duzeltme=False,
        )
        return HibritMetinMotoru(kisa_motor, acik_motor)
    if spec.startswith("ollama:"):
        model = spec.split(":", 1)[1].strip()
        if not model:
            raise ValueError("Ollama model adı boş olamaz (ör. ollama:qwen3.5:4b)")
        return OllamaMotoru(
            model=model,
            url=ollama_url,
            think=False,
            on_isle=on_isle,
            alan_baglami=alan_baglami,
            son_duzeltme=son_duzeltme,
            duzeltme_model=duzeltme_model,
            kisa_kenar_px=kisa_kenar_px,
        )
    raise ValueError(f"Desteklenmeyen motor tanımı: {spec!r}")


def _form_metrikleri(
    cikti: dict,
    ref: dict,
    motor_aktif: bool,
    kisa_kodlari: tuple[str, ...] = tuple(UST_ALAN_KODLARI),
    acik_kodlari: tuple[str, ...] = tuple(ACIK_ALAN_KODLARI),
) -> dict:
    METIN_KODLARI = tuple(kisa_kodlari) + tuple(acik_kodlari)
    alanlar = {a["alan_kodu"]: a for a in cikti.get("alanlar", [])}
    kirpilan = sum(1 for k in METIN_KODLARI if k in alanlar and alanlar[k].get("inceleme_gerekcesi") != "alan_siniri_dogrulanamadi")

    bos_ref = [k for k in METIN_KODLARI if ref.get(k, {}).get("durum") == "boş"]
    dolu_ref = [k for k in METIN_KODLARI if ref.get(k, {}).get("durum") == "okunabilir"]

    bos_dogru = sum(1 for k in bos_ref if alanlar.get(k, {}).get("durum") == "boş")
    yanlis_bos = sum(1 for k in dolu_ref if alanlar.get(k, {}).get("durum") == "boş")
    bos_halusinasyon = sum(
        1 for k in bos_ref
        if okuyucu.metin_normalize(alanlar.get(k, {}).get("ham_deger"))
    )

    kisa_tam = 0
    kisa_kucuk = 0
    kisa_oneri = 0
    kisa_ref = [k for k in kisa_kodlari if k in dolu_ref]
    kisa_hata = kisa_grafem = kisa_bos_yanit = 0
    kisa_motor_hatasi = sum(alanlar.get(k, {}).get("inceleme_gerekcesi") == "motor_hatasi" for k in kisa_ref)
    cer_hata = grafem_top = wer_hata = kelime_top = 0
    sure_top = 0.0
    cagrilan = 0
    ornekler: list[dict] = []

    for k in METIN_KODLARI:
        a = alanlar.get(k, {})
        if a.get("sure_sn", 0.0) > 0:
            sure_top += float(a["sure_sn"])
            cagrilan += 1

    if motor_aktif:
        for k in kisa_ref:
            alan_kaydi = alanlar.get(k, {})
            tahmin = okuyucu.metin_normalize(alan_kaydi.get("ham_deger"))
            oneri = okuyucu.metin_normalize(alan_kaydi.get("norm_deger") or tahmin)
            beklenen = okuyucu.metin_normalize(ref[k]["deger"])
            # `norm`: yazılanın listedeki karşılığı (ör. "Nijeryalı" → "Nijerya"); öneri buna göre puanlanır.
            beklenen_oneri = okuyucu.metin_normalize(ref[k].get("norm") or ref[k]["deger"])
            tam = tahmin == beklenen
            kucuk = okuyucu.turkce_kucult(tahmin) == okuyucu.turkce_kucult(beklenen)
            oneri_ok = okuyucu.turkce_kucult(oneri) == okuyucu.turkce_kucult(beklenen_oneri)
            kisa_tam += int(tam)
            kisa_kucuk += int(kucuk)
            kisa_oneri += int(oneri_ok)
            hata, grafem = okuyucu.karakter_hatalari(okuyucu.turkce_kucult(tahmin), okuyucu.turkce_kucult(beklenen))
            kisa_hata += hata
            kisa_grafem += grafem
            kisa_bos_yanit += int(not tahmin and alan_kaydi.get("inceleme_gerekcesi") == "okunaksiz")
            if not kucuk:
                ornekler.append({"alan": k, "beklenen": beklenen, "tahmin": tahmin})

        for k in acik_kodlari:
            if k not in dolu_ref:
                continue
            tahmin = alanlar.get(k, {}).get("ham_deger") or ""
            beklenen = ref[k]["deger"] or ""
            ch, gr = okuyucu.karakter_hatalari(tahmin, beklenen)
            wh, kl = okuyucu.kelime_hatalari(tahmin, beklenen)
            cer_hata += ch
            grafem_top += gr
            wer_hata += wh
            kelime_top += kl
            if ch > 0:
                ornekler.append({
                    "alan": k,
                    "beklenen": beklenen,
                    "tahmin": okuyucu.metin_normalize(tahmin),
                    "cer": round(ch / max(1, gr), 3),
                })

    return {
        "beklenen_kutu": len(METIN_KODLARI),
        "kirpilan": kirpilan,
        "bos_ref": len(bos_ref),
        "bos_dogru": bos_dogru,
        "dolu_ref": len(dolu_ref),
        "yanlis_bos": yanlis_bos,
        "bos_halusinasyon": bos_halusinasyon,
        "kisa_ref": len(kisa_ref),
        "kisa_tam": kisa_tam,
        "kisa_kucuk": kisa_kucuk,
        "kisa_oneri": kisa_oneri,
        "kisa_hata": kisa_hata,
        "kisa_grafem": kisa_grafem,
        "kisa_bos_yanit": kisa_bos_yanit,
        "kisa_motor_hatasi": kisa_motor_hatasi,
        "cer_hata": cer_hata,
        "grafem": grafem_top,
        "wer_hata": wer_hata,
        "kelime": kelime_top,
        "sure_sn": sure_top,
        "cagrilan": cagrilan,
        "hatali_ornekler": ornekler,
        # Her el yazısı alanının model çıktısı: hata olsun olmasın saklanır, böylece bir sonucun
        # nedeni (ör. bitişik yazılan sözcük) sonradan modeli yeniden çalıştırmadan incelenebilir.
        "alan_ciktilari": [
            {
                "alan_kodu": k,
                "beklenen_durum": ref.get(k, {}).get("durum"),
                "beklenen": ref.get(k, {}).get("deger"),
                "beklenen_oneri": ref.get(k, {}).get("norm") or ref.get(k, {}).get("deger"),
                "durum": alanlar.get(k, {}).get("durum"),
                "ham_deger": alanlar.get(k, {}).get("ham_deger"),
                "norm_deger": alanlar.get(k, {}).get("norm_deger"),
                "inceleme_gerekcesi": alanlar.get(k, {}).get("inceleme_gerekcesi"),
                "sure_sn": alanlar.get(k, {}).get("sure_sn"),
            }
            for k in METIN_KODLARI
        ],
    }


def _topla(satirlar: list[dict]) -> dict:
    keys = (
        "beklenen_kutu", "kirpilan", "bos_ref", "bos_dogru", "dolu_ref",
        "yanlis_bos", "bos_halusinasyon", "kisa_ref", "kisa_tam", "kisa_kucuk", "kisa_oneri",
        "kisa_hata", "kisa_grafem", "kisa_bos_yanit", "kisa_motor_hatasi",
        "cer_hata", "grafem", "wer_hata", "kelime", "cagrilan",
    )
    top = {k: sum(s[k] for s in satirlar) for k in keys}
    top["sure_sn"] = round(sum(s["sure_sn"] for s in satirlar), 2)
    top["cer"] = round(top["cer_hata"] / top["grafem"], 4) if top["grafem"] else None
    top["kisa_cer"] = round(top["kisa_hata"] / top["kisa_grafem"], 4) if top["kisa_grafem"] else None
    top["wer"] = round(top["wer_hata"] / top["kelime"], 4) if top["kelime"] else None
    top["sn_alan"] = round(top["sure_sn"] / top["cagrilan"], 2) if top["cagrilan"] else 0.0
    # 200 form × 9 el yazısı kutusu = 1.800 kutu için tahmini toplu süre (dk)
    top["tahmini_200_form_dk"] = round((top["sn_alan"] * 1800) / 60.0, 1) if top["cagrilan"] else 0.0
    return top


def kiyasla(
    pilot_dir: Path,
    hedef: str,
    motor_specleri: list[str],
    ollama_url: str = "http://127.0.0.1:11434",
    kirpim_klasoru: Path | None = None,
    on_isle: bool = True,
    alan_baglami: bool = True,
    son_duzeltme: bool = False,
    duzeltme_model: str | None = None,
    klasorler: list[Path] | tuple[Path, ...] = (),
    uygulama_sozlugu: bool = False,
    kisa_kenar_px: int = 0,
) -> list[dict]:
    sonuclar: list[dict] = []
    sozlukler = varsayilan_sozlukler() if uygulama_sozlugu else None
    klasor_hazir = [klasor_hazirla(Path(k)) for k in klasorler]

    tarama_hazir = None
    if hedef in {"tarama-2026-11-30", "hepsi"}:
        tdir = pilot_dir / "tarama-2026-11-30"
        duz, _, _ = sablon_hazirla.sablon_hazirla(olcek_okuyucu.pdf_sayfalari(str(tdir / "bos-form.pdf")))
        tmp_td = tempfile.TemporaryDirectory()
        sab_yollari = []
        for idx, gri in enumerate(duz, start=1):
            p = Path(tmp_td.name) / f"sablon_{idx}.png"
            okuyucu._png_yaz(p, gri)
            sab_yollari.append(str(p))
        sablon = olcek_okuyucu.sablon_yukle(sab_yollari)
        hiz = hizalama.Hizalayici(sablon)
        tbek = json.loads((tdir / "beklenen.json").read_text(encoding="utf-8"))["referans_formlar"]
        tformlar = [(tdir / f"form-{i:02d}.pdf", tbek[f"TARAMA-{i:02d}"], f"TARAMA-{i:02d}") for i in range(1, 7)]
        tarama_hazir = (tmp_td, sablon, hiz, tformlar)

    kor_hazir = None
    if hedef in {"tarama-2026-12-01", "hepsi"}:
        # Karar 0004 kör testi (#91): gerçek aday-v1 taramaları; anahtar dolduranlardan alındı ve
        # hiçbir ayarda kullanılmadı. Bu hedefe bakarak ayar değiştirilirse kör test olmaktan çıkar.
        kdir = pilot_dir / "tarama-2026-12-01"
        adir = pilot_dir / "aday-form"
        kbek = json.loads((kdir / "beklenen.json").read_text(encoding="utf-8"))
        kor_hazir = (
            sozlesme_okuyucu.sozlesme_yukle(adir / "aday-form-geometri.json", adir / "aday-form-bos.pdf"),
            [(kdir / dosya, kbek["referans_formlar"][ad], ad) for ad, dosya in kbek["dosyalar"].items()],
        )

    aday_hazir = None
    if hedef in {"aday-v1", "hepsi"}:
        adir = pilot_dir / "aday-form"
        sozlesme = sozlesme_okuyucu.sozlesme_yukle(adir / "aday-form-geometri.json", adir / "aday-form-bos.pdf")
        abek = json.loads((pilot_dir / "beklenen.json").read_text(encoding="utf-8"))["referans_formlar"]["PILOT-A"]
        bos_ref = {k: {"durum": "boş", "deger": None} for k in METIN_KODLARI}
        aday_hazir = (
            sozlesme,
            [
                (adir / "aday-form-bos.pdf", bos_ref, "ADAY-BOS"),
                (adir / "aday-form-sentetik.pdf", abek, "PILOT-A"),
            ],
        )

    try:
        for spec in motor_specleri:
            motor = motor_olustur(
                spec,
                ollama_url=ollama_url,
                on_isle=on_isle,
                alan_baglami=alan_baglami,
                son_duzeltme=son_duzeltme,
                duzeltme_model=duzeltme_model,
                kisa_kenar_px=kisa_kenar_px,
            )
            motor_aktif = not isinstance(motor, SadeceKirpmaMotoru)

            if tarama_hazir is not None:
                _, sablon, hiz, tformlar = tarama_hazir
                form_raporlari = []
                for pdf_yol, ref, ad in tformlar:
                    kk = (kirpim_klasoru / "tarama" / motor.ad.replace(":", "_")) if kirpim_klasoru else None
                    cikti = okuyucu.oku(
                        str(pdf_yol),
                        motor=motor,
                        sayfa_gruplamasi="doğrulanmış",
                        sozlukler=sozlukler,
                        kirpim_klasoru=str(kk) if kk else None,
                        sablon=sablon,
                        hizalayici=hiz,
                    )
                    m = _form_metrikleri(cikti, ref, motor_aktif)
                    m["form"] = ad
                    form_raporlari.append(m)
                sonuclar.append({
                    "hedef": "tarama-2026-11-30",
                    "motor": motor.ad,
                    "ozet": _topla(form_raporlari),
                    "formlar": form_raporlari,
                })

            for hedef_adi, hazir in (("tarama-2026-12-01", kor_hazir),):
                if hazir is None:
                    continue
                sozlesme, kformlar = hazir
                form_raporlari = []
                for pdf_yol, ref, ad in kformlar:
                    kk = (kirpim_klasoru / hedef_adi / motor.ad.replace(":", "_")) if kirpim_klasoru else None
                    cikti = okuyucu.oku_sozlesme(
                        pdf_yol,
                        sozlesme,
                        motor=motor,
                        sayfa_gruplamasi="doğrulanmış",
                        sozlukler=sozlukler,
                        kirpim_klasoru=str(kk) if kk else None,
                    )
                    m = _form_metrikleri(cikti, ref, motor_aktif)
                    m["form"] = ad
                    form_raporlari.append(m)
                sonuclar.append({
                    "hedef": hedef_adi,
                    "motor": motor.ad,
                    "ozet": _topla(form_raporlari),
                    "formlar": form_raporlari,
                })

            for kume in klasor_hazir:
                form_raporlari = []
                for pdf_yol, ref, ad in kume["formlar"]:
                    kk = (kirpim_klasoru / kume["ad"] / motor.ad.replace(":", "_")) if kirpim_klasoru else None
                    cikti = okuyucu.oku_sozlesme(
                        pdf_yol,
                        kume["sozlesme"],
                        motor=motor,
                        sayfa_gruplamasi="doğrulanmış",
                        sozlukler=sozlukler,
                        kirpim_klasoru=str(kk) if kk else None,
                    )
                    m = _form_metrikleri(cikti, ref, motor_aktif, kume["kisa"], kume["acik"])
                    m["form"] = ad
                    form_raporlari.append(m)
                sonuclar.append({
                    "hedef": kume["ad"],
                    "motor": motor.ad,
                    "ozet": _topla(form_raporlari),
                    "formlar": form_raporlari,
                })

            if aday_hazir is not None:
                sozlesme, aformlar = aday_hazir
                form_raporlari = []
                for pdf_yol, ref, ad in aformlar:
                    kk = (kirpim_klasoru / "aday-v1" / motor.ad.replace(":", "_")) if kirpim_klasoru else None
                    cikti = okuyucu.oku_sozlesme(
                        pdf_yol,
                        sozlesme,
                        motor=motor,
                        sayfa_gruplamasi="doğrulanmış",
                        sozlukler=sozlukler,
                        kirpim_klasoru=str(kk) if kk else None,
                    )
                    m = _form_metrikleri(cikti, ref, motor_aktif)
                    m["form"] = ad
                    form_raporlari.append(m)
                sonuclar.append({
                    "hedef": "aday-v1",
                    "motor": motor.ad,
                    "ozet": _topla(form_raporlari),
                    "formlar": form_raporlari,
                })
    finally:
        if tarama_hazir is not None:
            tarama_hazir[0].cleanup()

    for sonuc in sonuclar:
        sonuc["uygulama_sozlugu"] = uygulama_sozlugu
        sonuc["kisa_kenar_px"] = kisa_kenar_px if sonuc["motor"].startswith(("ollama:", "hibrit(ollama:")) else 0
    return sonuclar


def rapor_markdown(sonuclar: list[dict]) -> str:
    satirlar = [
        "# El yazısı yerel model kıyaslaması",
        "",
        "| Hedef | Motor | Kırpım | Boş doğru | Yanlış boş | Halüsinasyon | Kısa tam (Ham / Tr-küçük) | Kısa CER | Kısa boş yanıt / motor hatası | Açık CER | Açık WER | Süre (sn/alan) | 200 form tahmini |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in sonuclar:
        o = r["ozet"]
        kenar = r.get("kisa_kenar_px", 0)
        motor = f"`{r['motor']}` (+{kenar} px)" if kenar else f"`{r['motor']}`"
        kisa_cer = f"{o['kisa_cer']:.3f}" if o.get("kisa_cer") is not None else "-"
        cer_s = f"{o['cer']:.3f}" if o["cer"] is not None else "-"
        wer_s = f"{o['wer']:.3f}" if o["wer"] is not None else "-"
        if o["kisa_ref"]:
            if r.get("uygulama_sozlugu") or o.get("kisa_oneri", 0) > o["kisa_kucuk"]:
                oneri = o.get("kisa_oneri", 0)
                kisa_s = f"{o['kisa_tam']}/{o['kisa_ref']} ({o['kisa_kucuk']}/{o['kisa_ref']}, öneri: {oneri}/{o['kisa_ref']})"
            else:
                kisa_s = f"{o['kisa_tam']}/{o['kisa_ref']} ({o['kisa_kucuk']}/{o['kisa_ref']})"
        else:
            kisa_s = "-"
        satirlar.append(
            f"| {r['hedef']} | {motor} | {o['kirpilan']}/{o['beklenen_kutu']} | "
            f"{o['bos_dogru']}/{o['bos_ref']} | {o['yanlis_bos']} | {o['bos_halusinasyon']} | "
            f"{kisa_s} | {kisa_cer} | {o.get('kisa_bos_yanit', 0)} / {o.get('kisa_motor_hatasi', 0)} | "
            f"{cer_s} | {wer_s} | {o['sure_sn']}s ({o['sn_alan']}s) | ~{o['tahmini_200_form_dk']} dk |"
        )
    return "\n".join(satirlar)


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pilot-dir", type=Path, default=VARSAYILAN_PILOT, help="pilot örnekleri klasörü")
    ap.add_argument(
        "--hedef",
        choices=("tarama-2026-11-30", "tarama-2026-12-01", "aday-v1", "hepsi", "yok"),
        default=None,
        help="hazır kümeler (varsayılan: hepsi; --klasor verilirse yok)",
    )
    ap.add_argument(
        "--klasor",
        action="append",
        type=Path,
        default=[],
        help="beklenen.json taşıyan tarama klasörü; birden çok kez verilebilir",
    )
    ap.add_argument(
        "--motor",
        action="append",
        dest="motorlar",
        default=None,
        help="karşılaştırılacak motor (ör. kirpma, tesseract, ollama:qwen3.5:4b)",
    )
    ap.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    ap.add_argument("--ham-kirpim", action="store_true", help="E1 sıkı kırpma/büyütme ve kısa alan bağlamını kapat (taban kıyas)")
    ap.add_argument("--kisa-kenar-px", type=int, default=0,
                    help="Ollama kısa alan görüntüsünün dört yanına eklenecek beyaz kenar payı (#175)")
    ap.add_argument("--son-duzeltme", action="store_true", help="Kısa alanlara 2. katman muhafazakâr Türkçe öneri katmanı ekle")
    ap.add_argument("--duzeltme-model", default=None, help="2. katman öneri için ayrı Ollama modeli")
    ap.add_argument("--uygulama-sozlugu", action="store_true", help="uygulamadaki uyruk, bölüm ve program listeleriyle öneriyi ölç")
    ap.add_argument("--kirpim-klasoru", type=Path, default=None)
    ap.add_argument("--json", type=Path, default=None, help="ayrıntılı JSON çıktı yolu")
    ap.add_argument(
        "--kaydet",
        action="store_true",
        help="alan bazlı model çıktılarını ve ortamı docs/arastirma/olcum-ciktilari/ altına kaydet",
    )
    args = ap.parse_args(argv)
    if not 0 <= args.kisa_kenar_px <= VLM_MAX_KENAR // 2:
        ap.error(f"--kisa-kenar-px 0–{VLM_MAX_KENAR // 2} aralığında olmalı.")

    motorlar = args.motorlar or ["kirpma"]
    hedef = args.hedef or ("yok" if args.klasor else "hepsi")
    sonuclar = kiyasla(
        args.pilot_dir,
        hedef,
        motorlar,
        ollama_url=args.ollama_url,
        kirpim_klasoru=args.kirpim_klasoru,
        on_isle=not args.ham_kirpim,
        alan_baglami=not args.ham_kirpim,
        son_duzeltme=args.son_duzeltme,
        duzeltme_model=args.duzeltme_model,
        klasorler=args.klasor,
        uygulama_sozlugu=args.uygulama_sozlugu,
        kisa_kenar_px=args.kisa_kenar_px,
    )
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(sonuclar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.kaydet:
        kayit_adi = hedef if not args.klasor else "+".join(Path(k).name for k in args.klasor)
        yol = cikti_kaydet(sonuclar, ortam_bilgisi(motorlar, args.ollama_url), kayit_adi)
        print(f"Ölçüm çıktısı kaydedildi: {yol}", file=sys.stderr)
    print(rapor_markdown(sonuclar))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
