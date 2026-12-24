"""Toplama noktası istatistikleri: kâr-zarar, hile ve güvenlik, bölmeler, çevresel etki, tahmin, yoğunluk."""

import plotly.express as px
import plotly.graph_objects as go_
import streamlit as st

from ewaste.db import get_session
from ewaste.services import autosim, machine_stats
from ui import CUR, THEMES, current_theme, is_admin, money, num, page_header

ACCENT = "#E8772E"
RED = "#D2483D"


def _layout(fig, height=320):
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=10, b=0), legend_title_text="",
                      legend=dict(orientation="h", y=1.08, x=0))
    return fig


def _m(x: float) -> str:
    """Kartlarda kısa para gösterimi: büyük tutarlarda kuruş yazılmaz."""
    return f"{num(x, 0)} {CUR}" if abs(x) >= 1000 else money(x)


def render() -> None:
    page_header("Toplama noktası istatistikleri",
                "Makineye gelen atıklardan hesaplanır. Veriler simülasyondur; değerler yaklaşık tahmindir.",
                icon="query_stats")
    primary = THEMES[current_theme()]["primaryColor"]
    ms = autosim.machines()
    opts = ["hepsi"] + [m["code"] for m in ms]
    sel = st.selectbox("Makine", opts, key="mistat_makine",
                       format_func=lambda c: "Tüm makineler (Keşan)" if c == "hepsi"
                       else f"{c} · {autosim.get_machine(c)['name']}")
    mc = None if sel == "hepsi" else sel
    with get_session() as s:
        autosim.ensure_history(s)
        prof = machine_stats.profit_summary(s, machine=mc)
        daily = machine_stats.daily_series(s, 30, machine=mc)
        fraud = machine_stats.fraud_stats(s, 30, machine=mc)
        levels = [b for m in ms if mc in (None, m["code"]) for b in autosim.bin_levels(s, m["code"])]
        env = machine_stats.environment(s, 30, machine=mc)
        fc = machine_stats.forecast(s, 7, machine=mc)
        heat = machine_stats.heatmap(s, 28, machine=mc)

    tabs = st.tabs([":material/payments: Kâr-zarar", ":material/gpp_maybe: Hile ve güvenlik",
                    ":material/inventory_2: Bölmeler", ":material/eco: Çevresel etki",
                    ":material/trending_up: Gelecek hafta", ":material/calendar_view_week: Yoğunluk"])

    # ---------- kâr-zarar
    with tabs[0]:
        for key, title in (("bugun", "Bugün"), ("hafta", "Son 7 gün"), ("ay", "Son 30 gün")):
            p = prof[key]
            st.markdown(f"**{title}**")
            k = st.columns(5 if is_admin() else 4)
            k[0].metric("İşlem", p["islem"], help=f"{p['kabul']} atık kabul edildi", border=True)
            k[1].metric("Toplanan atık", f"{num(p['kg'], 1)} kg", border=True)
            k[2].metric("Brüt materyal değeri", _m(p["brut_deger"]),
                        help="Kabul edilen atıkların içeriğinin alt sınır değeri. Kâr değildir.", border=True)
            k[3].metric("Ziyaretçilere ödenen", _m(p["odeme"]), border=True)
            if is_admin():
                k[4].metric("İşletme kârı", _m(p["kar"]),
                            help="Net değer (geri kazanım − işleme maliyeti) − ödeme.", border=True)
        st.markdown("**Günlük ödeme ve kâr (son 30 gün)**")
        long = daily.melt(id_vars="gun", value_vars=["odeme", "kar"] if is_admin() else ["odeme"],
                          var_name="tür", value_name=CUR)
        long["tür"] = long["tür"].map({"odeme": "Ziyaretçilere ödenen", "kar": "İşletme kârı"})
        fig = px.bar(long, x="gun", y=CUR, color="tür", barmode="stack",
                     color_discrete_map={"Ziyaretçilere ödenen": primary, "İşletme kârı": ACCENT})
        st.plotly_chart(_layout(fig).update_xaxes(title=""), width="stretch", config={"displayModeBar": False})
        st.caption("Ödeme = net değer × (1 − kâr payı). Kâr payı ve işleme maliyeti Yönetim › Toplama noktası "
                   "bölümünden değiştirilebilir (işletme varsayımı).")

    # ---------- hile ve güvenlik
    with tabs[1]:
        k = st.columns(4)
        k[0].metric("İşlem (30 gün)", fraud["islem"], border=True)
        k[1].metric("Red oranı", f"%{fraud['red_orani'] * 100:.0f}", help=f"{fraud['red']} atık geri verildi", border=True)
        k[2].metric("Hile şüphesi", fraud["suphe"], help=f"Tüm işlemlerin %{fraud['suphe_orani'] * 100:.0f}'i",
                    border=True)
        k[3].metric("Önlenen yersiz ödeme", _m(fraud["onlenen_odeme"]),
                    help="Hileli atıklar kabul edilseydi, beyan edilen türün ortalama ödemesi kadar para çıkacaktı "
                         "(yaklaşık).", border=True)
        if not fraud["nedenler"].empty:
            fig = px.bar(fraud["nedenler"], x="adet", y="neden", color="tur", orientation="h",
                         color_discrete_map={"Hile şüphesi": RED, "Değersiz / veri yok": "#8A9A90"})
            fig.update_yaxes(categoryorder="total ascending", title="")
            st.plotly_chart(_layout(fig, 300).update_xaxes(title="adet"), width="stretch",
                            config={"displayModeBar": False})
            st.markdown("**Günlük kabul, inceleme ve red**")
            long = daily.melt(id_vars="gun", value_vars=["kabul", "inceleme", "red"], var_name="karar", value_name="adet")
            long["karar"] = long["karar"].map({"kabul": "Kabul", "inceleme": "İnceleme", "red": "Red"})
            fig = px.bar(long, x="gun", y="adet", color="karar", color_discrete_map={"Kabul": primary, "İnceleme": "#3E7CB1", "Red": RED})
            st.plotly_chart(_layout(fig, 260).update_xaxes(title=""), width="stretch",
                            config={"displayModeBar": False})
        st.caption("Kamera, metal sensörü, terazi ve sıklık kontrolleri hileyi yakalar. 'Değersiz' redler hile değildir: "
                   "atığın değeri işleme maliyetini karşılamadığı için geri verilmiştir.")

    # ---------- bölmeler
    with tabs[2]:
        for b in levels:
            with st.container(border=True):
                pct = min(b["ratio"], 1.0)
                st.markdown(f"**{b['machine']} · {b['label']}** · {num(b['kg'], 1)} / {num(b['capacity_kg'], 0)} kg · {b['items']} atık")
                st.progress(pct, text=f"%{pct * 100:.0f} dolu")
                if b["alert"]:
                    st.warning("%80'in üzerinde dolu: boşaltma gerekli.", icon=":material/warning:")
                last = b["last_emptied"].strftime("%d.%m.%Y %H:%M") if b["last_emptied"] else "henüz boşaltılmadı"
                st.caption(f"Son boşaltma: {last}")
                if is_admin() and st.button("Fabrikaya gönder", key=f"ist_bosalt_{b['machine']}_{b['key']}", icon=":material/local_shipping:"):
                    with get_session() as s:
                        r = autosim.empty_bin(s, b["key"], user_id=st.session_state.user_id, machine_code=b["machine"], process=False)
                    st.toast(f"{r['items']} atık fabrikaya yola çıktı." if r["shipment_id"] else "Bölme zaten boş.")
                    st.rerun()
        st.caption("%80'i geçen bölme için planlama ajanı sevkiyat önerir. Yük fabrikada işlenince geri kazanılan tahmini "
                   "miktarlar Materyal hareketleri sayfasına 'makine' kanalıyla yazılır.")

    # ---------- çevresel etki
    with tabs[3]:
        k = st.columns(3)
        k[0].metric("Kaçınılan CO₂ (30 gün)", f"{num(env['co2_kg'], 0)} kg", border=True,
                    help="Geri kazanılan metaller madenden yeniden üretilmeseydi oluşacak emisyon (üst sınır, yaklaşık).")
        k[1].metric("Ağaç eşdeğeri", f"{num(env['agac_esdegeri'], 0)} ağaç·yıl", border=True,
                    help="Bir ağacın yılda yaklaşık 21 kg CO₂ bağladığı varsayıldı.")
        k[2].metric("Araç yolu eşdeğeri", f"{num(env['araba_km'], 0)} km", border=True,
                    help="Bir binek aracın km başına yaklaşık 0,12 kg CO₂ saldığı varsayıldı.")
        tab = env["tablo"]
        if not tab.empty:
            show = tab.assign(gram=tab["gram"].map(lambda x: num(x, 2)),
                              katsayi=tab["katsayi"].map(lambda x: "—" if x != x or x is None else num(x, 1)),
                              co2_kg=tab["co2_kg"].map(lambda x: "—" if x != x or x is None else num(x, 2))).rename(columns={
                "materyal": "Materyal", "gram": "Geri kazanılabilir (g)", "katsayi": "kg CO₂ / kg (birincil üretim)",
                "co2_kg": "Kaçınılan CO₂ (kg)"})
            st.dataframe(show, hide_index=True, width="stretch")
        st.caption("Kaynak: Nuss & Eckelman (2014), PLoS ONE 9(7): e101298 — metallerin birincil üretiminin kg başına "
                   "sera gazı etkisi. Geri dönüşümün kendi emisyonu düşülmediği için değerler üst sınırdır. Katsayısı "
                   "olmayan materyaller (plastik, lityum vb.) hesaba katılmadı.")

    # ---------- tahmin
    with tabs[4]:
        k = st.columns(3)
        k[0].metric("Beklenen işlem (7 gün)", f"{num(fc['hafta_islem'], 0)}", border=True)
        k[1].metric("Beklenen atık", f"{num(fc['hafta_kg'], 0)} kg", border=True)
        k[2].metric("Beklenen ödeme", _m(fc["hafta_odeme"]), border=True)
        if not fc["tahmin"].empty:
            olcu = st.segmented_control("Gösterilen", ["islem", "kg", "odeme"], default="islem", key="tahmin_olcu",
                                        format_func={"islem": "İşlem sayısı", "kg": "Atık (kg)",
                                                     "odeme": f"Ödeme ({CUR})"}.get) or "islem"
            hist = fc["gecmis"]
            f = fc["tahmin"][fc["tahmin"]["olcu"] == olcu]
            fig = go_.Figure()
            fig.add_bar(x=hist["gun"], y=hist[olcu], name="Gerçekleşen", marker_color=primary)
            fig.add_scatter(x=list(f["gun"]) + list(f["gun"])[::-1], y=list(f["ust"]) + list(f["alt"])[::-1],
                            fill="toself", fillcolor="rgba(232,119,46,0.18)", line=dict(width=0), name="Olası aralık", mode="lines",
                            hoverinfo="skip")
            fig.add_scatter(x=f["gun"], y=f["tahmin"], mode="lines+markers", name="Tahmin",
                            line=dict(color=ACCENT, dash="dash"))
            st.plotly_chart(_layout(fig, 340), width="stretch", config={"displayModeBar": False})
        st.caption("Yöntem: son 14 günün ortalaması × haftanın gününe göre katsayı (son 4 haftadan). Turuncu bant, "
                   "günlük değerlerin bir standart sapmalık aralığıdır. Basit bir istatistiksel tahmindir.")

    # ---------- yoğunluk
    with tabs[5]:
        h = heat.loc[:, 7:22]
        fig = px.imshow(h, labels=dict(x="Saat", y="", color="Ort. işlem"), aspect="auto",
                        color_continuous_scale=["#F4F7F3", "#9FD9B9", primary] if current_theme() == "acik"
                        else ["#0C1412", "#2E6B4F", primary])
        fig.update_xaxes(tickmode="array", tickvals=list(h.columns), ticktext=[f"{x:02d}" for x in h.columns])
        st.plotly_chart(_layout(fig, 330), width="stretch", config={"displayModeBar": False})
        busiest = h.stack().idxmax() if h.values.sum() > 0 else None
        if busiest:
            st.markdown(f"En yoğun zaman: **{busiest[0]}, saat {busiest[1]:02d}:00–{busiest[1] + 1:02d}:00**.")
        st.caption("Son 4 haftada her gün ve saatte gelen ortalama işlem sayısı. Toplama ekibinin vardiya planı ve "
                   "bölme boşaltma saatleri buna göre ayarlanabilir.")
