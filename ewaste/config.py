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
CURRENCY = os.getenv("EWASTE_CURRENCY", "EUR")

# Bir fiyat bu kadar günden eskiyse arayüz uyarı gösterir.
PRICE_MAX_AGE_DAYS = int(os.getenv("EWASTE_PRICE_MAX_AGE_DAYS", "90"))

# API anahtarı: boş bırakılırsa API yazma işlemleri anahtarsız çalışır (yalnızca yerel geliştirme için).
API_KEY = os.getenv("EWASTE_API_KEY", "")

CLASSIFIER_PATH = MODELS_DIR / "category_classifier.joblib"

# Yapay zekâ sınıflandırıcısının önerisinin "emin" sayılması için gereken en düşük olasılık.
# Bunun altında kullanıcıdan onay istenir (insan denetimi).
CLASSIFIER_MIN_CONFIDENCE = float(os.getenv("EWASTE_CLASSIFIER_MIN_CONFIDENCE", "0.6"))
