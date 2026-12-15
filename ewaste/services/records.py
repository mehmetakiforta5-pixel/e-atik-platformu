"""E-atık kayıt işlemleri."""

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from ewaste.models import RECORD_STATUSES, Category, RecordMaterial, TrainingSample, WasteRecord
from ewaste.services import ServiceError
from ewaste.services.materials import get_material
from ewaste.units import to_grams


def list_categories(session: Session) -> list[Category]:
    return list(session.scalars(select(Category).order_by(Category.name_tr)))


def get_category(session: Session, code_or_id: "str | int") -> Category:
    if isinstance(code_or_id, int):
        cat = session.get(Category, code_or_id)
    else:
        cat = session.scalar(select(Category).where(Category.code == code_or_id))
    if cat is None:
        raise ServiceError(f"Kategori bulunamadı: '{code_or_id}'")
    return cat


def create_record(
    session: Session,
    name: str,
    category_code: str | None = None,
    user_id: int | None = None,
    brand: str | None = None,
    model: str | None = None,
    quantity: int = 1,
    weight_kg: float | None = None,
    weight_is_measured: bool = False,
    notes: str | None = None,
    category_method: str = "kullanici",
    category_confidence: float | None = None,
) -> WasteRecord:
    """Yeni e-atık kaydı oluşturur. Kategori boş bırakılabilir (yapay zekâ önerebilir)."""
    name = (name or "").strip()
    if not name:
        raise ServiceError("Atığın adı boş olamaz.")
    if quantity is None or int(quantity) < 1:
        raise ServiceError("Adet en az 1 olmalıdır.")
    if weight_kg is not None and weight_kg <= 0:
        raise ServiceError("Ağırlık sıfırdan büyük olmalıdır (bilinmiyorsa boş bırakın).")
    if weight_kg is None and weight_is_measured:
        raise ServiceError("Ağırlık girilmeden 'tartıldı' işaretlenemez.")
    if category_method not in ("kullanici", "yapay_zeka", "yapay_zeka_onayli"):
        raise ServiceError("Geçersiz kategori yöntemi.")

    category = get_category(session, category_code) if category_code else None
    record = WasteRecord(
        name=name,
        category_id=category.id if category else None,
        category_method=category_method if category else "kullanici",
        category_confidence=category_confidence if category else None,
        user_id=user_id,
        brand=(brand or "").strip() or None,
        model=(model or "").strip() or None,
        quantity=int(quantity),
        weight_kg=weight_kg,
        weight_is_measured=bool(weight_is_measured),
        notes=(notes or "").strip() or None,
    )
    session.add(record)
    session.flush()
    return record


def create_material_record(
    session: Session,
    material: "int | str",
    quantity: float,
    unit: str,
    user_id: int | None = None,
    is_measured: bool = True,
    notes: str | None = None,
) -> WasteRecord:
    """Doğrudan materyal girişi (örn. 500 g bakır). Tahmin yapılmaz; miktar kaydın kendisidir.

    is_measured=False ise miktar kullanıcı beyanıdır ve 'tahmin' olarak işaretlenir.
    """
    mat = get_material(session, material)
    grams = to_grams(quantity, unit)
    if grams <= 0:
        raise ServiceError("Miktar sıfırdan büyük olmalıdır.")
    record = WasteRecord(
        name=mat.name_tr,
        item_type="materyal",
        user_id=user_id,
        quantity=1,
        weight_kg=grams / 1000,
        weight_is_measured=bool(is_measured),
        status="analiz_edildi",
        notes=(notes or "").strip() or None,
    )
    rate = mat.recovery_rate
    record.materials.append(RecordMaterial(
        material_id=mat.id,
        value_type="olcum" if is_measured else "tahmin",
        quantity_g=grams,
        recoverable_g=grams * rate if rate is not None else None,
        confidence=1.0 if is_measured else 0.85,
        note="Tartılarak girildi." if is_measured else "Kullanıcı beyanı (tartılmadı).",
    ))
    session.add(record)
    session.flush()
    return record


