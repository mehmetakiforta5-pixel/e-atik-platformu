"""v0.6: sevkiyat ve fabrika, ajanlar, RAG, sayı denetimi, Gemini koruması."""

import inspect
import json
import random
from datetime import datetime, timedelta

import pytest

from ewaste.ai import agents, guard, llm, rag
from ewaste.models import AgentRun, MachineDeposit, MaterialTransaction, Shipment
from ewaste.services import ServiceError, assistant, auth, autosim, factory, machine
from ewaste.services import settings as cfg
from ewaste.services.machine import SensorReading

T0 = datetime(2027, 6, 1, 10, 0)


@pytest.fixture
def admin(session):
    return auth.create_user(session, f"a_{random.randint(0, 10**9)}", "test-sifre-123", role="admin")


@pytest.fixture
def full_bin(session):
    """KN-03'ün değerli bölmesini doldurur (önceki testlerden kalan içerikle birlikte %60'ı geçer)."""
    cfg.set_value(session, "kapasite_degerli_kg", 10)
    for i, (code, g) in enumerate([("dizustu_bilgisayar", 2100), ("masaustu_bilgisayar", 5000), ("cep_telefonu", 150),
                                   ("bilgisayar_anakarti", 310), ("kablo", 180)]):
        machine.deposit(session, SensorReading(code, g, code, 0.9, True, citizen=f"Dolu {i}"), None, at=T0 + timedelta(minutes=i),
                        machine_code="KN-03")
    return "KN-03"


def _proposal(session, code):
    agents.plan_shipments(session, now=T0 + timedelta(hours=1), use_llm=False)
    return next(s for s in factory.list_shipments(session, ("onerildi",)) if s.machine_code == code and s.bin_key == "degerli")


# ------------------------------------------------------------------ planlama ajanı ve onay
def test_plan_is_only_a_proposal_until_admin_approves(session, full_bin, admin):
    sh = _proposal(session, full_bin)
    before = next(b for b in autosim.bin_levels(session, full_bin) if b["key"] == "degerli")
    assert before["kg"] > 6 and "dolu" in sh.reason and sh.received_kg is None
    plain = auth.create_user(session, "sevk_kullanici", "test-sifre-123")
    for who in (None, plain.id):
        with pytest.raises(ServiceError):
            factory.decide(session, sh.id, True, who)
    factory.decide(session, sh.id, True, admin.id, at=T0 + timedelta(hours=2))
    after = next(b for b in autosim.bin_levels(session, full_bin) if b["key"] == "degerli")
    assert sh.status == "yolda" and sh.decided_by_name == admin.username and after["kg"] == 0
    with pytest.raises(ServiceError):
        factory.decide(session, sh.id, True, admin.id)


def test_rejected_plan_keeps_the_bin(session, full_bin, admin):
    sh = _proposal(session, full_bin)
    factory.decide(session, sh.id, False, admin.id, "bekleyelim")
    assert sh.status == "reddedildi"
    assert next(b for b in autosim.bin_levels(session, full_bin) if b["key"] == "degerli")["kg"] > 6


def test_replanning_does_not_duplicate_proposals(session, full_bin):
    a = _proposal(session, full_bin)
    b = _proposal(session, full_bin)
    assert a.id == b.id


