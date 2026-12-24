"""Sevkiyat ve fabrika süreci SİMÜLASYONU.

AKIŞ
    öneri (planlama ajanı) -> YÖNETİCİ ONAYI -> yolda -> kabul tartımı -> işleme adımları -> geri kazanım raporu

- Onaysız hiçbir sevkiyat yola çıkmaz. Ajan yalnızca öneri yazar, karar insanda (ya da simülasyonun açıkça
  "Simülasyon yöneticisi" diye işaretlenen uydurma yöneticisinde) kalır.
- Fabrikaya varan ağırlık, makinede ölçülen toplamdan %2'den fazla farklıysa işlem durur ve yönetici onayı bekler.
- Çıktılar TAHMİNDİR: bileşim verisi (g/kg) × ağırlık × rotanın geri kazanım oranı (data/recovery_rates.csv).

KÜTLE DENGESİ (her sevkiyatta sağlanır, testle denetlenir)
    kabul edilen kg = geri kazanılan + ayırmada kaybolan + izabede kaybolan + bileşimi bilinmeyen kalan
"""

import random
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ewaste.models import SHIPMENT_STATUSES, MachineDeposit, RecordMaterial, Shipment, ShipmentOutput, User, WasteRecord
from ewaste.services import ServiceError, recovery, transactions
from ewaste.services import settings as cfg

TOLERANCE = 0.02  # kabul tartımında izin verilen fark (işletme varsayımı)
STEPS = {
    "degerli": ["Kabul tartımı", "Söküm ve arındırma", "Parçalama", "Manyetik ayırma (demir)",
                "Girdap akımı (alüminyum)", "İzabe ve rafinasyon"],
    "pil": ["Kabul tartımı", "Deşarj ve söküm", "Pil geri kazanımı"],
}
OPEN = ("onerildi", "yolda", "tartim_farki", "isleniyor")
SIM_MANAGER = "Simülasyon yöneticisi (uydurma)"


def get(session: Session, shipment_id: int) -> Shipment:
    sh = session.get(Shipment, shipment_id)
    if sh is None:
        raise ServiceError(f"Sevkiyat bulunamadı: {shipment_id}")
    return sh


def list_shipments(session: Session, statuses: tuple[str, ...] | None = None, limit: int = 50) -> list[Shipment]:
    q = select(Shipment).order_by(Shipment.created_at.desc(), Shipment.id.desc()).limit(limit)
    if statuses:
        q = q.where(Shipment.status.in_(statuses))
    return list(session.scalars(q))


def _admin_name(session: Session, user_id: int | None, simulated: bool) -> str:
    if simulated:
        return SIM_MANAGER
    user = session.get(User, user_id) if user_id is not None else None
    if user is None or user.role != "admin" or not user.is_active:
        raise ServiceError("Bu kararı yalnızca yönetici verebilir.")
    return user.username


# ------------------------------------------------------------------ öneri ve onay
def save_proposal(session: Session, machine_code: str, bin_key: str, reason: str, priority: float | None = None,
                  proposed_by: str = "planlama_ajani", at: datetime | None = None) -> Shipment | None:
    """Öneriyi onay bekleyen sevkiyat olarak kaydeder. Aynı bölme için bekleyen öneri varsa onu günceller."""
    from ewaste.services import autosim

    level = next((b for b in autosim.bin_levels(session, machine_code) if b["key"] == bin_key), None)
    if level is None:
        raise ServiceError("Bilinmeyen bölme.")
    if level["items"] == 0:
        return None
    sh = session.scalar(select(Shipment).where(Shipment.machine_code == machine_code, Shipment.bin_key == bin_key,
                                               Shipment.status == "onerildi"))
    if sh is None:
        sh = Shipment(machine_code=machine_code, bin_key=bin_key, proposed_by=proposed_by)
        if at is not None:
            sh.created_at = at
        session.add(sh)
    sh.reason, sh.priority = reason, priority
    sh.item_count, sh.sent_kg = level["items"], level["kg"]
    session.flush()
    return sh


