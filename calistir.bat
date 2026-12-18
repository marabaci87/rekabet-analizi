@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv (
  echo Python sanal ortami olusturuluyor...
  python -m venv .venv || (echo Python bulunamadi. https://www.python.org/downloads/ adresinden kurun. & pause & exit /b 1)
)
.venv\Scripts\python -m pip install -q -r requirements.txt
set PYTHONPATH=%~dp0src
echo [1/2] Feed okunuyor...
.venv\Scripts\python -m rekabet.feed || (pause & exit /b 1)
echo [2/2] Pazaryerleri taraniyor (Chrome penceresi acilacak, kapatmayin)...
.venv\Scripts\python -m rekabet.prices
echo.
echo Bitti. Rapor outputs klasorunde.
pause
