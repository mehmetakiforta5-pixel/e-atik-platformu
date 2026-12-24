"""v0.2 özellikleri: toplama noktası simülasyonu, asistan, doğrudan materyal girişi, tema, geçiş."""

import random
import sqlite3

import pytest

from ewaste.services import ServiceError, assistant, auth, estimation, machine, records, stats
from ewaste.services import settings as cfg
from ewaste.services.machine import SensorReading


@pytest.fixture
def user(session):
    return auth.create_user(session, f"test_{random.randint(0, 10**9)}", "test-sifre-123")


# ------------------------------------------------------------------ toplama noktası
def test_honest_phone_is_accepted_and_paid(session, user):
    r = machine.deposit(session, SensorReading("cep_telefonu", 150, "cep_telefonu", 0.9, True), user.id)
    assert r.decision == "kabul" and r.payout > 0
    assert r.record_id is not None
    rec = records.get_record(session, r.record_id)
    assert rec.origin == "toplama_noktasi" and rec.weight_is_measured and rec.weight_kg == pytest.approx(0.15)
    assert machine.balance(session, user.id) == pytest.approx(r.payout)


def test_payout_formula(session, user):
    """ödeme = (alt değer × oran − maliyet) × (1 − kâr payı); kâr = net − ödeme."""
    r = machine.evaluate(session, SensorReading("cep_telefonu", 200, "cep_telefonu", 0.9, True), user.id)
    kar = cfg.get(session, "kar_payi")
    expected_cost = cfg.get(session, "islem_maliyeti_kg_tl") * 0.2
    assert r.processing_cost == pytest.approx(expected_cost)
    assert r.net_value == pytest.approx(r.recoverable_value - expected_cost)
    assert r.payout == pytest.approx(round(r.net_value * (1 - kar), 2))
    assert r.payout + r.operator_profit == pytest.approx(r.net_value, abs=0.01)
    assert r.recoverable_value <= r.value_low  # oran ≤ 1


def test_uses_lower_bound_of_composition(session, user):
    """Telefon devre kartı kaynağı aralık verir; ödeme alt sınırla hesaplanır (zarar etmemek için)."""
    r = machine.evaluate(session, SensorReading("telefon_devre_karti", 20, "telefon_devre_karti", 0.9, True), user.id)
    gold = next(x for x in r.value_lines if x["materyal"] == "Altın")
    assert gold["miktar_g"] == pytest.approx(0.020 * 0.65)  # min_g_per_kg = 0.65


@pytest.mark.parametrize("reading,reason_part", [
    (SensorReading("cep_telefonu", 150, "elektronik_degil", 0.9, False), "Kamera elektronik atık görmedi"),
    (SensorReading("cep_telefonu", 150, "kablo", 0.9, True), "uyuşmuyor"),
    (SensorReading("cep_telefonu", 150, "cep_telefonu", 0.9, False), "Metal algılanmadı"),
    (SensorReading("cep_telefonu", 2000, "cep_telefonu", 0.9, True), "aralığın dışında"),
    (SensorReading("cep_telefonu", 350, "cep_telefonu", 0.9, True), "aralığın dışında"),
])
def test_suspicious_deposits_are_rejected(session, user, reading, reason_part):
    r = machine.evaluate(session, reading, user.id)
    assert r.decision == "red" and r.reject_type == "suphe"
    assert any(reason_part in x for x in r.reasons)
    assert r.payout == 0


def test_low_camera_confidence_goes_to_review_without_payment(session, user):
    """v0.6: kamera emin değilse beyana güvenip ödeme yapılmaz; operatör incelemesine alınır."""
    r = machine.evaluate(session, SensorReading("cep_telefonu", 150, "kablo", 0.3, True), user.id)
    assert r.decision == "inceleme" and r.review_codes == ["kamera_belirsiz"]
    assert r.payout == 0 and r.proposed_payout > 0


def test_battery_goes_to_safe_bin_without_payment(session, user):
    r = machine.deposit(session, SensorReading("batarya_li_ion", 45, "batarya_li_ion", 0.9, True), user.id)
    assert r.decision == "guvenli_bolme" and r.payout == 0 and r.record_id is not None


