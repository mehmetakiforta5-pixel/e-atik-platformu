"""Akıllı Toplama Noktası SİMÜLASYONU.

Gerçek bir makine yoktur. Terazi, kamera ve metal sensörü değerlerini kullanıcı girer
veya senaryo üreticisi üretir. Sistem bu değerlere göre atığı kabul eder ya da reddeder
ve kabul ettiği atık için bir ödeme (sanal bakiye) teklif eder.

KARAR SIRASI
    1. Kamera elektronik atık görmedi mi?               -> RED (şüphe)
    2. Kamera beyandan farklı bir şey gördü mü?          -> RED (şüphe)
    3. Metal sensörü metal algılamadı mı?                -> RED (şüphe)
    4. Ağırlık türün kabul aralığının dışında mı?        -> RED (şüphe)
    5. Kişi kısa sürede çok fazla atık attı mı?          -> RED (şüphe)
    6. Li-iyon batarya mı?                               -> GÜVENLİ BÖLME (kabul, ödemesiz)
    7. Değeri işleme maliyetini karşılıyor mu?           -> değilse RED (değer)
    8. Kamera emin değil / ağırlık inceleme sınırının üstünde / günlük ödeme sınırı aşılıyor mu?
                                                         -> İNCELEME (ödeme yok, operatör karar verir)
    9. Hepsi tamam                                       -> KABUL + ödeme

ÖDEME
    sayılan ağırlık = min(terazi, tipik ağırlık × 1,25)              (ağırlık eklemek kazandırmasın)
    alt_değer       = Σ sayılan ağırlık × bileşimin ALT sınırı × ALIŞ fiyatı
    geri_kazanılan  = Σ alt_değer × rotanın geri kazanım oranı       (recovery.py, kaynaklı)
    net             = geri_kazanılan − işlem maliyeti (TL/kg) × gerçek ağırlık
    ödeme           = min(net × (1 − kâr payı), kategorinin ödeme üst sınırı)
    işletme kârı    = net − ödeme
"""

import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ewaste import config
from ewaste.models import Category, CompositionProfile, MachineDeposit, RecordMaterial, User
from ewaste.services import ServiceError, estimation, records, recovery
from ewaste.services import settings as cfg
from ewaste.services.materials import latest_price

NOT_EWASTE = "elektronik_degil"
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
    true_weight_g: float | None = None  # yalnızca test: eklenen ağırlık olmadan gerçek ağırlık (makine bunu GÖRMEZ)


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


