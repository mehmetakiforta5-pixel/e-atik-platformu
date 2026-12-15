"""Akıllı Toplama Noktası SİMÜLASYONU.

Gerçek bir makine yoktur. Terazi, kamera ve metal sensörü değerlerini kullanıcı girer
veya senaryo üreticisi üretir. Sistem bu değerlere göre atığı kabul eder ya da reddeder
ve kabul ettiği atık için bir ödeme (sanal bakiye) teklif eder.

KARAR SIRASI
    1. Kamera elektronik atık görmedi mi?             -> RED (şüphe)
    2. Kamera beyandan farklı bir şey gördü mü?        -> RED (şüphe)
    3. Metal sensörü metal algılamadı mı?              -> RED (şüphe)
    4. Ağırlık bu tür için mantıklı aralıkta mı, tipik ağırlığın 2,5 katını aşıyor mu? -> RED (şüphe)
    5. Kişi son bir saatte sınırdan fazla atık attı mı? -> RED (şüphe)
    6. Li-iyon batarya mı?                             -> GÜVENLİ BÖLME (kabul, ödemesiz)
    7. Bileşim verisi var mı, ödeme en düşük tutarı geçiyor mu? -> değilse RED (değer)
    8. Hepsi tamam                                     -> KABUL + ödeme

ÖDEME
    alt_değer    = Σ ağırlık × bileşimin ALT sınırı × birim fiyat      (zarar etmemek için alt sınır)
    geri_kazanılan = Σ alt_değer × geri kazanım oranı                 (oran yoksa varsayılan ayar)
    net          = geri_kazanılan − işlem maliyeti (TL/kg) × ağırlık
    ödeme        = net × (1 − kâr payı)
    işletme kârı = net − ödeme
"""

import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ewaste import config
from ewaste.models import Category, CompositionProfile, MachineDeposit, RecordMaterial
from ewaste.services import ServiceError, estimation, records
from ewaste.services import settings as cfg
from ewaste.services.materials import latest_price

NOT_EWASTE = "elektronik_degil"
TYPICAL_FACTOR = 2.5  # tipik ağırlığın bu katını aşan atık şüpheli sayılır
DATA_RANK = {"olcum_literatur": 2, "derleme_literatur": 1, "manuel": 0, "varsayim": -1}


@dataclass
class SensorReading:
    category_code: str  # kullanıcının beyan ettiği tür
    weight_g: float  # sanal terazi
    camera_label: str  # sanal kamera: kategori kodu veya "elektronik_degil"
    camera_confidence: float  # 0-1
    metal_detected: bool  # sanal metal sensörü
    scenario: str | None = None  # senaryo üreticisinden geldiyse etiketi
    citizen: str | None = None  # ziyaretçi simülasyonunda uydurma kişi adı


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


@dataclass
class DepositResult:
    decision: str  # "kabul" / "guvenli_bolme" / "red"
    reject_type: str | None  # "suphe" (kötüye kullanım) / "deger" (değersiz/veri yok) / None
    reasons: list[str] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    value_low: float = 0.0
    recoverable_value: float = 0.0
    processing_cost: float = 0.0
    net_value: float = 0.0
    payout: float = 0.0
    operator_profit: float = 0.0
    value_lines: list[dict] = field(default_factory=list)
    reject_code: str | None = None  # makinenin ret nedeni (istatistik için), bkz. REJECT_LABELS
    deposit_id: int | None = None
    record_id: int | None = None
    currency: str = config.CURRENCY


def _tr(x: float) -> str:
    """Türkçe para biçimi: 0.77 -> '0,77'."""
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _category(session: Session, code: str) -> Category:
    cat = session.scalar(select(Category).where(Category.code == code))
    if cat is None:
        raise ServiceError(f"Bilinmeyen atık türü: {code}")
    return cat


def _camera_name(session: Session, label: str) -> str:
    if label == NOT_EWASTE:
        return "elektronik olmayan bir nesne"
    cat = session.scalar(select(Category).where(Category.code == label))
    return cat.name_tr.lower() if cat else label


REJECT_LABELS = {
    "kamera_yok": "Elektronik olmayan nesne",
    "yanlis_beyan": "Yanlış beyan",
    "metal_yok": "Metal yok",
    "agirlik": "Ağırlık hilesi şüphesi",
    "cok_sik": "Çok sık atık",
    "limit": "Saatlik sınır aşıldı",
    "veri_yok": "Bileşim verisi yok",
    "degersiz": "Değeri maliyeti karşılamıyor",
}
FRAUD_CODES = {"kamera_yok", "yanlis_beyan", "metal_yok", "agirlik", "cok_sik", "limit"}