# ------------------------------------------------------------------ fabrika
def test_mass_balance_and_transactions(session, full_bin, admin):
    sh = _proposal(session, full_bin)
    factory.decide(session, sh.id, True, admin.id, at=T0 + timedelta(hours=2))
    factory.receive(session, sh.id, received_kg=sh.sent_kg * 0.995)
    r = factory.report(session, sh.id)
    assert r.recovered_kg + r.pre_loss_kg + r.end_loss_kg + r.unknown_kg == pytest.approx(r.received_kg)
    assert min(r.recovered_kg, r.pre_loss_kg, r.end_loss_kg, r.unknown_kg) >= 0
    for m in r.materials:
        assert m["geri_kazanilan_g"] + m["ayirmada_kayip_g"] + m["izabede_kayip_g"] == pytest.approx(m["giren_g"])
    # adım tablosu da kapanmalı: ürünler + kayıplar raporla aynı
    assert sum(s["urun_kg"] for s in r.steps) == pytest.approx(r.recovered_kg)
    assert sum(s["kayip_kg"] for s in r.steps[1:]) == pytest.approx(r.pre_loss_kg + r.end_loss_kg)
    assert all(s["giren_kg"] >= -1e-9 for s in r.steps)
    while sh.status == "isleniyor":
        factory.advance(session, sh.id, T0 + timedelta(hours=3))
    txs = session.query(MaterialTransaction).filter(MaterialTransaction.note.like(f"Sevkiyat #{sh.id} %")).all()
    assert sh.status == "tamamlandi" and txs and all(t.is_simulated and t.value_type == "tahmin" for t in txs)
    assert sum(t.quantity_g for t in txs) / 1000 == pytest.approx(r.recovered_kg, abs=1e-3)
    with pytest.raises(ServiceError):
        factory.advance(session, sh.id)


def test_weight_difference_stops_the_line(session, full_bin, admin):
    sh = _proposal(session, full_bin)
    factory.decide(session, sh.id, True, admin.id, at=T0 + timedelta(hours=2))
    factory.receive(session, sh.id, received_kg=sh.sent_kg * 0.9)
    assert sh.status == "tartim_farki" and not sh.outputs
    with pytest.raises(ServiceError):
        factory.advance(session, sh.id)
    with pytest.raises(ServiceError):
        factory.resolve_difference(session, sh.id, True, None)
    factory.resolve_difference(session, sh.id, True, admin.id)
    assert sh.status == "isleniyor" and sh.outputs


def test_waste_is_never_shipped_twice(session, full_bin, admin):
    sh = _proposal(session, full_bin)
    factory.decide(session, sh.id, True, admin.id, at=T0 + timedelta(hours=2))
    ids = {d.id for d in session.query(MachineDeposit).filter_by(shipment_id=sh.id)}
    machine.deposit(session, SensorReading("cep_telefonu", 150, "cep_telefonu", 0.9, True, citizen="Yeni"), None,
                    at=T0 + timedelta(hours=3), machine_code=full_bin)
    r = autosim.empty_bin(session, "degerli", at=T0 + timedelta(hours=4), machine_code=full_bin)
    assert r["items"] == 1 and not ids & {d.id for d in session.query(MachineDeposit).filter_by(shipment_id=r["shipment_id"])}


def test_approved_review_enters_the_next_shipment(session, admin):
    """Boşaltma sırasında incelemede olan atık sonradan onaylanınca kaybolmaz, sonraki sevkiyata girer."""
    d = session.get(MachineDeposit, machine.deposit(
        session, SensorReading("cep_telefonu", 150, "cep_telefonu", 0.4, True, citizen="Bekleyen"), None, at=T0,
        machine_code="KN-04").deposit_id)
    autosim._set_meta(session, "bosaltma:KN-04:degerli", (T0 + timedelta(hours=1)).isoformat())
    machine.review(session, d.id, True, admin.id, at=T0 + timedelta(hours=2))
    assert d in autosim._bin_deposits(session, "degerli", "KN-04")


def test_full_machine_refuses_waste(session, full_bin):
    cfg.set_value(session, "kapasite_degerli_kg", 1)
    r = machine.deposit(session, SensorReading("cep_telefonu", 150, "cep_telefonu", 0.9, True, citizen="Geç Kalan"), None,
                        at=T0 + timedelta(hours=1), machine_code=full_bin)
    assert r.decision == "red" and r.reject_code == "dolu" and r.payout == 0


def test_live_tick_moves_shipments_without_errors(session):
    autosim.set_auto(session, True)
    autosim.set_speed(session, 20)
    now = T0
    for _ in range(60):
        now += timedelta(seconds=3)
        autosim.tick(session, now)
    assert session.query(Shipment).count() > 0


