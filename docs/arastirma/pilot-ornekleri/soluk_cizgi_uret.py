"""temiz.pdf'ten soluk-cizgi.pdf üretir.

Sayfa 1: OLCEK_01 ile OLCEK_02 arasındaki yatay ayırıcı çizgi tamamen silinir.
Sayfa 2: OLCEK_16 ile OLCEK_17 arasındaki yatay çizgi soluklaştırılır ve aralıklı kesilir.
Diğer her şey (işaretler, metinler, dikey çizgiler) değişmez.
"""
import sys
import numpy as np
import cv2
import pymupdf

src, dst, preview_dir = sys.argv[1], sys.argv[2], sys.argv[3]

# (sayfa, y0, y1, işlem) — y değerleri 150 dpi sayfa görüntüsünde piksel
DEGISIKLIKLER = [
    (0, 538, 545, "sil"),     # OLCEK_01 / OLCEK_02 ayırıcısı
    (1, 297, 303, "soluk"),   # OLCEK_16 / OLCEK_17 ayırıcısı
]

def yatay_maske(gray):
    bw = (gray < 160).astype(np.uint8) * 255
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (60, 1))
    return cv2.morphologyEx(bw, cv2.MORPH_OPEN, k) > 0

doc = pymupdf.open(src)
out = pymupdf.open()
for pno, page in enumerate(doc):
    xref = page.get_images(full=True)[0][0]
    info = doc.extract_image(xref)
    gray = cv2.imdecode(np.frombuffer(info["image"], np.uint8), cv2.IMREAD_GRAYSCALE)
    color = cv2.imdecode(np.frombuffer(info["image"], np.uint8), cv2.IMREAD_COLOR)
    mask = yatay_maske(gray)
    for p, y0, y1, islem in DEGISIKLIKLER:
        if p != pno:
            continue
        band = np.zeros_like(mask)
        band[y0:y1 + 1, :] = mask[y0:y1 + 1, :]
        if islem == "sil":
            color[band] = 255
        elif islem == "soluk":
            color[band] = 215
            xs = np.arange(color.shape[1])
            gap = (xs % 45) < 18          # her 45 pikselde 18 piksellik boşluk
            cols = np.zeros_like(band)
            cols[:, gap] = True
            color[band & cols] = 255
    cv2.imwrite(f"{preview_dir}/soluk_p{pno + 1}.png", color)
    ok, png = cv2.imencode(".png", color)
    newp = out.new_page(width=page.rect.width, height=page.rect.height)
    newp.insert_image(newp.rect, stream=png.tobytes())
out.save(dst, garbage=4, deflate=True)
print("yazıldı:", dst, "sayfa:", len(out))
