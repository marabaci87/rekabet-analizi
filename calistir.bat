@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv (
  echo Python sanal ortami olusturuluyor...
  python -m venv .venv || (echo Python bulunamadi. https://www.python.org/downloads/ adresinden kurun. & pause & exit /b 1)
)
.venv\Scripts\python -m pip install -q -r requirements.txt
set PYTHONPATH=%~dp0src
echo [1/3] Feed okunuyor...
.venv\Scripts\python -m rekabet.feed || (pause & exit /b 1)
echo [2/3] Pazaryerleri taraniyor (Chrome penceresi acilacak, kapatmayin)...
.venv\Scripts\python -m rekabet.prices
echo [3/3] Rakip cok satanlar ve gorsel benzerlik...
.venv\Scripts\python -m rekabet.competitors
echo.
echo Bitti. Raporlar outputs klasorunde.
pause
