"""Arayüzün ortak parçaları: tema, sayfa geçişi, biçimlendirme, stil."""

import pandas as pd
import streamlit as st

from ewaste import config

CUR = config.CURRENCY

# ------------------------------------------------------------------ tema
# Açık tema: tasarım A (Yeşil Döngü) · Koyu tema: tasarım B (Kontrol Merkezi)
THEMES = {
    "acik": {
        "base": "light", "primaryColor": "#1B6B43", "backgroundColor": "#F4F7F3",
        "secondaryBackgroundColor": "#E7EFE9", "textColor": "#17221C",
    },
    "koyu": {
        "base": "dark", "primaryColor": "#6FD3A2", "backgroundColor": "#0C1412",
        "secondaryBackgroundColor": "#16231F", "textColor": "#E6EEEA",
    },
}
CARD = {"acik": ("#FFFFFF", "#DCE5DE", "#4F5E55"), "koyu": ("#13201C", "#26372F", "#9DB0A7")}  # zemin, kenar, soluk yazı


def current_theme() -> str:
    return st.session_state.get("theme", "acik")


def apply_theme(theme: str) -> None:
    """Streamlit temasını kullanıcının seçimine göre ayarlar.

    Not: Streamlit temayı bir sonraki çalıştırmada uygular; bu yüzden değişiklik olursa sayfa bir kez
    yeniden çalıştırılır. Bu, Streamlit'in iç ayar fonksiyonunu kullanır; çalışmazsa varsayılan tema kalır.
    """
    st.session_state.theme = theme if theme in THEMES else "acik"
    try:
        changed = False
        for key, value in THEMES[st.session_state.theme].items():
            if st._config.get_option(f"theme.{key}") != value:
                st._config.set_option(f"theme.{key}", value)
                changed = True
        if changed:
            st.rerun()
    except (AttributeError, RuntimeError, KeyError):
        pass


def inject_css() -> None:
    bg, border, muted = CARD[current_theme()]
    st.markdown(f"""
<style>
.block-container {{ padding-top: 3rem; max-width: 1200px; }}
/* Ana ekran kutucukları: anahtarı "tile_" ile başlayan düğmeler */
div[class*="st-key-tile_"] button {{
  min-height: 104px; width: 100%; border-radius: 14px; border: 1.5px solid {border};
  background: {bg}; justify-content: flex-start; text-align: left; padding: 16px 18px;
}}
div[class*="st-key-tile_"] button:hover {{ border-color: var(--primary-color, #1B6B43); }}
div[class*="st-key-tile_"] button p {{ font-size: 15px; line-height: 1.45; text-align: left;
  white-space: normal; overflow: visible; text-overflow: clip; }}
div[class*="st-key-tile_"] button div {{ white-space: normal; overflow: visible; }}
div[class*="st-key-tile_"] button > div {{ justify-content: flex-start; width: 100%; }}
div[class*="st-key-tile_"] button span[data-testid="stIconMaterial"] {{ font-size: 28px; margin-right: 6px; }}
.muted {{ color: {muted}; font-size: 0.9rem; }}
.menu-label {{ font-size: 12px; font-weight: 800; letter-spacing: 2px; color: var(--primary-color, #1B6B43); }}
.live-dot {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: #2FBF71;
  margin-right: 4px; animation: livedot 1.4s ease-in-out infinite; vertical-align: middle; }}
@keyframes livedot {{ 50% {{ opacity: .25; }} }}
.new-badge {{ background: #2FBF71; color: #fff; font-size: 11px; font-weight: 800; padding: 1px 7px; border-radius: 9px;
  animation: newfade 15s linear forwards; }}
@keyframes newfade {{ 0% {{ opacity: 1; }} 80% {{ opacity: 1; }} 100% {{ opacity: .35; }} }}
div.st-key-quickadd {{ min-height: 104px; border-radius: 14px !important; border-style: dashed !important;
  border-color: {border} !important; background: {bg}; }}
.big-decision {{ font-size: 1.6rem; font-weight: 700; margin: 0.2rem 0 0.4rem; }}
</style>""", unsafe_allow_html=True)


_NO_TRANSLATE = """<script>
// Sayfa Türkçedir: tarayıcının otomatik çevirisi sayfayı bozmasın (React "removeChild" hatasına yol açıyordu).
try {
  var d = window.parent.document, h = d.documentElement;
  h.setAttribute("lang", "tr"); h.setAttribute("translate", "no"); h.classList.add("notranslate");
  if (!d.querySelector('meta[name="google"]')) {
    var m = d.createElement("meta"); m.name = "google"; m.content = "notranslate"; d.head.appendChild(m);
  }
} catch (e) {}
</script>"""


def no_translate() -> None:
    """Tarayıcıya 'bu sayfa Türkçe, çevirme' der (otomatik çeviri arayüzü bozuyordu)."""
    if st.session_state.get("_no_translate_done"):
        return
    st.session_state._no_translate_done = True
    if hasattr(st, "iframe"):
        st.iframe(_NO_TRANSLATE, height=1)
    else:  # eski sürümler
        import streamlit.components.v1 as components

        components.html(_NO_TRANSLATE, height=0)


# ------------------------------------------------------------------ gezinme
def go(page: str, **state) -> None:
    """Başka bir sayfaya geç. İsteğe bağlı olarak o sayfaya bilgi taşı (örn. önceden doldurulmuş ad)."""
    st.session_state.page = page
    for k, v in state.items():
        st.session_state[k] = v
    st.rerun()


def page_header(title: str, subtitle: str | None = None, icon: str | None = None) -> None:
    """Her alt sayfanın üstü: ana ekrana dönüş düğmesi + başlık."""
    if st.button("Ana ekran", icon=":material/arrow_back:", key="back_home", type="tertiary"):
        go("ana")
    st.header(f"{f':material/{icon}: ' if icon else ''}{title}", anchor=False)
    if subtitle:
        st.caption(subtitle)


# ------------------------------------------------------------------ oturum
def is_admin() -> bool:
    return st.session_state.get("role") == "admin"


def scope_user_id() -> int | None:
    """Yönetici tüm kayıtları, kullanıcı yalnızca kendi kayıtlarını görür."""
    return None if is_admin() else st.session_state.get("user_id")


# ------------------------------------------------------------------ biçim
def num(x, digits: int = 2) -> str:
    """Türkçe sayı biçimi: 1234.5 -> '1.234,50'."""
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{x:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def money(x) -> str:
    return "—" if x is None or (isinstance(x, float) and pd.isna(x)) else f"{num(x)} {CUR}"


def gemini_on() -> bool:
    """Gemini yalnızca anahtar tanımlıysa VE kullanıcı bu oturumda açtıysa kullanılır."""
    from ewaste.ai import llm

    return llm.available() and bool(st.session_state.get("gemini_acik"))


def data_scope_picker(key: str, default: str = "hepsi") -> str:
    """Simüle veriyi dahil etme / çıkarma seçimi (Analiz ve Raporlar)."""
    from ewaste.services.stats import SCOPES

    keys = list(SCOPES)
    return st.radio("Veri kapsamı", keys, index=keys.index(default), format_func=SCOPES.get, horizontal=True, key=key,
                    help="Simüle: toplama makinesi simülasyonunun ürettiği kayıtlar ve örnek veri. Gerçek atık değildir.")


def show_error(e: Exception) -> None:
    st.error(str(e), icon=":material/error:")
