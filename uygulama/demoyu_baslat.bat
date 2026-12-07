@echo off
setlocal
chcp 65001 >nul

for %%I in ("%~dp0..") do set "KOK=%%~fI"
cd /d "%KOK%"

if exist "%KOK%\.venv\Scripts\python.exe" (
  set "PY=%KOK%\.venv\Scripts\python.exe"
) else (
  set "PY=python"
)

"%PY%" -m uygulama.baslat %*
if errorlevel 1 pause
