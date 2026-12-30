"""Derlenmiş uygulamaya giren Python bileşenlerinin lisans dosyalarını ve envanterini topla (#173).

`anket_tarama.spec` çağırır. Liste elle tutulmaz: PyInstaller'ın pakete koyduğu modüllerden çıkar.
"""
from __future__ import annotations

from importlib import metadata
from pathlib import Path
import sys
import sysconfig
from typing import Iterable

ENVANTER = "UCUNCU-TARAF.md"
LISANS_ADLARI = ("licen", "copying", "notice")
Dosya = tuple[str, str]  # paketteki yol, kaynak yol


def dagitimlar(moduller: Iterable[str]) -> list[metadata.Distribution]:
    """Üst düzey modül adlarının geldiği kurulu dağıtımlar; standart kütüphane atlanır."""
    harita = metadata.packages_distributions()
    adlar = {ad for modul in moduller for ad in harita.get(modul, ())}
    return [metadata.distribution(ad) for ad in sorted(adlar, key=str.lower)]


def lisans_dosyalari(dagitim: metadata.Distribution) -> list[Dosya]:
    """Dağıtımın kendi adlarıyla lisans ve bildirim dosyaları."""
    return [
        (yol.as_posix(), str(dagitim.locate_file(yol)))
        for yol in dagitim.files or ()
        if any(ad in yol.name.lower() for ad in LISANS_ADLARI) and yol.suffix not in (".py", ".pyc")
    ]


def python_lisansi() -> Path:
    adaylar = [Path(kok) / "LICENSE.txt" for kok in (sysconfig.get_path("stdlib"), sys.base_prefix)]
    for aday in adaylar:
        if aday.is_file():
            return aday
    raise SystemExit(f"Python lisans dosyası bulunamadı: {adaylar}")


def topla(moduller: Iterable[str], is_klasoru: Path) -> list[Dosya]:
    """Pakete eklenecek lisans dosyaları ve bunları listeleyen `UCUNCU-TARAF.md`."""
    dosyalar: list[Dosya] = [("PYTHON-LICENSE.txt", str(python_lisansi()))]
    satirlar = [
        "# Üçüncü taraf bileşenler",
        "",
        "Anket Tarama ile dağıtılan bileşenler ve lisans dosyaları. Yollar bu dosyanın klasörüne göredir.",
        "Web arayüzündeki paketler `uygulama/web/dist/lisanslar.txt` dosyasındadır.",
        "",
        f"- **Python {sys.version.split()[0]}**: `PYTHON-LICENSE.txt`",
    ]
    for dagitim in dagitimlar(moduller):
        bulunan = lisans_dosyalari(dagitim)
        if not bulunan:
            raise SystemExit(f"{dagitim.name} pakete giriyor ama kurulu dağıtımında lisans dosyası yok.")
        dosyalar += bulunan
        satirlar.append(f"- **{dagitim.name} {dagitim.version}**: " + ", ".join(f"`{hedef}`" for hedef, _ in bulunan))
    envanter = is_klasoru / ENVANTER
    envanter.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    return [*dosyalar, (ENVANTER, str(envanter))]