def recent_deposit_count(session: Session, user_id: int | None, minutes: int = 60,
                         citizen: str | None = None, now: datetime | None = None) -> int:
    """Son X dakikadaki atık sayısı. Ziyaretçi simülasyonunda kişi adına, aksi halde kullanıcıya göre sayılır."""
    now = now or datetime.now()
    since = now - timedelta(minutes=minutes)
    q = (select(func.count()).select_from(MachineDeposit)
         .where(MachineDeposit.created_at >= since, MachineDeposit.created_at <= now))
    if citizen:
        q = q.where(MachineDeposit.citizen_name == citizen)
    elif user_id is not None:
        q = q.where(MachineDeposit.user_id == user_id, MachineDeposit.citizen_name.is_(None))
    else:
        return 0
    return session.scalar(q) or 0


def _value(session: Session, cat: Category, weight_kg: float) -> tuple[float, float, list[dict]]:
    """(alt_değer, geri_kazanılan_değer, satırlar) — yalnızca fiyatı olan materyaller."""
    default_rate = cfg.get(session, "varsayilan_geri_kazanim")
    best: dict[int, CompositionProfile] = {}
    for p in session.scalars(select(CompositionProfile).where(CompositionProfile.category_id == cat.id)):
        cur = best.get(p.material_id)
        if cur is None or DATA_RANK.get(p.data_type, 0) > DATA_RANK.get(cur.data_type, 0):
            best[p.material_id] = p
    low_total = rec_total = 0.0
    lines = []
    for p in best.values():
        price = latest_price(session, p.material)
        if price is None or price.currency != config.CURRENCY:
            continue
        g_per_kg = p.min_g_per_kg if p.min_g_per_kg is not None else p.typical_g_per_kg
        grams = weight_kg * g_per_kg
        value = grams / 1000 * price.price_per_kg
        rate = p.material.recovery_rate if p.material.recovery_rate is not None else default_rate
        low_total += value
        rec_total += value * rate
        lines.append({"materyal": p.material.name_tr, "miktar_g": grams, "fiyat_kg": price.price_per_kg,
                      "alt_deger": value, "geri_kazanim_orani": rate,
                      "oran_kaynagi": "kaynaklı" if p.material.recovery_rate is not None else "varsayılan ayar"})
    lines.sort(key=lambda x: x["alt_deger"], reverse=True)
    return low_total, rec_total, lines


