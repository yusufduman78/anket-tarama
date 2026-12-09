#!/usr/bin/env bash
# Anket Tarama demo başlatıcısı (macOS). Finder'da çift tıklayın.
# İlk açılışta Python paketlerini kurar; Ollama modelleri eksikse indirir.
set -uo pipefail

KOK="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KOK"

bekle() { echo; read -r -p "Kapatmak için Enter'a basın..." _ || true; }

PY=""
for aday in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$aday" >/dev/null 2>&1 \
     && "$aday" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    PY="$aday"; break
  fi
done

if [ -z "$PY" ]; then
  echo "Python 3.10 veya üstü bulunamadı."
  echo "Python 3.12'yi https://www.python.org/downloads/ adresinden kurup bu dosyayı yeniden açın."
  bekle; exit 1
fi

"$PY" uygulama/kurulum.py "$@"
durum=$?
if [ $durum -ne 0 ]; then bekle; fi
exit $durum
