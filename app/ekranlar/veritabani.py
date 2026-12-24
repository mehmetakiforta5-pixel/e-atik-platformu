"""Materyal, kategori ve kaynak veritabanı."""


import pandas as pd
import streamlit as st
from sqlalchemy import select

from ewaste.db import get_session
from ewaste.models import Source
from ewaste.services import (
    materials,
    records,
    recovery,
)
from ui import CUR, page_header



def render() -> None:
    page_header("Materyal veritabanı", icon="database")
    with get_session() as s:
        rows = []
        for m in materials.list_materials(s):
            p = materials.latest_price(s, m)
            rows.append({
                "Materyal": m.name_tr, "Sembol": m.symbol, "Tehlikeli": m.is_hazardous,
                "AB kritik hammadde": m.is_critical_raw_material, "Kullanıldığı yerler": m.used_in,
                "Geri kazanım yöntemi": m.recovery_method,
                "Geri kazanım oranı": f"%{m.recovery_rate * 100:.0f}" if m.recovery_rate is not None else "rotaya göre (aşağıda)",
                f"Fiyat ({CUR}/kg)": p.price_per_kg if p else None,
                "Fiyat tarihi": p.price_date if p else None,
                "Çevresel not": m.environmental_note,
            })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

        st.subheader("Kategoriler ve bileşim verisi durumu")
        st.dataframe(pd.DataFrame([{
            "Kategori": c.name_tr, "Tür": "Parça" if c.kind == "parca" else "Cihaz",
            "Ortalama ağırlık (kg)": c.typical_weight_kg,
            "Ağırlık kaynağı": c.weight_source.short_name if c.weight_source else "—",
            "Kaynaklı bileşim verisi": f"{len(c.profiles)} materyal" if c.profiles else "YOK",
        } for c in records.list_categories(s)]), width="stretch", hide_index=True)

        st.subheader("Geri kazanım oranları (rotaya göre)")
        st.caption("Toplam oran = ön işleme × son işlem. VARSAYIM içeren satırlar kaynaklı ölçüm değildir.")
        names = {m.code: m.name_tr for m in materials.list_materials(s)}
        st.dataframe(pd.DataFrame([{
            "Rota": recovery.ROUTES[route], "Materyal": names.get(code, code), "Ön işleme": f"%{x.pre * 100:.1f}",
            "Son işlem": f"%{x.end * 100:.0f}", "Toplam": f"%{x.total * 100:.1f}", "Kaynak": x.source,
        } for (route, code), x in recovery.table().items()]), width="stretch", hide_index=True)

        st.subheader("Kaynaklar")
        for src in s.scalars(select(Source).order_by(Source.code)):
            st.markdown(f"**[{src.code}] {src.short_name}** — {src.citation}"
                        + (f"  \n{src.link}" if src.link else "")
                        + (f"  \n_Not: {src.note}_" if src.note else ""))