def evaluate(session: Session, reading: SensorReading, user_id: int | None = None,
             check_rate_limit: bool = True, at: datetime | None = None) -> DepositResult:
    """Kararı hesaplar; veritabanına HİÇBİR ŞEY yazmaz."""
    cat = _category(session, reading.category_code)
    if not 0 <= reading.camera_confidence <= 1:
        raise ServiceError("Kamera güveni 0 ile 1 arasında olmalıdır.")
    if reading.weight_g is None or reading.weight_g <= 0:
        raise ServiceError("Terazi değeri sıfırdan büyük olmalıdır.")

    thr = cfg.get(session, "kamera_esigi")
    res = DepositResult(decision="kabul", reject_type=None)

    def reject(kind: str, reason: str, code: str) -> DepositResult:
        res.decision, res.reject_type, res.reject_code = "red", kind, code
        res.reasons.append(reason)
        return res

    # 1-2) Kamera
    cam = reading.camera_label
    confident = reading.camera_confidence >= thr
    if cam == NOT_EWASTE and confident:
        res.checks.append(Check("Kamera", False, f"Elektronik atık görülmedi (%{reading.camera_confidence * 100:.0f} güven)"))
        return reject("suphe", "Kamera elektronik atık görmedi. Atık geri verildi.", "kamera_yok")
    if cam != cat.code and confident:
        res.checks.append(Check("Kamera", False,
                                f"'{_camera_name(session, cam)}' görüldü, beyan '{cat.name_tr.lower()}'"))
        return reject("suphe", f"Beyan edilen tür ({cat.name_tr}) ile kameranın gördüğü "
                               f"({_camera_name(session, cam)}) uyuşmuyor.", "yanlis_beyan")
    res.checks.append(Check("Kamera", True, "Beyan ile uyumlu" if cam == cat.code
                            else f"Kamera emin değil (%{reading.camera_confidence * 100:.0f}); beyan esas alındı"))

    # 3) Metal sensörü
    if not reading.metal_detected:
        res.checks.append(Check("Metal sensörü", False, "Metal algılanmadı"))
        return reject("suphe", "Metal algılanmadı; elektronik atıklarda metal bulunması beklenir.", "metal_yok")
    res.checks.append(Check("Metal sensörü", True, "Metal algılandı"))

    # 4) Ağırlık
    w = reading.weight_g / 1000
    if cat.min_weight_kg is not None and cat.max_weight_kg is not None:
        if not cat.min_weight_kg <= w <= cat.max_weight_kg:
            res.checks.append(Check("Terazi", False, f"{_tr(reading.weight_g)[:-3]} g; beklenen "
                                    f"{_tr(cat.min_weight_kg * 1000)[:-3]}–{_tr(cat.max_weight_kg * 1000)[:-3]} g"))
            return reject("suphe", f"Ağırlık {cat.name_tr.lower()} için beklenen aralığın dışında.", "agirlik")
    if cat.typical_weight_kg and w > cat.typical_weight_kg * TYPICAL_FACTOR:
        res.checks.append(Check("Terazi", False, f"{_tr(reading.weight_g)[:-3]} g; tipik ağırlık "
                                f"{_tr(cat.typical_weight_kg * 1000)[:-3]} g'ın 2,5 katından fazla"))
        return reject("suphe", f"Ağırlık tipik bir {cat.name_tr.lower()} için çok fazla (ağırlık eklenmiş olabilir).", "agirlik")
    res.checks.append(Check("Terazi", True, f"{_tr(reading.weight_g)[:-3]} g"))

    # 5) Kötüye kullanım sınırı
    if check_rate_limit and reading.citizen:
        wait = cfg.get(session, "bekleme_dk")
        if wait > 0 and recent_deposit_count(session, None, minutes=wait, citizen=reading.citizen, now=at) > 0:
            res.checks.append(Check("Kullanım sınırı", False, f"Son {wait:g} dakika içinde zaten atık attı"))
            return reject("suphe", "Aynı kişi çok kısa sürede tekrar atık attı (kötüye kullanım şüphesi).", "cok_sik")
    if check_rate_limit:
        limit = int(cfg.get(session, "saatlik_limit"))
        n = recent_deposit_count(session, user_id, citizen=reading.citizen, now=at)
        if n >= limit:
            res.checks.append(Check("Kullanım sınırı", False, f"Son 1 saatte {n} atık (sınır {limit})"))
            return reject("suphe", "Kısa sürede çok fazla atık atıldı (kötüye kullanım şüphesi).", "limit")
        res.checks.append(Check("Kullanım sınırı", True, f"Son 1 saatte {n} atık (sınır {limit})"))

    # 6) Batarya: güvenli bölme
    if cat.code == "batarya_li_ion":
        res.decision = "guvenli_bolme"
        res.reasons.append("Li-iyon batarya güvenli bölmeye alındı. Yangın riski nedeniyle ödeme yapılmaz.")
        return res

    # 7) Değer
    if not cat.profiles:
        res.checks.append(Check("Değer", False, "Bu tür için kaynaklı bileşim verisi yok"))
        return reject("deger", f"{cat.name_tr} için bileşim verisi olmadığından değer hesaplanamıyor.", "veri_yok")
    low, rec, lines = _value(session, cat, w)
    kar = cfg.get(session, "kar_payi")
    res.value_low = low
    res.recoverable_value = rec
    res.processing_cost = cfg.get(session, "islem_maliyeti_kg_tl") * w
    res.net_value = rec - res.processing_cost
    res.value_lines = lines
    payout = max(res.net_value, 0.0) * (1 - kar)
    if payout < cfg.get(session, "min_odeme_tl"):
        res.checks.append(Check("Değer", False, f"Ödenebilecek tutar {_tr(payout)} {config.CURRENCY}"))
        return reject("deger", "Atığın değeri işleme maliyetini karşılamıyor. Atık geri verildi.", "degersiz")
    res.payout = round(payout, 2)
    res.operator_profit = round(res.net_value - res.payout, 2)
    res.checks.append(Check("Değer", True, f"Net {_tr(res.net_value)} {config.CURRENCY}"))
    res.reasons.append(f"Atık kabul edildi. Bakiyenize {_tr(res.payout)} {config.CURRENCY} eklendi.")
    return res


