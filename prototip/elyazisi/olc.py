"""El yazısı (üst kısa alanlar + açık uçlu yanıtlar) okuyucusunu sentetik pilotla ölç.

Kullanım:
    python -m prototip.elyazisi.olc docs/arastirma/pilot-ornekleri [--motor kirpma|tesseract|ollama]

Her senaryo için çıktıyı beklenen.json'daki 9 metin alanıyla (UST_*, ACIK_*) karşılaştırır
ve #4 ölçütlerine (Exact Match, CER, WER, boş kutu, otomatik kabul hatası) göre raporlar.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import okuyucu
from .kirpici import ACIK_ALAN_KODLARI, UST_ALAN_KODLARI
from .motor import MetinMotoru, OllamaMotoru, SadeceKirpmaMotoru, TesseractMotoru

KABUL = "otomatik kabul"
METIN_KOD_KUMESI = set(UST_ALAN_KODLARI) | set(ACIK_ALAN_KODLARI)


def _ref_metin(referans: dict) -> dict:
    return {k: v for k, v in referans.items() if k in METIN_KOD_KUMESI}


def senaryo_degerlendir(senaryo: dict, cikti: dict, referans: dict, motor_aktif: bool) -> dict:
    """Bir senaryonun el yazısı çıktısını beklenen.json ile karşılaştır."""
    b = senaryo["beklenen"]
    ref = _ref_metin(referans)
    kayitlar = cikti.get("alanlar", [])
    alanlar = {a["alan_kodu"]: a for a in kayitlar}
    kontroller: list[tuple[str, bool, str]] = []

    def kontrol(ad: str, basarili: bool, ayrinti: str = "") -> None:
        kontroller.append((ad, bool(basarili), ayrinti))

    if "birlesik_form_sayisi" in b:
        kontrol(
            "birleşik form sayısı",
            cikti.get("birlesik_form_sayisi") == b["birlesik_form_sayisi"],
            f"beklenen {b['birlesik_form_sayisi']}, bulunan {cikti.get('birlesik_form_sayisi')}",
        )

    if b.get("birlesik_form_sayisi") == 0:
        kontrol(
            "form incelemeye gidiyor",
            cikti.get("inceleme_karari") == b.get("inceleme_karari"),
            f"gerekçe {cikti.get('inceleme_gerekcesi')}",
        )
        otomatik = [a for a in alanlar.values() if a["inceleme_karari"] == KABUL]
        kontrol("otomatik kabul yok", not otomatik, f"{len(otomatik)} alan otomatik kabul edildi")
        return {
            "kontroller": kontroller,
            "otomatik_kabul": 0,
            "otomatik_kabul_hatasi": 0,
            "inceleme": "tüm form",
            "kisa_tam_eslesme": "-",
            "acik_cer": "-",
            "acik_wer": "-",
        }

    if b.get("sayfa_sira_hatasi"):
        kontrol("sayfa sıra hatası yakalandı", cikti.get("sayfa_sira_hatasi") is True)

    eksik = {k for k in b.get("görüntü_eksik_alanlar", []) if k in METIN_KOD_KUMESI}
    if eksik:
        eksik_ok = all(alanlar.get(k, {}).get("durum") == "görüntü eksik" for k in eksik)
        kontrol("eksik sayfa metin alanları görüntü eksik", eksik_ok, f"{len(eksik)} alan")

    # Kimlik kümesi: 9 metin alanı (4 üst + 5 açık uçlu) tam birer kez kayıtlı olmalı.
    kodlar = [a["alan_kodu"] for a in kayitlar]
    eksik_kod = sorted(METIN_KOD_KUMESI - set(kodlar))
    fazla_kod = sorted(set(kodlar) - METIN_KOD_KUMESI)
    tekrar = sorted({k for k in kodlar if kodlar.count(k) > 1})
    kontrol(
        "9 metin alanı birer kez kayıtlı",
        not (eksik_kod or fazla_kod or tekrar),
        f"eksik: {eksik_kod or 'yok'}, fazla: {fazla_kod or 'yok'}, tekrar: {tekrar or 'yok'}",
    )

    # Mevcut sayfadaki her dolu referans alanı başarıyla kırpılmış olmalı (sınır hatası yok).
    mevcut_alanlar = [k for k in ref if k not in eksik]
    kirpma_hatali = [
        k for k in mevcut_alanlar
        if alanlar.get(k, {}).get("inceleme_gerekcesi") == "alan_siniri_dogrulanamadi"
    ]
    kontrol(
        "mevcut sayfa metin kutuları kırpıldı",
        not kirpma_hatali,
        f"{len(mevcut_alanlar) - len(kirpma_hatali)}/{len(mevcut_alanlar)}"
        + (f", sorunlu: {', '.join(kirpma_hatali)}" if kirpma_hatali else ""),
    )

    # Boş kutu ön filtresi: okunabilir dolu referans alanları yanlışlıkla `boş` sayılmamalı.
    yanlis_bos = [
        k for k in mevcut_alanlar
        if ref[k]["durum"] == "okunabilir" and alanlar.get(k, {}).get("durum") == "boş"
    ]
    kontrol(
        "dolu kutular yanlışlıkla boş sayılmadı",
        not yanlis_bos,
        f"sorunlu: {', '.join(yanlis_bos) or 'yok'}",
    )

    # Otomatik kabul hatası (yalnızca otomatik kabul edilen alanlar üzerinde).
    otomatik = [a for a in alanlar.values() if a["inceleme_karari"] == KABUL]
    hatali = []
    for a in otomatik:
        kod = a["alan_kodu"]
        if kod not in ref:
            continue
        r = ref[kod]
        if a["durum"] != r["durum"]:
            hatali.append(kod)
        elif r["durum"] == "okunabilir" and okuyucu.metin_normalize(a["deger"]) != okuyucu.metin_normalize(r["deger"]):
            hatali.append(kod)
    kontrol("otomatik kabullerde hata yok", not hatali, f"hatalı: {', '.join(hatali) or 'yok'}")

    # Motor aktifse #4 metin ölçütlerini hesapla (kısa alan Exact Match, açık uçlu CER/WER).
    kisa_eslesme_str = "-"
    acik_cer_str = "-"
    acik_wer_str = "-"
    if motor_aktif:
        okunabilir = {
            k: (alanlar.get(k, {}).get("ham_deger"), ref[k]["deger"])
            for k in mevcut_alanlar
            if ref[k]["durum"] == "okunabilir" and okuyucu.metin_normalize(ref[k]["deger"])
        }
        kisa_ref = [okunabilir[k] for k in UST_ALAN_KODLARI if k in okunabilir]
        if kisa_ref:
            eslesen = sum(
                okuyucu.metin_normalize(tahmin) == okuyucu.metin_normalize(beklenen)
                for tahmin, beklenen in kisa_ref
            )
            kisa_eslesme_str = f"{eslesen}/{len(kisa_ref)}"
        acik_ref = [okunabilir[k] for k in ACIK_ALAN_KODLARI if k in okunabilir]
        if acik_ref:
            cer_hatalari, grafemler = zip(*(okuyucu.karakter_hatalari(t, r) for t, r in acik_ref))
            wer_hatalari, kelimeler = zip(*(okuyucu.kelime_hatalari(t, r) for t, r in acik_ref))
            acik_cer_str = f"{sum(cer_hatalari) / sum(grafemler):.3f}"
            acik_wer_str = f"{sum(wer_hatalari) / sum(kelimeler):.3f}"

    return {
        "kontroller": kontroller,
        "otomatik_kabul": len(otomatik),
        "otomatik_kabul_hatasi": len(hatali),
        "inceleme": sum(1 for a in alanlar.values() if a["inceleme_karari"] != KABUL),
        "kisa_tam_eslesme": kisa_eslesme_str,
        "acik_cer": acik_cer_str,
        "acik_wer": acik_wer_str,
    }


def rapor(sonuclar: list[dict], motor_adi: str) -> str:
    satirlar = [
        f"# El yazısı okuyucu ölçümü (`motor={motor_adi}`)",
        "",
        "| Senaryo | Kontroller | Otomatik kabul | Otomatik kabul hatası | İnceleme | Kısa tam eşleşme | Açık uçlu CER | Açık uçlu WER |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for s in sonuclar:
        d = s["degerlendirme"]
        gecen = sum(1 for _, ok, _ in d["kontroller"] if ok)
        satirlar.append(
            f"| {s['girdi']} | {gecen}/{len(d['kontroller'])} | {d['otomatik_kabul']} | "
            f"{d['otomatik_kabul_hatasi']} | {d['inceleme']} | {d['kisa_tam_eslesme']} | "
            f"{d['acik_cer']} | {d['acik_wer']} |"
        )
    satirlar.append("")
    for s in sonuclar:
        satirlar.append(f"## {s['girdi']}")
        for ad, ok, ayrinti in s["degerlendirme"]["kontroller"]:
            satirlar.append(f"- {'✅' if ok else '❌'} {ad}" + (f" ({ayrinti})" if ayrinti else ""))
        for n in s["cikti"].get("notlar", []):
            satirlar.append(f"- not: {n}")
        satirlar.append("")
    return "\n".join(satirlar)


def _motor_sec(args: argparse.Namespace) -> tuple[MetinMotoru, bool]:
    if args.motor == "kirpma":
        return SadeceKirpmaMotoru(), False
    if args.motor == "tesseract":
        return TesseractMotoru(dil=args.dil), True
    if args.motor == "ollama":
        return OllamaMotoru(model=args.model, url=args.ollama_url), True
    raise ValueError(f"Desteklenmeyen motor: {args.motor}")


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("klasor", help="pilot örnekleri klasörü (beklenen.json içerir)")
    ap.add_argument("--motor", choices=("kirpma", "tesseract", "ollama"), default="kirpma",
                    help="okuma motoru (varsayılan: kirpma — motorsuz kırpma ve boş kutu doğrulaması)")
    ap.add_argument("--model", default="qwen2.5vl:3b", help="Ollama model adı (varsayılan: qwen2.5vl:3b)")
    ap.add_argument("--ollama-url", default="http://127.0.0.1:11434", help="yerel Ollama sunucu adresi")
    ap.add_argument("--dil", default="tur", help="Tesseract dil kodu (varsayılan: tur)")
    ap.add_argument("--kirpim-klasoru", default=None, help="kırpılan PNG dosyalarını bu klasöre kaydet")
    ap.add_argument("--json", default=None, help="ayrıntılı çıktıyı bu dosyaya yaz")
    args = ap.parse_args(argv)

    motor, motor_aktif = _motor_sec(args)
    with open(os.path.join(args.klasor, "beklenen.json"), encoding="utf-8") as f:
        beklenen = json.load(f)
    formlar = beklenen["referans_formlar"]

    sonuclar = []
    for senaryo in beklenen["senaryolar"]:
        yol = os.path.join(args.klasor, senaryo["girdi"])
        gruplama = senaryo.get("girdi_baglami", {}).get("sayfa_gruplamasi")
        cikti = okuyucu.oku(
            yol,
            motor=motor,
            sayfa_gruplamasi=gruplama,
            kirpim_klasoru=args.kirpim_klasoru,
        )
        cikti["girdi"] = senaryo["girdi"]
        referans = formlar[senaryo["beklenen"].get("referans", "PILOT-A")]
        sonuclar.append({
            "girdi": senaryo["girdi"],
            "cikti": cikti,
            "degerlendirme": senaryo_degerlendir(senaryo, cikti, referans, motor_aktif),
        })

    # Güvenli varsayılan: çok sayfalı her girdi gruplama bilgisi olmadan birleştirilmemeli.
    varsayilan = {
        "girdi": "gruplama bilgisi olmadan (tüm çok sayfalı girdiler)",
        "cikti": {"notlar": []},
        "degerlendirme": {
            "kontroller": [],
            "otomatik_kabul": 0,
            "otomatik_kabul_hatasi": 0,
            "inceleme": "tüm form",
            "kisa_tam_eslesme": "-",
            "acik_cer": "-",
            "acik_wer": "-",
        },
    }
    for senaryo in beklenen["senaryolar"]:
        yol = os.path.join(args.klasor, senaryo["girdi"])
        cikti = okuyucu.oku(yol, motor=motor)
        if cikti["sayfa_sayisi"] < 2:
            continue
        otomatik = sum(1 for a in cikti.get("alanlar", []) if a["inceleme_karari"] == KABUL)
        varsayilan["degerlendirme"]["kontroller"].append((
            f"{senaryo['girdi']} birleştirilmedi",
            cikti.get("birlesik_form_sayisi") == 0 and otomatik == 0,
            f"birleşik form {cikti.get('birlesik_form_sayisi')}, otomatik kabul {otomatik}",
        ))
    sonuclar.append(varsayilan)

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(
                [{"girdi": s["girdi"], "cikti": s["cikti"], "kontroller": s["degerlendirme"]["kontroller"]}
                 for s in sonuclar],
                f, ensure_ascii=False, indent=2,
            )

    print(rapor(sonuclar, motor.ad))
    basarisiz = sum(1 for s in sonuclar for _, ok, _ in s["degerlendirme"]["kontroller"] if not ok)
    return 1 if basarisiz else 0


if __name__ == "__main__":
    sys.exit(main())