@dataclass
class DepositResult:
    decision: str  # "kabul" / "guvenli_bolme" / "inceleme" / "red"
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
    review_codes: list[str] = field(default_factory=list)  # neden incelemede? bkz. REVIEW_LABELS
    proposed_payout: float = 0.0  # incelemedeyse operatör onaylarsa ödenecek tutar
    proposed_profit: float = 0.0
    payable_weight_g: float = 0.0  # ödemede sayılan ağırlık
    capped: bool = False  # ödeme üst sınırına takıldı mı?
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
    "operator_red": "Operatör incelemede reddetti",
    "dolu": "Bölme dolu",
}
REVIEW_LABELS = {
    "kamera_belirsiz": "Kamera emin değil",
    "agirlik_yuksek": "Ağırlık tipik değerin belirgin üstünde",
    "gunluk_sinir": "Günlük ödeme sınırı aşılıyor",
}
FRAUD_CODES = {"kamera_yok", "yanlis_beyan", "metal_yok", "agirlik", "cok_sik", "limit", "operator_red"}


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
        rr = recovery.rate_for(session, p.material, cat.code)
        rate = rr.total
        low_total += value
        rec_total += value * rate
        lines.append({"materyal": p.material.name_tr, "miktar_g": grams, "fiyat_kg": price.price_per_kg,
                      "alt_deger": value, "geri_kazanim_orani": rate,
                      "oran_kaynagi": rr.source + (" (varsayım içerir)" if rr.is_assumption else "")})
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
    if confident:
        res.checks.append(Check("Kamera", True, "Beyan ile uyumlu"))
    else:
        res.checks.append(Check("Kamera", False, f"Kamera emin değil (%{reading.camera_confidence * 100:.0f}, "
                                                 f"eşik %{thr * 100:.0f}); beyan tek başına yeterli sayılmaz"))
        res.review_codes.append("kamera_belirsiz")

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
    if cat.review_weight_kg is not None and w > cat.review_weight_kg:
        res.checks.append(Check("Terazi", False, f"{_tr(reading.weight_g)[:-3]} g; inceleme sınırı "
                                f"{_tr(cat.review_weight_kg * 1000)[:-3]} g"))
        res.review_codes.append("agirlik_yuksek")
    else:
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

    # 6) Batarya: güvenli bölme (kamera emin olmasa da pil geri verilmez; ödeme olmadığı için risk yoktur)
    if cat.code == "batarya_li_ion":
        res.decision, res.review_codes = "guvenli_bolme", []
        res.reasons.append("Li-iyon batarya güvenli bölmeye alındı. Yangın riski nedeniyle ödeme yapılmaz.")
        return res

    # 7) Değer
    if not cat.profiles:
        res.checks.append(Check("Değer", False, "Bu tür için kaynaklı bileşim verisi yok"))
        return reject("deger", f"{cat.name_tr} için bileşim verisi olmadığından değer hesaplanamıyor.", "veri_yok")
    payable = w
    if cat.typical_weight_kg:
        payable = min(w, cat.typical_weight_kg * cfg.get(session, "odeme_agirlik_payi"))
    res.payable_weight_g = payable * 1000
    low, rec, lines = _value(session, cat, payable)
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
    cap = cat.max_payout_tl if cat.max_payout_tl is not None else cfg.get(session, "genel_odeme_siniri_tl")
    if payout > cap:
        payout, res.capped = cap, True
    payout = round(payout, 2)
    profit = round(res.net_value - payout, 2)
    res.checks.append(Check("Değer", True, f"Net {_tr(res.net_value)} {config.CURRENCY}"
                            + (f"; ödeme üst sınırı {_tr(cap)} {config.CURRENCY} uygulandı" if res.capped else "")))

    # 8) Operatör incelemesi gerekiyor mu?
    if check_rate_limit:
        paid = paid_last_day(session, user_id, reading.citizen, at)
        if paid + payout > cfg.get(session, "gunluk_odeme_siniri_tl"):
            res.review_codes.append("gunluk_sinir")
    if res.review_codes:
        res.decision = "inceleme"
        res.proposed_payout, res.proposed_profit = payout, profit
        why = ", ".join(REVIEW_LABELS[c].lower() for c in res.review_codes)
        res.reasons.append(f"Atık incelemeye alındı ({why}). Operatör onaylarsa {_tr(payout)} {config.CURRENCY} "
                           "ödenecek; şu an ödeme yapılmadı.")
        return res

    res.payout, res.operator_profit = payout, profit
    res.reasons.append(f"Atık kabul edildi. Bakiyenize {_tr(res.payout)} {config.CURRENCY} eklendi.")
    return res


def paid_last_day(session: Session, user_id: int | None, citizen: str | None, now: datetime | None = None) -> float:
    """Kişinin son 24 saatte aldığı ödeme ile incelemede bekleyen ödemelerinin toplamı."""
    now = now or datetime.now()
    q = select(func.coalesce(func.sum(MachineDeposit.payout + func.coalesce(MachineDeposit.proposed_payout, 0.0)), 0.0)).where(
        MachineDeposit.created_at > now - timedelta(hours=24), MachineDeposit.created_at <= now,
        MachineDeposit.decision.in_(("kabul", "inceleme")))
    if citizen:
        q = q.where(MachineDeposit.citizen_name == citizen)
    elif user_id is not None:
        q = q.where(MachineDeposit.user_id == user_id, MachineDeposit.citizen_name.is_(None))
    else:
        return 0.0
    return float(session.scalar(q) or 0.0)


def _bin_is_full(session: Session, res: DepositResult, weight_g: float, machine_code: str) -> bool:
    from ewaste.services import autosim  # döngüsel içe aktarmayı önlemek için burada

    key = "pil" if res.decision == "guvenli_bolme" else "degerli"
    level = next(b for b in autosim.bin_levels(session, machine_code) if b["key"] == key)
    # Boş bölme, tek başına kapasiteyi aşan bir atığı da alabilir; aksi hâlde makine kilitlenirdi
    return level["kg"] > 0 and level["kg"] + weight_g / 1000 > level["capacity_kg"]