def test_worthless_item_is_rejected_as_no_value(session, user):
    """Değerli metali az olan küçük ev aleti, işleme maliyetini karşılamaz -> değersiz diye geri verilir."""
    r = machine.evaluate(session, SensorReading("kucuk_ev_aleti", 1200, "kucuk_ev_aleti", 0.9, True), user.id)
    assert r.decision == "red" and r.reject_type == "deger"


def test_category_without_any_data_is_rejected(session, user):
    from ewaste.models import Category
    session.add(Category(code="test_bos", name_tr="Test boş", kind="parca", min_weight_kg=0.01, max_weight_kg=5))
    session.flush()
    r = machine.evaluate(session, SensorReading("test_bos", 100, "test_bos", 0.9, True), user.id)
    assert r.decision == "red" and r.reject_type == "deger"


def test_charger_now_has_estimate(session, user):
    """Şarj cihazı için kaynaksız 'varsayım' profili var: tahmin üretilir ama güven düşüktür."""
    rec = records.create_record(session, "şarj", "sarj_cihazi", weight_kg=0.2)
    res = estimation.estimate_record(session, rec.id)
    assert res.ok and all(i.confidence_level == "Düşük" for i in res.items)


def test_rate_limit(session, user):
    cfg.set_value(session, "saatlik_limit", 2)
    try:
        for _ in range(2):
            machine.deposit(session, SensorReading("cep_telefonu", 150, "cep_telefonu", 0.9, True), user.id)
        r = machine.deposit(session, SensorReading("cep_telefonu", 150, "cep_telefonu", 0.9, True), user.id)
        assert r.decision == "red" and "Kısa sürede" in r.reasons[0]
    finally:
        cfg.set_value(session, "saatlik_limit", cfg.DEFS["saatlik_limit"].default)


def test_profit_setting_changes_payout(session, user):
    reading = SensorReading("dizustu_bilgisayar", 2000, "dizustu_bilgisayar", 0.9, True)
    cfg.set_value(session, "kar_payi", 0.1)
    high = machine.evaluate(session, reading, user.id).payout
    cfg.set_value(session, "kar_payi", 0.5)
    low = machine.evaluate(session, reading, user.id).payout
    cfg.set_value(session, "kar_payi", cfg.DEFS["kar_payi"].default)
    assert high > low


def test_settings_validation(session):
    with pytest.raises(ServiceError):
        cfg.set_value(session, "kar_payi", 1.5)
    with pytest.raises(ServiceError):
        cfg.set_value(session, "olmayan", 1)


def test_scenarios_and_bulk_test_are_reproducible(session):
    for sc in machine.SCENARIOS:
        r = machine.generate(session, sc, rng=random.Random(1))
        assert r.weight_g > 0 and 0 <= r.camera_confidence <= 1
    a = machine.bulk_test(session, n=100, seed=3)
    b = machine.bulk_test(session, n=100, seed=3)
    assert a == b
    assert 0.5 < a["hile_yakalama_orani"] <= 1
    assert a["durusta_haksiz_suphe_orani"] < 0.1


# ------------------------------------------------------------------ doğrudan materyal girişi
def test_material_record(session, user):
    rec = records.create_material_record(session, "bakır", 0.5, "kg", user_id=user.id)
    assert rec.item_type == "materyal" and rec.weight_kg == pytest.approx(0.5)
    assert rec.materials[0].value_type == "olcum" and rec.materials[0].quantity_g == pytest.approx(500)
    res = estimation.estimate_record(session, rec.id)
    assert res.ok and not res.warnings and res.items[0].quantity_g == pytest.approx(500)
    declared = records.create_material_record(session, "alüminyum", 100, "g", user_id=user.id, is_measured=False)
    assert declared.materials[0].value_type == "tahmin"
    with pytest.raises(ServiceError):
        records.create_material_record(session, "bakır", 0, "g")
    df = stats.records_df(session, user.id)
    assert set(df["tur"]) == {"Materyal"}


# ------------------------------------------------------------------ tema ve şifre
def test_theme_is_saved_per_user(session, user):
    auth.set_theme(session, user.id, "koyu")
    assert user.theme == "koyu"
    with pytest.raises(ServiceError):
        auth.set_theme(session, user.id, "mor")


