"""Ekle: cihaz, parça veya doğrudan materyal. Marka/model sorulmaz."""

import streamlit as st

from ewaste.ai import classifier
from ewaste.db import get_session
from ewaste.services import ServiceError, estimation, materials, records
from ewaste.units import SUPPORTED_UNITS, UnitError, format_grams
from ui import go, page_header, show_error

KINDS = {"Cihaz": "cihaz", "Parça": "parca", "Materyal": "materyal"}


def render() -> None:
    page_header("Ekle", "Ne eklediğini seç. Marka ve model gerekmez.", icon="add_circle")
    _last_result()
    st.session_state.setdefault("ekle_tur", "Cihaz")
    choice = st.segmented_control("Ne ekliyorsun?", list(KINDS), key="ekle_tur", label_visibility="collapsed")
    if choice is None:
        st.info("Yukarıdan bir tür seç: Cihaz, Parça veya Materyal.")
        return
    help_text = {
        "Cihaz": "Telefon, dizüstü bilgisayar, tablet, küçük ev aleti gibi bütün cihazlar.",
        "Parça": "Kablo, devre kartı, batarya, şarj aleti, sabit disk gibi parçalar.",
        "Materyal": "Ayrıştırılmış madenin kendisi: bakır, alüminyum, altın… Tahmin yapılmaz, girdiğin miktar kaydedilir.",
    }
    st.caption(help_text[choice])
    if KINDS[choice] == "materyal":
        _material_form()
    else:
        _item_form(KINDS[choice])


def _item_form(kind: str) -> None:
    with get_session() as s:
        cats = [c for c in records.list_categories(s) if c.kind == kind]
        all_cats = {c.code: (c.name_tr, c.kind) for c in records.list_categories(s)}
        names = {c.code: c.name_tr for c in cats}
        no_data = {c.code for c in cats if not c.profiles}  # oturum açıkken okunmalı

    name = st.text_input("Adı *", key="ekle_ad", placeholder="örn. eski iPhone 8, laptop şarj aleti, USB kablo")

    suggestion = None
    if name.strip():
        try:
            with get_session() as s:
                suggestion = classifier.classify(s, name)
        except ServiceError as e:
            show_error(e)
    confident = False
    if suggestion:
        best = suggestion.best
        best_kind = all_cats.get(best.category_code, ("", ""))[1]
        confident = suggestion.is_confident and best.category_code in names
        if suggestion.is_confident and best_kind != kind:
            other = "Parça" if best_kind == "parca" else "Cihaz"
            st.warning(f"Yapay zekâ bunun bir **{other.lower()}** olduğunu düşünüyor "
                       f"({best.category_name}, %{best.probability * 100:.0f}). Gerekirse üstten **{other}** seç.",
                       icon=":material/smart_toy:")
        else:
            probs = ", ".join(f"{p.category_name} %{p.probability * 100:.0f}" for p in suggestion.predictions)
            (st.success if confident else st.info)(f"{suggestion.message}  \nOlasılıklar: {probs}",
                                                   icon=":material/smart_toy:")

    codes = list(names)
    options = codes if confident else [""] + codes
    idx = codes.index(suggestion.best.category_code) if confident else 0
    with st.form("ekle_form"):
        category = st.selectbox("Kategori *", options, index=idx,
                                format_func=lambda c: names.get(c, "— Kategori seçin —"))
        c1, c2, c3 = st.columns([1, 2, 2], vertical_alignment="bottom")
        quantity = c1.number_input("Adet", min_value=1, value=1, step=1)
        weight = c2.number_input("Toplam ağırlık (kg, bilmiyorsan 0 bırak)", min_value=0.0, value=0.0,
                                 step=0.001, format="%.3f")
        measured = c3.checkbox("Terazide tartıldı (gerçek ölçüm)")
        notes = st.text_input("Not (isteğe bağlı)")
        submitted = st.form_submit_button("Kaydet ve analiz et", type="primary", icon=":material/save:")
    if category in no_data:
        st.caption(f":material/info: {names[category]} için kaynaklı bileşim verisi yok; kayıt yapılır ama "
                   "materyal tahmini üretilmez. Ölçüm girebilirsin.")
    if not submitted:
        return
    if not category:
        st.error("Lütfen bir kategori seçin.")
        return
    if measured and weight <= 0:
        st.error("'Tartıldı' işaretliyse ağırlığı da girmelisin.")
        return
    try:
        ai_used = confident and category == suggestion.best.category_code
        with get_session() as s:
            rec = records.create_record(
                s, name=name, category_code=category, user_id=st.session_state.user_id, quantity=int(quantity),
                weight_kg=weight if weight > 0 else None, weight_is_measured=measured and weight > 0, notes=notes,
                category_method="yapay_zeka_onayli" if ai_used else "kullanici",
            )
            rec.item_type = kind
            if suggestion is not None:
                records.confirm_category(s, rec.id, category, learn=True)
            res = estimation.estimate_record(s, rec.id)
            rec_id = rec.id
        _done(rec_id, res.warnings, f"{name} kaydedildi ve analiz edildi.")
    except (ServiceError, UnitError) as e:
        show_error(e)


def _material_form() -> None:
    with get_session() as s:
        mats = materials.list_materials(s)
    names = {m.code: m.name_tr for m in mats}
    with st.form("materyal_form"):
        c1, c2, c3 = st.columns([2, 1, 1], vertical_alignment="bottom")
        mat = c1.selectbox("Materyal *", list(names), format_func=names.get)
        qty = c2.number_input("Miktar *", min_value=0.0, step=1.0)
        unit = c3.selectbox("Birim", SUPPORTED_UNITS, index=SUPPORTED_UNITS.index("g"))
        measured = st.checkbox("Terazide tartıldı", value=True,
                               help="İşaretli değilse miktar 'beyan' olarak kaydedilir.")
        notes = st.text_input("Not (isteğe bağlı)", placeholder="örn. kablolardan ayrıştırıldı")
        submitted = st.form_submit_button("Kaydet", type="primary", icon=":material/save:")
    if not submitted:
        return
    try:
        with get_session() as s:
            rec = records.create_material_record(s, mat, qty, unit, user_id=st.session_state.user_id,
                                                 is_measured=measured, notes=notes)
            grams = rec.materials[0].quantity_g
            rec_id = rec.id
        _done(rec_id, [], f"{format_grams(grams)} {names[mat].lower()} kaydedildi.")
    except (ServiceError, UnitError) as e:
        show_error(e)


def _done(rec_id: int, warnings: list[str], text: str) -> None:
    """Sonucu kaydedip sayfayı yeniler; sonuç kutusu formun üstünde kalır (düğmeler çalışsın diye)."""
    st.session_state.selected_record = rec_id
    st.session_state.ekle_sonuc = {"id": rec_id, "text": text, "warnings": warnings}
    st.session_state.pop("ekle_ad", None)
    st.rerun()


def _last_result() -> None:
    res = st.session_state.get("ekle_sonuc")
    if not res:
        return
    with st.container(border=True):
        st.success(res["text"], icon=":material/check_circle:")
        for w in res["warnings"]:
            st.warning(w)
        c1, c2, _ = st.columns([1, 1, 2])
        if c1.button("Sonucu gör", icon=":material/arrow_forward:", type="primary", width="stretch"):
            st.session_state.pop("ekle_sonuc", None)
            go("kayitlar")
        if c2.button("Kapat", icon=":material/close:", width="stretch"):
            st.session_state.pop("ekle_sonuc", None)
            st.rerun()
