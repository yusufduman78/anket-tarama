"""Uçtan uca birleşik anket okuyucu ve #17/#18 çıktı üretici CLI.

Kullanım:
    # Pilot klasöründeki tüm senaryoları okuyup #17 Katman A/B ve #18 kuyruğu üret:
    python -m prototip.birlesik.calistir docs/arastirma/pilot-ornekleri --cikti cikti_pilot

    # Tek bir sentetik PDF üzerinde çalıştır:
    python -m prototip.birlesik.calistir --pdf docs/arastirma/pilot-ornekleri/temiz.pdf \
        --sablon docs/arastirma/pilot-ornekleri/temiz.pdf --gruplama doğrulanmış --cikti cikti_tek
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from prototip.elyazisi.motor import (
    VARSAYILAN_ACIK_MODEL,
    VARSAYILAN_KISA_MODEL,
    MetinMotoru,
    motor_olustur,
)
from prototip.olcek import okuyucu as olcek_okuyucu
from prototip.sozlesme import okuyucu as sozlesme_okuyucu

from .akisi import (
    disa_aktar,
    form_oku,
    inceleme_kuyrugu,
    katman_a_satirlari,
    katman_b_satiri,
    sozlesme_form_oku,
)


def _motor_sec(args: argparse.Namespace) -> MetinMotoru:
    return motor_olustur(
        args.motor or "kirpma",
        model=args.model,
        acik_model=args.acik_model,
        url=args.ollama_url,
        dil=args.dil,
        son_duzeltme=args.son_duzeltme,
    )


def rapor_olustur(form_sonuclari: list[dict], motor_adi: str) -> str:
    katman_a = katman_a_satirlari(form_sonuclari)
    kuyruk = inceleme_kuyrugu(katman_a)
    oncelik_sayim = {p: sum(1 for r in kuyruk if r["oncelik"] == p) for p in (1, 2, 3, 4)}

    satirlar = [
        f"# Birleşik anket okuma özeti (`motor={motor_adi}`)",
        "",
        "| Form ID | Girdi | Birleşik | Otomatik kabul (35) | İnceleme | Görüntü eksik | Sıra hatası |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for f in form_sonuclari:
        b = katman_b_satiri(f)
        satirlar.append(
            f"| {b['form_id']} | {b['kaynak_girdi']} | {b['birlesik_form_sayisi']} | "
            f"{b['otomatik_kabul_sayisi']} | {b['inceleme_sayisi']} | "
            f"{b['eksik_alan_sayisi']} | {'evet' if b['sayfa_sira_hatasi'] else 'hayır'} |"
        )
    satirlar.extend([
        "",
        "## İnceleme kuyruğu öncelik dağılımı (#18)",
        f"- **Öncelik 1 (Sayfa / Form):** {oncelik_sayim[1]}",
        f"- **Öncelik 2 (Ölçek):** {oncelik_sayim[2]}",
        f"- **Öncelik 3 (Kısa el yazısı):** {oncelik_sayim[3]}",
        f"- **Öncelik 4 (Açık uçlu):** {oncelik_sayim[4]}",
    ])
    return "\n".join(satirlar)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("klasor", nargs="?", default=None, help="pilot örnekleri klasörü (beklenen.json içerir)")
    ap.add_argument("--pdf", default=None, help="tek bir sentetik PDF yolu")
    ap.add_argument("--sablon", default=None, help="şablon PDF (varsayılan: klasördeki temiz.pdf)")
    ap.add_argument("--geometri", default=None, help="geometri.json sözleşmesi yolu (--pdf ve boş --sablon ile)")
    ap.add_argument("--gruplama", default=None, help="tek PDF için sayfa gruplaması (ör. doğrulanmış)")
    ap.add_argument("--form-id", default="ANK-SENTETIK-0001", help="tek PDF için form kimliği")
    ap.add_argument("--motor", choices=("kirpma", "tesseract", "ollama", "hibrit"), default=None,
                    help="el yazısı okuma motoru (--geometri dışında varsayılan: kirpma)")
    ap.add_argument("--model", default=VARSAYILAN_KISA_MODEL, help="Ollama kısa alan / tekil model adı")
    ap.add_argument("--acik-model", default=VARSAYILAN_ACIK_MODEL, help="Hibrit modda açık uçlu Ollama model adı")
    ap.add_argument("--son-duzeltme", action="store_true", help="Kısa alanlarda 2. katman Türkçe öneri üret")
    ap.add_argument("--ollama-url", default="http://127.0.0.1:11434", help="yerel Ollama sunucu adresi")
    ap.add_argument("--dil", default="tur", help="Tesseract dil kodu")
    ap.add_argument("--cikti", default=None, help="Katman A/B ve inceleme kuyruğunun yazılacağı klasör")
    ap.add_argument("--kirpim-klasoru", default=None, help="el yazısı ve ölçek inceleme kırpımı PNG klasörü")
    args = ap.parse_args(argv)

    if not args.klasor and not args.pdf:
        ap.error("ya bir pilot klasörü ya da --pdf belirtilmelidir")

    form_sonuclari: list[dict] = []
    rapor_motor_adi = args.motor

    if args.geometri:
        if not args.pdf or not args.sablon:
            ap.error("--geometri ile birlikte --pdf ve boş şablon için --sablon belirtilmelidir")
        sozlesme = sozlesme_okuyucu.sozlesme_yukle(args.geometri, args.sablon)
        motor = _motor_sec(args) if args.motor is not None else None
        form_sonuclari.append(sozlesme_form_oku(
            args.pdf,
            sozlesme,
            form_id=args.form_id,
            sayfa_gruplamasi=args.gruplama,
            kirpim_klasoru=args.kirpim_klasoru,
            motor=motor,
        ))
        rapor_motor_adi = f"sozlesme+{motor.ad}" if motor is not None else "sozlesme"
    elif args.klasor:
        motor = _motor_sec(args)
        rapor_motor_adi = motor.ad
        with open(os.path.join(args.klasor, "beklenen.json"), encoding="utf-8") as f:
            beklenen = json.load(f)
        sablon_yolu = args.sablon or os.path.join(args.klasor, "temiz.pdf")
        sablon = olcek_okuyucu.sablon_yukle(sablon_yolu)
        sablon_surumu = beklenen.get("sablon_surumu", "mevcut-2026-11")
        for idx, senaryo in enumerate(beklenen["senaryolar"], 1):
            yol = os.path.join(args.klasor, senaryo["girdi"])
            gruplama = senaryo.get("girdi_baglami", {}).get("sayfa_gruplamasi")
            form_sonuclari.append(form_oku(
                yol,
                sablon,
                form_id=f"PILOT-{idx:04d}",
                sablon_surumu=sablon_surumu,
                motor=motor,
                sayfa_gruplamasi=gruplama,
                kirpim_klasoru=args.kirpim_klasoru,
            ))
    else:
        if not args.sablon:
            ap.error("--pdf ile birlikte --sablon belirtilmelidir")
        motor = _motor_sec(args)
        rapor_motor_adi = motor.ad
        sablon = olcek_okuyucu.sablon_yukle(args.sablon)
        form_sonuclari.append(form_oku(
            args.pdf,
            sablon,
            form_id=args.form_id,
            motor=motor,
            sayfa_gruplamasi=args.gruplama,
            kirpim_klasoru=args.kirpim_klasoru,
        ))

    if args.cikti:
        disa_aktar(form_sonuclari, args.cikti)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(rapor_olustur(form_sonuclari, rapor_motor_adi))
    return 0


if __name__ == "__main__":
    sys.exit(main())
