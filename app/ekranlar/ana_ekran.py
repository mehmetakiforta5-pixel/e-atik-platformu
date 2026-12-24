"""Ana ekran: her şeye buradan ulaşılır (sol menü yok)."""

import plotly.express as px
import streamlit as st

from ewaste.db import get_session
from ewaste.ai import classifier
from ewaste.ai import llm
from ewaste.services import ServiceError, assistant, autosim, factory, machine, machine_stats, records, stats
from ewaste.units import format_grams
from ui import CUR, THEMES, current_theme, gemini_on, go, is_admin, money, num, scope_user_id

# (sayfa anahtarı, ikon, başlık, açıklama, yalnız yönetici?)
TILES = [
    ("ekle", "add_circle", "Ekle", "Cihaz, parça veya doğrudan materyal", False),
    ("toplama", "map", "Akıllı Toplama Noktaları", "Keşan haritası, makineleri canlı izle", False),
    ("mistat", "query_stats", "Toplama noktası istatistikleri", "Kâr, hile, çevre, tahmin, yoğunluk", False),
    ("fabrika", "factory", "Sevkiyat ve fabrika", "Yolda, işleniyor, geri kazanım raporu", False),
    ("onay", "fact_check", "Onay merkezi", "Ajan önerileri, senin kararın", True),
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
    """Toplama noktalarından canlı akış: makinelere birkaç saniyede bir yeni ziyaretçi gelir."""
    from datetime import datetime

    with get_session() as s:
        t = autosim.tick(s)
        items = machine_stats.feed(s, 7)
    icon = {"ok": ":material/check_circle:", "pil": ":material/battery_alert:", "red": ":material/block:",
            "inceleme": ":material/hourglass_top:"}
    color = {"ok": "green", "pil": "orange", "red": "red", "inceleme": "blue"}
    with st.container(border=True):
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        c1.markdown(f'<span class="live-dot"></span> **Toplama noktalarından canlı** · bugün {t.today_done} işlem'
                    + ("" if t.auto else " · otomatik ziyaretçiler kapalı"), unsafe_allow_html=True)
        if c2.button("Haritada izle", key="feed_go", icon=":material/map:", type="tertiary"):
            go("toplama")
        if not items:
            st.caption("Henüz işlem yok; ilk ziyaretçi birkaç saniye içinde gelecek.")
        for it in items:
            new = (datetime.now() - it["zaman"]).total_seconds() < 15
            badge = '<span class="new-badge">YENİ</span> ' if new else ""
            st.markdown(f":{color[it['tur']]}[{icon[it['tur']]}] {badge}{it['metin']} "
                        f'<span class="muted">· {it["makine"] or ""} · {_ago(it["zaman"])}</span>',
                        unsafe_allow_html=True)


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
        n_rev = len(machine.pending_reviews(s)) if is_admin() else 0
        n_ship = len(factory.list_shipments(s, ("onerildi", "tartim_farki"))) if is_admin() else 0
        bins = [b for m in autosim.machines() for b in autosim.bin_levels(s, m["code"]) if b["alert"]]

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
            for k in ("user_id", "username", "role", "page", "chat", "selected_record", "tn_makine"):
                st.session_state.pop(k, None)
            st.rerun()

    # ---------- menü (en üstte)
    st.markdown('<span class="menu-label">MENÜ</span>', unsafe_allow_html=True)
    tiles = [t for t in TILES if is_admin() or not t[4]]
    cells = tiles + [None]  # son hücre: hızlı ekleme
    for row in range(0, len(cells), 4):
        cols = st.columns(4)
        for col, tile in zip(cols, cells[row:row + 4]):
            if tile is None:
                with col.container(border=True, key="quickadd"):
                    with st.form("hizli_ekle", border=False):
                        name = st.text_input("Hızlı ekle", placeholder="Atığın adını yaz…", label_visibility="collapsed")
                        if st.form_submit_button("Hızlı ekle", icon=":material/add:", width="stretch"):
                            go("ekle", ekle_ad=name, ekle_tur=_guess_kind(name))
                continue
            key, icon, title, desc, _admin = tile
            if key == "onay" and n_rev + n_ship:
                desc = f":orange[{n_rev} atık, {n_ship} sevkiyat bekliyor]"
            if col.button(f"**{title}**  \n{desc}", key=f"tile_{key}", icon=f":material/{icon}:", width="stretch"):
                go(key)

    # ---------- göstergeler
    k = st.columns(4)
    k[0].metric("Kayıtlı atık", summ["kayit_sayisi"], border=True,
                help=f"Toplam adet: {summ['toplam_adet']}. Bunun {summ['simule_kayit_sayisi']} tanesi simüle kayıttır.")
    k[1].metric("Toplam ağırlık", f"{num(summ['toplam_agirlik_kg'])} kg",
                help=f"Tartılmış: {num(summ['tartilmis_agirlik_kg'])} kg", border=True)
    k[2].metric("Brüt materyal değeri", f"{num(summ['brut_deger'], 0)} {CUR}",
                help="Teorik içerik × en güncel fiyat. Kâr değildir.", border=True)
    if is_admin():
        k[3].metric("İşletme kârı (simülasyon)", f"{num(mstats['isletme_kari'], 0)} {CUR}",
                    help=f"Toplama noktalarında {mstats['islem']} işlem, %{mstats['kabul_orani'] * 100:.0f} kabul",
                    border=True)
    else:
        k[3].metric("Toplama noktaları", f"{mstats['kabul']} kabul / {mstats['red']} red", border=True)

    # ---------- alt: solda canlı akış, sağda grafik + uyarılar
    left, right = st.columns([7, 5], gap="medium")
    with left:
        _live_feed()
    with right:
        with st.container(border=True):
            st.markdown("**Materyal bazında miktar**")
            if totals.empty:
                st.caption("Henüz analiz edilmiş kayıt yok.")
            else:
                top = totals.head(6)
                long = top.melt(id_vars="materyal", value_vars=["tahmin_g", "olcum_g"], var_name="tür", value_name="gram")
                long["tür"] = long["tür"].map({"tahmin_g": "Tahmin", "olcum_g": "Ölçüm"})
                fig = px.bar(long, x="gram", y="materyal", color="tür", orientation="h", log_x=True,
                             category_orders={"materyal": list(top["materyal"])},
                             color_discrete_map={"Tahmin": THEMES[current_theme()]["primaryColor"], "Ölçüm": "#E8772E"})
                fig.update_layout(height=230, margin=dict(l=0, r=0, t=6, b=0), legend_title_text="",
                                  legend=dict(orientation="h", y=1.15, x=0), xaxis_title="gram (log)", yaxis_title="")
                st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        with st.container(border=True):
            st.markdown("**Dikkat gerektirenler**")
            icon = {"yuksek": ":material/error:", "orta": ":material/warning:", "bilgi": ":material/info:"}
            items = [{"level": "orta", "title": f"{b['machine']} {b['label'].lower()} %{min(b['ratio'], 1) * 100:.0f} dolu",
                      "text": "Sevkiyat önerisi Onay merkezinde bekliyor."} for b in bins] + alerts
            if not items:
                st.caption("Şu an dikkat gerektiren bir durum yok.")
            for al in items[:4]:
                st.markdown(f"{icon[al['level']]} **{al['title']}**  \n"
                            f'<span class="muted">{al["text"]}</span>', unsafe_allow_html=True)

    # ---------- asistan
    with st.container(border=True):
        st.markdown("**:material/smart_toy: Asistan**")
        st.caption("Sistem verisini sorabilir ya da kuralları ve mevzuatı kaynağıyla öğrenebilirsin. Örn. *En değerli materyal "
                   "hangisi?*  *Pili çöpe atabilir miyim?*  *Mağaza eski cihazımı almak zorunda mı?*")
        if llm.available():
            st.toggle("Gemini kullan", key="gemini_acik", help=llm.SENT_DATA_NOTICE)
            if gemini_on():
                st.caption(f":orange[:material/cloud_upload: {llm.SENT_DATA_NOTICE}]")
        chat = st.session_state.setdefault("chat", [])
        for msg in chat[-6:]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["text"])
        question = st.chat_input("Bir soru yaz…")
        if question:
            with get_session() as s:
                ans = assistant.answer(s, question, uid, is_admin(), use_llm=gemini_on())
            chat.append({"role": "user", "text": question})
            chat.append({"role": "assistant", "text": ans.text})
            st.rerun()
        if chat and st.button("Sohbeti temizle", type="tertiary", icon=":material/delete_sweep:"):
            st.session_state.chat = []
            st.rerun()

    if summ["simule_kayit_sayisi"]:
        st.caption(f"Bu ekrandaki {summ['kayit_sayisi']} kaydın {summ['simule_kayit_sayisi']} tanesi simüledir (makine simülasyonu veya "
                   "örnek veri). Analiz paneli ve raporlarda ayrı tutabilirsin.")
    st.caption(f"Tahmini toplam içerik: {format_grams(float(totals['toplam_g'].sum())) if not totals.empty else '—'}. "
               "Tahmin ve ölçüm değerleri tüm ekranlarda ayrı gösterilir.")
