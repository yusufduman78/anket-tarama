"""Sürüm zip'i üret: depo + derlenmiş web arayüzü + çift tık başlatıcıları.

Kullanım (depo kökünde, temiz çalışma ağacında):

    python -m uygulama.surum_paketle v0.2

Çıktı: `dist-surum/anket-tarama-<surum>.zip`. İçinde Node.js gerektirmeyen derlenmiş
arayüz (`uygulama/web/dist`), kökte "Anket Taramayi Baslat (Mac).command" ve
"Anket Taramayi Baslat (Windows).bat" ile `NASIL-ACILIR.md` bulunur. Python paketleri ve
Ollama modelleri zip'e girmez; başlatıcı ilk açılışta kurar.
"""
from __future__ import annotations

import argparse
import io
from pathlib import Path
import shutil
import subprocess
import tarfile
import time
import zipfile

KOK = Path(__file__).resolve().parents[1]
CALISTIRILABILIR = 0o755
NORMAL = 0o644

MAC_BASLATICI = """#!/usr/bin/env bash
exec "$(cd "$(dirname "$0")" && pwd)/uygulama/uygulamayi_baslat.command" "$@"
"""
WINDOWS_BASLATICI = '@echo off\r\ncall "%~dp0uygulama\\uygulamayi_baslat.bat" %*\r\n'


def _git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=KOK, check=True, capture_output=True).stdout


def _web_derle() -> Path:
    web = KOK / "uygulama" / "web"
    npm = shutil.which("npm")
    if not npm:
        raise SystemExit("npm bulunamadı: sürüm paketlemek için Node.js gerekli.")
    if not (web / "node_modules").exists():
        subprocess.run([npm, "ci"], cwd=web, check=True)
    subprocess.run([npm, "run", "build"], cwd=web, check=True)
    if not (web / "dist" / "lisanslar.txt").is_file():
        raise SystemExit("Web arayüzü paketlerinin lisans dosyası (dist/lisanslar.txt) üretilmedi.")
    return web / "dist"


def _ekle(zf: zipfile.ZipFile, ad: str, veri: bytes, kip: int, zaman: float) -> None:
    bilgi = zipfile.ZipInfo(ad, date_time=time.localtime(zaman)[:6])
    bilgi.create_system = 3  # Windows'ta da kip alanını Unix olarak işaretle.
    bilgi.external_attr = (0o100000 | kip) << 16  # Unix dosya kipi: .command çalıştırılabilir kalsın
    bilgi.compress_type = zipfile.ZIP_DEFLATED
    zf.writestr(bilgi, veri)


def paketle(surum: str, cikti_dizini: Path, kirli_izin: bool = False) -> Path:
    if not kirli_izin and _git("status", "--porcelain", "--untracked-files=no").strip():
        raise SystemExit("Çalışma ağacında commit edilmemiş değişiklik var; önce commit edin.")
    commit = _git("rev-parse", "--short", "HEAD").decode().strip()
    dist = _web_derle()
    kok_ad = f"anket-tarama-{surum}"
    cikti_dizini.mkdir(parents=True, exist_ok=True)
    hedef = cikti_dizini / f"{kok_ad}.zip"
    simdi = time.time()  # derlenmiş arayüz kaynaklardan yeni görünsün (yeniden derleme istenmesin)

    with zipfile.ZipFile(hedef, "w") as zf, tarfile.open(fileobj=io.BytesIO(_git("archive", "HEAD")), mode="r:") as tar:
        for uye in tar.getmembers():
            if not uye.isfile():
                continue
            veri = tar.extractfile(uye).read()  # type: ignore[union-attr]
            kip = CALISTIRILABILIR if uye.mode & 0o111 else NORMAL
            _ekle(zf, f"{kok_ad}/{uye.name}", veri, kip, uye.mtime)
        for dosya in sorted(p for p in dist.rglob("*") if p.is_file()):
            ad = f"{kok_ad}/uygulama/web/dist/{dosya.relative_to(dist).as_posix()}"
            _ekle(zf, ad, dosya.read_bytes(), NORMAL, simdi)
        _ekle(zf, f"{kok_ad}/Anket Taramayi Baslat (Mac).command", MAC_BASLATICI.encode(), CALISTIRILABILIR, simdi)
        _ekle(zf, f"{kok_ad}/Anket Taramayi Baslat (Windows).bat", WINDOWS_BASLATICI.encode(), NORMAL, simdi)
        notu = (KOK / "uygulama" / "NASIL-ACILIR.md").read_text(encoding="utf-8")
        notu = notu.replace("{SURUM}", surum).replace("{COMMIT}", commit)
        _ekle(zf, f"{kok_ad}/NASIL-ACILIR.md", notu.encode("utf-8"), NORMAL, simdi)
    return hedef


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("surum", help="sürüm etiketi, ör. v0.2")
    ap.add_argument("--cikti", type=Path, default=KOK / "dist-surum", help="zip'in yazılacağı klasör")
    ap.add_argument("--kirli-izin", action="store_true", help="commit edilmemiş değişiklik olsa da paketle (deneme için)")
    args = ap.parse_args(argv)
    hedef = paketle(args.surum, args.cikti, args.kirli_izin)
    print(f"{hedef} ({hedef.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
