"""Ekonomik değer hesaplayıcı."""


import pandas as pd
import streamlit as st

from ewaste.db import get_session
from ewaste.services import (
    ServiceError,
    materials,
    valuation,
)
from ewaste.units import SUPPORTED_UNITS, UnitError, format_grams
from ui import CUR, money, page_header, show_error



def render() -> None:
    page_header("Değer hesaplayıcı", icon="calculate")
    st.caption("Örn. 100 g bakır + 20 g alüminyum + 5 g demir. Değer = miktar × en güncel birim fiyat.")
    with get_session() as s:
        mats = materials.list_materials(s)
    names = {m.code: m.name_tr for m in mats}
    default = pd.DataFrame({"materyal": ["copper", "aluminium", "iron"], "miktar": [100.0, 20.0, 5.0],
                            "birim": ["g", "g", "g"]})
    table = st.data_editor(
        default, num_rows="dynamic", width="stretch",
        column_config={
            "materyal": st.column_config.SelectboxColumn("Materyal", options=list(names), required=True),
            "miktar": st.column_config.NumberColumn("Miktar", min_value=0.0, required=True),
            "birim": st.column_config.SelectboxColumn("Birim", options=SUPPORTED_UNITS, required=True),
        },
    )
    st.caption("Materyal kodları: " + ", ".join(f"{k} = {v}" for k, v in names.items()))
    cost = st.number_input(f"Toplam maliyet ({CUR}, isteğe bağlı)", 0.0, step=0.1)
    if st.button("Hesapla", type="primary"):
        items = [{"material": r.materyal, "quantity": r.miktar, "unit": r.birim}
                 for r in table.dropna().itertuples()]
        try:
            with get_session() as s:
                v = valuation.calculate_value(s, items, {"toplam": cost} if cost else None)
            c = st.columns(3)
            c[0].metric("Brüt değer", money(v.gross_value))
            c[1].metric("Maliyet", money(v.total_cost))
            c[2].metric("Net", money(v.net_value))
            st.dataframe(pd.DataFrame([{
                "Materyal": ln.material_name, "Miktar": format_grams(ln.quantity_g),
                f"Fiyat ({CUR}/kg)": ln.price_per_kg, "Fiyat tarihi": ln.price_date,
                "Fiyat kaynağı": ln.price_source, f"Değer ({CUR})": ln.value, "Uyarı": ln.warning,
            } for ln in v.lines]), width="stretch", hide_index=True)
            for w in v.warnings:
                st.warning(w)
        except (ServiceError, UnitError) as e:
            show_error(e)