def decide(session: Session, shipment_id: int, approve: bool, user_id: int | None = None, note: str | None = None,
           at: datetime | None = None, simulated_manager: bool = False) -> Shipment:
    """Yönetici sevkiyat önerisini onaylar veya reddeder. Onaylanınca bölme boşalır ve yük yola çıkar."""
    from ewaste.services import autosim

    name = _admin_name(session, user_id, simulated_manager)
    sh = get(session, shipment_id)
    if sh.status != "onerildi":
        raise ServiceError(f"Bu sevkiyat onay beklemiyor (durum: {SHIPMENT_STATUSES[sh.status]}).")
    at = at or datetime.now()
    sh.decided_by_id, sh.decided_by_name, sh.decided_at = user_id, name, at
    sh.note = (note or "").strip() or None
    if not approve:
        sh.status = "reddedildi"
        session.flush()
        return sh
    deps = autosim._bin_deposits(session, sh.bin_key, sh.machine_code, until=at)
    if not deps:
        raise ServiceError("Bölme boş; gönderilecek atık yok.")
    for d in deps:
        d.shipment_id = sh.id
    sh.item_count, sh.sent_kg = len(deps), sum(d.weight_g for d in deps) / 1000
    sh.status = "yolda"
    autosim._set_meta(session, f"bosaltma:{sh.machine_code}:{sh.bin_key}", at.isoformat())
    for r in session.scalars(select(WasteRecord).where(WasteRecord.id.in_([d.record_id for d in deps if d.record_id]))):
        r.status = "geri_donusume_gonderildi"
    session.flush()
    return sh


# ------------------------------------------------------------------ fabrika
def _weigh(sh: Shipment, attempt: int = 0) -> float:
    """Sanal fabrika kantarı: çoğunlukla ±%0,8; yaklaşık 25 sevkiyattan birinde belirgin eksik (kayıp simülasyonu)."""
    rng = random.Random(f"kantar-{sh.id}-{attempt}")
    if attempt == 0 and rng.random() < 0.04:
        return sh.sent_kg * rng.uniform(0.90, 0.96)
    return sh.sent_kg * (1 + rng.uniform(-0.008, 0.008))


def difference(sh: Shipment) -> float:
    """Tartım farkı oranı: (kabul − gönderilen) / gönderilen."""
    return 0.0 if not sh.sent_kg or sh.received_kg is None else (sh.received_kg - sh.sent_kg) / sh.sent_kg


def _compute_outputs(session: Session, sh: Shipment) -> None:
    scale = (sh.received_kg or 0.0) / sh.sent_kg if sh.sent_kg else 0.0
    grams: dict[tuple[str, int], float] = defaultdict(float)
    mats, cats = {}, {}
    q = (select(MachineDeposit, RecordMaterial).join(RecordMaterial, RecordMaterial.record_id == MachineDeposit.record_id)
         .where(MachineDeposit.shipment_id == sh.id, RecordMaterial.value_type == "tahmin"))
    for dep, rm in session.execute(q):
        code = dep.declared_category.code
        route = recovery.route_of(code)
        grams[(route, rm.material_id)] += rm.quantity_g * scale
        mats[rm.material_id], cats[route] = rm.material, code
    sh.outputs.clear()
    session.flush()
    for (route, mid), g in sorted(grams.items()):
        if g <= 0:
            continue
        r = recovery.rate_for(session, mats[mid], cats[route])
        sh.outputs.append(ShipmentOutput(
            material_id=mid, route=route, input_g=g, pre_loss_g=g * (1 - r.pre), end_loss_g=g * r.pre * (1 - r.end),
            recovered_g=g * r.total, rate_source=r.source[:60], is_assumption=r.is_assumption))
    session.flush()


def receive(session: Session, shipment_id: int, received_kg: float | None = None) -> Shipment:
    """Fabrika yükü yeniden tartar. Fark %2'yi aşarsa işleme başlamaz, yönetici onayı beklenir."""
    sh = get(session, shipment_id)
    if sh.status != "yolda":
        raise ServiceError("Bu sevkiyat yolda değil.")
    if received_kg is not None and received_kg <= 0:
        raise ServiceError("Kabul ağırlığı sıfırdan büyük olmalıdır.")
    sh.received_kg = received_kg if received_kg is not None else _weigh(sh)
    if abs(difference(sh)) > TOLERANCE:
        sh.status = "tartim_farki"
    else:
        sh.status, sh.step = "isleniyor", 1
        _compute_outputs(session, sh)
    session.flush()
    return sh


def resolve_difference(session: Session, shipment_id: int, accept: bool, user_id: int | None = None,
                       note: str | None = None, simulated_manager: bool = False) -> Shipment:
    """Tartım farkında yönetici kararı: farkı kabul edip işle (accept) veya yeniden tartım iste."""
    name = _admin_name(session, user_id, simulated_manager)
    sh = get(session, shipment_id)
    if sh.status != "tartim_farki":
        raise ServiceError("Bu sevkiyatta bekleyen tartım farkı yok.")
    if not accept:
        sh.received_kg = _weigh(sh, attempt=1)
        if abs(difference(sh)) > TOLERANCE:
            return sh
    sh.note = f"Tartım farkı kararı ({name}): " + ("fark kabul edildi" if accept else "yeniden tartıldı") + (
        f". {note.strip()}" if note and note.strip() else "")
    sh.status, sh.step = "isleniyor", 1
    _compute_outputs(session, sh)
    return sh