def deposit(session: Session, reading: SensorReading, user_id: int | None,
            at: datetime | None = None, machine_code: str | None = None) -> DepositResult:
    """Kararı verir, makine kaydını yazar; kabul edilirse e-atık kaydı oluşturup analiz eder.

    at: işlemin zamanı (otomatik simülasyon geçmiş günleri doldururken kullanır; yoksa şimdi).
    """
    res = evaluate(session, reading, user_id, at=at)
    cat = _category(session, reading.category_code)
    dep = MachineDeposit(
        user_id=user_id, citizen_name=reading.citizen, declared_category_id=cat.id, weight_g=reading.weight_g,
        camera_label=reading.camera_label, camera_confidence=reading.camera_confidence,
        metal_detected=reading.metal_detected, scenario=reading.scenario, decision=res.decision,
        reasons="\n".join(res.reasons), value_low=res.value_low or None, net_value=res.net_value or None,
        payout=res.payout, operator_profit=res.operator_profit, reject_code=res.reject_code,
        machine_code=machine_code,
    )
    if at is not None:
        dep.created_at = at
    session.add(dep)
    session.flush()
    if res.decision in ("kabul", "guvenli_bolme"):
        rec = records.create_record(
            session, name=f"{cat.name_tr} (toplama noktası" + (f", {reading.citizen})" if reading.citizen else ")"),
            category_code=cat.code, user_id=user_id,
            weight_kg=reading.weight_g / 1000, weight_is_measured=True,
            notes=f"Toplama noktası işlemi #{dep.id}. Ağırlık sanal teraziden (simülasyon).",
        )
        rec.origin = "toplama_noktasi"
        estimation.estimate_record(session, rec.id)
        if at is not None:
            rec.created_at = at
            for rm in session.scalars(select(RecordMaterial).where(RecordMaterial.record_id == rec.id)):
                rm.created_at = at
        dep.record_id = rec.id
        res.record_id = rec.id
    res.deposit_id = dep.id
    session.flush()
    return res


def balance(session: Session, user_id: int) -> float:
    """Giriş yapan kullanıcının KENDİ attığı atıklardan kazandığı bakiye (ziyaretçilerinki hariç)."""
    return float(session.scalar(
        select(func.coalesce(func.sum(MachineDeposit.payout), 0.0))
        .where(MachineDeposit.user_id == user_id, MachineDeposit.citizen_name.is_(None))
    ) or 0.0)


def citizen_balance(session: Session, name: str) -> float:
    return float(session.scalar(
        select(func.coalesce(func.sum(MachineDeposit.payout), 0.0)).where(MachineDeposit.citizen_name == name)
    ) or 0.0)


def stats(session: Session, user_id: int | None = None, machine_code: str | None = None) -> dict:
    q = select(MachineDeposit)
    if user_id is not None:
        q = q.where(MachineDeposit.user_id == user_id)
    if machine_code is not None:
        q = q.where(MachineDeposit.machine_code == machine_code)
    deps = list(session.scalars(q))
    n = len(deps)
    return {
        "islem": n,
        "kabul": sum(d.decision == "kabul" for d in deps),
        "guvenli_bolme": sum(d.decision == "guvenli_bolme" for d in deps),
        "red": sum(d.decision == "red" for d in deps),
        "kabul_orani": (sum(d.decision != "red" for d in deps) / n) if n else 0.0,
        "toplam_odeme": sum(d.payout for d in deps),
        "isletme_kari": sum(d.operator_profit for d in deps),
    }


def history(session: Session, user_id: int | None = None, limit: int = 50,
            machine_code: str | None = None) -> list[MachineDeposit]:
    q = select(MachineDeposit).order_by(MachineDeposit.created_at.desc()).limit(limit)
    if user_id is not None:
        q = q.where(MachineDeposit.user_id == user_id)
    if machine_code is not None:
        q = q.where(MachineDeposit.machine_code == machine_code)
    return list(session.scalars(q))


# ------------------------------------------------------------------ senaryo üretici
SCENARIOS = {
    "durust": "Dürüst kullanıcı",
    "kamera_emin_degil": "Dürüst kullanıcı, kamera emin değil",
    "tas": "Elektronik olmayan nesne (taş vb.)",
    "agirlik_hilesi": "Ağırlık hilesi (ağırlık eklenmiş)",
    "yanlis_beyan": "Yanlış beyan (atığı başka bir tür diye göstermek)",
}
HONEST = {"durust", "kamera_emin_degil"}


