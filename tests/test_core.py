"""Hesaplama tutarlılığı testleri: tahmin, ölçüm önceliği, değer, materyal hareketleri."""

from datetime import date

import pytest

from ewaste.services import ServiceError, estimation, materials, records, transactions, valuation


def test_material_resolution(session):
    for text in ["bakır", "Bakır", "BAKIR", "bakir", "Cu", "copper"]:
        assert materials.resolve_material(session, text).code == "copper"
    assert materials.resolve_material(session, "çelik").code == "steel"
    assert materials.resolve_material(session, "uranyum") is None


def test_estimate_is_weight_times_profile(session):
    """Tahmin = ağırlık × kaynaktaki g/kg (cep telefonu, S2: Cu 130 g/kg)."""
    rec = records.create_record(session, "Test telefon", "cep_telefonu", weight_kg=0.2, weight_is_measured=True)
    res = estimation.estimate_record(session, rec.id)
    cu = next(i for i in res.items if i.material_code == "copper")
    au = next(i for i in res.items if i.material_code == "gold")
    assert cu.quantity_g == pytest.approx(0.2 * 130)
    assert au.quantity_g == pytest.approx(0.2 * 0.32)
    assert cu.value_type == "tahmin"
    assert res.weight_basis == "olculdu"


def test_estimate_range_from_source(session):
    rec = records.create_record(session, "pcb", "telefon_devre_karti", weight_kg=0.01)
    res = estimation.estimate_record(session, rec.id)
    au = next(i for i in res.items if i.material_code == "gold")
    assert au.min_g == pytest.approx(0.01 * 0.65)
    assert au.max_g == pytest.approx(0.01 * 2.15)
    assert au.min_g <= au.quantity_g <= au.max_g


def test_default_weight_is_flagged_and_lowers_confidence(session):
    measured = records.create_record(session, "a", "cep_telefonu", weight_kg=0.12, weight_is_measured=True)
    default = records.create_record(session, "b", "cep_telefonu")
    r1 = estimation.estimate_record(session, measured.id)
    r2 = estimation.estimate_record(session, default.id)
    assert r2.weight_basis == "varsayilan"
    assert any("kategori ortalaması" in w for w in r2.warnings)
    c1 = {i.material_code: i.confidence for i in r1.items}
    c2 = {i.material_code: i.confidence for i in r2.items}
    assert all(c2[k] < c1[k] for k in c1)
    # Aynı ağırlıkta miktarlar aynı olmalı (yalnızca güven farklı)
    q1 = {i.material_code: i.quantity_g for i in r1.items}
    q2 = {i.material_code: i.quantity_g for i in r2.items}
    assert q1 == pytest.approx(q2)


def test_no_composition_data_gives_no_fake_numbers(session):
    from ewaste.models import Category
    session.add(Category(code="veri_yok", name_tr="Verisi olmayan tür", kind="parca"))
    session.flush()
    rec = records.create_record(session, "bilinmeyen parça", "veri_yok", weight_kg=0.1)
    res = estimation.estimate_record(session, rec.id)
    assert res.ok is False
    assert res.items == []
    assert any("KAYNAKLI bileşim verisi yok" in w for w in res.warnings)


def test_measurement_overrides_estimate(session):
    rec = records.create_record(session, "tel", "cep_telefonu", weight_kg=0.15, weight_is_measured=True)
    estimation.estimate_record(session, rec.id)
    records.add_measurement(session, rec.id, "bakır", 18.5, "g", "hassas terazi")
    res = estimation.estimate_record(session, rec.id)
    cu = [i for i in res.items if i.material_code == "copper"]
    assert len(cu) == 1 and cu[0].value_type == "olcum" and cu[0].quantity_g == pytest.approx(18.5)
    stored = [rm for rm in rec.materials if rm.material.code == "copper"]
    assert len(stored) == 1 and stored[0].value_type == "olcum"


def test_measurement_requires_method(session):
    rec = records.create_record(session, "tel", "cep_telefonu")
    with pytest.raises(ServiceError):
        records.add_measurement(session, rec.id, "bakır", 1, "g", "")


def test_value_example_from_project_definition(session):
    """100 g bakır + 20 g alüminyum + 5 g demir (proje tanımındaki örnek)."""
    v = valuation.calculate_value(session, [
        {"material": "bakır", "quantity": 100, "unit": "g"},
        {"material": "alüminyum", "quantity": 20, "unit": "g"},
        {"material": "demir", "quantity": 5, "unit": "g"},
    ])
    price = {m: materials.latest_price(session, materials.get_material(session, m)).price_per_kg
             for m in ("copper", "aluminium", "iron")}
    expected = 0.1 * price["copper"] + 0.02 * price["aluminium"] + 0.005 * price["iron"]
    assert v.gross_value == pytest.approx(expected)
    assert v.net_value == pytest.approx(expected)
    assert any("BRÜT" in w for w in v.warnings)