def test_change_password(session, user):
    with pytest.raises(ServiceError):
        auth.change_password(session, user.id, "yanlis", "yeni-sifre-123")
    auth.change_password(session, user.id, "test-sifre-123", "yeni-sifre-123")
    assert auth.authenticate(session, user.username, "yeni-sifre-123") is not None


# ------------------------------------------------------------------ asistan
def test_assistant_builtin_answers(session, user):
    machine.deposit(session, SensorReading("cep_telefonu", 150, "cep_telefonu", 0.9, True), user.id)
    machine.deposit(session, SensorReading("cep_telefonu", 150, "elektronik_degil", 0.9, False), user.id)
    assert "Bakır" in assistant.answer(session, "Bakır fiyatı ne?", user.id).text
    assert "Altın" in assistant.answer(session, "altının fiyatı", user.id).text
    assert "bakiye" in assistant.answer(session, "Bakiyem ne kadar?", user.id).text.lower()
    assert "Gerekçe" in assistant.answer(session, "atığım neden reddedildi", user.id).text
    assert "kayıt" in assistant.answer(session, "kaç kayıt var", user.id).text


def test_assistant_does_not_make_entries(session, user):
    before = len(records.list_records(session, user.id))
    a = assistant.answer(session, "500 gram bakır ekle", user.id)
    assert "kayıt yapmıyorum" in a.text
    assert len(records.list_records(session, user.id)) == before


def test_assistant_unknown_question_without_key(session, user, monkeypatch):
    monkeypatch.delenv("EWASTE_GEMINI_API_KEY", raising=False)
    a = assistant.answer(session, "uzaydaki taşlar ne renk", user.id)
    assert a.source == "yardim"
    assert "Al" not in assistant.answer(session, "Al bakalım", user.id).text.split("**")[1:2]


def test_alerts_report_stale_prices(session):
    titles = [a["title"] for a in stats.alerts(session)]
    assert any("fiyatı eski" in t for t in titles)


# ------------------------------------------------------------------ geçiş (eski veritabanı)
def test_migration_adds_columns_to_old_database(tmp_path):
    """v0.1 şemasıyla oluşturulmuş bir veritabanına yeni sütunlar veri kaybı olmadan eklenmeli."""
    from ewaste import db

    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR(50) UNIQUE, password_hash VARCHAR(300),
                            role VARCHAR(10), is_active BOOLEAN, created_at DATETIME);
        INSERT INTO users VALUES (1, 'eski', 'x', 'admin', 1, '2026-01-01');
    """)
    con.commit()
    con.close()
    old_engine = db.engine
    try:
        db.configure(f"sqlite:///{path}")
        db.init_db()
        con = sqlite3.connect(path)
        cols = [r[1] for r in con.execute("PRAGMA table_info(users)")]
        assert "theme" in cols
        assert con.execute("SELECT username, theme FROM users").fetchone() == ("eski", "acik")
        con.close()
    finally:
        db.engine = old_engine
        db.SessionLocal.configure(bind=old_engine)


# ------------------------------------------------------------------ v0.3: ziyaretçi, TL
def test_currency_is_tl(session):
    from ewaste import config
    from ewaste.services import materials
    assert config.CURRENCY == "TL"
    p = materials.latest_price(session, materials.get_material(session, "altın"))
    assert p.currency == "TL" and p.price_per_kg > 1_000_000  # ~6.000 TL/g


def test_visitor_scenarios(session, user):
    rng = random.Random(11)
    for sc in machine.VISIT_SCENARIOS:
        v = machine.visit(session, user.id, sc, rng=rng)
        assert v.citizen.split()[0] in machine.FIRST_NAMES and v.truth
        if sc in ("tas", "yanlis_beyan"):
            assert v.result.decision in ("red", "inceleme")  # kamera emin değilse otomatik ödeme yok
        if sc == "cok_sik":
            assert v.result.decision == "red" and "kısa sürede" in v.result.reasons[0]
    # ziyaretçi ödemeleri giriş yapan kullanıcının bakiyesine yazılmaz
    assert machine.balance(session, user.id) == 0


def test_citizen_balance(session, user):
    r = machine.deposit(session, SensorReading("cep_telefonu", 150, "cep_telefonu", 0.9, True, citizen="Test Kişi"),
                        user.id)
    assert machine.citizen_balance(session, "Test Kişi") == pytest.approx(r.payout)