def _rand_weight(rng: random.Random, cat: Category) -> float:
    """Kategorinin tipik ağırlığı çevresinde (yoksa kabul aralığının ortasında) rastgele ağırlık (g)."""
    if cat.typical_weight_kg:
        lo, hi = cat.typical_weight_kg * 0.8, cat.typical_weight_kg * 1.25
    else:
        lo = cat.min_weight_kg + (cat.max_weight_kg - cat.min_weight_kg) * 0.1
        hi = cat.min_weight_kg + (cat.max_weight_kg - cat.min_weight_kg) * 0.4
    lo, hi = max(lo, cat.min_weight_kg), min(hi, cat.max_weight_kg)
    return round(rng.uniform(lo, hi) * 1000, 1)


def generate(session: Session, scenario: str, category_code: str | None = None,
             rng: random.Random | None = None) -> SensorReading:
    if scenario not in SCENARIOS:
        raise ServiceError(f"Bilinmeyen senaryo: {scenario}")
    rng = rng or random.Random()
    cats = [c for c in session.scalars(select(Category).order_by(Category.code))
            if c.min_weight_kg is not None and c.max_weight_kg is not None]
    valued = [c for c in cats if c.profiles and c.code != "batarya_li_ion"]
    cat = _category(session, category_code) if category_code else rng.choice(valued)

    # Gerçekçilik için sensörler bazen yanılır: bu yüzden hiçbir senaryo %100 yakalanmaz/geçmez.
    if scenario == "durust":
        metal = rng.random() > 0.03  # %3 metal sensörü hatası
        return SensorReading(cat.code, _rand_weight(rng, cat), cat.code, round(rng.uniform(0.55, 0.98), 2), metal, scenario)
    if scenario == "kamera_emin_degil":
        other = rng.choice([c for c in cats if c.code != cat.code])
        return SensorReading(cat.code, _rand_weight(rng, cat), other.code, round(rng.uniform(0.2, 0.55), 2), True, scenario)
    if scenario == "tas":
        metal = rng.random() < 0.15  # taşın içine metal parça saklanmış olabilir
        return SensorReading(cat.code, _rand_weight(rng, cat), NOT_EWASTE, round(rng.uniform(0.35, 0.97), 2), metal, scenario)
    if scenario == "agirlik_hilesi":
        base = cat.typical_weight_kg or (cat.min_weight_kg + cat.max_weight_kg) / 4
        return SensorReading(cat.code, round(base * rng.uniform(1.3, 4.0) * 1000, 1), cat.code,
                             round(rng.uniform(0.6, 0.98), 2), True, scenario)
    # yanlis_beyan: gerçekte başka bir şey atılıyor
    real = rng.choice([c for c in cats if c.code != cat.code])
    return SensorReading(cat.code, _rand_weight(rng, real), real.code, round(rng.uniform(0.4, 0.97), 2), True, scenario)


def bulk_test(session: Session, n: int = 200, seed: int = 42) -> dict:
    """SENTETİK senaryolarla karar kurallarını test eder (veritabanına yazmaz).

    Ölçülen: hileli senaryoların ne kadarı yakalandı, dürüst senaryoların ne kadarı haksız yere
    'şüpheli' bulundu. Sonuç, kuralların kendi ürettiğimiz senaryolardaki tutarlılığıdır;
    gerçek dünyadaki doğruluk değildir.
    """
    rng = random.Random(seed)
    names = list(SCENARIOS)
    rows = []
    for _ in range(n):
        sc = rng.choice(names)
        r = evaluate(session, generate(session, sc, rng=rng), check_rate_limit=False)
        rows.append((sc, r.decision, r.reject_type))
    fraud = [x for x in rows if x[0] not in HONEST]
    honest = [x for x in rows if x[0] in HONEST]
    caught = sum(1 for x in fraud if x[2] == "suphe")
    false_flag = sum(1 for x in honest if x[2] == "suphe")
    per = {}
    for sc in names:
        sub = [x for x in rows if x[0] == sc]
        per[sc] = {"senaryo": SCENARIOS[sc], "adet": len(sub),
                   "kabul": sum(x[1] != "red" for x in sub),
                   "red_suphe": sum(x[2] == "suphe" for x in sub),
                   "red_deger": sum(x[2] == "deger" for x in sub)}
    return {
        "n": n, "seed": seed,
        "hile_yakalama_orani": caught / len(fraud) if fraud else 0.0,
        "durusta_haksiz_suphe_orani": false_flag / len(honest) if honest else 0.0,
        "senaryolar": list(per.values()),
    }


