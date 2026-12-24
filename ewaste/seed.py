"""Başlangıç verilerini (data/*.csv) veritabanına yükler.

Tekrar çalıştırmak güvenlidir: var olan kayıtlar kodlarına göre güncellenir, kopya oluşmaz.
Fiyatlar ise geçmiş tutulduğu için yalnızca aynı tarih+kaynak yoksa eklenir.
"""

import csv
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ewaste import config
from ewaste.models import (
    Category,
    CompositionProfile,
    Material,
    MaterialPrice,
    Source,
    TrainingSample,
)


def _read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return [{k: (v.strip() if isinstance(v, str) else v) for k, v in row.items()} for row in csv.DictReader(f)]


def _float_or_none(value: str | None) -> float | None:
    return float(value) if value not in (None, "") else None


def _bool(value: str | None) -> bool:
    return str(value).strip() in ("1", "true", "True", "evet")


def seed_all(session: Session, data_dir: Path | None = None) -> dict:
    """Tüm başlangıç verisini yükler ve kaç kayıt işlendiğini döndürür."""
    data_dir = data_dir or config.DATA_DIR
    counts = {}

    # 1) Kaynaklar
    sources = {}
    for row in _read_csv(data_dir / "sources.csv"):
        obj = session.scalar(select(Source).where(Source.code == row["code"])) or Source(code=row["code"])
        obj.short_name = row["short_name"]
        obj.citation = row["citation"]
        obj.link = row["link"] or None
        obj.source_type = row["source_type"]
        obj.note = row["note"] or None
        session.add(obj)
        sources[row["code"]] = obj
    session.flush()
    counts["kaynak"] = len(sources)

    # 2) Materyaller
    materials = {}
    for row in _read_csv(data_dir / "materials.csv"):
        obj = session.scalar(select(Material).where(Material.code == row["code"])) or Material(code=row["code"])
        obj.name_tr = row["name_tr"]
        obj.symbol = row["symbol"] or None
        obj.aliases = row["aliases"]
        obj.is_hazardous = _bool(row["is_hazardous"])
        obj.is_critical_raw_material = _bool(row["is_critical_raw_material"])
        obj.used_in = row["used_in"] or None
        obj.recovery_method = row["recovery_method"] or None
        obj.environmental_note = row["environmental_note"] or None
        session.add(obj)
        materials[row["code"]] = obj
    session.flush()
    counts["materyal"] = len(materials)

    # 3) Kategoriler
    categories = {}
    for row in _read_csv(data_dir / "categories.csv"):
        obj = session.scalar(select(Category).where(Category.code == row["code"])) or Category(code=row["code"])
        obj.name_tr = row["name_tr"]
        obj.description = row["description"] or None
        obj.typical_weight_kg = _float_or_none(row["typical_weight_kg"])
        obj.weight_source_id = sources[row["weight_source"]].id if row["weight_source"] else None
        obj.contains_battery_risk = _bool(row["contains_battery_risk"])
        obj.kind = row.get("kind") or "cihaz"
        obj.min_weight_kg = _float_or_none(row.get("min_weight_kg"))
        obj.max_weight_kg = _float_or_none(row.get("max_weight_kg"))
        obj.review_weight_kg = _float_or_none(row.get("review_weight_kg"))
        obj.max_payout_tl = _float_or_none(row.get("max_payout_tl"))
        session.add(obj)
        categories[row["code"]] = obj
    session.flush()
    counts["kategori"] = len(categories)

    # 4) Bileşim profilleri
    n = 0
    for row in _read_csv(data_dir / "composition_profiles.csv"):
        cat = categories[row["category_code"]]
        mat = materials[row["material_code"]]
        src = sources[row["source_code"]]
        obj = session.scalar(
            select(CompositionProfile).where(
                CompositionProfile.category_id == cat.id,
                CompositionProfile.material_id == mat.id,
                CompositionProfile.source_id == src.id,
            )
        ) or CompositionProfile(category_id=cat.id, material_id=mat.id, source_id=src.id)
        obj.typical_g_per_kg = float(row["typical_g_per_kg"])
        obj.min_g_per_kg = _float_or_none(row["min_g_per_kg"])
        obj.max_g_per_kg = _float_or_none(row["max_g_per_kg"])
        obj.data_type = row["data_type"]
        obj.note = row["note"] or None
        session.add(obj)
        n += 1
    counts["bilesim_profili"] = n

    # 5) Fiyatlar (geçmiş korunur)
    n = 0
    for row in _read_csv(data_dir / "prices.csv"):
        mat = materials[row["material_code"]]
        src = sources[row["source_code"]]
        price_date = date.fromisoformat(row["price_date"])
        exists = session.scalar(
            select(MaterialPrice).where(
                MaterialPrice.material_id == mat.id,
                MaterialPrice.price_date == price_date,
                MaterialPrice.source_id == src.id,
            )
        )
        if not exists:
            session.add(
                MaterialPrice(
                    material_id=mat.id,
                    price_per_kg=float(row["price_per_kg"]),
                    currency=row["currency"],
                    price_date=price_date,
                    source_id=src.id,
                    note=row["note"] or None,
                )
            )
            n += 1
    counts["yeni_fiyat"] = n

    # 6) Yapay zekâ başlangıç eğitim verisi
    n = 0
    existing = {(t.text, t.category_id) for t in session.scalars(select(TrainingSample))}
    for row in _read_csv(data_dir / "training" / "device_names.csv"):
        cat = categories[row["category_code"]]
        if (row["text"], cat.id) not in existing:
            session.add(TrainingSample(text=row["text"], category_id=cat.id, origin="seed"))
            existing.add((row["text"], cat.id))
            n += 1
    counts["yeni_egitim_ornegi"] = n

    # 7) Varsayılan ayarlar (yalnızca eksik olanlar eklenir; yöneticinin değiştirdikleri korunur)
    from ewaste.services.settings import ensure_defaults

    counts["yeni_ayar"] = ensure_defaults(session)

    session.flush()
    return counts
