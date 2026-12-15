"""OTOMATİK toplama noktası simülasyonu: sistem "dışarıdan" gelen atıklarla yaşar.

Gerçek bir makine yoktur. Bu modül, uydurma isimli ziyaretçilerin her gün makineye atık
bıraktığını canlandırır ve sistemin istatistikleri bu işlemlerden oluşur.

- Her günün ziyaretçi sayısı FARKLIDIR: ortalama ayardaki değerdir (varsayılan 20), ama bir gün
  10, başka bir gün 40 gelebilir; hafta sonları biraz daha kalabalıktır. Sayı tarihten türetilen
  bir rastgelelik tohumuyla belirlenir, yani aynı gün için hep aynı sayı çıkar.
- İlk çalıştırmada son birkaç haftanın verisi üretilir ki sistem "önceden beri çalışıyormuş" gibi
  görünsün. Uygulama günlerce kapalı kalırsa aradaki günler de sonradan doldurulur.
- Bugünün ziyaretçileri, uygulama açıkken birkaç saniyede bir canlı olarak gelir (tick).
- Bölmeler dolar; %80'i geçince uyarı verilir, boşaltılınca içindeki tahmini materyaller
  "makine" kanalıyla materyal hareketlerine giriş olarak işlenir.

Ziyaretçi işlemlerinin sahibi bir kullanıcı değildir (user_id = boş); tüm kullanıcılar görür.
"""

import random
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ewaste.models import MachineDeposit, RecordMaterial, Setting
from ewaste.services import ServiceError, machine, transactions
from ewaste.services import settings as cfg

HISTORY_DAYS = 28  # ilk açılışta doldurulan geçmiş gün sayısı
OPEN_HOUR, CLOSE_HOUR = 8, 22  # makinenin "açık" olduğu saatler (geçmiş günlerin saat dağılımı için)
BASE_INTERVAL_S = 12.0  # 1x hızda iki ziyaretçi arası saniye (animasyon 10 sn sürer)
SPEEDS = (1, 5, 20)
MAX_PER_TICK = 6

# Otomatik ziyaretçilerin senaryo karışımı: çoğu dürüst, bir kısmı hileli
AUTO_WEIGHTS = {"durust": 62, "kamera_emin_degil": 8, "pil": 6, "tas": 7, "agirlik_hilesi": 7,
                "yanlis_beyan": 6, "cok_sik": 4}

# Hangi atık ne sıklıkla gelir (varsayım): telefon, kablo ve şarj aleti en yaygın, masaüstü kasa nadir
CATEGORY_WEIGHTS = {"cep_telefonu": 18, "kablo": 16, "sarj_cihazi": 14, "kucuk_ev_aleti": 8, "dizustu_bilgisayar": 7,
                    "tablet": 6, "elektronik_devre_karti": 6, "sabit_disk": 6, "diger": 6, "telefon_devre_karti": 5,
                    "bilgisayar_anakarti": 5, "masaustu_bilgisayar": 3}

BINS = {"degerli": ("Değerli atık bölmesi", "kabul", "kapasite_degerli_kg"),
        "pil": ("Güvenli pil bölmesi", "guvenli_bolme", "kapasite_pil_kg")}
ALERT_LEVEL = 0.8


# ------------------------------------------------------------------ küçük durum deposu
def _meta(session: Session, key: str, default: str | None = None) -> str | None:
    row = session.get(Setting, f"sim:{key}")
    return row.value if row else default


def _set_meta(session: Session, key: str, value: str) -> None:
    row = session.get(Setting, f"sim:{key}") or Setting(key=f"sim:{key}", value="")
    row.value = value
    session.add(row)
    session.flush()


def is_auto(session: Session) -> bool:
    return _meta(session, "otomatik", "1") == "1"


def set_auto(session: Session, on: bool) -> None:
    _set_meta(session, "otomatik", "1" if on else "0")


def speed(session: Session) -> int:
    try:
        v = int(_meta(session, "hiz", "1"))
    except ValueError:
        v = 1
    return v if v in SPEEDS else 1


def set_speed(session: Session, value: int) -> None:
    if value not in SPEEDS:
        raise ServiceError(f"Hız şunlardan biri olmalı: {', '.join(f'{x}x' for x in SPEEDS)}")
    _set_meta(session, "hiz", str(value))


