"""Materyal giriş/çıkış hareketleri.

İKİNCİ PROJE İLE ENTEGRASYON NOKTASI
------------------------------------
Doğal dil sistemi yalnızca metni anlayıp şu fonksiyonları çağıracak:
    "100 gram bakır girişi yap"           -> add_transaction(material="bakır", quantity=100, unit="gram", channel="nlp")
    "Son bir ayda girilen bakırı göster"  -> summarize(material="bakır", start=..., end=...)
    "Bakır ve alüminyumu karşılaştır"     -> compare(["bakır", "alüminyum"], ...)
    "50 gram bakırın değerini hesapla"    -> valuation.calculate_value(...)
Bu modül NLP'ye bağımlı DEĞİLDİR; ana proje NLP olmadan tamamen çalışır.
"""

from dataclasses import dataclass
from datetime import datetime, time, date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ewaste.models import MaterialTransaction
from ewaste.services import ServiceError
from ewaste.services.materials import get_material
from ewaste.units import normalize_unit, to_grams

CHANNELS = ("web", "api", "nlp", "makine")
DIRECTIONS = ("giris", "cikis")


def add_transaction(
    session: Session,
    material: "int | str",
    quantity: float,
    unit: str,
    direction: str = "giris",
    channel: str = "web",
    value_type: str = "olcum",
    raw_text: str | None = None,
    record_id: int | None = None,
    user_id: int | None = None,
    note: str | None = None,
    is_simulated: bool = False,
) -> MaterialTransaction:
    if direction not in DIRECTIONS:
        raise ServiceError("Yön 'giris' veya 'cikis' olmalıdır.")
    if channel not in CHANNELS:
        raise ServiceError(f"Kanal şunlardan biri olmalıdır: {', '.join(CHANNELS)}")
    if value_type not in ("olcum", "tahmin"):
        raise ServiceError("Değer türü 'olcum' veya 'tahmin' olmalıdır.")
    mat = get_material(session, material)
    grams = to_grams(quantity, unit)
    if grams == 0:
        raise ServiceError("Miktar sıfır olamaz.")
    tx = MaterialTransaction(
        material_id=mat.id,
        direction=direction,
        quantity_g=grams,
        original_quantity=float(quantity),
        original_unit=normalize_unit(unit),
        value_type=value_type,
        channel=channel,
        raw_text=raw_text,
        record_id=record_id,
        user_id=user_id,
        note=note,
        is_simulated=is_simulated,
    )
    session.add(tx)
    session.flush()
    return tx


def _range(start: date | datetime | None, end: date | datetime | None):
    s = datetime.combine(start, time.min) if isinstance(start, date) and not isinstance(start, datetime) else start
    e = datetime.combine(end, time.max) if isinstance(end, date) and not isinstance(end, datetime) else end
    return s, e


def list_transactions(
    session: Session,
    material: "int | str | None" = None,
    start: date | None = None,
    end: date | None = None,
    limit: int = 500,
) -> list[MaterialTransaction]:
    q = select(MaterialTransaction).order_by(MaterialTransaction.created_at.desc()).limit(limit)
    if material is not None:
        q = q.where(MaterialTransaction.material_id == get_material(session, material).id)
    s, e = _range(start, end)
    if s:
        q = q.where(MaterialTransaction.created_at >= s)
    if e:
        q = q.where(MaterialTransaction.created_at <= e)
    return list(session.scalars(q))


@dataclass
class MaterialSummary:
    material_code: str
    material_name: str
    total_in_g: float
    total_out_g: float
    net_g: float
    count: int


def summarize(
    session: Session, material: "int | str", start: date | None = None, end: date | None = None
) -> MaterialSummary:
    mat = get_material(session, material)
    s, e = _range(start, end)
    q = (
        select(MaterialTransaction.direction, func.sum(MaterialTransaction.quantity_g), func.count())
        .where(MaterialTransaction.material_id == mat.id)
        .group_by(MaterialTransaction.direction)
    )
    if s:
        q = q.where(MaterialTransaction.created_at >= s)
    if e:
        q = q.where(MaterialTransaction.created_at <= e)
    totals = {d: (amt or 0.0, cnt) for d, amt, cnt in session.execute(q)}
    tin, cin = totals.get("giris", (0.0, 0))
    tout, cout = totals.get("cikis", (0.0, 0))
    return MaterialSummary(mat.code, mat.name_tr, tin, tout, tin - tout, cin + cout)


def compare(
    session: Session, materials: list["int | str"], start: date | None = None, end: date | None = None
) -> list[MaterialSummary]:
    if len(materials) < 2:
        raise ServiceError("Karşılaştırma için en az iki materyal gerekir.")
    return [summarize(session, m, start, end) for m in materials]