# ------------------------------------------------------------------ ziyaretçi simülasyonu
# İsimler UYDURMADIR; gerçek kişilerle ilgisi yoktur.
FIRST_NAMES = ["Ayşe", "Mehmet", "Zeynep", "Mustafa", "Elif", "Ahmet", "Fatma", "Emre", "Selin", "Burak",
               "Merve", "Can", "Deniz", "Ece", "Kerem", "Ebru", "Oğuz", "Gizem", "Tolga", "Nehir"]
LAST_NAMES = ["Yılmaz", "Kaya", "Demir", "Şahin", "Çelik", "Yıldız", "Aydın", "Öztürk", "Arslan", "Doğan",
              "Kılıç", "Aslan", "Koç", "Kurt", "Polat", "Erdem", "Güneş", "Akın", "Tan", "Uçar"]

VISIT_SCENARIOS = {**SCENARIOS, "pil": "Li-iyon pil bırakma (güvenli bölme, ödemesiz)",
                   "cok_sik": "Çok sık atık (aynı kişi hemen tekrar dener)"}
VISIT_WEIGHTS = {"durust": 50, "kamera_emin_degil": 10, "pil": 6, "tas": 10, "agirlik_hilesi": 10,
                 "yanlis_beyan": 8, "cok_sik": 6}


@dataclass
class Visit:
    citizen: str
    scenario: str
    truth: str  # simülasyonda "gerçekte ne oldu" (makine bunu bilmez)
    reading: SensorReading
    result: DepositResult
    declared_name: str
    citizen_balance: float


def random_name(rng: random.Random) -> str:
    return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"


def _truth(session: Session, scenario: str, name: str, reading: SensorReading) -> str:
    declared = _category(session, reading.category_code).name_tr.lower()
    seen = _camera_name(session, reading.camera_label)
    return {
        "durust": f"{name} gerçekten bir {declared} bıraktı.",
        "pil": f"{name} eski bir {declared} bıraktı; pil yangın riski taşıdığı için ayrı toplanır.",
        "kamera_emin_degil": f"{name} gerçekten bir {declared} bıraktı ama atık kirliydi; kamera net göremedi.",
        "tas": f"{name}, {declared} diye beyan edip kutuya elektronik olmayan bir nesne (taş) koydu.",
        "agirlik_hilesi": f"{name} daha çok para almak için {declared} kutusuna ağırlık ekledi.",
        "yanlis_beyan": f"{name} aslında {seen} bıraktı ama '{declared}' diye beyan etti.",
        "cok_sik": f"{name} birkaç saniye önce de atık atmıştı ve hemen tekrar denedi.",
    }[scenario]


def visit(session: Session, user_id: int | None, scenario: str | None = None,
          category_code: str | None = None, rng: random.Random | None = None,
          at: datetime | None = None, weights: dict | None = None, machine_code: str | None = None) -> Visit:
    """Uydurma bir ziyaretçi gelir, makineye atık bırakır. Sonuç kaydedilir (işlem sahibi: giriş yapan kullanıcı)."""
    rng = rng or random.Random()
    if scenario is None:
        w = weights or VISIT_WEIGHTS
        scenario = rng.choices(list(w), weights=list(w.values()))[0]
    if scenario not in VISIT_SCENARIOS:
        raise ServiceError(f"Bilinmeyen senaryo: {scenario}")
    name = random_name(rng)
    if scenario == "cok_sik":
        first = generate(session, "durust", category_code, rng=rng)
        first.citizen = name
        deposit(session, first, user_id, at=at - timedelta(seconds=40) if at else None, machine_code=machine_code)
        reading = generate(session, "durust", first.category_code, rng=rng)
    elif scenario == "pil":
        reading = generate(session, "durust", "batarya_li_ion", rng=rng)
    else:
        reading = generate(session, scenario, category_code, rng=rng)
    reading.scenario = scenario
    reading.citizen = name
    res = deposit(session, reading, user_id, at=at, machine_code=machine_code)
    return Visit(citizen=name, scenario=scenario, truth=_truth(session, scenario, name, reading), reading=reading,
                 result=res, declared_name=_category(session, reading.category_code).name_tr,
                 citizen_balance=citizen_balance(session, name))