# ------------------------------------------------------------------ ajan sınırları
def test_agent_tools_are_read_only(session, full_bin):
    """Hiçbir araç veritabanında satır eklemez, silmez veya değiştirmez."""
    sh = _proposal(session, full_bin)
    dep = session.query(MachineDeposit).first()
    session.flush()
    for name, (fn, _decl) in agents.TOOLS.items():
        args = {"islem_no": dep.id, "soru": "pil", "sevkiyat_no": sh.id}
        try:
            fn(session, **{k: v for k, v in args.items() if k in inspect.signature(fn).parameters})
        except ServiceError:
            pass  # fabrikaya varmamış sevkiyatın raporu yoktur
        assert not session.new and not session.dirty and not session.deleted, name
    source = inspect.getsource(agents)
    for forbidden in ("machine.review(", "factory.decide(", "factory.advance(", "machine.deposit(", ".payout ="):
        assert forbidden not in source


def test_explanations_never_change_the_decision_and_use_real_numbers(session):
    rng = random.Random(4)
    for _ in range(40):
        d = session.get(MachineDeposit, machine.visit(session, None, rng=rng).result.deposit_id)
        before = (d.decision, d.payout, d.proposed_payout)
        r = agents.explain_deposit(session, d.id)
        facts = [n for s in r.steps for n in guard.numbers_of(s["sonuc"])]
        assert not guard.unsupported_numbers(r.text.split("**Dayandığı")[0], facts)
        assert before == (d.decision, d.payout, d.proposed_payout)
        assert d.citizen_name not in json.dumps(r.steps, ensure_ascii=False)  # kişi adı ajana verilmez
    assert session.query(AgentRun).count() >= 40


def test_agent_refuses_unknown_tool(session):
    with pytest.raises(ServiceError):
        agents._Run(session, "test", None).use("odeme_yap", tutar=1000)


# ------------------------------------------------------------------ sayı denetimi
def test_number_guard():
    assert guard.numbers_in("1.234,5 g ve %60, 62,65 TL") == [1234.5, 60.0, 62.65]
    assert guard.unsupported_numbers("Ağırlık 200 g, 62,65 TL", [200, 62.65]) == []
    assert guard.unsupported_numbers("Ödeme 99 TL", [200, 62.65]) == [99.0]


# ------------------------------------------------------------------ RAG
def test_rag_cites_source_and_refuses_unknown(session):
    r = rag.answer(session, "Pili çöpe atabilir miyim?")
    assert r.found and r.hits[0].chunk.id == "03_pil_guvenligi#1" and "Kaynak" in r.text
    assert not rag.answer(session, "Pizza hamuru nasıl yapılır?").found


def test_rag_numbers_follow_settings(session):
    assert "%30" in rag.answer(session, "Kâr payı yüzde kaç, ödeme nasıl hesaplanır?").text
    cfg.set_value(session, "kar_payi", 0.4)
    assert "%40" in rag.answer(session, "Kâr payı yüzde kaç, ödeme nasıl hesaplanır?").text


def test_documents_match_category_limits(session):
    """Belgelerde örnek verilen sınırlar data/categories.csv ile aynı olmalı."""
    from ewaste.models import Category
    texts = " ".join(c.text for c in rag.load_chunks(session))
    c = {x.code: x for x in session.query(Category)}
    assert f"{c['cep_telefonu'].max_weight_kg * 1000:.0f} gramın üstü" in texts
    assert f"{c['cep_telefonu'].review_weight_kg * 1000:.0f} ile" in texts
    assert f"kabloda {c['kablo'].max_payout_tl:.0f} TL" in texts
    assert f"anakartında {c['bilgisayar_anakarti'].max_payout_tl:.0f} TL" in texts
    assert f"kartında {c['elektronik_devre_karti'].max_payout_tl:.0f} TL" in texts
    assert "{{" not in texts


