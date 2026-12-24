"""Materyal bileşimi tahmin motoru.

YÖNTEM (açık ve denetlenebilir):
    tahmini_miktar_g = cihaz_ağırlığı_kg × bileşim_g_per_kg   (kaynaklı profil)
    aralık           = ağırlık × min_g_per_kg ... ağırlık × max_g_per_kg (kaynak aralık veriyorsa)
    geri_kazanılabilir = tahmini_miktar × rotanın geri kazanım oranı (data/recovery_rates.csv)

Ölçüm varsa ölçüm kullanılır, tahmin yapılmaz.
Güven skoru SEZGİSEL (heuristic) bir skordur; deneysel test planında kalibre edilmelidir.
"""

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from ewaste.models import CompositionProfile, RecordMaterial, WasteRecord
from ewaste.services import ServiceError, recovery

# Veri türüne göre taban güven (kaynağın niteliği)
DATA_TYPE_BASE = {
    "olcum_literatur": 0.8,  # hakemli çalışmada laboratuvar ölçümü
    "derleme_literatur": 0.6,  # derleme / ikincil kaynak
    "manuel": 0.5,
    "varsayim": 0.3,  # kaynaksız proje varsayımı -> her zaman "Düşük" güven
}
# Ağırlığın nereden geldiğine göre çarpan
WEIGHT_FACTOR = {
    "olculdu": 1.0,  # tartıldı
    "kullanici": 0.85,  # kullanıcı yazdı ama tartılmadı
    "varsayilan": 0.6,  # kategori ortalaması kullanıldı
}
# Aralık (min-max) bilgisi yoksa belirsizlik bilinmiyor demektir -> küçük ceza
NO_RANGE_FACTOR = 0.9


def confidence_level(score: float | None) -> str:
    if score is None:
        return "—"
    if score >= 0.7:
        return "Yüksek"
    if score >= 0.45:
        return "Orta"
    return "Düşük"


@dataclass
class MaterialEstimate:
    material_code: str
    material_name: str
    value_type: str  # "tahmin" / "olcum"
    quantity_g: float
    min_g: float | None
    max_g: float | None
    recoverable_g: float | None
    confidence: float
    confidence_level: str
    source: str
    note: str


@dataclass
class EstimationResult:
    record_id: int
    ok: bool
    weight_kg: float | None
    weight_basis: str | None  # "olculdu" / "kullanici" / "varsayilan"
    items: list[MaterialEstimate] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    explanation: str = ""


def _weight_for(record: WasteRecord) -> tuple[float | None, str | None]:
    if record.weight_kg is not None:
        return record.weight_kg, ("olculdu" if record.weight_is_measured else "kullanici")
    if record.category and record.category.typical_weight_kg:
        return record.category.typical_weight_kg * max(record.quantity, 1), "varsayilan"
    return None, None


def _category_factor(record: WasteRecord) -> tuple[float, str | None]:
    """Kategori yapay zekâ ile belirlendi ve onaylanmadıysa güveni düşür."""
    if record.category_method == "yapay_zeka" and record.category_confidence is not None:
        return record.category_confidence, (
            f"Kategori yapay zekâ ile %{record.category_confidence * 100:.0f} olasılıkla belirlendi "
            "ve henüz kullanıcı tarafından onaylanmadı."
        )
    return 1.0, None


