"""Ana ekran: her şeye buradan ulaşılır (sol menü yok)."""

import plotly.express as px
import streamlit as st

from ewaste.db import get_session
from ewaste.ai import classifier
from ewaste.services import ServiceError, assistant, autosim, machine, machine_stats, records, stats
from ewaste.units import format_grams
from ui import THEMES, current_theme, go, is_admin, money, num, scope_user_id

# (sayfa anahtarı, ikon, başlık, açıklama, yalnız yönetici?)
TILES = [
    ("ekle", "add_circle", "Ekle", "Cihaz, parça veya doğrudan materyal", False),
    ("toplama", "recycling", "Akıllı Toplama Noktası", "Makine simülasyonu: tart, kontrol et, öde", False),
    ("mistat", "query_stats", "Toplama noktası istatistikleri", "Kâr, hile, çevre, tahmin, yoğunluk", False),
    ("kayitlar", "list_alt", "Kayıtlar", "Analiz, değer ve öneriler", False),
    ("analiz", "monitoring", "Analiz paneli", "Grafikler, eğilim, veri kalitesi", False),
    ("hesaplayici", "calculate", "Değer hesaplayıcı", "Miktar × güncel fiyat", False),
    ("hareketler", "swap_vert", "Materyal hareketleri", "Giriş, çıkış, karşılaştırma", False),
    ("raporlar", "description", "Raporlar", "Excel ve PDF olarak indir", False),
    ("veritabani", "database", "Materyal veritabanı", "Materyaller, fiyatlar, kaynaklar", False),
    ("ayarlar", "settings", "Ayarlar", "Tema ve hesap", False),
    ("yonetim", "admin_panel_settings", "Yönetim", "Fiyat, oran, kullanıcı, model", True),
]


def _guess_kind(name: str) -> str:
    """Yapay zekâ eminse Ekle sayfası doğru türle (Cihaz/Parça) açılsın."""
    if not name.strip():
        return "Cihaz"
    try:
        with get_session() as s:
            r = classifier.classify(s, name)
            if r.is_confident:
                cat = records.get_category(s, str(r.best.category_code))
                return "Parça" if cat.kind == "parca" else "Cihaz"
    except ServiceError:
        pass
    return "Cihaz"


@st.fragment(run_every=3)
def _live_feed() -> None:
    """Toplama noktasından canlı akış: makine birkaç saniyede bir yeni ziyaretçi alır."""
    with get_session() as s:
        t = autosim.tick(s)
        items = machine_stats.feed(s, 5)
    icon = {"ok": ":material/check_circle:", "pil": ":material/battery_alert:", "red": ":material/block:"}
    color = {"ok": "green", "pil": "orange", "red": "red"}
    with st.container(border=True):
        c1, c2 = st.columns([4, 1], vertical_alignment="center")
        c1.markdown(f"**:material/sensors: Toplama noktasından canlı** · bugün {t.today_done} işlem"
                    + ("" if t.auto else " · otomatik ziyaretçiler kapalı"))
        if c2.button("Makineyi izle", key="feed_go", icon=":material/visibility:", type="tertiary"):
            go("toplama")
        if not items:
            st.caption("Henüz işlem yok; ilk ziyaretçi birkaç saniye içinde gelecek.")
        for it in items:
            ago = _ago(it["zaman"])
            st.markdown(f":{color[it['tur']]}[{icon[it['tur']]}] {it['metin']} "
                        f'<span class="muted">· {ago}</span>', unsafe_allow_html=True)


def _ago(t) -> str:
    from datetime import datetime

    sec = (datetime.now() - t).total_seconds()
    if sec < 60:
        return "az önce"
    if sec < 3600:
        return f"{int(sec // 60)} dk önce"
    if sec < 86400:
        return f"{int(sec // 3600)} sa önce"
    return t.strftime("%d.%m %H:%M")


