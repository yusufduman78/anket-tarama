"""Uygulama verisinin yeri; ağır paket yüklemeden kullanılabilsin diye ayrı modülde (#19, #163)."""
from __future__ import annotations

import os
from pathlib import Path
import sys


def varsayilan_oturum_koku() -> Path:
    """Bulut eşitlemesi dışında işletim sistemine uygun yerel oturum klasörü (#19)."""
    if sys.platform == "win32":
        taban = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        taban = Path.home() / "Library" / "Application Support"
    else:
        taban = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    return taban / "anket-tarama" / "oturumlar"
