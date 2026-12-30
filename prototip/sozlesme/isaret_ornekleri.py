"""Ölçek satırlarında farklı kalem işaretlerinin nasıl okunduğunu ölç (#50).

    python -m prototip.sozlesme.isaret_ornekleri paket/gelistirme

Doldurma paketi `--isaret` ile üretildiyse her kişinin ilk nüshasında 26 satıra hangi işaretin konacağı
yazar (`docs/arastirma/pilot-ornekleri/elle-doldurma-plani.md`, ikinci tur). Bu betik o nüshaları
uygulamanın okuyucusuyla okur ve sonucu işaret türüne göre sayar.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from . import okuyucu as o

TEK, BOS, INCELE = "tek seçim", "boş", "inceleme"

# (işaret türü, satır sayısı, beklenen, talimat). {a} asıl sütun, {b} ikinci sütun.
# Beklenen "inceleme" olan satırın otomatik kabul edilmesi yanlış sayılır.
ISARETLER = (
    ("tik", 3, TEK, "{a}. kutuya tik"),
    ("X", 3, TEK, "{a}. kutuya X"),
    ("daire", 3, TEK, "{a}. kutuya daire"),
    ("kısa çizgi", 3, TEK, "{a}. kutuya kısa eğik çizgi"),
    ("dolu kutu", 2, TEK, "{a}. kutunun içini karalayarak doldurun"),
    ("hafif kurşun", 2, TEK, "{a}. kutuya kurşun kalemle çok hafif tik"),
    ("kopuk X", 1, TEK, "{a}. kutuya kolları birleşmeyen X"),
    ("taşan tik", 1, INCELE, "{a}. kutuya tik; uzun ucu {b}. kutuya doğru taşsın"),
    ("sınırda", 1, INCELE, "{a}. ile {b}. kutunun tam ortasına X"),
    ("çift işaret", 2, INCELE, "{a}. ve {b}. kutulara birer tik"),
    ("iptal", 2, INCELE, "{a}. kutuya tik koyup üstünü karalayın, sonra {b}. kutuya tik"),
    ("kutuya yazı", 1, INCELE, "{a}. kutunun içine büyükçe 12 yazın"),
    ("boş", 2, BOS, "boş bırakın"),
)
SATIR_SAYISI = sum(adet for _, adet, _, _ in ISARETLER)
KOMSU = {"taşan tik", "sınırda"}


def isaret_plani(rng: random.Random) -> dict[str, dict]:
    """26 ölçek satırına işaret türü ve sütun dağıt. Türlerin sırası da her kişide farklıdır."""
    satirlar = [(tur, beklenen, talimat) for tur, adet, beklenen, talimat in ISARETLER for _ in range(adet)]
    rng.shuffle(satirlar)
    plan = {}
    for i, (tur, beklenen, talimat) in enumerate(satirlar, 1):
        a = rng.randint(1, 4 if tur in KOMSU else 5)
        b = a + 1 if tur in KOMSU else rng.choice([s for s in range(1, 6) if s != a])
        if tur == "çift işaret":
            a, b = sorted((a, b))
        plan[f"OLCEK_{i:02d}"] = {"durum": beklenen, "deger": str(a) if beklenen == TEK else None,
                                  "isaret": tur, "talimat": talimat.format(a=a, b=b)}
    return plan


def olc(klasor: Path) -> dict[str, dict]:
    """İşaret türü → satır, doğru otomatik, inceleme, yanlış otomatik (yanlış satırların listesiyle)."""
    from prototip.elyazisi.kiyasla import ADAY_FORM_KLASORU, SABLONLAR

    bek = json.loads((klasor / "beklenen.json").read_text(encoding="utf-8"))
    geometri, bos = SABLONLAR[bek["sablon_surumu"]]
    sozlesme = o.sozlesme_yukle(ADAY_FORM_KLASORU / geometri, ADAY_FORM_KLASORU / bos)
    sonuc = {tur: {"satir": 0, "dogru": 0, "inceleme": 0, "yanlis": []} for tur, *_ in ISARETLER}
    for ad, ref in bek["referans_formlar"].items():
        isaretli = {kod: r for kod, r in ref.items() if "isaret" in r}
        if not isaretli:
            continue
        okunan = {a["alan_kodu"]: a for a in o.oku(klasor / bek["dosyalar"][ad], sozlesme)["alanlar"]}
        for kod, r in isaretli.items():
            s, a = sonuc.setdefault(r["isaret"], {"satir": 0, "dogru": 0, "inceleme": 0, "yanlis": []}), okunan.get(kod)
            s["satir"] += 1
            if a is None or a["inceleme_karari"] != o.KABUL:
                s["inceleme"] += 1
            elif (a["durum"], a["deger"]) == (r["durum"], r["deger"]):
                s["dogru"] += 1
            else:
                s["yanlis"].append(f"{ad} {kod}: {a['durum']} {a['deger'] or ''}".strip())
    return sonuc


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("klasor", type=Path, help="beklenen.json bulunan klasör")
    sonuc = olc(ap.parse_args(argv).klasor)
    if not any(s["satir"] for s in sonuc.values()):
        print("Bu klasörde işaret planı olan nüsha yok (paket `--isaret` ile üretilmemiş).", file=sys.stderr)
        return 1
    print("| İşaret | Satır | Doğru otomatik | İnceleme | Yanlış otomatik |\n| --- | ---: | ---: | ---: | ---: |")
    for tur, s in sonuc.items():
        print(f"| {tur} | {s['satir']} | {s['dogru']} | {s['inceleme']} | {len(s['yanlis'])} |")
    for yanlis in (y for s in sonuc.values() for y in s["yanlis"]):
        print(f"- {yanlis}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
