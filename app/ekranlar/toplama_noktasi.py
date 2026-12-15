"""Akıllı Toplama Noktası: makine SİMÜLASYONU."""

import random

import pandas as pd
import streamlit as st

from ewaste.db import get_session
from ewaste.models import DEPOSIT_DECISIONS
from ewaste.services import ServiceError, machine, records
from ewaste.services import settings as cfg
from ui import CUR, is_admin, money, num, page_header, show_error

NOT_EWASTE_LABEL = "Elektronik olmayan nesne"
SHORT_LABELS = {"durust": "Dürüst", "kamera_emin_degil": "Kamera emin değil", "tas": "Taş koyma",
                "agirlik_hilesi": "Ağırlık hilesi", "yanlis_beyan": "Yanlış beyan"}


def _apply_scenario(scenario: str) -> None:
    """Senaryo düğmesine basılınca sensör alanlarını doldurur (düğmenin geri çağrısı)."""
    with get_session() as s:
        r = machine.generate(s, scenario, st.session_state.get("tn_tur"), rng=random.Random())
    st.session_state.tn_tur = r.category_code
    st.session_state.tn_agirlik = float(r.weight_g)
    st.session_state.tn_kamera = r.camera_label
    st.session_state.tn_guven = float(r.camera_confidence)
    st.session_state.tn_metal = bool(r.metal_detected)
    st.session_state.tn_senaryo = scenario


def _reset_sensors(ranges: dict) -> None:
    """Tür değişince sensörleri o türe uygun, 'normal' değerlere getirir."""
    code = st.session_state.tn_tur
    lo, hi, typ = ranges[code]
    st.session_state.tn_agirlik = round((typ or (lo + (hi - lo) * 0.25)) * 1000, 1)
    st.session_state.tn_kamera = code
    st.session_state.tn_guven = 0.9
    st.session_state.tn_metal = True
    st.session_state.pop("tn_senaryo", None)


def render() -> None:
    page_header("Akıllı Toplama Noktası",
                "Bu bir SİMÜLASYONDUR: gerçek makine yok. Terazi, kamera ve metal sensörü değerlerini sen girersin "
                "ya da bir senaryo seçersin; sistem atığı kabul eder veya geri verir.", icon="recycling")
    uid = st.session_state.user_id
    with get_session() as s:
        cats = [c for c in records.list_categories(s) if c.min_weight_kg is not None]
        names = {c.code: c.name_tr for c in cats}
        ranges = {c.code: (c.min_weight_kg, c.max_weight_kg, c.typical_weight_kg) for c in cats}
        kar = cfg.get(s, "kar_payi")

    st.session_state.setdefault("tn_tur", "cep_telefonu" if "cep_telefonu" in names else next(iter(names)))
    st.session_state.setdefault("tn_agirlik", 150.0)
    st.session_state.setdefault("tn_kamera", st.session_state.tn_tur)
    st.session_state.setdefault("tn_guven", 0.9)
    st.session_state.setdefault("tn_metal", True)

    left, right = st.columns([1, 1], gap="large")
    with left, st.container(border=True):
        st.markdown("**1. Atığı makineye koy**")
        st.selectbox("Beyan edilen tür", list(names), format_func=names.get, key="tn_tur",
                     on_change=_reset_sensors, args=(ranges,))
        lo, hi, typ = ranges[st.session_state.tn_tur]
        st.caption(f"Makinenin kabul aralığı: {num(lo * 1000, 0)}–{num(hi * 1000, 0)} g"
                   + (f", tipik {num(typ * 1000, 0)} g" if typ else "") + " (işletme kuralı)")

        st.markdown("**Hazır senaryo** (sensörleri otomatik doldurur)")
        sc = st.columns(3)
        for i, (key, label) in enumerate(SHORT_LABELS.items()):
            sc[i % 3].button(label, key=f"sc_{key}", on_click=_apply_scenario, args=(key,), width="stretch",
                             help=machine.SCENARIOS[key])

        st.markdown("**2. Sensör değerleri**")
        st.number_input("Terazi (gram)", min_value=0.0, step=1.0, key="tn_agirlik")
        cam_opts = list(names) + [machine.NOT_EWASTE]
        st.selectbox("Kameranın gördüğü", cam_opts, key="tn_kamera",
                     format_func=lambda c: names.get(c, NOT_EWASTE_LABEL))
        st.slider("Kamera güveni", 0.0, 1.0, step=0.01, key="tn_guven")
        st.toggle("Metal sensörü metal algıladı", key="tn_metal")
        if st.button("Atığı makineye at", type="primary", icon=":material/move_to_inbox:", width="stretch"):
            reading = machine.SensorReading(
                st.session_state.tn_tur, st.session_state.tn_agirlik, st.session_state.tn_kamera,
                st.session_state.tn_guven, st.session_state.tn_metal, st.session_state.pop("tn_senaryo", None))
            try:
                with get_session() as s:
                    st.session_state.tn_sonuc = machine.deposit(s, reading, uid)
            except ServiceError as e:
                show_error(e)

    with right, st.container(border=True):
        st.markdown("**Makine ekranı**")
        res = st.session_state.get("tn_sonuc")
        if res is None:
            st.caption("Atık bekleniyor…")
        else:
            _show_result(res, kar)
        with get_session() as s:
            bal = machine.balance(s, uid)
        st.metric("Bakiyen (sanal)", money(bal), border=True)

    _history(uid)
    if is_admin():
        _bulk_test()


