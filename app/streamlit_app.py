"""Web arayüzü (Streamlit).

Çalıştırma (proje klasöründe):
    streamlit run app/streamlit_app.py

Arayüz yalnızca ewaste/ paketindeki servis fonksiyonlarını çağırır; hiçbir hesaplama burada yapılmaz.
"""

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import plotly.express as px  # noqa: E402
import streamlit as st  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from ewaste import config  # noqa: E402
from ewaste.ai import classifier, forecast  # noqa: E402
from ewaste.db import get_session, init_db  # noqa: E402
from ewaste.models import RECORD_STATUSES, Material, Source  # noqa: E402
from ewaste.seed import seed_all  # noqa: E402
from ewaste.services import (  # noqa: E402
    ServiceError,
    auth,
    estimation,
    export,
    materials,
    recommendations,
    records,
    stats,
    transactions,
    valuation,
)
from ewaste.units import SUPPORTED_UNITS, UnitError, format_grams  # noqa: E402

st.set_page_config(page_title="E-Atık Geri Kazanım Analizi", page_icon="♻️", layout="wide")
CUR = config.CURRENCY


# ------------------------------------------------------------------ kurulum
@st.cache_resource
def ensure_ready() -> bool:
    """İlk çalıştırmada tabloları kurar, kaynaklı verileri yükler ve modeli eğitir."""
    init_db()
    with get_session() as s:
        if not s.scalar(select(func.count()).select_from(Material)):
            seed_all(s)
    if classifier.model_info() is None:
        with get_session() as s:
            classifier.train(s)
    return True


ensure_ready()


def money(x) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{num(x)} {CUR}"