def test_assistant_routes_data_and_policy_questions(session):
    assert assistant.answer(session, "Bakır fiyatı ne?", None, True).source == "yerlesik"
    assert assistant.answer(session, "Kaç kayıt var?", None, True).source == "yerlesik"
    assert assistant.answer(session, "Mağaza eski cihazımı geri almak zorunda mı?", None, True).source == "belge"


# ------------------------------------------------------------------ Gemini (sahte cevaplarla)
@pytest.fixture
def fake_gemini(monkeypatch):
    monkeypatch.setenv("EWASTE_GEMINI_API_KEY", "sahte")
    sent, replies = [], []

    def call(contents, system=None, tools=None):
        sent.append(json.dumps(contents, ensure_ascii=False))
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(llm, "call", call)
    return sent, replies


def _say(text):
    return {"parts": [{"text": text}]}


def test_gemini_is_not_called_unless_user_turns_it_on(session, fake_gemini):
    sent, _ = fake_gemini
    assistant.answer(session, "Pili çöpe atabilir miyim?", None, True)
    assistant.answer(session, "uzaydaki taşlar ne renk", None, True)
    assert sent == []


def test_gemini_answer_without_citation_or_with_wrong_number_is_dropped(session, fake_gemini):
    sent, replies = fake_gemini
    q = "Pili teslim etmeden önce ne yapmalıyım?"
    replies += [_say("Bantlayın."), _say("Pili 45 dakika suda bekletin [1]."), _say("Uçlarını bantla kapatın [1]."), llm.LLMError("ağ")]
    assert [rag.answer(session, q, True).brain for _ in range(4)] == ["kural", "kural", "gemini", "kural"]


def test_gemini_never_receives_name_or_balance(session, fake_gemini):
    sent, replies = fake_gemini
    u = auth.create_user(session, "gizli_isim_42", "test-sifre-123")
    machine.deposit(session, SensorReading("cep_telefonu", 150, "cep_telefonu", 0.9, True), u.id)
    machine.visit(session, None, scenario="durust", rng=random.Random(1))
    replies.append(_say("Bilmiyorum."))
    assistant.answer(session, "zzqx vvrt", u.id, True, use_llm=True)
    assert sent and "gizli_isim_42" not in sent[0] and "bakiye" not in sent[0].lower()


def test_gemini_planner_uses_tools_and_is_checked(session, full_bin, fake_gemini):
    sent, replies = fake_gemini
    call = {"parts": [{"functionCall": {"name": "bolmeleri_oku", "args": {}}}]}
    now = T0 + timedelta(hours=1)
    order = agents.plan_shipments(session, now=now).data["sira"]
    good = [{"makine": m, "bolme": b, "gerekce": "Bölme dolmak üzere."} for m, b in reversed(order)]
    replies += [call, _say(json.dumps(good, ensure_ascii=False))]
    r = agents.plan_shipments(session, now=now, use_llm=True)
    assert r.brain == "gemini" and r.data["sira"] == list(reversed(order))
    bad = [[{"makine": "KN-99", "bolme": "degerli", "gerekce": "x"}],  # olmayan makine
           [{**g, "gerekce": "Bölme %987 dolu."} for g in good]]  # uydurma sayı
    for b in bad:
        replies += [call, _say(json.dumps(b, ensure_ascii=False))]
        r = agents.plan_shipments(session, now=now, use_llm=True)
        assert r.brain == "kural" and r.data["sira"] == order
    assert all(s.status == "onerildi" for s in factory.list_shipments(session) if s.id in r.data["sevkiyatlar"])


def test_gemini_cannot_call_forbidden_tool(session, fake_gemini):
    _, replies = fake_gemini
    d = machine.visit(session, None, scenario="durust", rng=random.Random(2)).result.deposit_id
    replies.append({"parts": [{"functionCall": {"name": "odeme_yap", "args": {"tutar": 5000}}}]})
    assert agents.explain_deposit(session, d, use_llm=True).brain == "kural"
