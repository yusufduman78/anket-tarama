# PyInstaller tarifi. Doğrudan değil `python -m uygulama.uygulama_derle <sürüm>` ile çalıştırılır.
import os
from pathlib import Path
import sys

from PyInstaller.utils.hooks import collect_submodules

KOK = Path(SPECPATH).resolve().parents[1]
SURUM = os.environ.get("ANKET_SURUM", "0").lstrip("v")
FORM_KLASORU = "docs/arastirma/pilot-ornekleri/aday-form"
AD = "Anket Tarama"
MAC = sys.platform == "darwin"
SIMGE = str(KOK / "uygulama" / "paket" / "simge.png")

sys.path.insert(0, SPECPATH)
import lisanslar

# Form üreticisi `sys.path` üzerinden kaynak dosya olarak yüklenir; yolları depodakiyle aynı kalmalı.
veri = [
    (str(KOK / "LICENSE"), "."),
    (str(KOK / "uygulama" / "web" / "dist"), "uygulama/web/dist"),
    (str(KOK / "prototip" / "olcek" / "soru_metinleri.json"), "prototip/olcek"),
]
for desen in ("*.json", "*-bos.pdf", "aday_form_uret.py"):
    veri += [(str(d), FORM_KLASORU) for d in sorted((KOK / FORM_KLASORU).glob(desen))]
veri += [(str(d), f"{FORM_KLASORU}/soru_turleri") for d in sorted((KOK / FORM_KLASORU / "soru_turleri").glob("*.py"))]

# PyMuPDF'in kullanmadığımız sayfa düzeni eklentisi: lisansı paketinde yazmıyor, dağıtmıyoruz.
EKLENTI = ["pymupdf.layout", "pymupdf4llm", "onnxruntime", "networkx"]

a = Analysis(
    [str(KOK / "uygulama" / "masaustu.py")],
    pathex=[str(KOK)],
    datas=veri,
    hiddenimports=["prototip.olcek.okuyucu", *collect_submodules("uygulama.api")],
    excludes=["PIL", "matplotlib", "pandas", "scipy", "IPython", "pytest", *EKLENTI],
)
for liste in (a.datas, a.binaries):
    liste[:] = [k for k in liste if not k[0].replace("\\", "/").startswith("pymupdf/layout/")]
# Pakete gerçekten giren her Python bileşeninin lisansı; lisanssız bileşen derlemeyi durdurur.
moduller = {k[0].replace("\\", "/").split("/")[0].split(".")[0] for k in (*a.pure, *a.binaries)}
var_olan = {k[0].replace("\\", "/") for k in a.datas}
a.datas += [(hedef, kaynak, "DATA") for hedef, kaynak in lisanslar.topla(moduller, Path(workpath)) if hedef not in var_olan]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=AD, console=False, icon=SIMGE, upx=False)
dizin = COLLECT(exe, a.binaries, a.datas, name=AD, upx=False)
if MAC:
    # OpenCV paketinin kitaplıkları macOS 15 ister; daha eski sistemde macOS açıkça uyarsın.
    app = BUNDLE(
        dizin,
        name=f"{AD}.app",
        icon=SIMGE,
        bundle_identifier="io.github.yusufduman78.anket-tarama",
        version=SURUM,
        info_plist={"NSHighResolutionCapable": True, "CFBundleDisplayName": AD, "LSMinimumSystemVersion": "15.0"},
    )
