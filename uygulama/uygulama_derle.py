"""Python gerektirmeyen masaüstü uygulamasını derle: macOS'ta `.dmg`, Windows'ta kurulum `.exe`'si (#163).

    python -m pip install -r requirements-derleme.txt
    python -m uygulama.uygulama_derle v0.2

Her sistem kendi paketini üretir (çapraz derleme yok); yayımlanan paketleri
`.github/workflows/uygulama-derle.yml` GitHub makinelerinde derler. Windows'ta Inno Setup 6 gerekir.
Çıktı: `dist-surum/`.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

from .surum_paketle import KOK, _web_derle

AD = "Anket Tarama"
PAKET = KOK / "uygulama" / "paket"


def cikti_adi(surum: str, sistem: str, mimari: str) -> str:
    """İndirme dosyasının uzantısız adı."""
    if sistem == "Darwin":
        return f"Anket-Tarama-{surum}-Mac-{'AppleSilicon' if mimari == 'arm64' else 'Intel'}"
    return f"Anket-Tarama-{surum}-Windows-Kurulum"


def _dmg(uygulama: Path, hedef: Path) -> None:
    with tempfile.TemporaryDirectory() as gecici:
        kaynak = Path(gecici) / AD
        kaynak.mkdir()
        subprocess.run(["ditto", str(uygulama), str(kaynak / uygulama.name)], check=True)
        (kaynak / "Applications").symlink_to("/Applications")
        subprocess.run(["hdiutil", "create", "-quiet", "-ov", "-volname", AD, "-srcfolder", str(kaynak),
                        "-format", "UDZO", str(hedef)], check=True)


def _inno_bul() -> str:
    adaylar = [shutil.which("ISCC"), *(str(Path(os.environ.get(d, "")) / "Inno Setup 6" / "ISCC.exe")
                                       for d in ("ProgramFiles(x86)", "ProgramFiles"))]
    for aday in adaylar:
        if aday and Path(aday).is_file():
            return aday
    raise SystemExit("Inno Setup 6 (ISCC.exe) bulunamadı: https://jrsoftware.org/isdl.php")


def _windows_kurulumu(klasor: Path, surum: str, hedef: Path, is_klasoru: Path) -> None:
    from PIL import Image

    simge = is_klasoru / "simge.ico"
    Image.open(PAKET / "simge.png").save(simge, sizes=[(b, b) for b in (16, 24, 32, 48, 64, 128, 256)])
    subprocess.run([_inno_bul(), "/Qp", f"/DSurum={surum.lstrip('v')}", f"/DKaynak={klasor}", f"/DSimge={simge}",
                    f"/DCikti={hedef.parent}", f"/DDosyaAdi={hedef.stem}", str(PAKET / "kurulum.iss")], check=True)


def derle(surum: str, cikti: Path, yalniz_uygulama: bool = False) -> Path:
    sistem = platform.system()
    if sistem not in ("Darwin", "Windows"):
        raise SystemExit("Masaüstü paketi yalnız macOS ve Windows'ta derlenir.")
    _web_derle()
    cikti = cikti.resolve()
    is_klasoru = cikti / "derleme"
    cikti.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
                    "--distpath", str(cikti / "uygulama"), "--workpath", str(is_klasoru),
                    str(PAKET / "anket_tarama.spec")],
                   cwd=KOK, check=True, env=dict(os.environ, ANKET_SURUM=surum))
    uygulama = cikti / "uygulama" / (f"{AD}.app" if sistem == "Darwin" else AD)
    if yalniz_uygulama:
        return uygulama
    ad = cikti_adi(surum, sistem, platform.machine())
    if sistem == "Darwin":
        hedef = cikti / f"{ad}.dmg"
        _dmg(uygulama, hedef)
    else:
        hedef = cikti / f"{ad}.exe"
        _windows_kurulumu(uygulama, surum, hedef, is_klasoru)
    return hedef


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("surum", help="sürüm etiketi, ör. v0.2")
    ap.add_argument("--cikti", type=Path, default=KOK / "dist-surum")
    ap.add_argument("--yalniz-uygulama", action="store_true", help="dmg/kurulum dosyası üretme")
    args = ap.parse_args(argv)
    print(derle(args.surum, args.cikti, args.yalniz_uygulama))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
