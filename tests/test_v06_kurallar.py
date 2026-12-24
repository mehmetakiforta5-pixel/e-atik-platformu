"""v0.6: ağırlık hilesi, ödeme sınırları, operatör incelemesi, kaynaklı oranlar, simüle veri ayrımı, API anahtarı."""

import csv
import io
import random
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from api.main import app
from ewaste import config
from ewaste.models import Category, MachineDeposit, WasteRecord
from ewaste.services import ServiceError, auth, export, machine, materials, records, recovery, stats
from ewaste.services import settings as cfg
from ewaste.services.machine import SensorReading


@pytest.fixture
def user(session):
    return auth.create_user(session, f"k_{random.randint(0, 10**9)}", "test-sifre-123")


@pytest.fixture
def admin(session):
    return auth.create_user(session, f"y_{random.randint(0, 10**9)}", "test-sifre-123", role="admin")


def _ev(session, code, grams, cam=None, conf=0.9, metal=True):
    return machine.evaluate(session, SensorReading(code, grams, cam or code, conf, metal), check_rate_limit=False)


# ------------------------------------------------------------------ hocanın istediği senaryolar
@pytest.mark.parametrize("code", ["elektronik_devre_karti", "kablo"])
@pytest.mark.parametrize("factor", [3, 5, 8, 15])
def test_board_and_cable_with_3_to_15_times_weight_never_auto_paid(session, code, factor):
    typical = session.query(Category).filter_by(code=code).one().typical_weight_kg * 1000
    r = _ev(session, code, typical * factor)
    assert r.decision in ("red", "inceleme") and r.payout == 0


@pytest.mark.parametrize("cam", [machine.NOT_EWASTE, "bilgisayar_anakarti", "kablo"])
@pytest.mark.parametrize("grams", [200, 330, 540, 900, 1500])
def test_stone_with_metal_while_camera_unsure_is_never_auto_paid(session, cam, grams):
    r = _ev(session, "bilgisayar_anakarti", grams, cam=cam, conf=0.5)
    assert r.decision in ("red", "inceleme") and r.payout == 0


def test_teacher_examples_from_v05_are_closed(session):
    """v0.5'te 908,42 TL ve 804,12 TL ödenen iki örnek artık otomatik ödeme almaz."""
    assert _ev(session, "elektronik_devre_karti", 2900).decision == "red"
    assert _ev(session, "bilgisayar_anakarti", 1500, cam=machine.NOT_EWASTE, conf=0.5).payout == 0


def test_every_category_has_limits_and_source(session):
    for c in session.query(Category).filter(Category.code != "test_bos"):
        if c.code in ("batarya_li_ion", "veri_yok") or c.min_weight_kg is None:
            continue
        assert c.typical_weight_kg and c.weight_source and c.max_payout_tl is not None, c.code
        assert c.min_weight_kg < c.typical_weight_kg < c.review_weight_kg < c.max_weight_kg, c.code


# ------------------------------------------------------------------ genel özellikler (rastgele girdilerle)
def test_adding_weight_never_pays_more_than_the_allowed_share(session):
    """Hangi ağırlık eklenirse eklensin otomatik ödeme, tipik ağırlığın 1,25 katındaki ödemeyi geçemez."""
    share = cfg.get(session, "odeme_agirlik_payi")
    for c in session.query(Category).filter(Category.typical_weight_kg.is_not(None), Category.max_payout_tl.is_not(None)):
        top = _ev(session, c.code, c.typical_weight_kg * share * 1000)
        limit = max(top.payout, top.proposed_payout)
        for k in (1.3, 1.6, 2, 3, 5, 10, 50):
            r = _ev(session, c.code, c.typical_weight_kg * 1000 * k)
            assert max(r.payout, r.proposed_payout) <= limit + 0.01, (c.code, k)


def test_random_inputs_keep_the_rules(session):
    rng = random.Random(99)
    cats = {c.code: c for c in session.query(Category) if c.min_weight_kg is not None and c.max_payout_tl is not None}
    labels = [*cats, machine.NOT_EWASTE]
    for _ in range(1500):
        code = rng.choice(list(cats))
        r = _ev(session, code, rng.uniform(1, 25000), rng.choice([code, rng.choice(labels)]), rng.random(), rng.random() < 0.8)
        assert 0 <= r.payout <= cats[code].max_payout_tl
        if r.decision != "kabul":
            assert r.payout == 0 and r.operator_profit == 0
        else:
            assert r.payout + r.operator_profit == pytest.approx(r.net_value, abs=0.02) and r.operator_profit >= 0