def num(x, digits=2) -> str:
    """Türkçe sayı biçimi: 1234.5 -> '1.234,50'."""
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{x:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def show_error(e: Exception) -> None:
    st.error(f"⚠️ {e}")


# ------------------------------------------------------------------ oturum
def login_page() -> None:
    st.title("♻️ E-Atık Geri Kazanım Analiz Platformu")
    with get_session() as s:
        n_users = auth.user_count(s)

    if n_users == 0:
        st.info("Sistemde henüz kullanıcı yok. İlk **yönetici** hesabını oluşturun.")
        with st.form("first_admin"):
            u = st.text_input("Kullanıcı adı")
            p = st.text_input("Şifre (en az 8 karakter)", type="password")
            if st.form_submit_button("Yönetici hesabını oluştur"):
                try:
                    with get_session() as s:
                        user = auth.create_user(s, u, p, role="admin")
                        _set_user(user)
                    st.rerun()
                except ServiceError as e:
                    show_error(e)
        return

    tab_login, tab_register = st.tabs(["Giriş yap", "Kayıt ol"])
    with tab_login, st.form("login"):
        u = st.text_input("Kullanıcı adı")
        p = st.text_input("Şifre", type="password")
        if st.form_submit_button("Giriş"):
            with get_session() as s:
                user = auth.authenticate(s, u, p)
            if user:
                _set_user(user)
                st.rerun()
            else:
                st.error("Kullanıcı adı veya şifre hatalı.")
    with tab_register, st.form("register"):
        u = st.text_input("Kullanıcı adı ", key="reg_u")
        p = st.text_input("Şifre (en az 8 karakter)", type="password", key="reg_p")
        if st.form_submit_button("Kayıt ol"):
            try:
                with get_session() as s:
                    user = auth.create_user(s, u, p, role="user")
                    _set_user(user)
                st.rerun()
            except ServiceError as e:
                show_error(e)


def _set_user(user) -> None:
    st.session_state.user_id = user.id
    st.session_state.username = user.username
    st.session_state.role = user.role


def is_admin() -> bool:
    return st.session_state.get("role") == "admin"


def scope_user_id() -> int | None:
    """Yönetici tüm kayıtları, kullanıcı yalnızca kendi kayıtlarını görür."""
    return None if is_admin() else st.session_state.user_id


# ------------------------------------------------------------------ sayfalar
def page_dashboard() -> None:
    st.header("📊 Analiz paneli")
    uid = scope_user_id()
    st.caption("Tüm sistem verileri" if uid is None else "Yalnızca sizin kayıtlarınız")
    with get_session() as s:
        summ = stats.summary(s, uid)
        totals = stats.material_totals(s, uid)
        rdf = stats.records_df(s, uid)
        monthly = stats.monthly_weight(s, uid)

    if summ["kayit_sayisi"] == 0:
        st.info("Henüz kayıt yok. **Yeni kayıt** sayfasından ilk e-atığınızı ekleyin.")
        return

    c = st.columns(5)
    c[0].metric("Kayıt", summ["kayit_sayisi"], help="Toplam adet: %d" % summ["toplam_adet"])
    c[1].metric("Toplam ağırlık", f"{num(summ['toplam_agirlik_kg'])} kg",
                help=f"Tartılmış: {num(summ['tartilmis_agirlik_kg'])} kg. Ağırlığı bilinmeyen kayıt: "
                     f"{summ['agirligi_bilinmeyen_kayit']}")
    c[2].metric("Brüt materyal değeri", money(summ["brut_deger"]),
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


def page_new_record() -> None:
    st.header("➕ Yeni e-atık kaydı")
    with get_session() as s:
        cats = records.list_categories(s)
    cat_names = {c.code: c.name_tr for c in cats}

    name = st.text_input("Atığın adı *", placeholder="örn. Samsung Galaxy A52, laptop şarj aleti")

    suggestion = None
    if name.strip():
        try:
            with get_session() as s:
                suggestion = classifier.classify(s, name)
        except ServiceError as e:
            show_error(e)
    if suggestion:
        probs = ", ".join(f"{p.category_name} %{p.probability * 100:.0f}" for p in suggestion.predictions)
        (st.success if suggestion.is_confident else st.warning)(f"🤖 {suggestion.message}  \nOlasılıklar: {probs}")

    codes = list(cat_names)
    confident = suggestion is not None and suggestion.is_confident
    # Model emin değilse kategori BOŞ başlar: kullanıcı bilinçli seçim yapmalı
    # (aksi halde listedeki ilk kategori yanlışlıkla kaydedilip modele yanlış öğretilebilir)
    options = codes if confident else [""] + codes
    default_idx = codes.index(suggestion.best.category_code) if confident else 0
    with st.form("new_record"):
        category = st.selectbox("Kategori *", options, index=default_idx,
                                format_func=lambda c: cat_names.get(c, "— Kategori seçin —"))
        c1, c2, c3 = st.columns(3)
        brand = c1.text_input("Marka")
        model = c2.text_input("Model")
        quantity = c3.number_input("Adet", min_value=1, value=1, step=1)
        c4, c5 = st.columns(2)
        weight_known = c4.checkbox("Ağırlığı biliyorum")
        weight = c4.number_input("Toplam ağırlık (kg)", min_value=0.0, value=0.0, step=0.001, format="%.3f")
        measured = c5.checkbox("Terazide tartıldı (gerçek ölçüm)")
        notes = st.text_area("Notlar")
        st.caption("Ağırlık girilmezse kategori ortalaması kullanılır ve sonuç **tahmin** olarak işaretlenir.")
        submitted = st.form_submit_button("Kaydet ve analiz et")

    if submitted:
        if not category:
            st.error("⚠️ Lütfen bir kategori seçin.")
            return
        if weight_known and weight <= 0:
            st.error("⚠️ 'Ağırlığı biliyorum' işaretli ama ağırlık 0. Ağırlığı girin veya işareti kaldırın.")
            return
        if measured and not weight_known:
            st.error("⚠️ 'Tartıldı' işaretlemek için önce 'Ağırlığı biliyorum' kutusunu işaretleyip ağırlığı girin.")
            return
        try:
            ai_used = confident and category == suggestion.best.category_code
            with get_session() as s:
                rec = records.create_record(
                    s, name=name, category_code=category, user_id=st.session_state.user_id, brand=brand,
                    model=model, quantity=int(quantity),
                    weight_kg=weight if weight_known else None,
                    weight_is_measured=measured and weight_known, notes=notes,
                    category_method="yapay_zeka_onayli" if ai_used else "kullanici",
                )
                if suggestion is not None:
                    # Kullanıcının bilinçli seçtiği kategori, modelin öğrenmesi için geri bildirimdir
                    records.confirm_category(s, rec.id, category, learn=True)
                res = estimation.estimate_record(s, rec.id)
                rec_id = rec.id
            st.success(f"Kayıt oluşturuldu (#{rec_id}).")
            for w in res.warnings:
                st.warning(w)
            st.session_state.selected_record = rec_id
            st.info("Ayrıntılar için **Kayıtlar** sayfasına gidin.")
        except (ServiceError, UnitError) as e:
            show_error(e)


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


def page_records() -> None:
    st.header("📁 Kayıtlar")
    uid = scope_user_id()
    with get_session() as s:
        recs = records.list_records(s, uid)
        options = {r.id: f"#{r.id} · {r.name} ({r.category.name_tr if r.category else 'kategori yok'})" for r in recs}
        rdf = stats.records_df(s, uid)
    if not recs:
        st.info("Kayıt yok.")
        return
    view = rdf.assign(
        kategori_yontemi=rdf["kategori_yontemi"].map(
            {"kullanici": "Kullanıcı", "yapay_zeka": "Yapay zekâ (onaysız)", "yapay_zeka_onayli": "Yapay zekâ (onaylı)"}),
        kayit_tarihi=pd.to_datetime(rdf["kayit_tarihi"]).dt.strftime("%d.%m.%Y"),
    ).fillna({"marka": "", "model": ""}).rename(columns={
        "kayit_id": "No", "ad": "Ad", "kategori": "Kategori", "kategori_yontemi": "Kategori yöntemi",
        "marka": "Marka", "model": "Model", "adet": "Adet", "agirlik_kg": "Ağırlık (kg)",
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
        icon = {"yuksek": "🔴", "orta": "🟠", "bilgi": "🔵"}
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
        if st.button("🗑️ Bu kaydı sil", type="secondary"):
            try:
                with get_session() as s:
                    records.delete_record(s, record_id, st.session_state.user_id, is_admin())
                st.session_state.pop("selected_record", None)
                st.rerun()
            except ServiceError as e:
                show_error(e)


def page_calculator() -> None:
    st.header("🧮 Ekonomik değer hesaplayıcı")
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


def page_transactions() -> None:
    st.header("⚖️ Materyal hareketleri")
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


def page_reports() -> None:
    st.header("📄 Raporlar")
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


def page_material_db() -> None:
    st.header("🧪 Materyal ve kaynak veritabanı")
    with get_session() as s:
        rows = []
        for m in materials.list_materials(s):
            p = materials.latest_price(s, m)
            rows.append({
                "Materyal": m.name_tr, "Sembol": m.symbol, "Tehlikeli": m.is_hazardous,
                "AB kritik hammadde": m.is_critical_raw_material, "Kullanıldığı yerler": m.used_in,
                "Geri kazanım yöntemi": m.recovery_method,
                "Geri kazanım oranı": f"%{m.recovery_rate * 100:.0f}" if m.recovery_rate is not None else "tanımsız",
                f"Fiyat ({CUR}/kg)": p.price_per_kg if p else None,
                "Fiyat tarihi": p.price_date if p else None,
                "Çevresel not": m.environmental_note,
            })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

        st.subheader("Kategoriler ve bileşim verisi durumu")
        st.dataframe(pd.DataFrame([{
            "Kategori": c.name_tr, "Ortalama ağırlık (kg)": c.typical_weight_kg,
            "Ağırlık kaynağı": c.weight_source.short_name if c.weight_source else "—",
            "Kaynaklı bileşim verisi": f"{len(c.profiles)} materyal" if c.profiles else "YOK",
        } for c in records.list_categories(s)]), width="stretch", hide_index=True)

        st.subheader("Kaynaklar")
        for src in s.scalars(select(Source).order_by(Source.code)):
            st.markdown(f"**[{src.code}] {src.short_name}** — {src.citation}"
                        + (f"  \n🔗 {src.link}" if src.link else "")
                        + (f"  \n_Not: {src.note}_" if src.note else ""))


def page_admin() -> None:
    st.header("🛠️ Yönetim")
    t_price, t_rate, t_cat, t_users, t_ai = st.tabs(["Fiyatlar", "Geri kazanım oranları", "Kategoriler",
                                                     "Kullanıcılar", "Yapay zekâ modeli"])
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
                   "Kaynaklı bir değer bulana kadar boş bırakın; sistem bu durumda teorik içerik gösterir.")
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

    with t_cat:
        with get_session() as s:
            cats = records.list_categories(s)
            st.dataframe(pd.DataFrame([{"Kod": c.code, "Ad": c.name_tr, "Ortalama ağırlık (kg)": c.typical_weight_kg,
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


# ------------------------------------------------------------------ ana akış
if "user_id" not in st.session_state:
    login_page()
    st.stop()

pages = {
    "Panel": page_dashboard,
    "Yeni kayıt": page_new_record,
    "Kayıtlar": page_records,
    "Değer hesaplayıcı": page_calculator,
    "Materyal hareketleri": page_transactions,
    "Raporlar": page_reports,
    "Materyal veritabanı": page_material_db,
}
if is_admin():
    pages["Yönetim"] = page_admin

with st.sidebar:
    st.markdown(f"### ♻️ E-Atık Platformu\n👤 **{st.session_state.username}** ({'yönetici' if is_admin() else 'kullanıcı'})")
    choice = st.radio("Sayfa", list(pages), label_visibility="collapsed")
    if st.button("Çıkış yap"):
        for k in ("user_id", "username", "role", "selected_record"):
            st.session_state.pop(k, None)
        st.rerun()
    st.caption("Tahminler literatür ortalamalarına dayanır. Ölçüm ve tahmin her ekranda ayrı gösterilir.")

pages[choice]()
