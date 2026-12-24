"""Onay merkezi: ajanlar önerir, YÖNETİCİ karar verir (incelemedeki atıklar + sevkiyatlar)."""

import json

import pandas as pd
import streamlit as st

from ewaste.ai import agents
from ewaste.db import get_session
from ewaste.services import ServiceError, autosim, factory, machine
from ui import gemini_on, go, is_admin, money, num, page_header

ADVICE = {"onayla": ":green-badge[Ajan önerisi: onaylanabilir]", "kontrol": ":orange-badge[Ajan önerisi: gözle bakılmalı]",
          "reddet": ":red-badge[Ajan önerisi: reddet]"}


def render() -> None:
    page_header("Onay merkezi", "Ajanlar okur ve önerir; son kararı burada sen verirsin.", icon="fact_check")
    if not is_admin():
        st.error("Bu sayfa yalnızca yöneticiler içindir.")
        return
    with get_session() as s:
        n_rev = len(machine.pending_reviews(s))
        n_ship = len(factory.list_shipments(s, ("onerildi", "tartim_farki")))
    t1, t2, t3 = st.tabs([f"İncelemedeki atıklar ({n_rev})", f"Sevkiyatlar ({n_ship})", "Ajan günlüğü"])
    with t1:
        _reviews()
    with t2:
        _shipments()
    with t3:
        _log()


def _review(dep_id: int, approve: bool) -> None:
    try:
        with get_session() as s:
            d = machine.review(s, dep_id, approve, st.session_state.user_id)
            msg = f"#{d.id} onaylandı, {money(d.payout)} ödendi." if approve else f"#{d.id} reddedildi, atık iade edildi."
        st.toast(msg)
    except ServiceError as e:
        st.toast(str(e), icon=":material/error:")


def _reviews() -> None:
    st.caption("Kamera emin olmadığında, ağırlık türe göre yüksek kaldığında veya günlük ödeme sınırı aşıldığında atık burada "
               "bekler. Onaylamadan ödeme yapılmaz. Ziyaretçilerin dört günden uzun bekleyen atıklarını simülasyonun uydurma "
               "operatörü karara bağlar (Yönetim › Toplama noktası'ndan kapatılabilir).")
    with get_session() as s:
        items = machine.pending_reviews(s)
        total = len(items)
        cards = []
        for d in items[-8:][::-1]:  # en yeni 8 tanesi
            r = agents.explain_deposit(s, d.id, use_llm=False)
            cards.append((d.id, d.declared_category.name_tr, d.citizen_name or (d.user.username if d.user else "—"),
                          d.machine_code or "elle", d.created_at, d.proposed_payout or 0.0, r))
        s.rollback()  # ekranı açmak ajan günlüğünü doldurmasın
    if not cards:
        st.success("Bekleyen inceleme yok.", icon=":material/check_circle:")
        return
    if total > len(cards):
        st.caption(f"En yeni {len(cards)} kayıt gösteriliyor; toplam {total} atık bekliyor.")
    for did, item, who, mc, at, offer, r in cards:
        with st.container(border=True):
            left, right = st.columns([5, 2], vertical_alignment="center")
            left.markdown(f"**#{did} · {item}** · {who} · {mc} · {at:%d.%m %H:%M}  \n{ADVICE[r.data['oneri']]}")
            left.markdown(r.text)
            right.metric("Onaylanırsa ödenecek", money(offer))
            b1, b2 = right.columns(2)
            b1.button("Onayla", key=f"on_{did}", type="primary", on_click=_review, args=(did, True), width="stretch")
            b2.button("Reddet", key=f"red_{did}", on_click=_review, args=(did, False), width="stretch")


def _decide(sid: int, approve: bool) -> None:
    try:
        with get_session() as s:
            factory.decide(s, sid, approve, st.session_state.user_id)
        st.toast(f"Sevkiyat #{sid} " + ("onaylandı, yola çıktı." if approve else "reddedildi."))
    except ServiceError as e:
        st.toast(str(e), icon=":material/error:")


