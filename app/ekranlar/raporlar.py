"""Excel ve PDF raporları."""

from datetime import date

import streamlit as st

from ewaste.db import get_session
from ewaste.services import (
    export,
    stats,
)
from ui import page_header, scope_user_id



def render() -> None:
    page_header("Raporlar", icon="description")
    uid = scope_user_id()
    st.caption("Raporlarda tahmin ve ölçüm değerleri ayrı sütunlarda gösterilir.")
    c = st.columns(2)
    with get_session() as s:
        xlsx = export.excel_report(s, uid)
        pdf = export.pdf_report(s, uid)
    c[0].download_button("Excel indir (.xlsx)", xlsx, f"e-atik-rapor-{date.today()}.xlsx",
                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    c[1].download_button("PDF indir", pdf, f"e-atik-rapor-{date.today()}.pdf", "application/pdf")
    with get_session() as s:
        st.subheader("Materyal toplamları")
        st.dataframe(stats.material_totals(s, uid), width="stretch", hide_index=True)