def advance(session: Session, shipment_id: int, at: datetime | None = None) -> Shipment:
    """Yükü bir sonraki adıma geçirir; son adımda geri kazanılan materyaller hareketlere yazılır."""
    sh = get(session, shipment_id)
    if sh.status == "yolda":
        return receive(session, shipment_id)
    if sh.status != "isleniyor":
        raise ServiceError(f"Bu sevkiyat ilerletilemez (durum: {SHIPMENT_STATUSES[sh.status]}).")
    sh.step += 1
    if sh.step >= len(STEPS[sh.bin_key]):
        _complete(session, sh, at or datetime.now())
    session.flush()
    return sh


def _complete(session: Session, sh: Shipment, at: datetime) -> None:
    sh.step, sh.status, sh.completed_at = len(STEPS[sh.bin_key]), "tamamlandi", at
    totals: dict[int, float] = defaultdict(float)
    for o in sh.outputs:
        totals[o.material_id] += o.recovered_g
    for mid, g in totals.items():
        if round(g, 4) <= 0:
            continue
        tx = transactions.add_transaction(
            session, mid, round(g, 4), "g", direction="giris", channel="makine", value_type="tahmin",
            user_id=sh.decided_by_id, is_simulated=sh.is_simulated,
            note=f"Sevkiyat #{sh.id} ({sh.machine_code}) fabrikada işlendi; miktar tahminidir (simülasyon).")
        tx.created_at = at
    ids = [d.record_id for d in session.scalars(select(MachineDeposit).where(MachineDeposit.shipment_id == sh.id)) if d.record_id]
    for r in session.scalars(select(WasteRecord).where(WasteRecord.id.in_(ids))):
        r.status = "islendi"


def run_to_end(session: Session, shipment_id: int, at: datetime | None = None, simulated_manager: bool = False) -> Shipment:
    """Geçmiş günlerin simülasyonunda bütün adımları bir kerede işler. Tartım farkında gerçek yönetici beklenir."""
    sh = get(session, shipment_id)
    while sh.status in ("yolda", "isleniyor") or (sh.status == "tartim_farki" and simulated_manager):
        if sh.status == "tartim_farki":
            resolve_difference(session, sh.id, True, simulated_manager=True)
        else:
            advance(session, sh.id, at)
    return sh


def tick(session: Session, now: datetime, speed: int = 1) -> int:
    """Canlı simülasyon: yoldaki ve işlenen sevkiyatları 1x hızda yaklaşık 10 saniyede bir adım ilerletir."""
    from ewaste.services import autosim

    raw = autosim._meta(session, "fabrika_sonraki")
    if raw and now < datetime.fromisoformat(raw) <= now + timedelta(seconds=10):
        return 0
    moved = 0
    for sh in list_shipments(session, ("yolda", "isleniyor")):
        advance(session, sh.id, now)
        moved += 1
    if cfg.get(session, "simule_yonetici") >= 0.5:  # bir günden uzun bekleyen farkı uydurma yönetici kapatır
        for sh in list_shipments(session, ("tartim_farki",)):
            if sh.decided_at and now - sh.decided_at > timedelta(days=1):
                resolve_difference(session, sh.id, True, simulated_manager=True)
    if moved or not raw:
        autosim._set_meta(session, "fabrika_sonraki", (now + timedelta(seconds=10 / speed)).isoformat())
    return moved


# ------------------------------------------------------------------ rapor
@dataclass
class Report:
    received_kg: float
    recovered_kg: float
    pre_loss_kg: float
    end_loss_kg: float
    unknown_kg: float
    value: float
    assumption_value_share: float  # değerin ne kadarı varsayımlı oranlara dayanıyor?
    materials: list[dict]
    steps: list[dict]