def estimate_record(session: Session, record_id: int, save: bool = True) -> EstimationResult:
    """Bir kaydın materyal bileşimini tahmin eder ve (save=True ise) sonucu kaydeder."""
    record = session.get(WasteRecord, record_id)
    if record is None:
        raise ServiceError(f"Kayıt bulunamadı: {record_id}")

    weight_kg, basis = _weight_for(record)
    result = EstimationResult(record_id=record.id, ok=False, weight_kg=weight_kg, weight_basis=basis)

    if record.item_type == "materyal":
        # Doğrudan materyal girişi: tahmin yok, girilen miktar gösterilir
        for rm in record.materials:
            rate = rm.material.recovery_rate
            if save:
                rm.recoverable_g = rm.quantity_g * rate if rate is not None else None
            result.items.append(MaterialEstimate(
                material_code=rm.material.code, material_name=rm.material.name_tr, value_type=rm.value_type,
                quantity_g=rm.quantity_g, min_g=None, max_g=None,
                recoverable_g=rm.quantity_g * rate if rate is not None else None,
                confidence=rm.confidence or 1.0,
                confidence_level="Ölçüm" if rm.value_type == "olcum" else "Beyan",
                source=rm.note or "Kullanıcı girişi", note=rm.note or "",
            ))
        result.ok = bool(result.items)
        result.explanation = "Doğrudan materyal girişi: miktar girildiği gibi kullanılır, tahmin yapılmaz."
        return result

    if record.category is None:
        result.warnings.append("Kategori belirlenmeden tahmin yapılamaz.")
        return result

    measured = {rm.material_id: rm for rm in record.materials if rm.value_type == "olcum"}

    profiles = list(
        session.scalars(select(CompositionProfile).where(CompositionProfile.category_id == record.category_id))
    )
    if not profiles and not measured:
        result.warnings.append(
            f"'{record.category.name_tr}' kategorisi için sistemde KAYNAKLI bileşim verisi yok. "
            "Tahmin üretilmedi. Ölçüm girin veya yöneticiden kaynaklı profil eklemesini isteyin."
        )
        return result

    if profiles and weight_kg is None:
        result.warnings.append(
            "Ağırlık bilinmiyor ve bu kategori için kaynaklı ortalama ağırlık yok. "
            "Miktar hesaplamak için ağırlık girin."
        )

    if basis == "varsayilan":
        src = record.category.weight_source.short_name if record.category.weight_source else "—"
        result.warnings.append(
            f"Ağırlık girilmediği için kategori ortalaması kullanıldı: "
            f"{record.category.typical_weight_kg} kg/adet × {record.quantity} adet (kaynak: {src})."
        )

    cat_factor, cat_warning = _category_factor(record)
    if cat_warning:
        result.warnings.append(cat_warning)

    # Aynı materyal için birden fazla kaynak varsa ölçüm türü daha güçlü olanı kullan
    best_profile: dict[int, CompositionProfile] = {}
    for p in profiles:
        cur = best_profile.get(p.material_id)
        if cur is None or DATA_TYPE_BASE.get(p.data_type, 0.5) > DATA_TYPE_BASE.get(cur.data_type, 0.5):
            best_profile[p.material_id] = p

    def known(material) -> float | None:
        r = recovery.known_rate(material, record.category.code)
        return r.total if r else None

    # 1) Ölçümler (her zaman öncelikli)
    for rm in measured.values():
        rate = known(rm.material)
        result.items.append(
            MaterialEstimate(
                material_code=rm.material.code,
                material_name=rm.material.name_tr,
                value_type="olcum",
                quantity_g=rm.quantity_g,
                min_g=rm.min_g,
                max_g=rm.max_g,
                recoverable_g=rm.quantity_g * rate if rate is not None else None,
                confidence=1.0,
                confidence_level="Ölçüm",
                source=rm.note or "Ölçüm",
                note="Gerçek ölçüm değeri.",
            )
        )

    # 2) Tahminler (ölçümü olmayan materyaller için)
    new_rows: list[RecordMaterial] = []
    if weight_kg is not None:
        weight_factor = WEIGHT_FACTOR[basis]
        for material_id, p in best_profile.items():
            if material_id in measured:
                continue
            qty = weight_kg * p.typical_g_per_kg
            mn = weight_kg * p.min_g_per_kg if p.min_g_per_kg is not None else None
            mx = weight_kg * p.max_g_per_kg if p.max_g_per_kg is not None else None
            has_range = mn is not None and mx is not None
            score = DATA_TYPE_BASE.get(p.data_type, 0.5) * weight_factor * cat_factor
            if not has_range:
                score *= NO_RANGE_FACTOR
            score = round(min(score, 0.99), 3)
            rate = known(p.material)
            recoverable = qty * rate if rate is not None else None
            note_parts = [p.note or ""]
            if not has_range:
                note_parts.append("Kaynak belirsizlik aralığı vermiyor.")
            note = " ".join(x for x in note_parts if x).strip()

            result.items.append(
                MaterialEstimate(
                    material_code=p.material.code,
                    material_name=p.material.name_tr,
                    value_type="tahmin",
                    quantity_g=qty,
                    min_g=mn,
                    max_g=mx,
                    recoverable_g=recoverable,
                    confidence=score,
                    confidence_level=confidence_level(score),
                    source=p.source.short_name,
                    note=note,
                )
            )
            new_rows.append(
                RecordMaterial(
                    record_id=record.id,
                    material_id=material_id,
                    value_type="tahmin",
                    quantity_g=qty,
                    min_g=mn,
                    max_g=mx,
                    recoverable_g=recoverable,
                    confidence=score,
                    source_id=p.source_id,
                    note=note,
                )
            )

    if any(i.recoverable_g is None for i in result.items):
        result.warnings.append(
            "Bazı materyallerin geri kazanım oranı tanımlı değil; bu materyaller için yalnızca "
            "cihazdaki TEORİK İÇERİK gösteriliyor (geri kazanılabilir miktar değil)."
        )

    result.items.sort(key=lambda i: i.quantity_g, reverse=True)
    result.ok = len(result.items) > 0
    result.explanation = (
        "Tahmin = ağırlık (kg) × literatürdeki bileşim (g/kg). "
        "Değerler cihazın kendisine ait ölçüm değildir; kaynak çalışmadaki ortalamalardır."
    )

    if save and weight_kg is not None:
        # Eski tahminleri sil (ölçümler kalır), yenilerini yaz
        for rm in list(record.materials):
            if rm.value_type == "tahmin":
                record.materials.remove(rm)  # delete-orphan sayesinde veritabanından da silinir
            else:  # ölçüm: geri kazanım oranı değişmiş olabilir, güncelle
                rate = known(rm.material)
                rm.recoverable_g = rm.quantity_g * rate if rate is not None else None
        session.flush()
        for row in new_rows:
            record.materials.append(row)
        if result.ok and record.status == "kayit":
            record.status = "analiz_edildi"
        session.flush()

    return result
