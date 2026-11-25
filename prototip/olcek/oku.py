"""Bir formun fotoğraflarını ya da taramasını oku ve sonucu yazdır.

Kullanım:
    python -m prototip.olcek.oku --sablon sablon-1.png sablon-2.png --dogrulanmis foto-1.jpg foto-2.jpg

--sablon, okunan formların basıldığı baskının düz görüntüsüdür (sablon_hazirla.py ile hazırlanır)
ya da o baskının PDF'idir. --dogrulanmis, verilen sayfaların aynı nüshaya ait olduğu dışarıdan
biliniyorsa verilir; verilmezse çok sayfalı girdi birleştirilmez ve incelemeye gider.

Gerçek formlar yalnızca kurumun yetkilendirdiği ortamda okunur; çıktılar depoya eklenmez.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import hizalama, okuyucu


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sayfalar", nargs="+", help="formun sayfa görüntüleri ya da PDF'i")
    ap.add_argument("--sablon", nargs="+", required=True, help="şablon: PDF ya da iki sayfa görüntüsü")
    ap.add_argument("--dogrulanmis", action="store_true", help="sayfalar aynı nüshaya ait (doğrulanmış)")
    ap.add_argument("--hizalamasiz", action="store_true",
                    help="hizalama yapma (girdi şablonla aynı boyutta düz görüntü ise)")
    ap.add_argument("--json", default=None, help="ayrıntılı sonucu bu dosyaya yaz")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    sablon = okuyucu.sablon_yukle(args.sablon if len(args.sablon) > 1 else args.sablon[0])
    hizalayici = None if args.hizalamasiz else hizalama.Hizalayici(sablon)
    girdi = args.sayfalar if len(args.sayfalar) > 1 else args.sayfalar[0]
    sonuc = okuyucu.oku(girdi, sablon, "doğrulanmış" if args.dogrulanmis else None, hizalayici)

    print(f"Şablon geometrisi: {sablon.geometri.ozet()}")
    for h in sonuc.get("hizalama", []):
        print(f"Hizalama: başarılı={h['basarili']}, sayfa={h['tip']}, tutarlı eşleşme={h['tutarli_eslesme']}, "
              f"skorlar={h['skorlar']}, gerekçe={h['gerekce']}")
    for n in sonuc.get("notlar", []):
        print(f"Not: {n}")
    if not sonuc.get("birlesik_form_sayisi"):
        print(f"Form okunmadı: {sonuc.get('inceleme_gerekcesi')}")
    for a in sonuc.get("alanlar", []):
        print(f"{a['alan_kodu']}: {a['durum']:<13} {a['deger'] or '-':<5} {a['inceleme_karari']}"
              + (f" ({a['inceleme_gerekcesi']})" if a.get("inceleme_gerekcesi") else ""))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(sonuc, f, ensure_ascii=False, indent=2, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
