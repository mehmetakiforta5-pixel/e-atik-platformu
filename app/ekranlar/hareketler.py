"""Materyal hareketleri (2. projenin kullanacağı altyapı)."""

from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from ewaste.db import get_session
from ewaste.services import (
    ServiceError,
    materials,
    stats,
    transactions,
)
from ewaste.units import SUPPORTED_UNITS, UnitError, format_grams
from ui import page_header, scope_user_id, show_error



def render() -> None:
    page_header("Materyal hareketleri", icon="swap_vert")
    st.caption("Ayrıştırılmış materyallerin giriş/çıkış kaydı. İleride doğal dil sistemi "
               "(\"100 gram bakır girişi yap\") aynı altyapıyı kullanacak.")
    with get_session() as s:
        mats = materials.list_materials(s)
    names = {m.code: m.name_tr for m in mats}

    with st.form("tx"):
        c = st.columns(4)
        mat = c[0].selectbox("Materyal", list(names), format_func=names.get)
        qty = c[1].number_input("Miktar", min_value=0.0, step=1.0)
        unit = c[2].selectbox("Birim", SUPPORTED_UNITS, index=SUPPORTED_UNITS.index("g"))
        direction = c[3].selectbox("Yön", ["giris", "cikis"], format_func=lambda d: "Giriş" if d == "giris" else "Çıkış")
        vt = st.radio("Değer türü", ["olcum", "tahmin"], horizontal=True,
                      format_func=lambda x: "Ölçüm (tartıldı)" if x == "olcum" else "Tahmin")
        note = st.text_input("Not")
        if st.form_submit_button("Kaydet"):
            try:
                with get_session() as s:
                    tx = transactions.add_transaction(s, mat, qty, unit, direction=direction, channel="web",
                                                      value_type=vt, user_id=st.session_state.user_id, note=note)
                    st.success(f"Kaydedildi: {format_grams(tx.quantity_g)} {names[mat]}")
            except (ServiceError, UnitError) as e:
                show_error(e)

    st.subheader("Özet ve karşılaştırma (tüm sistem)")
    c = st.columns(3)
    start = c[0].date_input("Başlangıç", date.today() - timedelta(days=30))
    end = c[1].date_input("Bitiş", date.today())
    chosen = c[2].multiselect("Materyaller", list(names), default=["copper", "aluminium"], format_func=names.get)
    if len(chosen) >= 1:
        with get_session() as s:
            sums = [transactions.summarize(s, m, start, end) for m in chosen]
        df = pd.DataFrame([{"Materyal": x.material_name, "Giriş (g)": x.total_in_g, "Çıkış (g)": x.total_out_g,
                            "Net (g)": x.net_g, "İşlem sayısı": x.count} for x in sums])
        st.dataframe(df, width="stretch", hide_index=True)
        if len(chosen) >= 2:
            st.plotly_chart(px.bar(df, x="Materyal", y="Net (g)"), width="stretch")
    with get_session() as s:
        st.dataframe(stats.transactions_df(s, scope_user_id()), width="stretch", hide_index=True)
