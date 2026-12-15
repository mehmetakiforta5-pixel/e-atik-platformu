"""Kayıtlar: liste, analiz, değer, öneriler, düzenleme."""


import pandas as pd
import streamlit as st

from ewaste.db import get_session
from ewaste.models import RECORD_STATUSES
from ewaste.services import (
    ServiceError,
    estimation,
    materials,
    recommendations,
    records,
    stats,
    valuation,
)
from ewaste.units import SUPPORTED_UNITS, UnitError, format_grams
from ui import CUR, is_admin, money, num, page_header, scope_user_id, show_error



def _estimation_table(res) -> pd.DataFrame:
    return pd.DataFrame([{
        "Materyal": i.material_name,
        "Tür": "Ölçüm" if i.value_type == "olcum" else "Tahmin",
        "Miktar": format_grams(i.quantity_g),
        "Alt sınır": format_grams(i.min_g),
        "Üst sınır": format_grams(i.max_g),
        "Geri kazanılabilir": format_grams(i.recoverable_g) if i.recoverable_g is not None else "oran tanımsız",
        "Güven": i.confidence_level,
        "Kaynak": i.source,
        "Not": i.note,
    } for i in res.items])


def render() -> None:
    page_header("Kayıtlar", "Bir kayıt seç: materyal analizi, değer, öneriler ve düzenleme.", icon="list_alt")
    uid = scope_user_id()
    with get_session() as s:
        recs = records.list_records(s, uid)
        options = {r.id: f"#{r.id} · {r.name} ({r.category.name_tr if r.category else 'saf materyal'})" for r in recs}
        rdf = stats.records_df(s, uid)
    if not recs:
        st.info("Henüz kayıt yok. Ana ekrandaki **Ekle** kutucuğundan ilk atığını ekleyebilirsin.")
        return
    view = rdf.assign(
        kategori_yontemi=rdf["kategori_yontemi"].map(
            {"kullanici": "Kullanıcı", "yapay_zeka": "Yapay zekâ (onaysız)", "yapay_zeka_onayli": "Yapay zekâ (onaylı)"}),
        kayit_tarihi=pd.to_datetime(rdf["kayit_tarihi"]).dt.strftime("%d.%m.%Y"),
    ).drop(columns=["marka", "model"]).rename(columns={
        "kayit_id": "No", "ad": "Ad", "tur": "Tür", "kaynak": "Kaynak", "kategori": "Kategori",
        "kategori_yontemi": "Kategori yöntemi", "adet": "Adet", "agirlik_kg": "Ağırlık (kg)",
        "agirlik_kaynagi": "Ağırlık kaynağı", "durum": "Durum", "kullanici": "Kullanıcı", "kayit_tarihi": "Tarih",
    })
    st.dataframe(view, width="stretch", hide_index=True)

    ids = list(options)
    sel = st.session_state.get("selected_record")
    idx = ids.index(sel) if sel in ids else 0
    record_id = st.selectbox("Ayrıntısını görmek istediğiniz kayıt", ids, index=idx, format_func=options.get)
    st.session_state.selected_record = record_id

    with get_session() as s:
        rec = records.get_record(s, record_id, st.session_state.user_id, is_admin())
        res = estimation.estimate_record(s, record_id, save=False)
        recs_list = recommendations.recommend(rec)
        cats = records.list_categories(s)
        mats = materials.list_materials(s)
        rec_view = {
            "name": rec.name, "category_code": rec.category.code if rec.category else None,
            "category_method": rec.category_method, "weight": rec.weight_kg,
            "measured": rec.weight_is_measured, "status": rec.status, "quantity": rec.quantity,
        }

    st.subheader(rec_view["name"])
    m = st.columns(4)
    m[0].metric("Adet", rec_view["quantity"])
    m[1].metric("Ağırlık", f"{num(res.weight_kg, 3)} kg" if res.weight_kg else "bilinmiyor",
                help=stats.WEIGHT_BASIS_TR[res.weight_basis])
    m[2].metric("Ağırlık kaynağı", stats.WEIGHT_BASIS_TR[res.weight_basis])
    m[3].metric("Durum", RECORD_STATUSES.get(rec_view["status"], rec_view["status"]))

    tab_an, tab_val, tab_rec, tab_edit = st.tabs(["Materyal analizi", "Ekonomik değer", "Öneriler", "Düzenle / ölçüm ekle"])

    with tab_an:
        st.caption(res.explanation)
        for w in res.warnings:
            st.warning(w)
        if res.items:
            st.dataframe(_estimation_table(res), width="stretch", hide_index=True)
            st.caption("Güven düzeyi sezgisel bir skordur: kaynak türü × ağırlık bilgisinin niteliği × "
                       "kategori güveni. Ölçüm satırları tahmin değildir.")
        if st.button("Analizi yeniden çalıştır ve kaydet"):
            with get_session() as s:
                estimation.estimate_record(s, record_id, save=True)
            st.rerun()

    with tab_val:
        basis = st.radio("Hesap temeli", ["icerik", "geri_kazanilabilir"], horizontal=True,
                         format_func=lambda b: "Cihazdaki teorik içerik" if b == "icerik"
                         else "Geri kazanılabilir miktar (oran tanımlı materyaller)")
        st.markdown("**Maliyetler** (isteğe bağlı) — brüt değerden düşülür")
        cc = st.columns(4)
        costs = {
            "toplama": cc[0].number_input(f"Toplama ({CUR})", 0.0, step=0.1),
            "tasima": cc[1].number_input(f"Taşıma ({CUR})", 0.0, step=0.1),
            "islem": cc[2].number_input(f"İşleme ({CUR})", 0.0, step=0.1),
            "enerji": cc[3].number_input(f"Enerji ({CUR})", 0.0, step=0.1),
        }
        with get_session() as s:
            v = valuation.value_record(s, records.get_record(s, record_id), basis=basis, costs=costs)
        k = st.columns(3)
        rng = f"{money(v.gross_min)} – {money(v.gross_max)}" if v.gross_min is not None else None
        k[0].metric("Brüt değer", money(v.gross_value), help=f"Aralık: {rng}" if rng else None)
        k[1].metric("Toplam maliyet", money(v.total_cost))
        k[2].metric("Net (brüt − maliyet)", money(v.net_value))
        if rng:
            st.caption(f"Belirsizlik aralığı (kaynak aralığı olan materyaller için): {rng}")
        if v.lines:
            st.dataframe(pd.DataFrame([{
                "Materyal": ln.material_name, "Miktar": format_grams(ln.quantity_g),
                f"Fiyat ({CUR}/kg)": ln.price_per_kg, "Fiyat tarihi": ln.price_date,
                f"Değer ({CUR})": ln.value, "Uyarı": ln.warning,
            } for ln in v.lines]), width="stretch", hide_index=True)
        for w in v.warnings:
            st.warning(w)

    with tab_rec:
        icon = {"yuksek": ":material/error:", "orta": ":material/warning:", "bilgi": ":material/info:"}
        if not recs_list:
            st.caption("Bu kayıt için öneri yok.")
        for r in recs_list:
            st.markdown(f"{icon[r.priority]} **{r.title}**  \n{r.reason}")

    with tab_edit:
        cat_names = {c.code: c.name_tr for c in cats}
        codes = list(cat_names)
        with st.form("edit_cat"):
            st.markdown("**Kategoriyi onayla / düzelt** (yapay zekâ bu bilgiden öğrenir)")
            cur = rec_view["category_code"]
            new_cat = st.selectbox("Kategori", codes, index=codes.index(cur) if cur in codes else 0,
                                   format_func=cat_names.get)
            if st.form_submit_button("Kategoriyi kaydet"):
                with get_session() as s:
                    records.confirm_category(s, record_id, new_cat)
                    estimation.estimate_record(s, record_id)
                st.rerun()
        with st.form("edit_weight"):
            st.markdown("**Ağırlık**")
            w = st.number_input("Toplam ağırlık (kg)", min_value=0.0, value=float(rec_view["weight"] or 0.0),
                                step=0.001, format="%.3f")
            meas = st.checkbox("Terazide tartıldı", value=rec_view["measured"])
            if st.form_submit_button("Ağırlığı kaydet ve yeniden analiz et"):
                try:
                    with get_session() as s:
                        records.update_weight(s, record_id, w if w > 0 else None, meas)
                        estimation.estimate_record(s, record_id)
                    st.rerun()
                except ServiceError as e:
                    show_error(e)
        with st.form("add_measure"):
            st.markdown("**Gerçek ölçüm ekle** (ölçüm, aynı materyalin tahmininin yerini alır)")
            mc = st.columns(3)
            mat_code = mc[0].selectbox("Materyal", [x.code for x in mats],
                                       format_func=lambda c: next(x.name_tr for x in mats if x.code == c))
            qty = mc[1].number_input("Miktar", min_value=0.0, step=0.01)
            unit = mc[2].selectbox("Birim", SUPPORTED_UNITS, index=SUPPORTED_UNITS.index("g"))
            method = st.text_input("Ölçüm yöntemi / kaynağı *", placeholder="örn. hassas terazi, XRF analizi, laboratuvar raporu")
            if st.form_submit_button("Ölçümü kaydet"):
                try:
                    with get_session() as s:
                        records.add_measurement(s, record_id, mat_code, qty, unit, method)
                        estimation.estimate_record(s, record_id)
                    st.rerun()
                except (ServiceError, UnitError) as e:
                    show_error(e)
        with st.form("status"):
            status = st.selectbox("Geri dönüşüm durumu", list(RECORD_STATUSES),
                                  index=list(RECORD_STATUSES).index(rec_view["status"]),
                                  format_func=RECORD_STATUSES.get)
            if st.form_submit_button("Durumu güncelle"):
                with get_session() as s:
                    records.set_status(s, record_id, status)
                st.rerun()
        if st.button("Bu kaydı sil", icon=":material/delete:", type="secondary"):
            try:
                with get_session() as s:
                    records.delete_record(s, record_id, st.session_state.user_id, is_admin())
                st.session_state.pop("selected_record", None)
                st.rerun()
            except ServiceError as e:
                show_error(e)
