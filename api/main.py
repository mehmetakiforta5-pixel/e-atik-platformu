"""REST API (FastAPI).

Bu API, ileride geliştirilecek doğal dil (NLP) materyal giriş sisteminin ve diğer
yazılımların platforma bağlanacağı kapıdır. Arayüz (Streamlit) bu API'ye bağımlı değildir.

Çalıştırma:
    uvicorn api.main:app --reload
Otomatik belgeler:  http://127.0.0.1:8000/docs
"""

import hmac
from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

from ewaste import __version__, config
from ewaste.ai import classifier
from ewaste.db import get_session, init_db
from ewaste.services import ServiceError, estimation, materials, records, stats, transactions, valuation
from ewaste.units import SUPPORTED_UNITS, UnitError, convert, normalize_unit



@asynccontextmanager
async def lifespan(_app):
    init_db()  # tablolar yoksa oluşturulur
    yield


app = FastAPI(
    lifespan=lifespan,
    title="E-Atık Geri Kazanım Analiz API",
    version=__version__,
    description="Elektronik atık kaydı, materyal bileşimi tahmini, ekonomik değer hesaplama ve materyal "
                "hareketleri. Tahmin ve ölçüm değerleri her yanıtta ayrı işaretlenir.",
)


def require_key(x_api_key: str | None = Header(default=None)) -> None:
    """Yazma işlemleri X-API-Key başlığı ister. EWASTE_API_KEY tanımlı değilse yazma tamamen KAPALIDIR."""
    if not config.API_KEY:
        raise HTTPException(status_code=403, detail="Yazma kapalı: sunucuda EWASTE_API_KEY tanımlı değil. "
                                                    "Açmak için bir anahtar tanımlayın (bkz. README › REST API).")
    if not x_api_key or not hmac.compare_digest(x_api_key.encode(), config.API_KEY.encode()):
        raise HTTPException(status_code=401, detail="Geçersiz veya eksik API anahtarı (X-API-Key).")


def _bad(e: Exception) -> HTTPException:
    return HTTPException(status_code=400, detail=str(e))


# ---------- Şemalar ----------
class QuantityItem(BaseModel):
    material: str = Field(..., examples=["bakır"])
    quantity: float = Field(..., ge=0, examples=[100])
    unit: str = Field("g", examples=["gram"])


class ValueRequest(BaseModel):
    items: list[QuantityItem]
    costs: dict[str, float] | None = Field(None, examples=[{"islem": 0.2, "tasima": 0.1}])


class ConvertRequest(BaseModel):
    quantity: float
    from_unit: str
    to_unit: str


class TransactionRequest(BaseModel):
    material: str = Field(..., examples=["bakır"])
    quantity: float = Field(..., gt=0, examples=[100])
    unit: str = Field("g", examples=["gram"])
    direction: str = Field("giris", examples=["giris"])
    channel: str = Field("api", examples=["nlp"])
    value_type: str = Field("olcum", examples=["olcum"])
    raw_text: str | None = Field(None, examples=["100 gram bakır girişi yap"])
    note: str | None = None


class RecordRequest(BaseModel):
    name: str = Field(..., examples=["Samsung Galaxy A52"])
    category_code: str | None = Field(None, examples=["cep_telefonu"])
    brand: str | None = None
    model: str | None = None
    quantity: int = 1
    weight_kg: float | None = Field(None, gt=0)
    weight_is_measured: bool = False
    notes: str | None = None
    auto_classify: bool = Field(True, description="Kategori boşsa yapay zekâ önersin mi?")


class ClassifyRequest(BaseModel):
    text: str


# ---------- Genel ----------
@app.get("/api/v1/health")
def health():
    return {"status": "ok", "version": __version__, "currency": config.CURRENCY,
            "classifier": classifier.model_info()}


@app.get("/api/v1/units")
def units():
    return {"supported": SUPPORTED_UNITS, "storage_unit": "g"}


@app.post("/api/v1/units/convert")
def units_convert(req: ConvertRequest):
    try:
        return {"quantity": convert(req.quantity, req.from_unit, req.to_unit),
                "unit": normalize_unit(req.to_unit)}
    except UnitError as e:
        raise _bad(e)