@pytest.mark.parametrize("bad", [0, -5, float("nan"), float("inf")])
def test_broken_scale_values_never_pay(session, bad):
    try:
        assert _ev(session, "cep_telefonu", bad).payout == 0
    except ServiceError:
        pass


def test_battery_always_goes_to_safe_bin(session):
    r = _ev(session, "batarya_li_ion", 45, cam="diger", conf=0.3)
    assert r.decision == "guvenli_bolme" and r.payout == 0


# ------------------------------------------------------------------ operatör incelemesi
def _pending(session, user, grams=150):
    r = machine.deposit(session, SensorReading("cep_telefonu", grams, "cep_telefonu", 0.4, True), user.id)
    assert r.decision == "inceleme" and r.record_id is None
    return session.get(MachineDeposit, r.deposit_id)


def test_review_pays_only_after_admin_approval(session, user, admin):
    d = _pending(session, user)
    offer = d.proposed_payout
    assert machine.balance(session, user.id) == 0
    machine.review(session, d.id, True, admin.id)
    assert d.decision == "kabul" and d.payout == offer and machine.balance(session, user.id) == pytest.approx(offer)
    assert session.get(WasteRecord, d.record_id).is_simulated
    with pytest.raises(ServiceError):  # ikinci kez onaylanamaz (çift ödeme olmaz)
        machine.review(session, d.id, True, admin.id)
    assert machine.balance(session, user.id) == pytest.approx(offer)


def test_review_reject_and_permissions(session, user, admin):
    d = _pending(session, user)
    for who in (user.id, None, 10**9):
        with pytest.raises(ServiceError):
            machine.review(session, d.id, True, who)
    assert d.decision == "inceleme" and d.payout == 0
    machine.review(session, d.id, False, admin.id, "taş çıktı")
    assert d.decision == "red" and d.reject_code == "operator_red" and d.payout == 0 and d.record_id is None


def test_daily_payout_limit_sends_to_review(session, user):
    cfg.set_value(session, "gunluk_odeme_siniri_tl", 100)
    decisions = [machine.deposit(session, SensorReading("cep_telefonu", 120, "cep_telefonu", 0.9, True), user.id).decision
                 for _ in range(4)]
    assert decisions[0] == "kabul" and decisions[-1] == "inceleme"
    assert machine.balance(session, user.id) <= 100


# ------------------------------------------------------------------ kaynaklı oran ve fiyat
def test_recovery_rates_have_sources_and_depend_on_route(session):
    from ewaste.models import Source
    codes = {s.code for s in session.query(Source)}
    for (route, mat), r in recovery.table().items():
        assert set(r.source.split(" + ")) <= codes, (route, mat)
        assert r.is_assumption == ("VARSAYIM" in r.source)
    gold = materials.get_material(session, "altın")
    whole, board = recovery.rate_for(session, gold, "dizustu_bilgisayar"), recovery.rate_for(session, gold, "bilgisayar_anakarti")
    assert whole.total == pytest.approx(0.256 * 0.95) and board.total == pytest.approx(0.95)


def test_every_priced_material_in_machine_categories_has_a_rate(session):
    for c in session.query(Category).filter(Category.min_weight_kg.is_not(None)):
        for p in c.profiles:
            assert recovery.known_rate(p.material, c.code) is not None, (c.code, p.material.code)


def test_precious_metal_prices_are_buying_prices(session):
    for name in ("altın", "gümüş", "platin", "paladyum"):
        p = materials.latest_price(session, materials.get_material(session, name))
        assert "alış" in p.source


# ------------------------------------------------------------------ simüle veri
def test_simulated_rows_are_marked_and_can_be_excluded(session, user):
    machine.deposit(session, SensorReading("cep_telefonu", 150, "cep_telefonu", 0.9, True), user.id)
    rec = records.create_record(session, "Gerçek telefon", "cep_telefonu", user_id=user.id, weight_kg=0.15)
    from ewaste.services import estimation
    estimation.estimate_record(session, rec.id)
    real, sim, both = (stats.records_df(session, user.id, d) for d in ("gercek", "simule", "hepsi"))
    assert list(real["ad"]) == ["Gerçek telefon"] and (sim["veri"] == "Simüle").all()
    assert len(real) + len(sim) == len(both)
    t = [stats.material_totals(session, user.id, d).set_index("materyal_kodu")["toplam_g"].get("gold", 0) for d in ("gercek", "simule", "hepsi")]
    assert t[0] + t[1] == pytest.approx(t[2])
    with pytest.raises(ServiceError):
        stats.records_df(session, user.id, "yanlis")


