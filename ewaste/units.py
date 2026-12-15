"""Birim dönüşümleri ve miktar ayrıştırma.

Sistem içinde tüm materyal miktarları GRAM olarak saklanır.
Bu modül ikinci proje (doğal dil girişi) için de ortak altyapıdır:
"1,5 kg" -> (1.5, "kg") -> 1500 g
"""

import re

# Her birimin grama çevrim katsayısı
_UNIT_TO_GRAM = {
    "mg": 0.001,
    "g": 1.0,
    "kg": 1000.0,
    "t": 1_000_000.0,
    "lb": 453.59237,
    "oz": 28.349523125,
}

# Kullanıcının yazabileceği farklı yazımlar -> standart birim
_UNIT_ALIASES = {
    "mg": "mg", "miligram": "mg", "milligram": "mg", "milligrams": "mg",
    "g": "g", "gr": "g", "gram": "g", "grams": "g", "gramm": "g",
    "kg": "kg", "kilo": "kg", "kilogram": "kg", "kilograms": "kg", "kgs": "kg",
    "t": "t", "ton": "t", "tonne": "t", "tons": "t", "tonnes": "t",
    "lb": "lb", "lbs": "lb", "pound": "lb", "pounds": "lb", "libre": "lb",
    "oz": "oz", "ons": "oz", "ounce": "oz", "ounces": "oz",
}

SUPPORTED_UNITS = sorted(_UNIT_TO_GRAM)


class UnitError(ValueError):
    """Bilinmeyen birim veya geçersiz miktar."""


def normalize_unit(unit: str) -> str:
    """'Kilogram', 'KG', 'kilo' -> 'kg'."""
    key = (unit or "").strip().lower().rstrip(".")
    # Türkçe ekleri temizle: "gramlık", "kiloluk" gibi
    for suffix in ("lık", "lik", "luk", "lük"):
        if key.endswith(suffix) and key[: -len(suffix)] in _UNIT_ALIASES:
            key = key[: -len(suffix)]
    if key not in _UNIT_ALIASES:
        raise UnitError(f"Bilinmeyen birim: '{unit}'. Desteklenen: {', '.join(SUPPORTED_UNITS)}")
    return _UNIT_ALIASES[key]


def to_grams(quantity: float, unit: str) -> float:
    """Verilen miktarı grama çevirir."""
    if quantity is None:
        raise UnitError("Miktar boş olamaz.")
    quantity = float(quantity)
    if quantity < 0:
        raise UnitError("Miktar negatif olamaz.")
    return quantity * _UNIT_TO_GRAM[normalize_unit(unit)]


def convert(quantity: float, from_unit: str, to_unit: str) -> float:
    """Bir birimden diğerine çevirir. Örn. convert(2, 'kg', 'g') -> 2000."""
    return to_grams(quantity, from_unit) / _UNIT_TO_GRAM[normalize_unit(to_unit)]


def parse_number(text: str) -> float:
    """Türkçe ve İngilizce sayı yazımlarını okur: '1,5' '1.5' '1.250,75' '1,250.75'."""
    s = str(text).strip().replace(" ", "")
    if not s:
        raise UnitError("Sayı boş.")
    if "," in s and "." in s:
        # Son görülen ayraç ondalık ayracıdır
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError as exc:
        raise UnitError(f"Sayı okunamadı: '{text}'") from exc


_QUANTITY_RE = re.compile(r"^\s*([0-9][0-9.,\s]*)\s*([a-zA-ZçğıöşüÇĞİÖŞÜ.]+)\s*$")


def parse_quantity(text: str) -> tuple[float, str]:
    """'250 gram' -> (250.0, 'g'), '1,5 kg' -> (1.5, 'kg')."""
    m = _QUANTITY_RE.match(text or "")
    if not m:
        raise UnitError(f"Miktar ifadesi anlaşılamadı: '{text}'. Örnek: '250 g' veya '1,5 kg'")
    return parse_number(m.group(1)), normalize_unit(m.group(2))


def format_grams(grams: float | None) -> str:
    """Gram değerini okunur biçimde gösterir: 0.32 -> '320 mg', 1500 -> '1,50 kg'."""
    if grams is None:
        return "—"
    if grams == 0:
        return "0 g"
    if abs(grams) < 1:
        return f"{grams * 1000:,.1f} mg".replace(",", "X").replace(".", ",").replace("X", ".")
    if abs(grams) < 1000:
        return f"{grams:,.2f} g".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{grams / 1000:,.2f} kg".replace(",", "X").replace(".", ",").replace("X", ".")