def _show_result(res: machine.DepositResult, kar: float) -> None:
    label = DEPOSIT_DECISIONS[res.decision]
    box = {"kabul": st.success, "guvenli_bolme": st.warning, "red": st.error}[res.decision]
    icon = {"kabul": ":material/check_circle:", "guvenli_bolme": ":material/shield:", "red": ":material/block:"}
    box(f"**{label}**  \n" + "  \n".join(res.reasons), icon=icon[res.decision])
    for c in res.checks:
        mark = ":material/check:" if c.ok else ":material/close:"
        st.markdown(f"{mark} **{c.name}**: {c.detail}")
    if res.decision == "kabul":
        st.markdown("**Ödeme hesabı**")
        st.dataframe(pd.DataFrame([
            {"Adım": "Materyal değeri (bileşimin alt sınırıyla)", f"Tutar ({CUR})": res.value_low},
            {"Adım": "× geri kazanım oranı", f"Tutar ({CUR})": res.recoverable_value},
            {"Adım": "− işleme ve taşıma maliyeti", f"Tutar ({CUR})": -res.processing_cost},
            {"Adım": "= Net değer", f"Tutar ({CUR})": res.net_value},
            {"Adım": f"Sana ödenen (%{(1 - kar) * 100:.0f})", f"Tutar ({CUR})": res.payout},
            {"Adım": f"İşletmede kalan (%{kar * 100:.0f})", f"Tutar ({CUR})": res.operator_profit},
        ]), hide_index=True, width="stretch",
            column_config={f"Tutar ({CUR})": st.column_config.NumberColumn(format="%.3f")})
        with st.expander("Materyal ayrıntısı"):
            st.dataframe(pd.DataFrame(res.value_lines).rename(columns={
                "materyal": "Materyal", "miktar_g": "Miktar (g)", "fiyat_kg": f"Fiyat ({CUR}/kg)",
                "alt_deger": f"Değer ({CUR})", "geri_kazanim_orani": "Geri kazanım oranı", "oran_kaynagi": "Oran kaynağı",
            }), hide_index=True, width="stretch")
        st.caption("Fiyatlar örnek ve eskidir; ödeme sanal bakiyedir, gerçek para değildir.")


def _history(uid: int) -> None:
    with get_session() as s:
        hist = machine.history(s, None if is_admin() else uid, limit=30)
        rows = [{
            "No": d.id, "Tarih": d.created_at.strftime("%d.%m %H:%M"), "Kullanıcı": d.user.username if d.user else "—",
            "Tür": d.declared_category.name_tr, "Ağırlık (g)": d.weight_g, "Karar": DEPOSIT_DECISIONS[d.decision],
            f"Ödeme ({CUR})": d.payout, "Gerekçe": d.reasons.replace("\n", " "),
            "Senaryo": machine.SCENARIOS.get(d.scenario, "elle girildi") if d.scenario else "elle girildi",
        } for d in hist]
        st_ = machine.stats(s, None if is_admin() else uid)
    st.markdown("#### Geçmiş")
    k = st.columns(4)
    k[0].metric("İşlem", st_["islem"])
    k[1].metric("Kabul oranı", f"%{st_['kabul_orani'] * 100:.0f}")
    k[2].metric("Toplam ödeme", money(st_["toplam_odeme"]))
    if is_admin():
        k[3].metric("İşletme kârı", money(st_["isletme_kari"]))
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.caption("Henüz işlem yok.")


def _bulk_test() -> None:
    with st.expander("Toplu senaryo testi (yönetici)"):
        st.caption("Kuralların ne kadar iyi çalıştığını görmek için çok sayıda SENTETİK senaryo üretir. "
                   "Veritabanına yazmaz. Sonuç, kendi ürettiğimiz senaryolardaki başarıdır; gerçek dünyadaki "
                   "doğruluk değildir.")
        c1, c2 = st.columns(2)
        n = c1.slider("Senaryo sayısı", 50, 1000, 300, step=50)
        seed = c2.number_input("Rastgelelik tohumu (aynı sayı = aynı sonuç)", value=42, step=1)
        if st.button("Testi çalıştır", icon=":material/science:"):
            with get_session() as s:
                r = machine.bulk_test(s, n=n, seed=int(seed))
            k = st.columns(2)
            k[0].metric("Hile yakalama oranı", f"%{r['hile_yakalama_orani'] * 100:.1f}")
            k[1].metric("Dürüst kullanıcıya haksız şüphe", f"%{r['durusta_haksiz_suphe_orani'] * 100:.1f}")
            st.dataframe(pd.DataFrame(r["senaryolar"]).rename(columns={
                "senaryo": "Senaryo", "adet": "Adet", "kabul": "Kabul", "red_suphe": "Red (şüphe)",
                "red_deger": "Red (değersiz/veri yok)"}), hide_index=True, width="stretch")
            st.caption("Not: Kablo ve devre kartlarının ağırlığı çok değişken olduğundan, yalnızca teraziyle "
                       "ağırlık hilesini yakalamak zordur. Bu, simülasyonun ortaya koyduğu bir bulgudur.")