def render() -> None:
    uid = st.session_state.user_id
    scope = scope_user_id()
    with get_session() as s:
        summ = stats.summary(s, scope)
        totals = stats.material_totals(s, scope)
        alerts = stats.alerts(s, scope)
        bal = machine.balance(s, uid)
        mstats = machine.stats(s, None)

    # ---------- üst bant
    left, right = st.columns([3, 2], vertical_alignment="center")
    with left:
        st.header(f"Hoş geldin, {st.session_state.username}", anchor=False)
        st.markdown('<span class="muted">Yapay zekâ destekli e-atık geri kazanım platformu</span>',
                    unsafe_allow_html=True)
    with right:
        c1, c2 = st.columns([3, 2], vertical_alignment="center")
        c1.markdown(f"**Bakiyen:** {money(bal)}  \n"
                    f'<span class="muted">{"Yönetici" if is_admin() else "Kullanıcı"}</span>',
                    unsafe_allow_html=True)
        if c2.button("Çıkış yap", icon=":material/logout:", width="stretch"):
            for k in ("user_id", "username", "role", "page", "chat", "selected_record"):
                st.session_state.pop(k, None)
            st.rerun()

    # ---------- hızlı ekleme
    with st.container(border=True):
        with st.form("hizli_ekle", border=False):
            c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
            name = c1.text_input("Bugün hangi atığı kaydediyoruz?",
                                 placeholder="Atığın adını yaz, yapay zekâ kategorisini önersin (örn. Samsung Galaxy A52)")
            if c2.form_submit_button("Ekle", type="primary", icon=":material/arrow_forward:", width="stretch"):
                go("ekle", ekle_ad=name, ekle_tur=_guess_kind(name))

    _live_feed()

    # ---------- göstergeler
    k = st.columns(4)
    k[0].metric("Kayıtlı atık", summ["kayit_sayisi"], help=f"Toplam adet: {summ['toplam_adet']}", border=True)
    k[1].metric("Toplam ağırlık", f"{num(summ['toplam_agirlik_kg'])} kg",
                help=f"Tartılmış: {num(summ['tartilmis_agirlik_kg'])} kg", border=True)
    k[2].metric("Brüt materyal değeri", money(summ["brut_deger"]),
                help="Teorik içerik × en güncel fiyat. Kâr değildir.", border=True)
    if is_admin():
        k[3].metric("İşletme kârı (simülasyon)", money(mstats["isletme_kari"]),
                    help=f"Toplama noktasında {mstats['islem']} işlem, %{mstats['kabul_orani'] * 100:.0f} kabul",
                    border=True)
    else:
        k[3].metric("Toplama noktası", f"{mstats['kabul']} kabul / {mstats['red']} red", border=True)

    # ---------- kutucuklar
    st.subheader("Ne yapmak istiyorsun?", anchor=False)
    tiles = [t for t in TILES if is_admin() or not t[4]]
    for row in range(0, len(tiles), 4):
        cols = st.columns(4)
        for col, (key, icon, title, desc, _admin) in zip(cols, tiles[row:row + 4]):
            if col.button(f"**{title}**  \n{desc}", key=f"tile_{key}", icon=f":material/{icon}:", width="stretch"):
                go(key)

    # ---------- grafik + uyarılar
    g, a = st.columns([3, 2])
    with g, st.container(border=True):
        st.markdown("**Materyal bazında miktar**")
        if totals.empty:
            st.caption("Henüz analiz edilmiş kayıt yok. Bir atık ekleyince grafik dolacak.")
        else:
            top = totals.head(8)
            long = top.melt(id_vars="materyal", value_vars=["tahmin_g", "olcum_g"], var_name="tür", value_name="gram")
            long["tür"] = long["tür"].map({"tahmin_g": "Tahmin", "olcum_g": "Ölçüm"})
            fig = px.bar(long, x="gram", y="materyal", color="tür", orientation="h", log_x=True,
                         category_orders={"materyal": list(top["materyal"])},
                         color_discrete_map={"Tahmin": THEMES[current_theme()]["primaryColor"], "Ölçüm": "#E8772E"})
            fig.update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0), legend_title_text="",
                              xaxis_title="gram (logaritmik)", yaxis_title="")
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            st.caption("Logaritmik eksen: altın gibi küçük miktarlar da görünsün diye.")
    with a, st.container(border=True):
        st.markdown("**Dikkat gerektirenler**")
        icon = {"yuksek": ":material/error:", "orta": ":material/warning:", "bilgi": ":material/info:"}
        if not alerts:
            st.caption("Şu an dikkat gerektiren bir durum yok.")
        for al in alerts[:5]:
            st.markdown(f"{icon[al['level']]} **{al['title']}**  \n"
                        f'<span class="muted">{al["text"]}</span>', unsafe_allow_html=True)

    # ---------- asistan
    with st.container(border=True):
        st.markdown("**:material/smart_toy: Asistan**")
        mode = "Gemini bağlı" if assistant.gemini_key() else "yerleşik mod"
        st.caption(f"Sistemdeki verilerle ilgili soru sor ({mode}). Örn. *En değerli materyal hangisi?*  "
                   f"*Bakır fiyatı ne?*  *Atığım neden reddedildi?*")
        chat = st.session_state.setdefault("chat", [])
        for msg in chat[-6:]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["text"])
        question = st.chat_input("Bir soru yaz…")
        if question:
            with get_session() as s:
                ans = assistant.answer(s, question, uid, is_admin())
            chat.append({"role": "user", "text": question})
            chat.append({"role": "assistant", "text": ans.text})
            st.rerun()
        if chat and st.button("Sohbeti temizle", type="tertiary", icon=":material/delete_sweep:"):
            st.session_state.chat = []
            st.rerun()

    st.caption(f"Tahmini toplam içerik: {format_grams(float(totals['toplam_g'].sum())) if not totals.empty else '—'}. "
               "Tahmin ve ölçüm değerleri tüm ekranlarda ayrı gösterilir.")