def _make_record(session: Session, dep: MachineDeposit, cat: Category, at: datetime | None) -> int:
    """Kabul edilen atık için e-atık kaydı oluşturur (simüle olarak işaretli) ve bileşimini tahmin eder."""
    rec = records.create_record(
        session, name=f"{cat.name_tr} (toplama noktası" + (f", {dep.citizen_name})" if dep.citizen_name else ")"),
        category_code=cat.code, user_id=dep.user_id,
        weight_kg=dep.weight_g / 1000, weight_is_measured=True,
        notes=f"Toplama noktası işlemi #{dep.id}. Ağırlık sanal teraziden (simülasyon).",
    )
    rec.origin = "toplama_noktasi"
    rec.is_simulated = dep.is_simulated
    estimation.estimate_record(session, rec.id)
    if at is not None:
        rec.created_at = at
        for rm in session.scalars(select(RecordMaterial).where(RecordMaterial.record_id == rec.id)):
            rm.created_at = at
    dep.record_id = rec.id
    session.flush()
    return rec.id


def deposit(session: Session, reading: SensorReading, user_id: int | None,
            at: datetime | None = None, machine_code: str | None = None) -> DepositResult:
    """Kararı verir, makine kaydını yazar; kabul edilirse e-atık kaydı oluşturup analiz eder.

    at: işlemin zamanı (otomatik simülasyon geçmiş günleri doldururken kullanır; yoksa şimdi).
    """
    res = evaluate(session, reading, user_id, at=at)
    cat = _category(session, reading.category_code)
    if machine_code and res.decision != "red" and _bin_is_full(session, res, reading.weight_g, machine_code):
        res.decision, res.reject_type, res.reject_code = "red", "kapasite", "dolu"
        res.payout = res.operator_profit = res.proposed_payout = res.proposed_profit = 0.0
        res.review_codes = []
        res.reasons = ["Makinenin bölmesi dolu; atık geri verildi. Sevkiyat onaylanınca yeniden kabul edilir."]
    dep = MachineDeposit(
        user_id=user_id, citizen_name=reading.citizen, declared_category_id=cat.id, weight_g=reading.weight_g,
        camera_label=reading.camera_label, camera_confidence=reading.camera_confidence,
        metal_detected=reading.metal_detected, scenario=reading.scenario, decision=res.decision,
        reasons="\n".join(res.reasons), value_low=res.value_low or None, net_value=res.net_value or None,
        payout=res.payout, operator_profit=res.operator_profit, reject_code=res.reject_code,
        machine_code=machine_code, is_simulated=True,
        review_code=",".join(res.review_codes) or None if res.decision == "inceleme" else None,
        proposed_payout=res.proposed_payout if res.decision == "inceleme" else None,
        proposed_profit=res.proposed_profit if res.decision == "inceleme" else None,
    )
    if at is not None:
        dep.created_at = at
    session.add(dep)
    session.flush()
    if res.decision in ("kabul", "guvenli_bolme"):
        res.record_id = _make_record(session, dep, cat, at)
    res.deposit_id = dep.id
    session.flush()
    return res


def pending_reviews(session: Session, limit: int = 200, before: datetime | None = None) -> list[MachineDeposit]:
    """Operatör kararı bekleyen atıklar (en eski önce)."""
    q = select(MachineDeposit).where(MachineDeposit.decision == "inceleme").order_by(MachineDeposit.created_at)
    if before is not None:
        q = q.where(MachineDeposit.created_at < before)
    return list(session.scalars(q.limit(limit)))


def review(session: Session, deposit_id: int, approve: bool, reviewer_id: int | None = None, note: str | None = None,
           at: datetime | None = None, simulated_operator: bool = False) -> MachineDeposit:
    """İncelemedeki atığı karara bağlar. Yalnızca YÖNETİCİ (veya simülasyonun uydurma operatörü) yapabilir.

    Ajanlar bu fonksiyonu ÇAĞIRMAZ; yalnızca öneri üretirler. Ödeme tutarı da burada yeniden hesaplanmaz:
    kural tabanlı çekirdeğin önerdiği tutar aynen ödenir.
    """
    if not simulated_operator:
        user = session.get(User, reviewer_id) if reviewer_id is not None else None
        if user is None or user.role != "admin" or not user.is_active:
            raise ServiceError("İncelemeyi yalnızca yönetici karara bağlayabilir.")
    dep = session.get(MachineDeposit, deposit_id)
    if dep is None:
        raise ServiceError(f"İşlem bulunamadı: {deposit_id}")
    if dep.decision != "inceleme":
        raise ServiceError("Bu işlem incelemede değil; zaten karara bağlanmış.")
    at = at or datetime.now()
    who = "Simülasyon operatörü" if simulated_operator else "Operatör"
    dep.reviewed_by_id, dep.reviewed_at = reviewer_id, at
    dep.review_note = (note or "").strip() or who
    if approve:
        dep.decision, dep.payout, dep.operator_profit = "kabul", dep.proposed_payout or 0.0, dep.proposed_profit or 0.0
        dep.reasons += f"\n{who} inceledi ve onayladı. {_tr(dep.payout)} {config.CURRENCY} ödendi."
        _make_record(session, dep, dep.declared_category, dep.created_at)
    else:
        dep.decision, dep.reject_code = "red", "operator_red"
        dep.reasons += f"\n{who} inceledi ve reddetti. Ödeme yapılmadı, atık iade edildi."
    # Öneri tutarı artık beklemede değildir (günlük sınır hesabında iki kez sayılmasın)
    dep.proposed_payout = dep.proposed_profit = None
    session.flush()
    return dep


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
        "inceleme": sum(d.decision == "inceleme" for d in deps),
        "kabul_orani": (sum(d.decision in ("kabul", "guvenli_bolme") for d in deps) / n) if n else 0.0,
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
                             round(rng.uniform(0.6, 0.98), 2), True, scenario, true_weight_g=round(base * 1000, 1))
    # yanlis_beyan: gerçekte başka bir şey atılıyor
    real = rng.choice([c for c in cats if c.code != cat.code])
    return SensorReading(cat.code, _rand_weight(rng, real), real.code, round(rng.uniform(0.4, 0.97), 2), True, scenario)