# ------------------------------------------------------------------ günlük plan
def planned_count(session: Session, day: date) -> int:
    """O gün gelecek ziyaretçi sayısı: ortalamanın çevresinde, güne göre değişir (log-normal)."""
    mean = cfg.get(session, "ortalama_gunluk_ziyaretci")
    rng = random.Random(f"gun-{day.isoformat()}")
    factor = 1.3 if day.weekday() >= 5 else 1.0
    n = round(mean * factor * rng.lognormvariate(0, 0.42))
    extra = int(_meta(session, f"ek:{day.isoformat()}", "0") or 0)
    return int(max(2, min(n, mean * 3))) + extra


def add_extra(session: Session, day: date, n: int = 10) -> int:
    """Yönetici gösterim için bugüne ek ziyaretçi ekleyebilir."""
    key = f"ek:{day.isoformat()}"
    total = int(_meta(session, key, "0") or 0) + n
    _set_meta(session, key, str(total))
    return total


def _arrival_times(day: date, n: int) -> list[datetime]:
    """Geçmiş bir gün için ziyaret saatleri: öğle ve akşam yoğun, sabah ve gece sakin."""
    rng = random.Random(f"saat-{day.isoformat()}")
    out = []
    for _ in range(n):
        r = rng.random()
        if r < 0.38:
            h = rng.gauss(12.8, 1.3)
        elif r < 0.80:
            h = rng.gauss(18.4, 1.6)
        else:
            h = rng.uniform(OPEN_HOUR, CLOSE_HOUR)
        h = min(max(h, OPEN_HOUR + 0.05), CLOSE_HOUR - 0.05)
        out.append(datetime.combine(day, time()) + timedelta(hours=h))
    return sorted(out)


def _auto_visit(session: Session, rng: random.Random, at: datetime):
    """Bir otomatik ziyaretçi: senaryo ve atık türü gerçekçi sıklıklarla seçilir."""
    scenario = rng.choices(list(AUTO_WEIGHTS), weights=list(AUTO_WEIGHTS.values()))[0]
    code = None
    if scenario != "pil":
        code = rng.choices(list(CATEGORY_WEIGHTS), weights=list(CATEGORY_WEIGHTS.values()))[0]
    try:
        return machine.visit(session, None, scenario=scenario, category_code=code, rng=rng, at=at)
    except ServiceError:  # tür veritabanında yoksa rastgele türle dene
        return machine.visit(session, None, scenario=scenario, rng=rng, at=at)


def _auto_filter(q):
    return q.where(MachineDeposit.user_id.is_(None), MachineDeposit.citizen_name.is_not(None))


def visitors_on(session: Session, day: date) -> int:
    """O gün makineye gelen otomatik ziyaretçi işlemi sayısı."""
    start = datetime.combine(day, time())
    q = _auto_filter(select(func.count()).select_from(MachineDeposit)).where(
        MachineDeposit.created_at >= start, MachineDeposit.created_at < start + timedelta(days=1))
    return session.scalar(q) or 0


# ------------------------------------------------------------------ geçmiş günleri doldurma
def _run_day(session: Session, day: date) -> int:
    n = planned_count(session, day)
    rng = random.Random(f"ziyaret-{day.isoformat()}")
    made = 0
    for at in _arrival_times(day, n):
        _auto_visit(session, rng, at)
        made += 1
    _auto_empty(session, datetime.combine(day, time(CLOSE_HOUR, 30)))
    return made


def ensure_history(session: Session, today: date | None = None, days: int = HISTORY_DAYS) -> int:
    """Doldurulmamış geçmiş günleri (dün dahil) üretir. Kaç ziyaretçi üretildiğini döndürür."""
    today = today or date.today()
    last = _meta(session, "son_doldurulan_gun")
    start = today - timedelta(days=days)
    if last:
        start = max(start, date.fromisoformat(last) + timedelta(days=1))
    made = 0
    d = start
    while d < today:
        made += _run_day(session, d)
        d += timedelta(days=1)
    if made or not last:
        _set_meta(session, "son_doldurulan_gun", (today - timedelta(days=1)).isoformat())
    return made


# ------------------------------------------------------------------ canlı akış
@dataclass
class TickResult:
    new_visits: list
    today_done: int
    today_planned: int
    auto: bool
    speed: int


