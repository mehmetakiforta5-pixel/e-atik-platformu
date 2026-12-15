#!/bin/bash
# macOS / Linux başlatıcı. macOS'ta çift tıklanabilir.
cd "$(dirname "$0")" || exit 1

PY=$(command -v python3 || command -v python)
if [ -z "$PY" ]; then
    echo "[HATA] Python bulunamadı. python.org/downloads adresinden Python 3.11 veya 3.12 kurun."
    read -r -p "Kapatmak için Enter'a basın..."
    exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
    echo "[1/3] Sanal ortam oluşturuluyor..."
    "$PY" -m venv .venv || { echo "[HATA] Sanal ortam oluşturulamadı."; read -r; exit 1; }
fi

if [ ! -f ".venv/kurulum_tamam" ]; then
    echo "[2/3] Paketler yükleniyor (ilk seferde birkaç dakika sürebilir)..."
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt || { echo "[HATA] Paketler yüklenemedi."; read -r; exit 1; }
    touch .venv/kurulum_tamam
fi

if [ ! -f "instance/ewaste.db" ]; then
    echo "[3/3] Veritabanı kuruluyor ve yapay zekâ modeli eğitiliyor..."
    .venv/bin/python scripts/init_db.py || { echo "[HATA] Veritabanı kurulamadı."; read -r; exit 1; }
fi

echo
echo "Program açılıyor: http://localhost:8501  (kapatmak için bu pencerede Ctrl+C)"
.venv/bin/python -m streamlit run app/streamlit_app.py
