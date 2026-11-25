"""Ölçek okuyucusunu sentetik pilot örnekleriyle ölç.

Kullanım:
    python -m prototip.olcek.olc docs/arastirma/pilot-ornekleri [--json sonuc.json]

Her senaryo için okuyucunun çıktısını beklenen.json ile karşılaştırır ve
#4'teki ölçütlere göre bir Markdown rapor yazdırır.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import okuyucu

KABUL = "otomatik kabul"


def _ref_olcek(referans: dict) -> dict:
    return {k: v for k, v in referans.items() if k.startswith("OLCEK_")}


def senaryo_degerlendir(senaryo: dict, cikti: dict, referans: dict) -> dict:
    """Bir senaryonun sonucunu beklentiyle karşılaştır."""
    b = senaryo["beklenen"]
    ref = _ref_olcek(referans)
    alanlar = {a["alan_kodu"]: a for a in cikti.get("alanlar", [])}
    kontroller: list[tuple[str, bool, str]] = []

    def kontrol(ad, basarili, ayrinti=""):
        kontroller.append((ad, bool(basarili), ayrinti))

    if "birlesik_form_sayisi" in b:
        kontrol("birleşik form sayısı", cikti.get("birlesik_form_sayisi") == b["birlesik_form_sayisi"],
                f"beklenen {b['birlesik_form_sayisi']}, bulunan {cikti.get('birlesik_form_sayisi')}")
    if b.get("birlesik_form_sayisi") == 0:
        kontrol("form incelemeye gidiyor", cikti.get("inceleme_karari") == b.get("inceleme_karari"),
                f"gerekçe {cikti.get('inceleme_gerekcesi')}")
        otomatik = [a for a in alanlar.values() if a["inceleme_karari"] == KABUL]
        kontrol("otomatik kabul yok", not otomatik, f"{len(otomatik)} alan otomatik kabul edildi")
        return {"kontroller": kontroller, "otomatik_kabul": 0, "otomatik_kabul_hatasi": 0,
                "inceleme": "tüm form"}

    if b.get("sayfa_sira_hatasi"):
        kontrol("sayfa sıra hatası yakalandı", cikti.get("sayfa_sira_hatasi") is True)

    eksik = set(b.get("görüntü_eksik_alanlar", []))
    for kod in sorted(k for k in eksik if k.startswith("OLCEK_")):
        a = alanlar.get(kod, {})
        if a.get("durum") != "görüntü eksik":
            kontrol(f"{kod} görüntü eksik", False, f"bulunan {a.get('durum')}")
    if eksik:
        olcek_eksik = [k for k in eksik if k.startswith("OLCEK_")]
        kontrol("eksik sayfa alanları görüntü eksik",
                all(alanlar.get(k, {}).get("durum") == "görüntü eksik" for k in olcek_eksik),
                f"{len(olcek_eksik)} ölçek alanı")

    for kod in b.get("incelemeye_gidecek_alanlar", []):
        a = alanlar.get(kod)
        kontrol(f"{kod} incelemeye gidiyor", a and a["inceleme_karari"] != KABUL,
                f"bulunan {a and a['durum']}, {a and a.get('inceleme_gerekcesi')}")

    for kod in b.get("dogru_eslesmesi_beklenen_alanlar", []):
        a = alanlar.get(kod)
        r = ref.get(kod, {})
        kontrol(f"{kod} doğru ve otomatik kabul",
                a and a["inceleme_karari"] == KABUL and a["deger"] == r.get("deger"),
                f"beklenen {r.get('deger')}, bulunan {a and a['deger']}")

    for kod in b.get("dogru_okunursa_kabul_edilebilir_alanlar", []):
        a = alanlar.get(kod)
        r = ref.get(kod, {})
        uygun = a and (a["inceleme_karari"] != KABUL or a["deger"] == r.get("deger"))
        kontrol(f"{kod} doğru ya da incelemede", uygun,
                f"{a and a['inceleme_karari']}, değer {a and a['deger']}")

    if "bolunen_alan" in b:
        kod = b["bolunen_alan"]
        kayitlar = [a for a in cikti.get("alanlar", []) if a["alan_kodu"] == kod]
        kontrol(f"{kod} tek kayıt", len(kayitlar) == b.get("bolunen_alan_kayit_sayisi", 1),
                f"{len(kayitlar)} kayıt")
        if kayitlar:
            kontrol(f"{kod} doğru değer", kayitlar[0]["deger"] == ref.get(kod, {}).get("deger"),
                    f"beklenen {ref.get(kod, {}).get('deger')}, bulunan {kayitlar[0]['deger']}")

    # Genel ölçütler: otomatik kabul edilen alanlarda hata (yanlış değer ya da yanlış soru).
    otomatik = [a for a in alanlar.values() if a["inceleme_karari"] == KABUL]
    hatali = [a["alan_kodu"] for a in otomatik
              if a["alan_kodu"] in ref and (a["deger"] != ref[a["alan_kodu"]]["deger"]
                                            or a["durum"] != ref[a["alan_kodu"]]["durum"])]
    beklenen_hata = (b.get("yanlis_soru_eslesmesi_sayisi") if "yanlis_soru_eslesmesi_sayisi" in b else 0)
    kontrol("otomatik kabullerde hata yok", len(hatali) == beklenen_hata,
            f"hatalı: {', '.join(hatali) or 'yok'}")
    kontrol("26 ölçek alanı kayıtlı", len(alanlar) == okuyucu.SORU_SAYISI, f"{len(alanlar)} alan")

    return {"kontroller": kontroller, "otomatik_kabul": len(otomatik),
            "otomatik_kabul_hatasi": len(hatali),
            "inceleme": sum(1 for a in alanlar.values() if a["inceleme_karari"] != KABUL)}


def rapor(sonuclar: list[dict]) -> str:
    satirlar = ["# Ölçek okuyucu ölçümü", "",
                "| Senaryo | Kontroller | Otomatik kabul | Otomatik kabul hatası | İncelemeye giden |",
                "| --- | --- | --- | --- | --- |"]
    for s in sonuclar:
        d = s["degerlendirme"]
        gecen = sum(1 for _, ok, _ in d["kontroller"] if ok)
        satirlar.append(f"| {s['girdi']} | {gecen}/{len(d['kontroller'])} | {d['otomatik_kabul']} | "
                        f"{d['otomatik_kabul_hatasi']} | {d['inceleme']} |")
    satirlar.append("")
    for s in sonuclar:
        satirlar.append(f"## {s['girdi']}")
        for ad, ok, ayrinti in s["degerlendirme"]["kontroller"]:
            satirlar.append(f"- {'✅' if ok else '❌'} {ad}" + (f" ({ayrinti})" if ayrinti else ""))
        for n in s["cikti"].get("notlar", []):
            satirlar.append(f"- not: {n}")
        satirlar.append("")
    return "\n".join(satirlar)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("klasor", help="pilot örnekleri klasörü (beklenen.json içerir)")
    ap.add_argument("--sablon", default=None, help="şablon PDF (varsayılan: klasördeki temiz.pdf)")
    ap.add_argument("--json", default=None, help="ayrıntılı çıktıyı bu dosyaya yaz")
    args = ap.parse_args(argv)

    with open(os.path.join(args.klasor, "beklenen.json"), encoding="utf-8") as f:
        beklenen = json.load(f)
    sablon = okuyucu.sablon_yukseklikleri(args.sablon or os.path.join(args.klasor, "temiz.pdf"))
    referans = beklenen["referans_formlar"]["PILOT-A"]

    sonuclar = []
    for senaryo in beklenen["senaryolar"]:
        yol = os.path.join(args.klasor, senaryo["girdi"])
        gruplama = senaryo.get("girdi_baglami", {}).get("sayfa_gruplamasi", "doğrulanmış")
        cikti = okuyucu.oku(yol, sablon, gruplama)
        cikti["girdi"] = senaryo["girdi"]
        sonuclar.append({"girdi": senaryo["girdi"], "cikti": cikti,
                         "degerlendirme": senaryo_degerlendir(senaryo, cikti, referans)})

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump([{"girdi": s["girdi"], "cikti": s["cikti"],
                        "kontroller": s["degerlendirme"]["kontroller"]} for s in sonuclar],
                      f, ensure_ascii=False, indent=2)
    sys.stdout.reconfigure(encoding="utf-8")
    print(rapor(sonuclar))
    basarisiz = sum(1 for s in sonuclar for _, ok, _ in s["degerlendirme"]["kontroller"] if not ok)
    return 1 if basarisiz else 0


if __name__ == "__main__":
    sys.exit(main())
