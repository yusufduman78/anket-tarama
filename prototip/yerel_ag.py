"""Bu bilgisayardaki servislere (Ollama, uygulamanın kendi sunucusu) bağlantı.

`urllib.request.urlopen` Windows ve macOS'un vekil sunucu (proxy) ayarını da uygular. Vekil tanımlı bir
kurum bilgisayarında `127.0.0.1` isteği vekile gidebilir: Ollama bulunamaz, el yazısı görüntüsü
bilgisayardan çıkar. Yerel istekler bu yüzden vekili hiç kullanmaz. İnternetten indirmelerde kullanmayın.
"""
from __future__ import annotations

import urllib.request

_ACICI = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def yerel_ac(istek: str | urllib.request.Request, timeout: float):
    """`urlopen` gibi, ama sistemin vekil sunucu ayarını kullanmadan."""
    return _ACICI.open(istek, timeout=timeout)
