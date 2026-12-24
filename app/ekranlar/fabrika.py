"""Sevkiyat ve fabrika: onaylanan yükler kabulden geri kazanım raporuna kadar izlenir (SİMÜLASYON)."""

from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from ewaste.ai import agents
from ewaste.db import get_session
from ewaste.models import SHIPMENT_STATUSES
from ewaste.services import ServiceError, autosim, factory
from ui import CARD, CUR, THEMES, current_theme, gemini_on, go, is_admin, money, num, page_header

ACCENT = "#E8772E"


def render() -> None:
    page_header("Sevkiyat ve fabrika", "Bu bir SİMÜLASYONDUR: gerçek taşıma veya tesis yok. Miktarlar, bileşim verisi ve kaynaklı "
                "geri kazanım oranlarıyla hesaplanan tahminlerdir.", icon="factory")
    _live()
    st.markdown("#### Geri kazanım ve fire raporu")
    _report()


@st.fragment(run_every=3)
def _live() -> None:
    with get_session() as s:
        autosim.tick(s)
        tot = factory.totals(s)
        active = [_row(x) for x in factory.list_shipments(s, ("yolda", "isleniyor", "tartim_farki"))]
        waiting = len(factory.list_shipments(s, ("onerildi",)))
    k = st.columns(4)
    k[0].metric("Tamamlanan sevkiyat", tot["sevkiyat"], border=True)
    k[1].metric("İşlenen atık", f"{num(tot['islenen_kg'], 0)} kg", border=True)
    k[2].metric("Geri kazanılan", f"{num(tot['geri_kazanilan_kg'], 0)} kg", border=True)
    k[3].metric("Geri kazanım", f"%{tot['oran'] * 100:.0f}", border=True,
                help="Geri kazanılan ağırlık / işlenen ağırlık. Kalanı ayırma ve izabe kaybı ile bileşimi bilinmeyen malzemedir.")
    if waiting:
        c1, c2 = st.columns([4, 1], vertical_alignment="center")
        c1.info(f"{waiting} sevkiyat önerisi yönetici onayı bekliyor.", icon=":material/pending_actions:")
        if is_admin() and c2.button("Onay merkezi", icon=":material/fact_check:", width="stretch"):
            go("onay")
    st.markdown("#### Şu an yolda ve fabrikada")
    if not active:
        st.caption("Şu an hareket eden yük yok. Bir sevkiyat onaylanınca burada adım adım ilerler.")
    for a in active:
        with st.container(border=True):
            st.markdown(f"**Sevkiyat #{a['id']} · {a['machine']} · {a['bin']}** · {num(a['kg'])} kg · {a['items']} atık  \n"
                        f'<span class="muted">{SHIPMENT_STATUSES[a["status"]]} · onaylayan: {escape(a["by"])}</span>',
                        unsafe_allow_html=True)
            st.markdown(_track(a), unsafe_allow_html=True)


def _row(x) -> dict:
    return {"id": x.id, "machine": x.machine_code, "bin": autosim.BINS[x.bin_key][0], "key": x.bin_key, "status": x.status,
            "kg": x.received_kg or x.sent_kg, "items": x.item_count, "step": x.step, "by": x.decided_by_name or "—"}


def _track(a: dict) -> str:
    """Adım çizgisi: biten yeşil, süren turuncu, bekleyen gri. Durum yalnızca renkle değil simgeyle de gösterilir."""
    card, border, muted = CARD[current_theme()]
    primary = THEMES[current_theme()]["primaryColor"]
    names = ["Yolda", *factory.STEPS[a["key"]]]
    now = 0 if a["status"] == "yolda" else (1 if a["status"] == "tartim_farki" else a["step"] + 1)
    cells = []
    for i, n in enumerate(names):
        if i < now:
            mark, col, weight = "✓", primary, 600
        elif i == now:
            mark, col, weight = ("!" if a["status"] == "tartim_farki" else "●"), ACCENT, 800
        else:
            mark, col, weight = "○", muted, 400
        cells.append(f'<div style="flex:1 1 105px;border-top:4px solid {col if i <= now else border};padding:6px 6px 2px 0">'
                     f'<span style="color:{col};font-weight:800">{mark}</span> '
                     f'<span style="font-size:.85rem;font-weight:{weight}">{escape(n)}</span></div>')
    return f'<div style="display:flex;flex-wrap:wrap;gap:6px">{"".join(cells)}</div>'