# ---------- Materyaller ----------
def _material_dict(s, m) -> dict:
    p = materials.latest_price(s, m)
    return {
        "code": m.code, "name": m.name_tr, "symbol": m.symbol, "aliases": m.alias_list(),
        "is_hazardous": m.is_hazardous, "is_critical_raw_material": m.is_critical_raw_material,
        "recovery_rate": m.recovery_rate, "recovery_rate_note": m.recovery_rate_note,
        "price": None if p is None else {
            "price_per_kg": p.price_per_kg, "currency": p.currency, "date": p.price_date.isoformat(),
            "source": p.source, "is_stale": p.is_stale,
        },
    }


@app.get("/api/v1/materials")
def list_materials():
    with get_session() as s:
        return [_material_dict(s, m) for m in materials.list_materials(s)]


@app.get("/api/v1/materials/resolve")
def resolve_material(q: str = Query(..., examples=["bakir"])):
    """Serbest metindeki materyal adını tanır ('bakır', 'Cu', 'copper' -> copper)."""
    with get_session() as s:
        m = materials.resolve_material(s, q)
        if m is None:
            raise HTTPException(404, f"Materyal tanınmadı: '{q}'")
        return _material_dict(s, m)


@app.get("/api/v1/categories")
def list_categories():
    with get_session() as s:
        return [{"code": c.code, "name": c.name_tr, "typical_weight_kg": c.typical_weight_kg,
                 "has_composition_data": bool(c.profiles)} for c in records.list_categories(s)]


# ---------- Ekonomik değer ----------
@app.post("/api/v1/value/calculate")
def value_calculate(req: ValueRequest):
    """Örn. 100 g bakır + 20 g alüminyum + 5 g demir için brüt değer."""
    try:
        with get_session() as s:
            r = valuation.calculate_value(s, [i.model_dump() for i in req.items], req.costs)
            return r.__dict__ | {"lines": [ln.__dict__ for ln in r.lines]}
    except (ServiceError, UnitError) as e:
        raise _bad(e)


# ---------- Materyal hareketleri (2. proje bu uçları kullanacak) ----------
@app.post("/api/v1/transactions", dependencies=[Depends(require_key)], status_code=201)
def create_transaction(req: TransactionRequest):
    try:
        with get_session() as s:
            tx = transactions.add_transaction(s, **req.model_dump())
            return {"id": tx.id, "material": tx.material.code, "material_name": tx.material.name_tr,
                    "quantity_g": tx.quantity_g, "original_quantity": tx.original_quantity,
                    "original_unit": tx.original_unit, "direction": tx.direction, "channel": tx.channel,
                    "value_type": tx.value_type, "created_at": tx.created_at.isoformat()}
    except (ServiceError, UnitError) as e:
        raise _bad(e)


@app.get("/api/v1/transactions")
def get_transactions(material: str | None = None, start: date | None = None, end: date | None = None,
                     limit: int = Query(100, le=1000)):
    try:
        with get_session() as s:
            return [{"id": t.id, "material": t.material.code, "quantity_g": t.quantity_g,
                     "direction": t.direction, "channel": t.channel, "value_type": t.value_type,
                     "raw_text": t.raw_text, "is_simulated": t.is_simulated, "created_at": t.created_at.isoformat()}
                    for t in transactions.list_transactions(s, material, start, end, limit)]
    except ServiceError as e:
        raise _bad(e)


@app.get("/api/v1/transactions/summary")
def transaction_summary(material: str, start: date | None = None, end: date | None = None):
    """Örn. 'Son bir ayda girilen toplam bakır': material=bakır&start=2026-11-12"""
    try:
        with get_session() as s:
            return transactions.summarize(s, material, start, end).__dict__
    except ServiceError as e:
        raise _bad(e)


@app.get("/api/v1/transactions/compare")
def transaction_compare(materials_csv: str = Query(..., alias="materials", examples=["bakır,alüminyum"]),
                        start: date | None = None, end: date | None = None):
    try:
        with get_session() as s:
            names = [m.strip() for m in materials_csv.split(",") if m.strip()]
            return [x.__dict__ for x in transactions.compare(s, names, start, end)]
    except ServiceError as e:
        raise _bad(e)


