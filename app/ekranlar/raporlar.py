"""Excel ve PDF raporları."""

from datetime import date

import streamlit as st

from ewaste.db import get_session
from ewaste.services import (
    export,
    stats,
)
from ui import data_scope_picker, page_header, scope_user_id



def render() -> None:
    page_header("Raporlar", icon="description")
    uid = scope_user_id()
    st.caption("Raporlarda tahmin ve ölçüm değerleri ayrı sütunlarda gösterilir.")
    data = data_scope_picker("rapor_kapsam", default="gercek")
    with get_session() as s:
        summ = stats.summary(s, uid, data)
        xlsx = export.excel_report(s, uid, data)
        pdf = export.pdf_report(s, uid, data)
    warn = export.simulation_note(summ)
    if warn:
        st.warning(warn + " Bu uyarı indirdiğin dosyalara da yazılır.", icon=":material/science:")
    elif not summ["kayit_sayisi"]:
        st.info("Bu kapsamda kayıt yok; rapor boş çıkar. Ana ekrandaki Ekle kutucuğundan kayıt ekleyebilirsin.")
    c = st.columns(2)
    suffix = {"gercek": "elle-girilen", "simule": "SIMULE", "hepsi": "tumu"}[data]
    c[0].download_button("Excel indir (.xlsx)", xlsx, f"e-atik-rapor-{suffix}-{date.today()}.xlsx",
                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    c[1].download_button("PDF indir", pdf, f"e-atik-rapor-{suffix}-{date.today()}.pdf", "application/pdf")
    with get_session() as s:
        st.subheader("Materyal toplamları")
        st.dataframe(stats.material_totals(s, uid, data), width="stretch", hide_index=True)