def _resolve(sid: int, accept: bool) -> None:
    try:
        with get_session() as s:
            sh = factory.resolve_difference(s, sid, accept, st.session_state.user_id)
            ok = sh.status == "isleniyor"
        st.toast(f"Sevkiyat #{sid} işlenmeye başladı." if ok else "Yeniden tartıldı; fark sürüyor.")
    except ServiceError as e:
        st.toast(str(e), icon=":material/error:")


def _shipments() -> None:
    c1, c2 = st.columns([3, 1], vertical_alignment="center")
    c1.caption("Planlama ajanı doluluğa, dolma hızına ve pil güvenliğine bakarak sıra önerir. Bir bölme %80'i geçince kendiliğinden "
               "çalışır; istersen şimdi de çalıştırabilirsin.")
    if c2.button("Ajana plan yaptır", icon=":material/smart_toy:", width="stretch"):
        with get_session() as s:
            st.session_state.plan_sonuc = agents.plan_shipments(s, use_llm=gemini_on())
        st.rerun()
    plan = st.session_state.get("plan_sonuc")
    if plan is not None:
        with st.container(border=True):
            st.markdown(plan.text)
            st.caption("Beyin: " + ("Gemini (cevap denetimden geçti)" if plan.brain == "gemini" else "kurallar"))
    with get_session() as s:
        rows = [(x.id, x.status, x.machine_code, autosim.BINS[x.bin_key][0], x.reason, x.priority, x.item_count, x.sent_kg,
                 x.received_kg, factory.difference(x)) for x in factory.list_shipments(s, ("onerildi", "tartim_farki"))]
    if not rows:
        st.success("Karar bekleyen sevkiyat yok.", icon=":material/check_circle:")
    for sid, status, mc, label, reason, prio, n, sent, got, diff in sorted(rows, key=lambda r: -(r[5] or 0)):
        with st.container(border=True):
            left, right = st.columns([5, 2], vertical_alignment="center")
            left.markdown(f"**Sevkiyat #{sid} · {mc} · {label}**" + (f" · öncelik {num(prio)}" if prio is not None else ""))
            if status == "onerildi":
                left.markdown(reason)
                right.button("Onayla ve gönder", key=f"so_{sid}", type="primary", on_click=_decide, args=(sid, True), width="stretch")
                right.button("Reddet", key=f"sr_{sid}", on_click=_decide, args=(sid, False), width="stretch")
            else:
                left.warning(f"Fabrika kantarı {num(got)} kg ölçtü, makine toplamı {num(sent)} kg. Fark %{num(diff * 100, 1)} "
                             f"(izin verilen %{factory.TOLERANCE * 100:.0f}). İşleme durduruldu.", icon=":material/scale:")
                right.button("Farkı kabul et, işle", key=f"fk_{sid}", type="primary", on_click=_resolve, args=(sid, True), width="stretch")
                right.button("Yeniden tarttır", key=f"ft_{sid}", on_click=_resolve, args=(sid, False), width="stretch")
    if st.button("Fabrikayı izle", icon=":material/factory:", type="tertiary"):
        go("fabrika")


def _log() -> None:
    st.caption("Ajanların her çalışması: hangi araçları okudu, ne önerdi? Araçların hepsi salt okunurdur.")
    with get_session() as s:
        runs = [(r.id, r.agent, r.target or "—", r.brain, r.created_at, r.output, r.steps) for r in agents.recent_runs(s)]
    if not runs:
        st.info("Henüz ajan çalışması yok.")
    for rid, agent, target, brain, at, out, steps in runs:
        with st.expander(f"#{rid} · {agent} · {target} · {brain} · {at:%d.%m %H:%M}"):
            st.markdown(out)
            st.dataframe(pd.DataFrame([{"Araç": x["arac"], "Girdi": json.dumps(x["girdi"], ensure_ascii=False),
                                        "Sonuç": json.dumps(x["sonuc"], ensure_ascii=False)[:400]} for x in json.loads(steps)]),
                         hide_index=True, width="stretch")
