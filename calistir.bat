@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv (
  echo Python sanal ortami olusturuluyor...
  python -m venv .venv || (echo Python bulunamadi. https://www.python.org/downloads/ adresinden kurun. & pause & exit /b 1)
  .venv\Scripts\python -m pip install -q -r requirements.txt
)
set PYTHONPATH=%~dp0src
if not exist logs mkdir logs
.venv\Scripts\python -m rekabet.feed
echo.
echo Bitti. Sonuclar: data\processed\scope_models.csv
pause