def tick(session: Session, now: datetime | None = None) -> TickResult:
    """Uygulama açıkken birkaç saniyede bir çağrılır; zamanı gelen ziyaretçileri makineye gönderir."""
    now = now or datetime.now()
    ensure_history(session, now.date())
    planned = planned_count(session, now.date())
    done = visitors_on(session, now.date())
    sp = speed(session)
    auto = is_auto(session)
    visits = []
    if auto and done < planned:
        interval = BASE_INTERVAL_S / sp
        last = session.scalar(_auto_filter(select(func.max(MachineDeposit.created_at)))
                              .where(MachineDeposit.created_at >= datetime.combine(now.date(), time())))
        due = 1 if last is None else int((now - last).total_seconds() // interval)
        n = max(0, min(due, planned - done, MAX_PER_TICK))
        rng = random.Random()
        for i in range(n):
            at = now - timedelta(seconds=interval * (n - 1 - i))
            if last is not None and at <= last:
                at = last + timedelta(seconds=1)
            visits.append(_auto_visit(session, rng, at))
            last = at
        if visits:
            _auto_empty(session, now, only_full=True)
        done = visitors_on(session, now.date())
    return TickResult(visits, done, planned, auto, sp)


def latest_deposit(session: Session) -> MachineDeposit | None:
    return session.scalar(select(MachineDeposit).order_by(MachineDeposit.created_at.desc(),
                                                          MachineDeposit.id.desc()).limit(1))


# ------------------------------------------------------------------ bölmeler
def _last_empty(session: Session, key: str) -> datetime | None:
    v = _meta(session, f"bosaltma:{key}")
    return datetime.fromisoformat(v) if v else None


def _bin_deposits(session: Session, key: str, until: datetime | None = None) -> list[MachineDeposit]:
    decision = BINS[key][1]
    q = select(MachineDeposit).where(MachineDeposit.decision == decision)
    since = _last_empty(session, key)
    if since:
        q = q.where(MachineDeposit.created_at > since)
    if until:
        q = q.where(MachineDeposit.created_at <= until)
    return list(session.scalars(q))


def bin_levels(session: Session) -> list[dict]:
    out = []
    for key, (label, _dec, cap_key) in BINS.items():
        deps = _bin_deposits(session, key)
        kg = sum(d.weight_g for d in deps) / 1000
        cap = cfg.get(session, cap_key)
        out.append({"key": key, "label": label, "kg": kg, "capacity_kg": cap, "ratio": kg / cap if cap else 0.0,
                    "items": len(deps), "alert": kg / cap >= ALERT_LEVEL if cap else False,
                    "last_emptied": _last_empty(session, key)})
    return out


def empty_bin(session: Session, key: str, at: datetime | None = None, user_id: int | None = None) -> dict:
    """Bölmeyi boşaltır; içindeki atıkların TAHMİNİ materyallerini materyal hareketlerine giriş olarak yazar."""
    if key not in BINS:
        raise ServiceError("Bilinmeyen bölme.")
    at = at or datetime.now()
    deps = _bin_deposits(session, key, until=at)
    rec_ids = [d.record_id for d in deps if d.record_id]
    grams: dict[int, float] = defaultdict(float)
    if rec_ids:
        for rm in session.scalars(select(RecordMaterial).where(RecordMaterial.record_id.in_(rec_ids),
                                                               RecordMaterial.value_type == "tahmin")):
            grams[rm.material_id] += rm.recoverable_g if rm.recoverable_g is not None else rm.quantity_g
    n_tx = 0
    for mat_id, g in grams.items():
        if g <= 0:
            continue
        tx = transactions.add_transaction(
            session, mat_id, round(g, 4), "g", direction="giris", channel="makine", value_type="tahmin",
            user_id=user_id, note=f"{BINS[key][0]} boşaltıldı ({len(deps)} atık); miktar tahminidir.")
        tx.created_at = at
        n_tx += 1
    _set_meta(session, f"bosaltma:{key}", at.isoformat(timespec="seconds"))
    session.flush()
    return {"items": len(deps), "kg": sum(d.weight_g for d in deps) / 1000, "materials": n_tx}


def _auto_empty(session: Session, at: datetime, only_full: bool = False) -> None:
    """Simülasyonda toplama ekibi: geçmiş günlerde %85'i geçen bölmeyi akşam boşaltır.

    Canlı modda (only_full) yalnızca bölme tamamen dolarsa boşaltılır; uyarıyı görmek mümkün olsun.
    """
    for key, (_label, _dec, cap_key) in BINS.items():
        cap = cfg.get(session, cap_key)
        kg = sum(d.weight_g for d in _bin_deposits(session, key, until=at)) / 1000
        if cap and kg / cap >= (1.0 if only_full else 0.85):
            empty_bin(session, key, at)