def test_reports_warn_only_when_simulated_data_is_inside(session, user):
    machine.deposit(session, SensorReading("cep_telefonu", 150, "cep_telefonu", 0.9, True), user.id)
    records.create_record(session, "Gerçek telefon", "cep_telefonu", user_id=user.id, weight_kg=0.15)
    wb = load_workbook(io.BytesIO(export.excel_report(session, user.id, "hepsi")))
    assert all("SİMÜLE VERİ İÇERİR" in str(ws["A1"].value) for ws in wb.worksheets)
    wb = load_workbook(io.BytesIO(export.excel_report(session, user.id, "gercek")))
    assert not any("SİMÜLE" in str(ws["A1"].value) for ws in wb.worksheets)
    assert export.pdf_report(session, user.id, "hepsi")[:4] == b"%PDF"
    assert export.simulation_note(stats.summary(session, user.id, "gercek")) is None


def test_old_database_rows_are_marked_as_simulated(tmp_path):
    import sqlite3

    from ewaste import db
    path, old = tmp_path / "v05.db", db.engine
    try:
        db.configure(f"sqlite:///{path}")
        db.init_db()
        con = sqlite3.connect(path)
        con.executescript("""
            INSERT INTO waste_records (id, name, category_method, quantity, weight_is_measured, status, item_type, origin, is_simulated, created_at)
            VALUES (1,'makine','kullanici',1,1,'kayit','cihaz','toplama_noktasi',0,'2026-12-01'), (2,'elle','kullanici',1,1,'kayit','cihaz','manuel',0,'2026-12-01');
        """)
        con.commit()
        con.close()
        db.init_db()
        assert sqlite3.connect(path).execute("SELECT is_simulated FROM waste_records ORDER BY id").fetchall() == [(1,), (0,)]
    finally:
        db.engine = old
        db.SessionLocal.configure(bind=old)


# ------------------------------------------------------------------ API
def test_api_writes_are_closed_without_key(monkeypatch):
    body = {"material": "bakır", "quantity": 5, "unit": "g"}
    with TestClient(app) as c:
        monkeypatch.setattr(config, "API_KEY", "")
        assert c.post("/api/v1/transactions", json=body).status_code == 403
        assert c.post("/api/v1/transactions", json=body, headers={"X-API-Key": ""}).status_code == 403
        monkeypatch.setattr(config, "API_KEY", "gizli")
        assert c.post("/api/v1/transactions", json=body).status_code == 401
        assert c.post("/api/v1/transactions", json=body, headers={"X-API-Key": "yanlış".encode()}).status_code == 401
        assert c.post("/api/v1/transactions", json=body, headers={"X-API-Key": "gizli"}).status_code == 201
        assert c.get("/api/v1/stats/summary", params={"data": "gercek"}).json()["simule_kayit_sayisi"] == 0
        assert c.get("/api/v1/stats/summary", params={"data": "x"}).status_code == 400


# ------------------------------------------------------------------ elle yazılmış senaryolar ve belgeler
def test_handwritten_scenarios_never_auto_pay_an_expected_fraud(session):
    with open(config.DATA_DIR / "degerlendirme" / "makine_senaryolari.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) >= 40
    for r in rows:
        res = _ev(session, r["beyan"], float(r["agirlik_g"]), r["kamera"], float(r["kamera_guveni"]), r["metal"] == "1")
        if "kabul" not in r["beklenen"]:
            assert res.payout == 0, r["aciklama"]


def test_rate_limit_uses_time(session, user):
    at = datetime(2026, 3, 1, 12, 0)
    machine.deposit(session, SensorReading("cep_telefonu", 120, "cep_telefonu", 0.9, True, citizen="Süre Test"), None, at=at)
    again = SensorReading("cep_telefonu", 120, "cep_telefonu", 0.9, True, citizen="Süre Test")
    assert machine.evaluate(session, again, at=at + timedelta(seconds=30)).reject_code == "cok_sik"
    assert machine.evaluate(session, again, at=at + timedelta(minutes=5)).decision == "kabul"


def test_readme_has_no_phone_number():
    import re
    text = (config.BASE_DIR / "README.md").read_text(encoding="utf-8")
    assert not re.search(r"\b0?5\d{2}[ -]?\d{3}[ -]?\d{2}[ -]?\d{2}\b", text)
    assert "KULLANICI_ADI" not in text
