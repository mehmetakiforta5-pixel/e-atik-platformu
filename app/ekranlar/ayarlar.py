"""Ayarlar: her kullanıcı kendi temasını seçer, şifresini değiştirir."""

import streamlit as st

from ewaste.db import get_session
from ewaste.services import ServiceError, assistant, auth
from ui import apply_theme, current_theme, go, is_admin, page_header, show_error

THEME_LABELS = {"acik": "Açık", "koyu": "Koyu"}


def render() -> None:
    page_header("Ayarlar", icon="settings")

    with st.container(border=True):
        st.markdown("**Görünüm**")
        st.caption("Seçimin hesabına kaydedilir; bir dahaki girişte de aynı temayla açılır.")
        choice = st.segmented_control("Tema", list(THEME_LABELS), format_func=THEME_LABELS.get,
                                      default=current_theme(), key="tema_secim")
        if choice and choice != current_theme():
            with get_session() as s:
                auth.set_theme(s, st.session_state.user_id, choice)
            apply_theme(choice)  # sayfayı yeni temayla yeniden çizer

    with st.container(border=True), st.form("sifre"):
        st.markdown("**Şifre değiştir**")
        old = st.text_input("Mevcut şifre", type="password")
        new = st.text_input("Yeni şifre (en az 8 karakter)", type="password")
        new2 = st.text_input("Yeni şifre (tekrar)", type="password")
        if st.form_submit_button("Şifreyi değiştir"):
            if new != new2:
                st.error("Yeni şifreler aynı değil.")
            else:
                try:
                    with get_session() as s:
                        auth.change_password(s, st.session_state.user_id, old, new)
                    st.success("Şifre değiştirildi.")
                except ServiceError as e:
                    show_error(e)

    with st.container(border=True):
        st.markdown("**Asistan**")
        if assistant.gemini_key():
            st.write(f"Gemini bağlı (model: `{assistant.GEMINI_MODEL}`). Serbest sorular da cevaplanır.")
        else:
            st.write("Yerleşik modda çalışıyor: sistem verisiyle ilgili sık soruları cevaplar. Serbest sorular "
                     "için bir Gemini API anahtarı tanımlanabilir (README › Asistan).")

    if is_admin() and st.button("Yönetim ekranına git", icon=":material/admin_panel_settings:"):
        go("yonetim")
