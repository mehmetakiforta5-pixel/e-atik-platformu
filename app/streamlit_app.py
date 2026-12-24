"""Web arayüzü (Streamlit) — giriş noktası.

Çalıştırma (proje klasöründe):
    streamlit run app/streamlit_app.py

Sayfalar app/ekranlar/ klasöründedir; sol menü yoktur, her şeye ana ekrandan ulaşılır.
Arayüz yalnızca ewaste/ paketindeki servis fonksiyonlarını çağırır; hesaplama burada yapılmaz.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # ewaste paketi için
sys.path.insert(0, str(Path(__file__).resolve().parent))  # ui ve ekranlar için

import streamlit as st  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from ewaste.ai import classifier  # noqa: E402
from ewaste.db import get_session, init_db  # noqa: E402
from ewaste.models import TrainingSample, User  # noqa: E402
from ewaste.seed import seed_all  # noqa: E402
from ewaste.services import ServiceError, auth, autosim  # noqa: E402
from ekranlar import (  # noqa: E402
    ana_ekran,
    analiz,
    ayarlar,
    ekle,
    fabrika,
    hareketler,
    hesaplayici,
    kayitlar,
    makine_istatistik,
    onay,
    raporlar,
    toplama_noktasi,
    veritabani,
    yonetim,
)
from ui import apply_theme, inject_css, is_admin, no_translate, show_error  # noqa: E402

st.set_page_config(page_title="E-Atık Geri Kazanım", page_icon=":material/recycling:", layout="wide",
                   initial_sidebar_state="collapsed")


@st.cache_resource(show_spinner="Sistem hazırlanıyor (ilk açılışta toplama noktasının geçmiş haftaları üretiliyor)…")
def ensure_ready() -> bool:
    """İlk çalıştırmada tabloları kurar, verileri yükler, modeli eğitir. Gemini anahtarını secrets'tan okur."""
    init_db()
    with get_session() as s:  # güvenle tekrar çalışır: eksik veri/ayar eklenir, var olan korunur
        seed_all(s)
    with get_session() as s:  # toplama noktası: geçmiş günlerin ziyaretçilerini üret (ilk açılışta ~birkaç saniye)
        autosim.ensure_history(s)
    with get_session() as s:  # model yoksa veya eğitim verisi değiştiyse yeniden eğit
        info = classifier.model_info()
        if info is None or info["n_samples"] != s.scalar(select(func.count()).select_from(TrainingSample)):
            classifier.train(s)
    try:  # .streamlit/secrets.toml içinde GEMINI_API_KEY varsa kullan (dosya GitHub'a yüklenmez)
        if "GEMINI_API_KEY" in st.secrets and not os.getenv("EWASTE_GEMINI_API_KEY"):
            os.environ["EWASTE_GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]
    except Exception:  # secrets dosyası yoksa sorun değil
        pass
    return True


PAGES = {
    "ana": ana_ekran.render,
    "ekle": ekle.render,
    "toplama": toplama_noktasi.render,
    "mistat": makine_istatistik.render,
    "fabrika": fabrika.render,
    "onay": onay.render,
    "kayitlar": kayitlar.render,
    "analiz": analiz.render,
    "hesaplayici": hesaplayici.render,
    "hareketler": hareketler.render,
    "raporlar": raporlar.render,
    "veritabani": veritabani.render,
    "ayarlar": ayarlar.render,
    "yonetim": yonetim.render,
}


def _set_user(user: User) -> None:
    st.session_state.user_id = user.id
    st.session_state.username = user.username
    st.session_state.role = user.role
    st.session_state.theme = user.theme or "acik"
    st.session_state.page = "ana"


def login_page() -> None:
    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        st.header(":material/recycling: E-Atık Geri Kazanım", anchor=False)
        st.caption("Yapay zekâ destekli e-atık yönetimi ve geri kazanım analizi")
        with get_session() as s:
            n_users = auth.user_count(s)
        with st.container(border=True):
            if n_users == 0:
                st.info("Sistemde henüz kullanıcı yok. İlk **yönetici** hesabını oluştur.")
                with st.form("first_admin", border=False):
                    u = st.text_input("Kullanıcı adı")
                    p = st.text_input("Şifre (en az 8 karakter)", type="password")
                    if st.form_submit_button("Yönetici hesabını oluştur", type="primary", width="stretch"):
                        try:
                            with get_session() as s:
                                _set_user(auth.create_user(s, u, p, role="admin"))
                            st.rerun()
                        except ServiceError as e:
                            show_error(e)
                return
            tab_login, tab_register = st.tabs(["Giriş yap", "Kayıt ol"])
            with tab_login, st.form("login", border=False):
                u = st.text_input("Kullanıcı adı")
                p = st.text_input("Şifre", type="password")
                if st.form_submit_button("Giriş", type="primary", width="stretch"):
                    with get_session() as s:
                        user = auth.authenticate(s, u, p)
                    if user:
                        _set_user(user)
                        st.rerun()
                    else:
                        st.error("Kullanıcı adı veya şifre hatalı.")
            with tab_register, st.form("register", border=False):
                u = st.text_input("Kullanıcı adı ", key="reg_u")
                p = st.text_input("Şifre (en az 8 karakter)", type="password", key="reg_p")
                if st.form_submit_button("Kayıt ol", width="stretch"):
                    try:
                        with get_session() as s:
                            _set_user(auth.create_user(s, u, p, role="user"))
                        st.rerun()
                    except ServiceError as e:
                        show_error(e)


# ------------------------------------------------------------------ ana akış
ensure_ready()

if "user_id" not in st.session_state:
    apply_theme("acik")
    inject_css()
    no_translate()
    login_page()
    st.stop()

apply_theme(st.session_state.get("theme", "acik"))
inject_css()
no_translate()

page = st.session_state.get("page", "ana")
if page in ("yonetim", "onay") and not is_admin():
    page = "ana"
PAGES.get(page, ana_ekran.render)()
