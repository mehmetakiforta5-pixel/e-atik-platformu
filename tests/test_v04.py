"""v0.4: otomatik toplama noktası simülasyonu ve istatistikleri."""

import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select

from ewaste.db import get_session
from ewaste.models import MachineDeposit, MaterialTransaction, WasteRecord
from ewaste.services import ServiceError, auth, autosim, machine, machine_stats, records

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))


def test_daily_count_varies_and_is_repeatable():
    with get_session() as s:
        days = [date(2026, 3, 1) + timedelta(days=i) for i in range(30)]
        counts = [autosim.planned_count(s, d) for d in days]
        assert len(set(counts)) > 8  # her gün aynı sayı değil
        assert max(counts) >= 2 * min(counts)  # belirgin değişkenlik (ör. 10 / 40)
        assert counts == [autosim.planned_count(s, d) for d in days]  # aynı gün hep aynı sayı


def test_deposit_with_timestamp_and_reject_code():
    at = datetime(2026, 2, 3, 14, 5)
    with get_session() as s:
        stone = machine.SensorReading("cep_telefonu", 150, machine.NOT_EWASTE, 0.9, False, citizen="Test Taş")
        r = machine.deposit(s, stone, None, at=at)
        assert r.decision == "red" and r.reject_code == "kamera_yok"
        dep = s.get(MachineDeposit, r.deposit_id)
        assert dep.created_at == at and dep.reject_code == "kamera_yok"
        ok = machine.deposit(s, machine.SensorReading("cep_telefonu", 160, "cep_telefonu", 0.9, True,
                                                      citizen="Test Dürüst"), None, at=at)
        assert ok.decision == "kabul" and ok.reject_code is None
        assert s.get(WasteRecord, ok.record_id).created_at == at


def test_battery_scenario_goes_to_safe_bin():
    with get_session() as s:
        v = machine.visit(s, None, scenario="pil", rng=random.Random(5), at=datetime(2026, 2, 4, 10, 0))
        assert v.reading.category_code == "batarya_li_ion"
        assert v.result.decision == "guvenli_bolme" and v.result.payout == 0


def test_history_fill_is_idempotent_and_tick_respects_plan():
    today = date(2026, 5, 20)
    with get_session() as s:
        made = autosim.ensure_history(s, today=today, days=3)
        assert made >= sum(autosim.planned_count(s, today - timedelta(days=i)) for i in (1, 2, 3))
        assert autosim.ensure_history(s, today=today, days=3) == 0  # ikinci kez üretmez
        for i in (1, 2, 3):
            d = today - timedelta(days=i)
            assert autosim.visitors_on(s, d) >= autosim.planned_count(s, d)
        autosim.set_auto(s, True)
        autosim.set_speed(s, 1)
        now = datetime.combine(today, datetime.min.time()) + timedelta(hours=12)
        t1 = autosim.tick(s, now)
        assert len(t1.new_visits) == 1
        assert autosim.tick(s, now + timedelta(seconds=2)).new_visits == []  # henüz zamanı gelmedi
        t3 = autosim.tick(s, now + timedelta(seconds=autosim.INTERVAL_S[1] * 3 + 1))
        assert 1 <= len(t3.new_visits) <= autosim.MAX_PER_TICK
        # günlük sınır yok: planlanan sayı aşılsa da gelmeye devam eder
        later = now + timedelta(hours=1)
        for k in range(12):
            autosim.tick(s, later + timedelta(seconds=autosim.INTERVAL_S[1] * (k + 1) + 1))
        assert autosim.visitors_on(s, today) > 3
        codes = {v.reading.citizen for v in t3.new_visits}
        assert len(codes) == len(t3.new_visits) or len(t3.new_visits) == 1  # farklı kişiler
        autosim.set_auto(s, False)
        assert autosim.tick(s, now + timedelta(minutes=10)).new_visits == []
        autosim.set_auto(s, True)
        with pytest.raises(ServiceError):
            autosim.set_speed(s, 7)


