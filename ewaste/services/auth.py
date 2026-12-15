"""Kullanıcı yönetimi ve şifre güvenliği.

Şifreler ASLA düz metin saklanmaz. Python'un standart kütüphanesindeki PBKDF2-SHA256
algoritması ve her kullanıcıya özel rastgele "tuz" (salt) kullanılır.
"""

import hashlib
import hmac
import secrets

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ewaste.models import User
from ewaste.services import ServiceError

_ITERATIONS = 200_000
ROLES = ("user", "admin")


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), _ITERATIONS).hex()
    return f"pbkdf2_sha256${_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _algo, iterations, salt, digest = stored.split("$")
        check = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations)).hex()
        return hmac.compare_digest(check, digest)
    except (ValueError, AttributeError):
        return False


def user_count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(User)) or 0


def create_user(session: Session, username: str, password: str, role: str = "user") -> User:
    username = (username or "").strip()
    if len(username) < 3:
        raise ServiceError("Kullanıcı adı en az 3 karakter olmalıdır.")
    if len(password or "") < 8:
        raise ServiceError("Şifre en az 8 karakter olmalıdır.")
    if role not in ROLES:
        raise ServiceError("Rol 'user' veya 'admin' olmalıdır.")
    if session.scalar(select(User).where(User.username == username)):
        raise ServiceError("Bu kullanıcı adı zaten kullanılıyor.")
    user = User(username=username, password_hash=hash_password(password), role=role)
    session.add(user)
    session.flush()
    return user


def authenticate(session: Session, username: str, password: str) -> User | None:
    user = session.scalar(select(User).where(User.username == (username or "").strip()))
    if user and user.is_active and verify_password(password or "", user.password_hash):
        return user
    return None


def list_users(session: Session) -> list[User]:
    return list(session.scalars(select(User).order_by(User.username)))


def set_role(session: Session, user_id: int, role: str) -> User:
    if role not in ROLES:
        raise ServiceError("Geçersiz rol.")
    user = session.get(User, user_id)
    if user is None:
        raise ServiceError("Kullanıcı bulunamadı.")
    if user.role == "admin" and role != "admin" and _active_admin_count(session) <= 1:
        raise ServiceError("Sistemde en az bir yönetici kalmalıdır.")
    user.role = role
    return user


def set_active(session: Session, user_id: int, active: bool) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise ServiceError("Kullanıcı bulunamadı.")
    if user.role == "admin" and not active and _active_admin_count(session) <= 1:
        raise ServiceError("Son aktif yönetici devre dışı bırakılamaz.")
    user.is_active = active
    return user


def _active_admin_count(session: Session) -> int:
    return session.scalar(
        select(func.count()).select_from(User).where(User.role == "admin", User.is_active.is_(True))
    ) or 0


THEMES = ("acik", "koyu")


def set_theme(session: Session, user_id: int, theme: str) -> User:
    if theme not in THEMES:
        raise ServiceError("Tema 'acik' veya 'koyu' olmalıdır.")
    user = session.get(User, user_id)
    if user is None:
        raise ServiceError("Kullanıcı bulunamadı.")
    user.theme = theme
    session.flush()
    return user


def change_password(session: Session, user_id: int, old: str, new: str) -> None:
    user = session.get(User, user_id)
    if user is None or not verify_password(old or "", user.password_hash):
        raise ServiceError("Mevcut şifre hatalı.")
    if len(new or "") < 8:
        raise ServiceError("Yeni şifre en az 8 karakter olmalıdır.")
    user.password_hash = hash_password(new)
    session.flush()
