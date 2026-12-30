"""Çift tık başlatıcısının ilk adımı: Python ortamını hazırla, sonra uygulamayı başlat.

Yalnız standart kütüphaneyle çalışır; böylece temiz bir bilgisayarda, paketler kurulmadan
önce de çağrılabilir. `uygulamayi_baslat.command` (macOS) ve `uygulamayi_baslat.bat` (Windows)
bu dosyayı sistemdeki Python ile çalıştırır.

- `.venv` yoksa oluşturur ve `requirements.txt`'i kurar.
- `requirements.txt` değiştiyse (özet damgası tutmuyorsa) paketleri yeniden kurar.
- Ardından `.venv` içindeki Python ile `python -m uygulama.baslat` çalıştırır; ek argümanlar aynen geçer.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import subprocess
import sys
import venv

KOK = Path(__file__).resolve().parents[1]
EN_AZ_PYTHON = (3, 10)


def venv_python(venv_dizini: Path) -> Path:
    return venv_dizini / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def gereksinim_ozeti(gereksinim: Path) -> str:
    return hashlib.sha256(gereksinim.read_bytes()).hexdigest()


def kurulum_gerekli(venv_dizini: Path, gereksinim: Path) -> bool:
    damga = venv_dizini / ".gereksinim-ozeti"
    if not venv_python(venv_dizini).is_file() or not damga.is_file():
        return True
    return damga.read_text(encoding="utf-8").strip() != gereksinim_ozeti(gereksinim)


def ortami_kur(venv_dizini: Path, gereksinim: Path) -> None:
    if not venv_python(venv_dizini).is_file():
        print("İlk açılış: Python ortamı hazırlanıyor (.venv)...", flush=True)
        venv.create(venv_dizini, with_pip=True)
    print("Gerekli Python paketleri kuruluyor. Yalnız ilk açılışta, birkaç dakika sürebilir...", flush=True)
    subprocess.check_call([
        str(venv_python(venv_dizini)), "-m", "pip", "install",
        "--disable-pip-version-check", "--quiet", "-r", str(gereksinim),
    ])
    (venv_dizini / ".gereksinim-ozeti").write_text(gereksinim_ozeti(gereksinim), encoding="utf-8")
    print("Python paketleri hazır.", flush=True)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if sys.version_info < EN_AZ_PYTHON:
        surum = ".".join(map(str, sys.version_info[:3]))
        print(f"Python {surum} çok eski; en az 3.10 gerekli (önerilen 3.12): https://www.python.org/downloads/")
        return 1
    venv_dizini = KOK / ".venv"
    gereksinim = KOK / "requirements.txt"
    try:
        if kurulum_gerekli(venv_dizini, gereksinim):
            ortami_kur(venv_dizini, gereksinim)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"Python paketleri kurulamadı: {exc}")
        print("İnternet bağlantısını kontrol edip başlatıcıyı yeniden çalıştırın.")
        return 1
    komut = [str(venv_python(venv_dizini)), "-m", "uygulama.baslat", *(sys.argv[1:] if argv is None else argv)]
    try:
        return subprocess.call(komut, cwd=KOK)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
