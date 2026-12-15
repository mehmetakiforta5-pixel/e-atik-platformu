"""Ekonomik değer hesaplama.

ÖNEMLİ: Burada hesaplanan değer BRÜT MATERYAL DEĞERİDİR (miktar × birim fiyat).
Bu, geri dönüşüm kârı DEĞİLDİR. Gerçek kâr için toplama, taşıma, enerji, işleme
ve arıtma maliyetleri düşülmelidir. Bu maliyetler kullanıcıdan ayrıca alınır.
"""

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from ewaste import config
from ewaste.services import ServiceError
from ewaste.services.materials import get_material, latest_price
from ewaste.units import to_grams


@dataclass
class ValueLine:
    material_code: str
    material_name: str
    quantity_g: float
    min_g: float | None
    max_g: float | None
    value_type: str
    price_per_kg: float | None
    price_date: str | None
    price_source: str | None
    value: float | None
    value_min: float | None
    value_max: float | None
    warning: str | None = None


@dataclass
class ValuationResult:
    currency: str
    lines: list[ValueLine] = field(default_factory=list)
    gross_value: float = 0.0
    gross_min: float | None = None
    gross_max: float | None = None
    costs: dict[str, float] = field(default_factory=dict)
    total_cost: float = 0.0
    net_value: float = 0.0
    warnings: list[str] = field(default_factory=list)
    basis: str = "icerik"  # "icerik" (teorik içerik) veya "geri_kazanilabilir"

    @property
    def missing_price_materials(self) -> list[str]:
        return [ln.material_name for ln in self.lines if ln.price_per_kg is None]


def _line(session: Session, material, quantity_g, min_g=None, max_g=None, value_type="tahmin") -> ValueLine:
    mat = get_material(session, material)
    price = latest_price(session, mat)
    line = ValueLine(
        material_code=mat.code,
        material_name=mat.name_tr,
        quantity_g=quantity_g,
        min_g=min_g,
        max_g=max_g,
        value_type=value_type,
        price_per_kg=None,
        price_date=None,
        price_source=None,
        value=None,
        value_min=None,
        value_max=None,
    )
    if price is None:
        line.warning = "Fiyat tanımlı değil; değere dahil edilmedi."
        return line
    if price.currency != config.CURRENCY:
        line.warning = f"Fiyat {price.currency} cinsinden; sistem para birimi {config.CURRENCY}. Dahil edilmedi."
        return line
    line.price_per_kg = price.price_per_kg
    line.price_date = price.price_date.isoformat()
    line.price_source = price.source
    line.value = quantity_g / 1000 * price.price_per_kg
    if min_g is not None and max_g is not None:
        line.value_min = min_g / 1000 * price.price_per_kg
        line.value_max = max_g / 1000 * price.price_per_kg
    if price.is_stale:
        line.warning = f"Fiyat {price.age_days} gün önceye ait ({line.price_date}); güncellenmeli."
    return line


def _finish(result: ValuationResult, costs: dict[str, float] | None) -> ValuationResult:
    priced = [ln for ln in result.lines if ln.value is not None]
    result.gross_value = sum(ln.value for ln in priced)
    # Aralık: aralığı olmayan satırlar için tipik değer hem alt hem üst sınır sayılır
    if any(ln.value_min is not None for ln in priced):
        result.gross_min = sum(ln.value_min if ln.value_min is not None else ln.value for ln in priced)
        result.gross_max = sum(ln.value_max if ln.value_max is not None else ln.value for ln in priced)
    costs = {k: float(v) for k, v in (costs or {}).items() if v}
    if any(v < 0 for v in costs.values()):
        raise ServiceError("Maliyetler negatif olamaz.")
    result.costs = costs
    result.total_cost = sum(costs.values())
    result.net_value = result.gross_value - result.total_cost

    if result.missing_price_materials:
        result.warnings.append(
            "Fiyatı olmayan materyaller toplam değere dahil edilmedi: " + ", ".join(result.missing_price_materials)
        )
    if any(ln.warning and "gün önceye" in ln.warning for ln in result.lines):
        result.warnings.append(
            "Kullanılan fiyatların bazıları eski. Sonuç yalnızca örnek niteliğindedir; "
            "Yönetim > Fiyatlar bölümünden güncel fiyat girin."
        )
    if not costs:
        result.warnings.append(
            "Maliyet girilmedi: gösterilen değer BRÜT materyal değeridir, geri dönüşüm kârı değildir."
        )
    return result


def calculate_value(
    session: Session,
    items: list[dict],
    costs: dict[str, float] | None = None,
) -> ValuationResult:
    """Serbest hesaplama: items = [{"material": "bakır", "quantity": 100, "unit": "g"}, ...]

    Örn. 100 g bakır + 20 g alüminyum + 5 g demir.
    """
    if not items:
        raise ServiceError("En az bir materyal girilmelidir.")
    result = ValuationResult(currency=config.CURRENCY)
    for it in items:
        grams = to_grams(it["quantity"], it.get("unit", "g"))
        result.lines.append(_line(session, it["material"], grams, value_type=it.get("value_type", "kullanici")))
    return _finish(result, costs)


def value_record(
    session: Session,
    record,
    basis: str = "icerik",
    costs: dict[str, float] | None = None,
) -> ValuationResult:
    """Bir kaydın ekonomik değeri.

    basis="icerik": cihazdaki teorik materyal içeriği
    basis="geri_kazanilabilir": yalnızca geri kazanım oranı tanımlı materyaller × oran
    """
    if basis not in ("icerik", "geri_kazanilabilir"):
        raise ServiceError("basis 'icerik' veya 'geri_kazanilabilir' olmalıdır.")
    result = ValuationResult(currency=config.CURRENCY, basis=basis)
    for rm in record.materials:
        if basis == "icerik":
            q, mn, mx = rm.quantity_g, rm.min_g, rm.max_g
        else:
            if rm.recoverable_g is None:
                continue
            rate = rm.recoverable_g / rm.quantity_g if rm.quantity_g else 0
            q = rm.recoverable_g
            mn = rm.min_g * rate if rm.min_g is not None else None
            mx = rm.max_g * rate if rm.max_g is not None else None
        result.lines.append(_line(session, rm.material, q, mn, mx, value_type=rm.value_type))
    if not result.lines:
        result.warnings.append(
            "Hesaplanacak materyal yok. Önce analiz yapın"
            + (" veya geri kazanım oranlarını tanımlayın." if basis == "geri_kazanilabilir" else ".")
        )
    return _finish(result, costs)