def excess_payout(session: Session, reading: SensorReading, res: DepositResult) -> float:
    """Hile işe yaradıysa makinenin fazladan ödediği tutar (TL).

    Ağırlık hilesinde: eklenen ağırlık sayesinde alınan FARK. Diğer hilelerde: ödemenin tamamı.
    """
    if res.decision != "kabul":
        return 0.0
    if reading.true_weight_g:
        honest = evaluate(session, SensorReading(reading.category_code, reading.true_weight_g, reading.camera_label,
                                                 reading.camera_confidence, reading.metal_detected),
                          check_rate_limit=False)
        return max(res.payout - honest.payout, 0.0)
    return res.payout


def score(session: Session, readings: list[SensorReading]) -> dict:
    """Etiketli senaryolarda kararları ölçer (veritabanına yazmaz)."""
    rows = []
    for rd in readings:
        r = evaluate(session, rd, check_rate_limit=False)
        fraud = rd.scenario not in HONEST
        rows.append((rd.scenario, r.decision, r.reject_type, excess_payout(session, rd, r) if fraud else 0.0))
    fraud = [x for x in rows if x[0] not in HONEST]
    honest = [x for x in rows if x[0] in HONEST]

    def ratio(items, cond):
        return sum(1 for x in items if cond(x)) / len(items) if items else 0.0

    per = []
    for sc in SCENARIOS:
        sub = [x for x in rows if x[0] == sc]
        per.append({"senaryo": SCENARIOS[sc], "adet": len(sub),
                    "kabul": sum(x[1] in ("kabul", "guvenli_bolme") for x in sub),
                    "inceleme": sum(x[1] == "inceleme" for x in sub),
                    "red_suphe": sum(x[2] == "suphe" for x in sub),
                    "red_deger": sum(x[2] == "deger" for x in sub),
                    "fazla_odeme_tl": round(sum(x[3] for x in sub), 2)})
    return {
        "n": len(rows),
        "hile_yakalama_orani": ratio(fraud, lambda x: x[2] == "suphe"),  # makinenin kendisi reddetti
        "hile_durdurma_orani": ratio(fraud, lambda x: x[2] == "suphe" or x[1] == "inceleme"),  # + operatöre düştü
        "hileye_odeme_orani": ratio(fraud, lambda x: x[1] == "kabul"),
        "fazla_odeme_tl": round(sum(x[3] for x in fraud), 2),
        "durusta_haksiz_suphe_orani": ratio(honest, lambda x: x[2] == "suphe"),
        "durust_inceleme_orani": ratio(honest, lambda x: x[1] == "inceleme"),
        "senaryolar": per,
    }


def bulk_test(session: Session, n: int = 200, seed: int = 42) -> dict:
    """SENTETİK senaryolarla karar kurallarını test eder (veritabanına yazmaz).

    Sonuç, kuralların KENDİ ÜRETTİĞİMİZ senaryolardaki tutarlılığıdır; gerçek dünyadaki doğruluk değildir.
    Elle yazılmış senaryolar için bkz. scripts/evaluate_machine.py.
    """
    rng = random.Random(seed)
    names = list(SCENARIOS)
    return {"seed": seed, **score(session, [generate(session, rng.choice(names), rng=rng) for _ in range(n)])}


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
