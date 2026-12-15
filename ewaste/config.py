"""Proje ayarları.

Ayarlar ortam değişkenlerinden (environment variables) okunur; yoksa varsayılan kullanılır.
Böylece kodu değiştirmeden veritabanını veya para birimini değiştirebilirsiniz.
"""

import os
from pathlib import Path

# Proje kök klasörü (bu dosyanın iki üst klasörü)
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
INSTANCE_DIR = BASE_DIR / "instance"  # veritabanı dosyası burada durur (GitHub'a yüklenmez)

# Varsayılan: proje içinde SQLite dosyası. PostgreSQL'e geçmek için yalnızca bu adresi değiştirin:
#   EWASTE_DATABASE_URL=postgresql+psycopg://kullanici:sifre@localhost/ewaste
DATABASE_URL = os.getenv("EWASTE_DATABASE_URL", f"sqlite:///{(INSTANCE_DIR / 'ewaste.db').as_posix()}")

# Ekonomik hesaplarda kullanılan tek para birimi. Fiyatlar bu birimde girilmelidir.
CURRENCY = os.getenv("EWASTE_CURRENCY", "TL")

# Bir fiyat bu kadar günden eskiyse arayüz uyarı gösterir.
PRICE_MAX_AGE_DAYS = int(os.getenv("EWASTE_PRICE_MAX_AGE_DAYS", "120"))

# API anahtarı: boş bırakılırsa API yazma işlemleri anahtarsız çalışır (yalnızca yerel geliştirme için).
API_KEY = os.getenv("EWASTE_API_KEY", "")

CLASSIFIER_PATH = MODELS_DIR / "category_classifier.joblib"

# Yapay zekâ önerisinin "emin" sayılması için gereken koşullar. Emin değilse kullanıcı seçer (insan denetimi).
# Kural: en olası kategori en az %40 olmalı VE ikinci tahmini en az 15 puan geçmeli.
CLASSIFIER_MIN_CONFIDENCE = float(os.getenv("EWASTE_CLASSIFIER_MIN_CONFIDENCE", "0.4"))
CLASSIFIER_MIN_MARGIN = float(os.getenv("EWASTE_CLASSIFIER_MIN_MARGIN", "0.15"))