# ---------- Yapay zekâ ----------
@app.post("/api/v1/classify")
def classify(req: ClassifyRequest):
    try:
        with get_session() as s:
            r = classifier.classify(s, req.text)
            return {"is_confident": r.is_confident, "message": r.message,
                    "predictions": [p.__dict__ for p in r.predictions]}
    except ServiceError as e:
        raise _bad(e)


# ---------- Kayıtlar ----------
def _estimation_dict(res) -> dict:
    return {"record_id": res.record_id, "ok": res.ok, "weight_kg": res.weight_kg,
            "weight_basis": res.weight_basis, "warnings": res.warnings, "explanation": res.explanation,
            "items": [i.__dict__ for i in res.items]}


@app.post("/api/v1/records", dependencies=[Depends(require_key)], status_code=201)
def create_record(req: RecordRequest):
    try:
        with get_session() as s:
            data = req.model_dump(exclude={"auto_classify"})
            classification = None
            if not data["category_code"] and req.auto_classify and classifier.model_info():
                c = classifier.classify(s, req.name)
                classification = {"message": c.message, "is_confident": c.is_confident}
                if c.is_confident:
                    data["category_code"] = c.best.category_code
                    data["category_method"] = "yapay_zeka"
                    data["category_confidence"] = c.best.probability
            rec = records.create_record(s, **data)
            res = estimation.estimate_record(s, rec.id) if rec.category_id else None
            return {"id": rec.id, "category": rec.category.code if rec.category else None,
                    "category_method": rec.category_method, "classification": classification,
                    "estimation": _estimation_dict(res) if res else None}
    except (ServiceError, UnitError) as e:
        raise _bad(e)


@app.get("/api/v1/records/{record_id}")
def get_record(record_id: int):
    try:
        with get_session() as s:
            r = records.get_record(s, record_id)
            return {"id": r.id, "name": r.name, "category": r.category.code if r.category else None,
                    "category_method": r.category_method, "quantity": r.quantity, "weight_kg": r.weight_kg,
                    "weight_is_measured": r.weight_is_measured, "status": r.status,
                    "is_simulated": r.is_simulated,
                    "created_at": r.created_at.isoformat(),
                    "materials": [{"material": m.material.code, "value_type": m.value_type,
                                   "quantity_g": m.quantity_g, "min_g": m.min_g, "max_g": m.max_g,
                                   "recoverable_g": m.recoverable_g, "confidence": m.confidence}
                                  for m in r.materials]}
    except ServiceError as e:
        raise HTTPException(404, str(e))


@app.post("/api/v1/records/{record_id}/estimate", dependencies=[Depends(require_key)])
def estimate(record_id: int):
    try:
        with get_session() as s:
            return _estimation_dict(estimation.estimate_record(s, record_id))
    except ServiceError as e:
        raise _bad(e)


@app.get("/api/v1/records/{record_id}/value")
def record_value(record_id: int, basis: str = "icerik"):
    try:
        with get_session() as s:
            r = valuation.value_record(s, records.get_record(s, record_id), basis=basis)
            return r.__dict__ | {"lines": [ln.__dict__ for ln in r.lines]}
    except ServiceError as e:
        raise _bad(e)


# ---------- İstatistik ----------
@app.get("/api/v1/stats/summary")
def stats_summary(data: str = Query("hepsi", description="hepsi / gercek / simule")):
    """Özet. Simüle kayıtlar varsayılan olarak dahildir; veri_kapsami alanı hangisi olduğunu söyler."""
    try:
        with get_session() as s:
            return stats.summary(s, data=data)
    except ServiceError as e:
        raise _bad(e)


@app.get("/api/v1/stats/materials")
def stats_materials(data: str = Query("hepsi", description="hepsi / gercek / simule")):
    try:
        with get_session() as s:
            df = stats.material_totals(s, data=data)
    except ServiceError as e:
        raise _bad(e)
    return df.astype(object).where(df.notna(), None).to_dict(orient="records")