def test_costs_are_subtracted(session):
    v = valuation.calculate_value(session, [{"material": "altın", "quantity": 1, "unit": "g"}],
                                  costs={"islem": 5, "tasima": 2})
    assert v.total_cost == 7
    assert v.net_value == pytest.approx(v.gross_value - 7)


def test_missing_price_is_reported_not_guessed(session):
    v = valuation.calculate_value(session, [{"material": "lityum", "quantity": 10, "unit": "g"}])
    assert v.gross_value == 0
    assert v.lines[0].value is None
    assert "Lityum" in v.missing_price_materials


def test_new_price_is_used_and_history_kept(session):
    mat = materials.get_material(session, "copper")
    n_before = len(mat.prices)
    materials.add_price(session, "bakır", 9.0, date.today(), "test kaynağı")
    session.refresh(mat)
    assert len(mat.prices) == n_before + 1
    assert materials.latest_price(session, mat).price_per_kg == 9.0
    with pytest.raises(ServiceError):
        materials.add_price(session, "bakır", 9.0, date.today(), "")


def test_recovery_rate_applied(session):
    materials.set_recovery_rate(session, "bakır", 0.9, "test dayanağı")
    rec = records.create_record(session, "tel", "cep_telefonu", weight_kg=0.1)
    res = estimation.estimate_record(session, rec.id)
    cu = next(i for i in res.items if i.material_code == "copper")
    assert cu.recoverable_g == pytest.approx(cu.quantity_g * 0.9)
    with pytest.raises(ServiceError):
        materials.set_recovery_rate(session, "bakır", 1.5, "x")


def test_transactions_summary_and_compare(session):
    before = transactions.summarize(session, "copper")  # başka testlerin kayıtlarından bağımsız ol
    transactions.add_transaction(session, "bakır", 100, "gram", channel="nlp", raw_text="100 gram bakır girişi yap")
    transactions.add_transaction(session, "bakır", 1, "kg")
    transactions.add_transaction(session, "bakır", 50, "g", direction="cikis")
    transactions.add_transaction(session, "alüminyum", 250, "g")
    s = transactions.summarize(session, "copper")
    assert s.total_in_g - before.total_in_g == pytest.approx(1100)
    assert s.total_out_g - before.total_out_g == pytest.approx(50)
    assert s.net_g - before.net_g == pytest.approx(1050)
    cmp = transactions.compare(session, ["bakır", "alüminyum"])
    assert [c.material_code for c in cmp] == ["copper", "aluminium"]
    with pytest.raises(ServiceError):
        transactions.add_transaction(session, "bakır", 1, "g", channel="sms")


def test_record_validation(session):
    with pytest.raises(ServiceError):
        records.create_record(session, "", "cep_telefonu")
    with pytest.raises(ServiceError):
        records.create_record(session, "x", "cep_telefonu", weight_kg=-1)
    with pytest.raises(ServiceError):
        records.create_record(session, "x", "cep_telefonu", weight_is_measured=True)
    with pytest.raises(ServiceError):
        records.create_record(session, "x", "olmayan_kategori")


def test_summary_has_no_nan_when_weights_unknown(session):
    """Hata düzeltmesi: ağırlığı bilinmeyen kayıtlar panelde 'nan kg' göstermemeli."""
    import math
    from ewaste.services import stats
    records.create_record(session, "ağırlıksız pil", "batarya_li_ion")
    s = stats.summary(session)
    assert not math.isnan(s["toplam_agirlik_kg"])
    assert not math.isnan(s["brut_deger"])


def test_measured_recoverable_updates_when_rate_changes(session):
    """Hata düzeltmesi: geri kazanım oranı değişince ölçüm satırı da güncellenmeli."""
    rec = records.create_record(session, "tel", "cep_telefonu", weight_kg=0.1)
    records.add_measurement(session, rec.id, "altın", 0.05, "g", "laboratuvar")
    materials.set_recovery_rate(session, "altın", 0.8, "test")
    estimation.estimate_record(session, rec.id)
    au = next(rm for rm in rec.materials if rm.material.code == "gold")
    assert au.value_type == "olcum" and au.recoverable_g == pytest.approx(0.04)
    materials.set_recovery_rate(session, "altın", None, None)
