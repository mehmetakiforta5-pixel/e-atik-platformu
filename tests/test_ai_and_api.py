import pandas as pd
from fastapi.testclient import TestClient

from api.main import app
from ewaste import config
from ewaste.ai import classifier, forecast
from ewaste.services import auth, records


def test_classifier_basic(session):
    assert classifier.classify(session, "laptop şarj adaptörü").best.category_code == "sarj_cihazi"
    assert classifier.classify(session, "USB Type-C kablo").best.category_code == "kablo"
    r = classifier.classify(session, "xyz")
    assert len(r.predictions) == 3
    assert abs(sum(p.probability for p in r.predictions) - 1) <= 1  # olasılıklar 0-1 arası


def test_classifier_beats_baseline(session):
    ev = classifier.evaluate(session)
    assert ev.accuracy > ev.baseline_accuracy * 3


def test_user_confirmation_becomes_training_data(session):
    from ewaste.models import TrainingSample
    rec = records.create_record(session, "Benzersiz Cihaz 9000", "cep_telefonu", category_method="yapay_zeka",
                                category_confidence=0.7)
    records.confirm_category(session, rec.id, "tablet")
    sample = session.query(TrainingSample).filter_by(text="Benzersiz Cihaz 9000").one()
    assert sample.origin == "kullanici_onayi" and sample.category.code == "tablet"
    assert rec.category_method == "yapay_zeka_onayli"


def test_forecast_needs_enough_data():
    short = pd.DataFrame({"ay": pd.to_datetime(["2026-01-01", "2026-02-01"]), "agirlik_kg": [1.0, 2.0]})
    assert forecast.forecast_monthly(short).ok is False
    data = pd.DataFrame({"ay": pd.date_range("2026-01-01", periods=6, freq="MS"),
                         "agirlik_kg": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]})
    fc = forecast.forecast_monthly(data, horizon=2)
    assert fc.ok and abs(fc.slope_kg_per_month - 1.0) < 1e-9
    assert list(fc.forecast["agirlik_kg"].round(6)) == [7.0, 8.0]


def test_password_hashing(session):
    u = auth.create_user(session, "deneme_kullanici", "guclu-sifre-1")
    assert "guclu-sifre-1" not in u.password_hash
    assert auth.authenticate(session, "deneme_kullanici", "guclu-sifre-1") is not None
    assert auth.authenticate(session, "deneme_kullanici", "yanlis-sifre") is None


def test_api_flow(monkeypatch):
    monkeypatch.setattr(config, "API_KEY", "test-anahtari")
    with TestClient(app, headers={"X-API-Key": "test-anahtari"}) as c:
        assert c.get("/api/v1/health").json()["status"] == "ok"
        assert c.get("/api/v1/materials/resolve", params={"q": "bakir"}).json()["code"] == "copper"
        assert c.get("/api/v1/materials/resolve", params={"q": "yok"}).status_code == 404

        # İkinci projenin yapacağı çağrı: "100 gram bakır girişi yap"
        r = c.post("/api/v1/transactions", json={"material": "bakır", "quantity": 100, "unit": "gram",
                                                 "channel": "nlp", "raw_text": "100 gram bakır girişi yap"})
        assert r.status_code == 201 and r.json()["quantity_g"] == 100
        assert c.post("/api/v1/transactions", json={"material": "bakır", "quantity": 1, "unit": "litre"}).status_code == 400

        summary = c.get("/api/v1/transactions/summary", params={"material": "bakır"}).json()
        assert summary["total_in_g"] >= 100

        v = c.post("/api/v1/value/calculate", json={"items": [{"material": "bakır", "quantity": 50, "unit": "g"}]})
        assert v.status_code == 200 and v.json()["gross_value"] > 0

        rec = c.post("/api/v1/records", json={"name": "Xiaomi Redmi Note 9", "weight_kg": 0.199,
                                              "weight_is_measured": True})
        assert rec.status_code == 201
        body = rec.json()
        rid = body["id"]
        assert c.get(f"/api/v1/records/{rid}").status_code == 200
        assert c.get(f"/api/v1/records/{rid}/value").status_code == 200
        assert c.get("/api/v1/stats/summary").json()["kayit_sayisi"] >= 1
        assert isinstance(c.get("/api/v1/stats/materials").json(), list)
