@echo off
rem Anket Tarama demo baslaticisi (Windows). Cift tiklayin.
rem Ilk acilista Python paketlerini kurar; Ollama modelleri eksikse indirir.
setlocal
chcp 65001 >nul

for %%I in ("%~dp0..") do set "KOK=%%~fI"
cd /d "%KOK%"

set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=python"

if not defined PY (
  echo Python 3.10 veya ustu bulunamadi.
  echo Python 3.12yi https://www.python.org/downloads/ adresinden kurun; kurulumda "Add python.exe to PATH" kutusunu isaretleyin.
  pause
  exit /b 1
)

%PY% uygulama\kurulum.py %*
if errorlevel 1 pause
