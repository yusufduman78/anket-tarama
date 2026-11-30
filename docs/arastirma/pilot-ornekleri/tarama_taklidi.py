"""Depodaki sentetik PDF'den tekrarlanabilir tarama örnekleri üret."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np
import pymupdf


def ornek_uret(kaynak: pymupdf.Document, hedef: Path, dpi: int,
               aci: float, kayma_mm: tuple[float, float], jpeg: int) -> None:
    with pymupdf.open() as cikti:
        for sira, sayfa in enumerate(kaynak):
            goruntu = sayfa.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
            gri = np.frombuffer(goruntu.samples, dtype=np.uint8).reshape(
                goruntu.height, goruntu.width
            )
            yon = 1 if sira % 2 == 0 else -1
            merkez = ((goruntu.width - 1) / 2, (goruntu.height - 1) / 2)
            donusum = cv2.getRotationMatrix2D(merkez, yon * aci, 1.0)
            for eksen, mm in enumerate(kayma_mm):
                donusum[eksen, 2] += yon * mm * dpi / 25.4
            duzlem = cv2.warpAffine(
                gri, donusum, (goruntu.width, goruntu.height),
                flags=cv2.INTER_LINEAR, borderValue=255,
            )
            basarili, veri = cv2.imencode(
                ".jpg", duzlem, [cv2.IMWRITE_JPEG_QUALITY, jpeg]
            )
            if not basarili:
                raise RuntimeError("JPEG oluşturulamadı")
            yeni = cikti.new_page(width=sayfa.rect.width, height=sayfa.rect.height)
            yeni.insert_image(yeni.rect, stream=veri.tobytes())
        cikti.set_metadata({
            "title": f"Sentetik tarama örneği - {dpi} dpi",
            "subject": "Görüntü işleme testi için dijital olarak üretilmiştir.",
        })
        cikti.save(hedef)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kaynak", type=Path)
    parser.add_argument("hedef", type=Path)
    args = parser.parse_args()
    args.hedef.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(args.kaynak) as kaynak:
        ornek_uret(kaynak, args.hedef / "sentetik-tarama-300dpi.pdf",
                    300, 0.7, (1.5, 2.0), 85)
        ornek_uret(kaynak, args.hedef / "sentetik-tarama-200dpi.pdf",
                    200, 1.25, (2.0, 3.0), 60)


if __name__ == "__main__":
    main()
