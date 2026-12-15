@echo off
chcp 65001 >nul
cd /d "%~dp0"
title E-Atik Platformu

REM Python'u bul: once "py" baslaticisi, sonra "python" denenir.
REM (Microsoft Store'un sahte "python" kisayolu --version testinde basarisiz olur, bu yuzden atlanir.)
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY (
    python --version >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo.
    echo [HATA] Python bulunamadi.
    echo python.org/downloads adresinden Python 3.12 indirip kurun.
    echo Kurulumun ilk ekraninda "Add python.exe to PATH" kutusunu MUTLAKA isaretleyin.
    echo Kurduktan sonra VS Code'u tamamen kapatip yeniden acin.
    echo.
    pause
    exit /b 1
)
echo Python bulundu:
%PY% --version

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Sanal ortam olusturuluyor...
    %PY% -m venv .venv
    if errorlevel 1 goto hata
)

if not exist ".venv\kurulum_tamam" (
    echo [2/3] Paketler yukleniyor - ilk seferde birkac dakika surebilir...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto hata
    echo ok> ".venv\kurulum_tamam"
)

if not exist "instance\ewaste.db" (
    echo [3/3] Veritabani kuruluyor ve yapay zeka modeli egitiliyor...
    ".venv\Scripts\python.exe" scripts\init_db.py
    if errorlevel 1 goto hata
)

echo.
echo Program aciliyor. Tarayicida http://localhost:8501 adresi acilacak.
echo Kapatmak icin bu pencereyi kapatin.
echo.
".venv\Scripts\python.exe" -m streamlit run app\streamlit_app.py
pause
exit /b 0

:hata
echo.
echo [HATA] Kurulum tamamlanamadi. Yukaridaki mesaji kopyalayip ekip arkadasiniza veya Claude'a gonderin.
pause
exit /b 1
