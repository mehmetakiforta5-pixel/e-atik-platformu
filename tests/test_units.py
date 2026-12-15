import pytest

from ewaste.units import UnitError, convert, format_grams, normalize_unit, parse_number, parse_quantity, to_grams


@pytest.mark.parametrize("q,unit,expected", [
    (100, "g", 100), (1, "kg", 1000), (250, "gram", 250), (1, "kilogram", 1000),
    (500, "mg", 0.5), (1, "ton", 1_000_000), (2, "KG", 2000), (1, "lb", 453.59237),
])
def test_to_grams(q, unit, expected):
    assert to_grams(q, unit) == pytest.approx(expected)


def test_convert_round_trip():
    assert convert(1.5, "kg", "g") == pytest.approx(1500)
    assert convert(convert(123.4, "g", "oz"), "oz", "g") == pytest.approx(123.4)


@pytest.mark.parametrize("text,expected", [("1,5", 1.5), ("1.5", 1.5), ("1.250,75", 1250.75), ("1,250.75", 1250.75)])
def test_parse_number(text, expected):
    assert parse_number(text) == pytest.approx(expected)


@pytest.mark.parametrize("text,expected", [
    ("250 gram", (250.0, "g")), ("1,5 kg", (1.5, "kg")), ("100g", (100.0, "g")), ("1 kilogramlık", (1.0, "kg")),
])
def test_parse_quantity(text, expected):
    assert parse_quantity(text) == expected


def test_errors():
    with pytest.raises(UnitError):
        normalize_unit("litre")
    with pytest.raises(UnitError):
        to_grams(-5, "g")
    with pytest.raises(UnitError):
        parse_quantity("bakır")


def test_format_grams():
    assert format_grams(0.32) == "320,0 mg"
    assert format_grams(1500) == "1,50 kg"
    assert format_grams(None) == "—"