def report(session: Session, shipment_id: int) -> Report:
    """Geri kazanım ve fire raporu: hangi adımda ne girdi, ne çıktı, ne kayboldu?"""
    from ewaste import config
    from ewaste.services.materials import latest_price

    sh = get(session, shipment_id)
    if sh.received_kg is None or not sh.outputs:
        raise ServiceError("Rapor, fabrika kabulünden sonra oluşur.")
    rec = sh.received_kg
    mats: dict[int, dict] = {}
    value = assumed = 0.0
    for o in sh.outputs:
        p = latest_price(session, o.material)
        v = o.recovered_g / 1000 * p.price_per_kg if p and p.currency == config.CURRENCY else 0.0
        value += v
        assumed += v if o.is_assumption else 0.0
        m = mats.setdefault(o.material_id, {"kod": o.material.code, "materyal": o.material.name_tr, "giren_g": 0.0,
                                            "geri_kazanilan_g": 0.0, "ayirmada_kayip_g": 0.0, "izabede_kayip_g": 0.0,
                                            "deger": 0.0, "kaynak": set(), "varsayim": False})
        m["giren_g"] += o.input_g
        m["geri_kazanilan_g"] += o.recovered_g
        m["ayirmada_kayip_g"] += o.pre_loss_g
        m["izabede_kayip_g"] += o.end_loss_g
        m["deger"] += v
        m["kaynak"].add(o.rate_source)
        m["varsayim"] |= o.is_assumption
    rows = sorted(mats.values(), key=lambda x: -x["deger"])
    for m in rows:
        m["kaynak"] = "; ".join(sorted(m["kaynak"]))
        m["oran"] = m["geri_kazanilan_g"] / m["giren_g"] if m["giren_g"] else 0.0

    def tot(field, cond=lambda o: True):
        return sum(getattr(o, field) for o in sh.outputs if cond(o)) / 1000

    recovered, pre, end = tot("recovered_g"), tot("pre_loss_g"), tot("end_loss_g")
    steps = [{"adim": STEPS[sh.bin_key][0], "giren_kg": sh.sent_kg, "urun_kg": 0.0, "kayip_kg": sh.sent_kg - rec,
              "aciklama": "Makine toplamı ile fabrika kantarı arasındaki fark"}]
    if sh.bin_key == "pil":
        steps += [{"adim": STEPS["pil"][1], "giren_kg": rec, "urun_kg": 0.0, "kayip_kg": pre,
                   "aciklama": "Pil güvenli biçimde boşaltılır ve sökülür"},
                  {"adim": STEPS["pil"][2], "giren_kg": rec - pre, "urun_kg": recovered, "kayip_kg": end,
                   "aciklama": "Kobalt, nikel, bakır ve lityum geri kazanılır"}]
    else:
        fe, al = (lambda o: o.route == "cihaz" and o.material.code in ("iron", "steel")), (
            lambda o: o.route == "cihaz" and o.material.code == "aluminium")
        w = defaultdict(float)
        for d in session.scalars(select(MachineDeposit).where(MachineDeposit.shipment_id == sh.id)):
            w[recovery.route_of(d.declared_category.code)] += d.weight_g / 1000
        dev = w["cihaz"] * (rec / sh.sent_kg if sh.sent_kg else 0)
        fe_out, al_out = tot("recovered_g", fe), tot("recovered_g", al)
        fe_loss = tot("pre_loss_g", fe) + tot("end_loss_g", fe)
        al_loss = tot("pre_loss_g", al) + tot("end_loss_g", al)
        after = dev - fe_out - fe_loss - al_out - al_loss + (rec - dev)
        steps += [
            {"adim": STEPS["degerli"][1], "giren_kg": rec, "urun_kg": 0.0, "kayip_kg": 0.0,
             "aciklama": f"{rec - dev:.2f} kg kart ve kablo ayrılıp doğrudan son adıma gönderilir".replace(".", ",")},
            {"adim": STEPS["degerli"][2], "giren_kg": dev, "urun_kg": 0.0, "kayip_kg": 0.0,
             "aciklama": "Cihazlar küçük parçalara kırılır"},
            {"adim": STEPS["degerli"][3], "giren_kg": dev, "urun_kg": fe_out, "kayip_kg": fe_loss,
             "aciklama": "Mıknatıs demiri çeker"},
            {"adim": STEPS["degerli"][4], "giren_kg": dev - fe_out - fe_loss, "urun_kg": al_out, "kayip_kg": al_loss,
             "aciklama": "Girdap akımı alüminyumu iter"},
            {"adim": STEPS["degerli"][5], "giren_kg": after, "urun_kg": recovered - fe_out - al_out,
             "kayip_kg": pre + end - fe_loss - al_loss,
             "aciklama": "Bakır, altın, gümüş, paladyum ve plastik fraksiyonu; ayırmada kaçan pay kayba dahildir"}]
    return Report(rec, recovered, pre, end, rec - recovered - pre - end, value,
                  assumed / value if value else 0.0, rows, steps)


def totals(session: Session) -> dict:
    """Tamamlanan bütün sevkiyatların özeti."""
    done = list_shipments(session, ("tamamlandi",), limit=10000)
    rec = sum(s.received_kg or 0 for s in done)
    out = sum(o.recovered_g for s in done for o in s.outputs) / 1000
    return {"sevkiyat": len(done), "islenen_kg": rec, "geri_kazanilan_kg": out,
            "oran": out / rec if rec else 0.0, "bekleyen": len(list_shipments(session, ("onerildi", "tartim_farki")))}