def _report() -> None:
    with get_session() as s:
        opts = {x.id: f"#{x.id} · {x.machine_code} · {autosim.BINS[x.bin_key][0]} · {num(x.received_kg)} kg · "
                      f"{(x.completed_at or x.created_at):%d.%m.%Y}"
                for x in factory.list_shipments(s, ("tamamlandi", "isleniyor")) if x.outputs}
    if not opts:
        st.caption("Henüz işlenmiş sevkiyat yok.")
        return
    sid = st.selectbox("Sevkiyat", list(opts), format_func=opts.get)
    try:
        with get_session() as s:
            r = factory.report(s, sid)
            sh = factory.get(s, sid)
            by, reason, note = sh.decided_by_name, sh.reason, sh.note
    except ServiceError as e:
        st.error(str(e))
        return
    k = st.columns(4)
    k[0].metric("Fabrikaya giren", f"{num(r.received_kg)} kg", border=True)
    k[1].metric("Geri kazanılan", f"{num(r.recovered_kg)} kg", border=True)
    k[2].metric("Fire (ayırma + izabe)", f"{num(r.pre_loss_kg + r.end_loss_kg)} kg", border=True)
    k[3].metric("Tahmini değer", money(r.value), border=True, help="Geri kazanılan materyal × güncel alış fiyatı. Kâr değildir.")
    st.caption(f"Onaylayan: {by or '—'}. Gerekçe: {reason}" + (f" Not: {note}" if note else ""))

    left, right = st.columns([5, 4], gap="medium")
    with left:
        st.markdown("**Kütle dengesi (kg)**")
        parts = pd.DataFrame({"kg": [r.recovered_kg, r.pre_loss_kg, r.end_loss_kg, r.unknown_kg],
                              "pay": ["Geri kazanılan", "Ayırmada kaybolan", "İzabede kaybolan", "Bileşimi bilinmeyen"], "": ""})
        fig = px.bar(parts, x="kg", y="", color="pay", orientation="h", height=210, text=parts["kg"].map(lambda v: num(v)),
                     color_discrete_map={"Geri kazanılan": THEMES[current_theme()]["primaryColor"], "Ayırmada kaybolan": ACCENT,
                                         "İzabede kaybolan": "#8E5AA8", "Bileşimi bilinmeyen": "#8A9A90"})
        fig.update_layout(margin=dict(l=0, r=0, t=6, b=0), legend_title_text="", xaxis_title="",
                          legend=dict(orientation="h", y=-0.35, x=0))
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    with right:
        with st.container(border=True):
            st.markdown("**:material/smart_toy: Fabrika ajanının özeti**")
            key = f"fab_ozet_{sid}"
            if key not in st.session_state or st.session_state[key][0] != r.recovered_kg:
                with get_session() as s:
                    st.session_state[key] = (r.recovered_kg, agents.explain_shipment(s, sid, use_llm=gemini_on()).text)
            st.markdown(st.session_state[key][1])
    st.markdown("**Adım adım**")
    st.dataframe(pd.DataFrame([{"Adım": x["adim"], "Giren (kg)": num(x["giren_kg"]), "Çıkan ürün (kg)": num(x["urun_kg"]),
                                "Kayıp (kg)": num(x["kayip_kg"]), "Ne oluyor?": x["aciklama"]} for x in r.steps]),
                 hide_index=True, width="stretch")
    st.markdown("**Materyallere göre**")
    st.dataframe(pd.DataFrame([{
        "Materyal": m["materyal"], "Giren (g)": num(m["giren_g"]), "Geri kazanılan (g)": num(m["geri_kazanilan_g"]),
        "Ayırmada kayıp (g)": num(m["ayirmada_kayip_g"]), "İzabede kayıp (g)": num(m["izabede_kayip_g"]),
        "Oran": f"%{m['oran'] * 100:.0f}", f"Değer ({CUR})": num(m["deger"]) if m["deger"] else "—",
        "Oranın kaynağı": m["kaynak"]} for m in r.materials]), hide_index=True, width="stretch", height="content")
    st.caption(f"Tahmini değerin %{r.assumption_value_share * 100:.0f} kadarı, bir parçası proje varsayımı (VARSAYIM) olan oranlara "
               "dayanır. Kaynak kodlarının açılımı Materyal veritabanı sayfasındadır.")
