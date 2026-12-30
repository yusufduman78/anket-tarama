"""Ollama'yı bulma ve arka planda başlatma (#103).

Kullanıcı Ollama'yı elle açmakla uğraşmasın: uygulama el yazısı durumunu sorduğunda Ollama
kapalıysa kendisi başlatır. Başlatma beklemez; durum ucu bir sonraki sorguda hazır olduğunu görür.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import threading
import time

YENIDEN_DENEME_SN = 30.0
# Windows'ta alt süreç penceresiz konsolla açılır; diğer sistemlerde bayrak yoktur.
PENCERESIZ = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def ollama_komutu_bul() -> str | None:
    """`ollama` komutunu PATH'te, yoksa macOS/Windows'un olağan kurulum yerlerinde ara."""
    bulunan = shutil.which("ollama")
    if bulunan:
        return bulunan
    adaylar = [
        Path("/Applications/Ollama.app/Contents/Resources/ollama"),
        # Uygulamanın kendisi kurduğunda yönetici izni istemeyen kullanıcı klasörü (#163).
        Path.home() / "Applications" / "Ollama.app" / "Contents" / "Resources" / "ollama",
        Path("/usr/local/bin/ollama"),
    ]
    yerel = os.environ.get("LOCALAPPDATA")
    if yerel:
        adaylar.append(Path(yerel) / "Programs" / "Ollama" / "ollama.exe")
    return next((str(a) for a in adaylar if a.is_file()), None)


def ollama_sunucusunu_baslat(komut: str) -> bool:
    """`ollama serve`'ü uygulamadan bağımsız (kapanınca ölmeyecek) bir süreç olarak başlat."""
    secenek: dict = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL}
    if os.name == "nt":
        # DETACHED_PROCESS kullanılmaz: konsolsuz kalan Ollama'nın her model süreci kendine görünür bir
        # terminal penceresi açar. Penceresiz konsol alt süreçlere de geçer.
        secenek["creationflags"] = PENCERESIZ | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        secenek["start_new_session"] = True
    try:
        subprocess.Popen([komut, "serve"], **secenek)
        return True
    except OSError:
        return False


class OllamaBaslatici:
    """Kapalı Ollama'yı en çok `YENIDEN_DENEME_SN`'de bir başlatmayı dener."""

    def __init__(self, etkin: bool = True):
        self.etkin = etkin
        self._kilit = threading.Lock()
        self._son_deneme: float | None = None

    def kurulu_mu(self) -> bool:
        return ollama_komutu_bul() is not None

    def baslatiliyor_mu(self) -> bool:
        son = self._son_deneme
        return son is not None and time.monotonic() - son < YENIDEN_DENEME_SN

    def baslat(self) -> bool:
        """Başlatma isteği gönderildiyse ya da yakın zamanda gönderilmişse True."""
        if not self.etkin:
            return False
        with self._kilit:
            if self.baslatiliyor_mu():
                return True
            komut = ollama_komutu_bul()
            if komut is None or not ollama_sunucusunu_baslat(komut):
                return False
            self._son_deneme = time.monotonic()
            return True
