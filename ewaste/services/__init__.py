"""İş kuralları (servis katmanı). Arayüz ve API yalnızca buradaki fonksiyonları çağırır."""


class ServiceError(ValueError):
    """Kullanıcıya gösterilebilecek, açıklamalı hata."""