def visible_to(user_id: int):
    """Kullanıcının görebildiği kayıtlar: kendi kayıtları + toplama noktası (ziyaretçi) kayıtları."""
    return or_(WasteRecord.user_id == user_id,
               and_(WasteRecord.user_id.is_(None), WasteRecord.origin == "toplama_noktasi"))


def get_record(session: Session, record_id: int, user_id: int | None = None, is_admin: bool = True,
               write: bool = False) -> WasteRecord:
    record = session.get(WasteRecord, record_id)
    if record is None:
        raise ServiceError(f"Kayıt bulunamadı: {record_id}")
    if not is_admin and record.user_id != user_id:
        public = record.user_id is None and record.origin == "toplama_noktasi"
        if write or not public:
            raise ServiceError("Bu kayda erişim yetkiniz yok." if not public
                               else "Toplama noktası kayıtlarını yalnızca yönetici değiştirebilir.")
    return record


def list_records(session: Session, user_id: int | None = None) -> list[WasteRecord]:
    """user_id verilirse o kullanıcının kayıtları + toplama noktası kayıtları; verilmezse hepsi."""
    q = select(WasteRecord).order_by(WasteRecord.created_at.desc())
    if user_id is not None:
        q = q.where(visible_to(user_id))
    return list(session.scalars(q))


def confirm_category(session: Session, record_id: int, category_code: str, learn: bool = True) -> WasteRecord:
    """Kullanıcı kategoriyi onaylar veya düzeltir.

    learn=True ise kayıt adı yapay zekâ için yeni bir eğitim örneği olur (insan geri bildirimi).
    """
    record = get_record(session, record_id)
    category = get_category(session, category_code)
    was_ai = record.category_method in ("yapay_zeka", "yapay_zeka_onayli")
    record.category_id = category.id
    record.category_method = "yapay_zeka_onayli" if was_ai else "kullanici"
    record.category_confidence = None
    if learn:
        exists = session.scalar(
            select(TrainingSample).where(TrainingSample.text == record.name, TrainingSample.category_id == category.id)
        )
        if not exists:
            session.add(TrainingSample(text=record.name, category_id=category.id, origin="kullanici_onayi"))
    session.flush()
    return record


def update_weight(session: Session, record_id: int, weight_kg: float | None, is_measured: bool) -> WasteRecord:
    record = get_record(session, record_id)
    if weight_kg is not None and weight_kg <= 0:
        raise ServiceError("Ağırlık sıfırdan büyük olmalıdır.")
    record.weight_kg = weight_kg
    record.weight_is_measured = bool(is_measured and weight_kg is not None)
    session.flush()
    return record


def set_status(session: Session, record_id: int, status: str) -> WasteRecord:
    if status not in RECORD_STATUSES:
        raise ServiceError(f"Geçersiz durum. Geçerli değerler: {', '.join(RECORD_STATUSES)}")
    record = get_record(session, record_id)
    record.status = status
    session.flush()
    return record


def add_measurement(
    session: Session,
    record_id: int,
    material: "int | str",
    quantity: float,
    unit: str,
    method_note: str,
) -> RecordMaterial:
    """Bir kayda GERÇEK ÖLÇÜM ekler. Ölçüm, aynı materyalin tahmininin yerini alır."""
    record = get_record(session, record_id)
    mat = get_material(session, material)
    if not method_note or not method_note.strip():
        raise ServiceError("Ölçüm yöntemi/kaynağı yazılmalıdır (örn. 'hassas terazi', 'XRF analizi').")
    grams = to_grams(quantity, unit)
    # Aynı materyalin eski ölçümünü ve tahminini kaldır
    for rm in list(record.materials):
        if rm.material_id == mat.id:
            record.materials.remove(rm)
    session.flush()
    rate = mat.recovery_rate
    row = RecordMaterial(
        material_id=mat.id,
        value_type="olcum",
        quantity_g=grams,
        recoverable_g=grams * rate if rate is not None else None,
        confidence=1.0,
        note=method_note.strip(),
    )
    record.materials.append(row)
    session.flush()
    return row


def delete_record(session: Session, record_id: int, user_id: int | None = None, is_admin: bool = True) -> None:
    record = get_record(session, record_id, user_id=user_id, is_admin=is_admin, write=True)
    session.delete(record)
    session.flush()
