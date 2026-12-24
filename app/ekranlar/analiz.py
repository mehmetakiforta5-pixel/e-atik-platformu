"""Analiz paneli: ayrıntılı grafikler, veri kalitesi, eğilim."""


import pandas as pd
import plotly.express as px
import streamlit as st

from ewaste.ai import forecast
from ewaste.db import get_session
from ewaste.services import (
    stats,
)
from ewaste.units import format_grams
from ui import data_scope_picker, num, page_header, scope_user_id



def render() -> None:
    page_header("Analiz paneli", icon="monitoring")
    uid = scope_user_id()
    st.caption("Tüm sistem verileri" if uid is None else "Yalnızca sizin kayıtlarınız")
    data = data_scope_picker("analiz_kapsam")
    with get_session() as s:
        summ = stats.summary(s, uid, data)
        totals = stats.material_totals(s, uid, data)
        rdf = stats.records_df(s, uid, data)
        monthly = stats.monthly_weight(s, uid, data)
    if summ["simule_kayit_sayisi"]:
        st.warning(f"Aşağıdaki sayılar simüle veri içerir: {summ['kayit_sayisi']} kaydın {summ['simule_kayit_sayisi']} tanesi gerçek "
                   "atık değildir.", icon=":material/science:")

    if summ["kayit_sayisi"] == 0:
        st.info("Bu kapsamda henüz kayıt yok. Ana ekrandaki **Ekle** kutucuğundan ilk e-atığını ekleyebilirsin.")
        return

    c = st.columns(5)
    c[0].metric("Kayıt", summ["kayit_sayisi"], help="Toplam adet: %d" % summ["toplam_adet"])
    c[1].metric("Toplam ağırlık", f"{num(summ['toplam_agirlik_kg'])} kg",
                help=f"Tartılmış: {num(summ['tartilmis_agirlik_kg'])} kg. Ağırlığı bilinmeyen kayıt: "
                     f"{summ['agirligi_bilinmeyen_kayit']}")
    c[2].metric("Brüt materyal değeri", f"{num(summ['brut_deger'], 0)} TL",
                help="Teorik içerik × en güncel fiyat. Kâr değildir; maliyetler düşülmemiştir.")
    c[3].metric("Kritik hammadde", format_grams(summ["kritik_hammadde_g"]))
    c[4].metric("Tehlikeli madde", format_grams(summ["tehlikeli_madde_g"]),
                help="Doğru yönetildiğinde çevreye karışması önlenen tehlikeli madde miktarı (tahmin).")

    st.subheader("Veri kalitesi")
    q = st.columns(4)
    q[0].metric("Analiz edilen kayıt", f"%{summ['analiz_orani'] * 100:.0f}")
    q[1].metric("Tartılmış ağırlık", f"%{summ['tartilmis_agirlik_orani'] * 100:.0f}")
    q[2].metric("Onaylı kategori", f"%{summ['kategori_onay_orani'] * 100:.0f}")
    q[3].metric("Ölçüm satırı", f"%{summ['olcum_orani'] * 100:.0f}",
                help="Materyal satırlarının ne kadarı gerçek ölçüm (geri kalanı tahmin).")

    left, right = st.columns(2)
    with left:
        st.subheader("Kategorilere göre dağılım")
        cat = rdf.groupby("kategori").agg(kayit=("kayit_id", "count"), agirlik_kg=("agirlik_kg", "sum")).reset_index()
        metric = st.radio("Ölçüt", ["kayit", "agirlik_kg"], horizontal=True,
                          format_func=lambda x: "Kayıt sayısı" if x == "kayit" else "Ağırlık (kg)")
        st.plotly_chart(px.bar(cat.sort_values(metric), x=metric, y="kategori", orientation="h"),
                        width="stretch")
    with right:
        st.subheader("Materyal bazında tahmini miktar")
        if totals.empty:
            st.info("Analiz edilmiş kayıt yok.")
        else:
            long = totals.melt(id_vars="materyal", value_vars=["tahmin_g", "olcum_g"], var_name="tür",
                               value_name="gram")
            long["tür"] = long["tür"].map({"tahmin_g": "Tahmin", "olcum_g": "Ölçüm"})
            log = st.checkbox("Logaritmik eksen (altın gibi küçük miktarları görmek için)", value=True)
            fig = px.bar(long, x="gram", y="materyal", color="tür", orientation="h", log_x=log)
            st.plotly_chart(fig, width="stretch")

    if not totals.empty:
        st.subheader("Materyallere göre brüt değer")
        priced = totals.dropna(subset=["brut_deger"])
        if not priced.empty:
            st.plotly_chart(px.pie(priced, names="materyal", values="brut_deger", hole=0.4),
                            width="stretch")
        unpriced = totals[totals["brut_deger"].isna()]["materyal"].tolist()
        if unpriced:
            st.caption("Fiyatı tanımlı olmadığı için değere katılmayanlar: " + ", ".join(unpriced))

    st.subheader("Zamana göre atık miktarı ve eğilim tahmini")
    fc = forecast.forecast_monthly(monthly)
    hist = fc.history.assign(tür="Gerçekleşen")
    chart = pd.concat([hist, fc.forecast.assign(tür="Tahmin (doğrusal eğilim)")]) if fc.ok else hist
    if not chart.empty:
        st.plotly_chart(px.line(chart, x="ay", y="agirlik_kg", color="tür", markers=True),
                        width="stretch")
    (st.info if fc.ok else st.warning)(fc.message)
