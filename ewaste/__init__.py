"""E-Atık Yönetim ve Geri Kazanım Analiz Platformu - çekirdek paket.

Bu paket arayüzden (Streamlit) ve API'den (FastAPI) BAĞIMSIZDIR.
Tüm iş kuralları burada durur; arayüz ve API yalnızca bu fonksiyonları çağırır.
Böylece ileride eklenecek doğal dil (NLP) sistemi de aynı fonksiyonları kullanabilir.
"""

__version__ = "0.6.0"