def test_empty_bin_writes_machine_transactions():
    with get_session() as s:
        for i in range(3):
            machine.deposit(s, machine.SensorReading("kablo", 400, "kablo", 0.9, True, citizen=f"Kablo {i}"),
                            None, at=datetime(2026, 5, 21, 9, i), machine_code="KN-02")
        before = next(b for b in autosim.bin_levels(s, "KN-02") if b["key"] == "degerli")
        assert before["kg"] > 0
        r = autosim.empty_bin(s, "degerli", at=datetime(2026, 5, 21, 23, 0), machine_code="KN-02")
        assert r["items"] >= 3 and r["materials"] > 0
        n = s.scalar(select(func.count()).select_from(MaterialTransaction).where(MaterialTransaction.channel == "makine"))
        assert n >= r["materials"]
        after = next(b for b in autosim.bin_levels(s, "KN-02") if b["key"] == "degerli")
        assert after["kg"] < before["kg"]


def test_machine_statistics():
    today = date(2026, 5, 21)
    with get_session() as s:
        prof = machine_stats.profit_summary(s, today)
        assert prof["ay"]["islem"] >= prof["hafta"]["islem"] >= prof["bugun"]["islem"]
        assert prof["ay"]["odeme"] >= 0
        fr = machine_stats.fraud_stats(s, 30, today)
        assert 0 <= fr["red_orani"] <= 1 and fr["onlenen_odeme"] >= 0
        env = machine_stats.environment(s, 30, today)
        assert env["co2_kg"] >= 0
        fc = machine_stats.forecast(s, 7, today=today)
        if not fc["tahmin"].empty:
            assert (fc["tahmin"]["tahmin"] >= 0).all()
        hm = machine_stats.heatmap(s, 28, today)
        assert hm.shape == (7, 24)
        feed = machine_stats.feed(s, 5)
        assert feed and all(f["metin"] for f in feed)


def test_users_see_machine_records_but_cannot_delete_them():
    with get_session() as s:
        u = auth.create_user(s, "v04_kullanici", "sifre12345")
        rec = s.scalar(select(WasteRecord).where(WasteRecord.origin == "toplama_noktasi", WasteRecord.user_id.is_(None)))
        assert rec is not None
        assert rec.id in {r.id for r in records.list_records(s, u.id)}
        assert records.get_record(s, rec.id, u.id, is_admin=False).id == rec.id
        with pytest.raises(ServiceError):
            records.delete_record(s, rec.id, u.id, is_admin=False)


def test_schematic_html_from_deposit():
    from ekranlar import makine_sema

    with get_session() as s:
        dep = s.scalar(select(MachineDeposit).where(MachineDeposit.decision == "red").limit(1))
        sc = makine_sema.scene_from_deposit(dep)
        html = makine_sema.build_html(sc)
        assert "<svg" in html and "RET" in html and sc["who"] in html
        assert "<svg" in makine_sema.build_html(None)  # makine boşta


def test_four_machines_in_kesan():
    ms = autosim.machines()
    assert [m["code"] for m in ms] == ["KN-01", "KN-02", "KN-03", "KN-04"]
    assert {m["name"] for m in ms} >= {"Kipa AVM", "Bendis AVM"}
    assert all(40.7 < m["lat"] < 41.0 and 26.5 < m["lon"] < 26.8 for m in ms)  # Keşan civarı
    with get_session() as s:
        ov = autosim.machine_overview(s, date(2026, 5, 20))
        assert len(ov) == 4 and all("fill" in o and "today" in o for o in ov)
        used = {d.machine_code for d in s.scalars(select(MachineDeposit).where(MachineDeposit.citizen_name.is_not(None)))}
        assert len(used - {None}) >= 2  # ziyaretçiler farklı makinelere gidiyor
        assert machine_stats.profit_summary(s, date(2026, 5, 21), machine="KN-01")["ay"]["islem"] >= 0
