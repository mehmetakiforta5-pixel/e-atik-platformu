"""Materyal veritabanı işlemleri: arama, fiyat, geri kazanım oranı."""

import unicodedata
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ewaste import config
from ewaste.models import Material, MaterialPrice, Source
from ewaste.services import ServiceError

_TR_MAP = str.maketrans({"İ": "i", "I": "ı"})


def normalize_text(text: str) -> str:
    """Türkçe uyumlu küçük harf + aksan temizleme: 'BAKIR' / 'Bakır' / 'bakir' -> 'bakir'."""
    s = (text or "").translate(_TR_MAP).lower().strip()
    s = s.replace("ı", "i")
    s = unicodedata.normalize("NFKD", s)
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def resolve_material(session: Session, text: str) -> Material | None:
    """Kullanıcının yazdığı materyal adını veritabanındaki materyale eşler.

    Kod, sembol, Türkçe ad ve takma adlarla (aliases) eşleşme yapılır.
    İkinci proje (NLP) "bakır", "Cu", "copper" yazıldığında bu fonksiyonu kullanacak.
    """
    key = normalize_text(text)
    if not key:
        return None
    for mat in session.scalars(select(Material)):
        candidates = [mat.code, mat.name_tr, mat.symbol or "", *mat.alias_list()]
        if key in {normalize_text(c) for c in candidates if c}:
            return mat
    return None


def get_material(session: Session, material: "int | str | Material") -> Material:
    """id, ad veya nesne verilebilir; bulunamazsa açıklayıcı hata verir."""
    if isinstance(material, Material):
        return material
    if isinstance(material, int):
        obj = session.get(Material, material)
    else:
        obj = resolve_material(session, material)
    if obj is None:
        raise ServiceError(f"Materyal bulunamadı: '{material}'")
    return obj


def list_materials(session: Session) -> list[Material]:
    return list(session.scalars(select(Material).order_by(Material.name_tr)))


@dataclass
class PriceInfo:
    price_per_kg: float
    currency: str
    price_date: date
    source: str
    age_days: int
    is_stale: bool


def latest_price(session: Session, material: Material) -> PriceInfo | None:
    """Materyalin en güncel tarihli fiyatı (yoksa None)."""
    price = session.scalar(
        select(MaterialPrice)
        .where(MaterialPrice.material_id == material.id)
        .order_by(MaterialPrice.price_date.desc(), MaterialPrice.created_at.desc())
        .limit(1)
    )
    if price is None:
        return None
    age = (date.today() - price.price_date).days
    return PriceInfo(
        price_per_kg=price.price_per_kg,
        currency=price.currency,
        price_date=price.price_date,
        source=price.source.short_name if price.source else "—",
        age_days=age,
        is_stale=age > config.PRICE_MAX_AGE_DAYS,
    )


def add_price(
    session: Session,
    material: "int | str | Material",
    price_per_kg: float,
    price_date: date,
    source_note: str,
    currency: str | None = None,
) -> MaterialPrice:
    """Yeni fiyat ekler (eski fiyatlar geçmiş olarak kalır). Kaynak notu zorunludur."""
    mat = get_material(session, material)
    currency = currency or config.CURRENCY
    if price_per_kg is None or price_per_kg < 0:
        raise ServiceError("Fiyat negatif olamaz.")
    if not source_note or not source_note.strip():
        raise ServiceError("Fiyatın kaynağı yazılmalıdır (örn. 'LME, 12.12.2026').")
    if price_date > date.today():
        raise ServiceError("Fiyat tarihi gelecekte olamaz.")
    manual = session.scalar(select(Source).where(Source.code == "MANUEL"))
    price = MaterialPrice(
        material_id=mat.id,
        price_per_kg=float(price_per_kg),
        currency=currency,
        price_date=price_date,
        source_id=manual.id if manual else None,
        note=source_note.strip(),
    )
    session.add(price)
    session.flush()
    return price


def set_recovery_rate(
    session: Session, material: "int | str | Material", rate: float | None, note: str | None
) -> Material:
    """Geri kazanım oranını (0-1) ayarlar. Kaynak/not zorunludur; None verilirse oran silinir."""
    mat = get_material(session, material)
    if rate is None:
        mat.recovery_rate = None
        mat.recovery_rate_note = None
        mat.recovery_rate_source_id = None
        return mat
    if not 0 <= rate <= 1:
        raise ServiceError("Geri kazanım oranı 0 ile 1 arasında olmalıdır (örn. %95 için 0.95).")
    if not note or not note.strip():
        raise ServiceError("Geri kazanım oranının kaynağı/dayanağı yazılmalıdır.")
    manual = session.scalar(select(Source).where(Source.code == "MANUEL"))
    mat.recovery_rate = float(rate)
    mat.recovery_rate_note = note.strip()
    mat.recovery_rate_source_id = manual.id if manual else None
    return mat
