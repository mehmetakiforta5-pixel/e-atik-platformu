"""Yönetim: fiyatlar, oranlar, kategoriler, kullanıcılar, model, toplama noktası ayarları."""

from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

from ewaste.ai import classifier
from ewaste.db import get_session
from ewaste.services import (
    ServiceError,
    auth,
    materials,
    records,
)
from ui import CUR, page_header, show_error



def render() -> None:
    page_header("Yönetim", icon="admin_panel_settings")
    t_price, t_rate, t_machine, t_cat, t_users, t_ai = st.tabs([
        "Fiyatlar", "Geri kazanım oranları", "Toplama noktası", "Kategoriler", "Kullanıcılar", "Yapay zekâ modeli"])
    with get_session() as s:
        mats = materials.list_materials(s)
    names = {m.code: m.name_tr for m in mats}

    with t_price, st.form("price"):
        st.caption(f"Yeni fiyat eklenir, eski fiyatlar geçmiş olarak kalır. Para birimi: {CUR}/kg.")
        c = st.columns(3)
        mat = c[0].selectbox("Materyal", list(names), format_func=names.get)
        price = c[1].number_input(f"Fiyat ({CUR}/kg)", min_value=0.0, step=0.01, format="%.4f")
        pdate = c[2].date_input("Fiyat tarihi", date.today())
        src = st.text_input("Kaynak *", placeholder="örn. LME resmi kapanış, 12.12.2026")
        if st.form_submit_button("Fiyatı ekle"):
            try:
                with get_session() as s:
                    materials.add_price(s, mat, price, pdate, src)
                st.success("Fiyat eklendi.")
            except ServiceError as e:
                show_error(e)

    with t_rate, st.form("rate"):
        st.caption("Geri kazanım oranı, cihazdaki materyalin ne kadarının gerçekte geri kazanıldığıdır. "
                   "Boş bırakırsan data/recovery_rates.csv içindeki kaynaklı oranlar kullanılır (atığın türüne göre değişir). "
                   "Buraya yazdığın oran bütün türlerde onların yerine geçer.")
        c = st.columns(2)
        mat = c[0].selectbox("Materyal ", list(names), format_func=names.get)
        clear = c[1].checkbox("Oranı kaldır")
        rate = st.slider("Geri kazanım oranı (%)", 0, 100, 90)
        note = st.text_input("Kaynak / dayanak *", placeholder="örn. Yazar (yıl), tablo no, süreç türü")
        if st.form_submit_button("Kaydet"):
            try:
                with get_session() as s:
                    materials.set_recovery_rate(s, mat, None if clear else rate / 100, note)
                st.success("Kaydedildi. Mevcut kayıtlar 'Analizi yeniden çalıştır' ile güncellenir.")
            except ServiceError as e:
                show_error(e)

    with t_machine:
        _machine_settings()

    with t_cat:
        with get_session() as s:
            cats = records.list_categories(s)
            st.dataframe(pd.DataFrame([{"Kod": c.code, "Ad": c.name_tr, "Tür": c.kind,
                                        "Ortalama ağırlık (kg)": c.typical_weight_kg,
                                        "Ağırlık kaynağı": c.weight_source.code if c.weight_source else "—",
                                        "Makine kabul aralığı (kg)": f"{c.min_weight_kg}–{c.max_weight_kg}",
                                        "İnceleme sınırı (kg)": c.review_weight_kg, "Ödeme üst sınırı (TL)": c.max_payout_tl,
                                        "Bileşim profili": len(c.profiles)} for c in cats]),
                         width="stretch", hide_index=True)
        st.info("Yeni kategori veya bileşim profili eklemek için `data/categories.csv` ve "
                "`data/composition_profiles.csv` dosyalarına KAYNAĞIYLA birlikte satır ekleyip "
                "`python scripts/init_db.py` çalıştırın. Böylece her veri GitHub'da izlenebilir kalır.")

    with t_users:
        with get_session() as s:
            users = auth.list_users(s)
            st.dataframe(pd.DataFrame([{"id": u.id, "Kullanıcı": u.username, "Rol": u.role, "Aktif": u.is_active,
                                        "Oluşturma": u.created_at} for u in users]),
                         width="stretch", hide_index=True)
            umap = {u.id: u.username for u in users}
        with st.form("user_edit"):
            c = st.columns(3)
            uid = c[0].selectbox("Kullanıcı", list(umap), format_func=umap.get)
            role = c[1].selectbox("Rol", list(auth.ROLES))
            active = c[2].checkbox("Aktif", value=True)
            if st.form_submit_button("Güncelle"):
                try:
                    with get_session() as s:
                        auth.set_role(s, uid, role)
                        auth.set_active(s, uid, active)
                    st.rerun()
                except ServiceError as e:
                    show_error(e)

    with t_ai:
        info = classifier.model_info()
        st.write(f"Model eğitim zamanı: **{info['trained_at']}**, örnek sayısı: **{info['n_samples']}**"
                 if info else "Model eğitilmemiş.")
        c = st.columns(2)
        if c[0].button("Modeli yeniden eğit (kullanıcı onaylarıyla birlikte)"):
            with get_session() as s:
                r = classifier.train(s)
            st.success(f"Eğitildi: {r.n_samples} örnek ({r.n_user_confirmed} kullanıcı onaylı).")
        if c[1].button("Başarıyı ölç (çapraz doğrulama)"):
            with get_session() as s:
                ev = classifier.evaluate(s)
            k = st.columns(3)
            k[0].metric("Doğruluk", f"{ev.accuracy:.2f}")
            k[1].metric("Makro F1", f"{ev.macro_f1:.2f}")
            k[2].metric("Basit karşılaştırma modeli", f"{ev.baseline_accuracy:.2f}")
            st.warning(ev.warning)
            st.code(ev.report)
            cm = pd.DataFrame(ev.confusion, index=ev.labels, columns=ev.labels)
            st.plotly_chart(px.imshow(cm, text_auto=True, labels=dict(x="Tahmin", y="Gerçek")),
                            width="stretch")


def _machine_settings() -> None:
    from ewaste.services import settings as cfg

    st.caption("Bu değerler işletme VARSAYIMLARIDIR; toplama noktası simülasyonundaki kabul/red ve ödeme "
               "hesabını belirler.")
    with get_session() as s:
        values = cfg.all_values(s)
    with st.form("machine_settings"):
        new = {}
        for d in cfg.DEFS.values():
            step = 1.0 if d.key in ("saatlik_limit", "simule_yonetici") else 0.01
            new[d.key] = st.number_input(d.label, min_value=float(d.min), max_value=float(d.max),
                                         value=float(values[d.key]), step=step, help=d.help)
        if st.form_submit_button("Kaydet", type="primary"):
            try:
                with get_session() as s:
                    for k, v in new.items():
                        cfg.set_value(s, k, v)
                st.success("Ayarlar kaydedildi.")
            except ServiceError as e:
                show_error(e)
