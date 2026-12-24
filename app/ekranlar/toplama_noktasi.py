"""Akıllı Toplama Noktası: makine SİMÜLASYONU."""

import random
from datetime import date

import pandas as pd
import streamlit as st

from ewaste.db import get_session
from sqlalchemy import select

from ewaste.models import DEPOSIT_DECISIONS, Material, RecordMaterial
from ewaste.services import ServiceError, autosim, machine, records
from ewaste.services import settings as cfg
from ewaste.units import format_grams
from ui import CARD, CUR, THEMES, current_theme, go, is_admin, money, num, page_header, show_error

from ekranlar import makine_sema
from ekranlar.kesan_harita import kesan_harita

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
    lo, hi, typ, _rev = ranges[code]
    st.session_state.tn_agirlik = round((typ or (lo + (hi - lo) * 0.25)) * 1000, 1)
    st.session_state.tn_kamera = code
    st.session_state.tn_guven = 0.9
    st.session_state.tn_metal = True
    st.session_state.pop("tn_senaryo", None)


def render() -> None:
    code = st.session_state.get("tn_makine")
    if code and code in {m["code"] for m in autosim.machines()}:
        _machine_view(code)
    else:
        _map_view()


def _controls(show_label: bool = True) -> None:
    """Otomatik ziyaretçi ve hız ayarı (tüm makineler için ortak)."""
    with get_session() as s:
        auto, speed = autosim.is_auto(s), autosim.speed(s)
    c1, c2 = st.columns([2, 3], vertical_alignment="center")
    if is_admin():
        on = c1.toggle("Otomatik ziyaretçiler", value=auto, help="Kapalıysa makinelere yeni ziyaretçi gelmez.")
        if on != auto:
            with get_session() as s:
                autosim.set_auto(s, on)
            st.rerun()
    else:
        c1.markdown("**Otomatik ziyaretçiler:** " + ("açık" if auto else "kapalı"))
    sp = c2.segmented_control("Simülasyon hızı", autosim.SPEEDS, default=speed, format_func=lambda x: f"{x}x",
                              key="tn_hiz", label_visibility="visible" if show_label else "collapsed",
                              help="1x: 5–20 saniyede bir yeni ziyaretçi. 20x: saniyede birkaç ziyaretçi.")
    if sp and sp != speed:
        with get_session() as s:
            autosim.set_speed(s, int(sp))
        st.rerun()


# ------------------------------------------------------------------ 1) harita görünümü
def _map_view() -> None:
    page_header("Akıllı Toplama Noktaları · Keşan / Edirne",
                "Bu bir SİMÜLASYONDUR: gerçek makine yok. Şehrin 4 işlek noktasındaki makinelere uydurma isimli "
                "ziyaretçiler durmadan atık bırakır. Bir makineye tıkla, içini canlı izle.", icon="map")
    with st.container(border=True):
        _controls()
    _map_live()


@st.fragment(run_every=3)
def _map_live() -> None:
    with get_session() as s:
        t = autosim.tick(s)
        ov = autosim.machine_overview(s)
    left, right = st.columns([3, 1.25], gap="medium")
    with left:
        val = kesan_harita(ov, current_theme(), height=560)
        if val and val.get("nonce") != st.session_state.get("tn_harita_nonce"):
            st.session_state.tn_harita_nonce = val.get("nonce")
            st.session_state.tn_makine = val.get("code")
            st.rerun(scope="app")
        st.caption("Harita görüntüleri internetten yüklenir (Esri / OpenStreetMap). Makine konumları yaklaşıktır; "
                   "data/machines.csv dosyasından değiştirilebilir.")
    with right:
        st.markdown(f"**Makineler** · bugün toplam **{t.today_done}** işlem"
                    + ("" if t.auto else "  \n:orange[otomatik ziyaretçiler kapalı]"))
        for m in ov:
            with st.container(border=True):
                dot = ":orange[●]" if m["alert"] else ":green[●]"
                st.markdown(f"{dot} **{m['code']} · {m['name']}**  \n"
                            f'<span class="muted">{m["place"]} · bugün {m["today"]} işlem</span>', unsafe_allow_html=True)
                st.progress(min(m["fill"], 1.0), text=f"{m['fill_label']} %{min(m['fill'], 1.0) * 100:.0f} dolu"
                            + (" · boşaltma gerekli" if m["alert"] else ""))
                if st.button("Makineyi aç", key=f"ac_{m['code']}", icon=":material/arrow_forward:", width="stretch"):
                    st.session_state.tn_makine = m["code"]
                    st.rerun(scope="app")


# ------------------------------------------------------------------ 2) makine görünümü
def _machine_view(code: str) -> None:
    m = autosim.get_machine(code)
    b1, b2, _ = st.columns([1.2, 1.2, 5])
    if b1.button("Haritaya dön", icon=":material/map:", type="tertiary"):
        st.session_state.tn_makine = None
        st.rerun()
    if b2.button("Ana ekran", icon=":material/arrow_back:", type="tertiary", key="back_home_m"):
        st.session_state.tn_makine = None
        go("ana")
    st.header(f":material/recycling: {m['code']} · {m['name']}", anchor=False)
    st.markdown(f'<span class="muted">{m["place"]} · Keşan / Edirne · Simülasyon: ziyaretçiler ve isimler uydurmadır.</span>',
                unsafe_allow_html=True)
    ms = autosim.machines()
    pick = st.segmented_control("Makine", [x["code"] for x in ms], default=code, key=f"tn_sec_{code}",
                                format_func=lambda c: f"{c} · {autosim.get_machine(c)['name']}", label_visibility="collapsed")
    if pick and pick != code:
        st.session_state.tn_makine = pick
        st.rerun()
    uid = st.session_state.user_id
    with get_session() as s:
        cats = [c for c in records.list_categories(s) if c.min_weight_kg is not None]
        names = {c.code: c.name_tr for c in cats}
        ranges = {c.code: (c.min_weight_kg, c.max_weight_kg, c.typical_weight_kg, c.review_weight_kg) for c in cats}
        kar = cfg.get(s, "kar_payi")
    with st.container(border=True):
        _controls()
    with st.expander("Senaryoyu kendin seç (bu makineye ziyaretçi gönder)"):
        _manual_visit(uid, names, code)
    with st.expander("Elle sensör girişi (atığı kendin at)"):
        _manual_form(uid, names, ranges, code)
    if is_admin():
        _bulk_test()
    _live(uid, kar, code)


@st.fragment(run_every=3)
def _live(uid: int, kar: float, code: str) -> None:
    """Her 3 saniyede bir: zamanı gelen ziyaretçileri makinelere gönderir ve şemayı bu makinenin son işlemiyle günceller."""
    with get_session() as s:
        t = autosim.tick(s)
        dep = autosim.latest_deposit(s, code)
        sc = _scene(s, dep) if dep else None
        levels = autosim.bin_levels(s, code)
        today = autosim.visitors_on(s, date.today(), code)

    st.markdown(f"**Bugün bu makineye {today} işlem geldi** · tüm makinelerde {t.today_done} · hız {t.speed}x"
                + ("" if t.auto else " · :orange[otomatik ziyaretçiler kapalı]"))
    _embed(makine_sema.build_html(sc, code), height=680)
    left, right = st.columns([3, 2], gap="medium")
    with left, st.container(border=True):
        if sc is None:
            st.markdown("**Makine bekliyor.** İlk ziyaretçi birkaç saniye içinde gelecek.")
        else:
            _dep_story(sc, kar)
    with right:
        _bins(levels, code)
    _history(uid, code)

    if sc is not None:
        st.markdown("#### Atık makinenin içinde ne yaşıyor?")
        st.caption(f"Son işlem (#{sc['id']}, {sc['who']}) adım adım. Değerler simülasyondur ve tahminidir.")
        _embed(makine_sema.journey_html(sc, _journey_colors()), height=300)


def _scene(s, dep) -> dict:
    tops = []
    if dep.record_id:
        q = (select(Material.name_tr).join(RecordMaterial, RecordMaterial.material_id == Material.id)
             .where(RecordMaterial.record_id == dep.record_id, RecordMaterial.value_type == "tahmin",
                    Material.code.in_(("gold", "silver", "palladium", "platinum", "copper", "cobalt", "aluminium"))))
        tops = list(s.scalars(q))
        prio = ["Altın", "Gümüş", "Paladyum", "Platin", "Bakır", "Kobalt", "Alüminyum"]
        tops.sort(key=lambda n: prio.index(n) if n in prio else 99)
    return makine_sema.scene_from_deposit(dep, cfg.get(s, "kamera_esigi"), tops)


def _journey_colors() -> dict:
    t = THEMES[current_theme()]
    card, border, muted = CARD[current_theme()]
    return {"bg": t["backgroundColor"], "card": card, "border": border, "ink": t["textColor"], "muted": muted,
            "primary": t["primaryColor"]}


def _dep_story(sc: dict, kar: float) -> None:
    st.markdown(f"**:material/person: {sc['who']}** makineye bir **{sc['declared'].lower()}** bıraktığını beyan etti.")
    st.caption(f"İşlem #{sc['id']} · {sc['time']}")
    box = {"kabul": st.success, "guvenli_bolme": st.warning, "red": st.error, "inceleme": st.info}[sc["decision_raw"]]
    icon = {"kabul": ":material/check_circle:", "guvenli_bolme": ":material/shield:", "red": ":material/block:",
            "inceleme": ":material/hourglass_top:"}
    box(f"**{DEPOSIT_DECISIONS[sc['decision_raw']]}**  \n" + sc["reasons"].replace("\n", "  \n"),
        icon=icon[sc["decision_raw"]])
    line = f"**Terazi:** {sc['weight_text']} · **Kamera:** {sc['cam']} · **Metal:** {'var' if sc['metal'] else 'yok'}"
    if sc["decision_raw"] == "kabul":
        line += f"  \n**Ödenen:** {money(sc['payout'])} (en çok net değerin %{(1 - kar) * 100:.0f}'i; kalanı işletmede)"
    elif sc["decision_raw"] == "inceleme":
        line += f"  \n**Onaylanırsa ödenecek:** {money(sc['proposed'])} · karar Onay merkezinde yöneticinin"
    st.markdown(line)
    if sc["decision_raw"] == "kabul" and sc["top_materials"]:
        st.caption("İçindeki değerli materyaller (tahmini): " + ", ".join(sc["top_materials"][:4]))
    st.caption("Değerler yaklaşık tahmindir; ödeme sanal bakiyedir, gerçek para değildir.")


def _bins(levels: list[dict], code: str) -> None:
    for b in levels:
        with st.container(border=True):
            pct = min(b["ratio"], 1.0)
            st.markdown(f"**{b['label']}** · {num(b['kg'], 1)} / {num(b['capacity_kg'], 0)} kg ({b['items']} atık)")
            st.progress(pct, text=f"%{pct * 100:.0f} dolu")
            if b["alert"]:
                st.warning("Bölme %80'in üzerinde dolu: boşaltma gerekli.", icon=":material/warning:")
            last = b["last_emptied"].strftime("%d.%m.%Y %H:%M") if b["last_emptied"] else "henüz boşaltılmadı"
            st.caption(f"Son boşaltma: {last}")
            if is_admin() and st.button("Fabrikaya gönder", key=f"bosalt_{code}_{b['key']}", icon=":material/local_shipping:"):
                with get_session() as s:
                    r = autosim.empty_bin(s, b["key"], user_id=st.session_state.user_id, machine_code=code, process=False)
                st.toast(f"{r['items']} atık ({num(r['kg'], 1)} kg) fabrikaya yola çıktı: sevkiyat #{r['shipment_id']}."
                         if r["shipment_id"] else "Bölme zaten boş.")
                st.rerun()


def _manual_visit(uid: int, names: dict, code: str) -> None:
    st.caption("Belirli bir senaryoyu hemen görmek için kendin bir ziyaretçi gönder (otomatik ziyaretçilerden bağımsız).")
    c1, c2, c3 = st.columns([2, 2, 2], vertical_alignment="bottom")
    sc_opts = ["rastgele"] + list(machine.VISIT_SCENARIOS)
    scenario = c1.selectbox("Senaryo", sc_opts, key="zv_senaryo",
                            format_func=lambda k: "Rastgele (çoğu dürüst, bazısı hileli)" if k == "rastgele"
                            else machine.VISIT_SCENARIOS[k])
    cat_choice = c2.selectbox("Atık türü", ["rastgele"] + list(names), key="zv_tur",
                              format_func=lambda k: "Rastgele" if k == "rastgele" else names[k])
    if c3.button("Ziyaretçi gönder", type="primary", icon=":material/person_add:", width="stretch"):
        try:
            with get_session() as s:
                v = machine.visit(s, uid, None if scenario == "rastgele" else scenario,
                                  None if cat_choice == "rastgele" or scenario == "pil" else cat_choice,
                                  rng=random.Random(), machine_code=code)
            st.success(f"{v.citizen} geldi. Şemada izleyebilirsin. Simülasyonda gerçekte olan: {v.truth}")
        except ServiceError as e:
            show_error(e)


def _embed(html: str, height: int) -> None:
    """Animasyonu gösterir. Yeni Streamlit sürümlerinde st.iframe, eskilerde components.html kullanılır."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:  # eski sürümler için
        import streamlit.components.v1 as components

        components.html(html, height=height)


def _manual_form(uid: int, names: dict, ranges: dict, code: str) -> None:
    st.session_state.setdefault("tn_tur", "cep_telefonu" if "cep_telefonu" in names else next(iter(names)))
    st.session_state.setdefault("tn_agirlik", 150.0)
    st.session_state.setdefault("tn_kamera", st.session_state.tn_tur)
    st.session_state.setdefault("tn_guven", 0.9)
    st.session_state.setdefault("tn_metal", True)
    st.selectbox("Beyan edilen tür", list(names), format_func=names.get, key="tn_tur",
                 on_change=_reset_sensors, args=(ranges,))
    lo, hi, typ, rev = ranges[st.session_state.tn_tur]
    st.caption(f"Makinenin kabul aralığı: {num(lo * 1000, 0)}–{num(hi * 1000, 0)} g"
               + (f", tipik {num(typ * 1000, 0)} g" if typ else "") + (f". {num(rev * 1000, 0)} g üstü operatör incelemesine gider"
                                                                        if rev else "") + ".")
    st.markdown("**Hazır senaryo** (sensörleri otomatik doldurur)")
    sc = st.columns(5)
    for i, (key, label) in enumerate(SHORT_LABELS.items()):
        sc[i].button(label, key=f"sc_{key}", on_click=_apply_scenario, args=(key,), width="stretch",
                     help=machine.SCENARIOS[key])
    c1, c2 = st.columns(2)
    c1.number_input("Terazi (gram)", min_value=0.0, step=1.0, key="tn_agirlik")
    cam_opts = list(names) + [machine.NOT_EWASTE]
    c2.selectbox("Kameranın gördüğü", cam_opts, key="tn_kamera", format_func=lambda c: names.get(c, NOT_EWASTE_LABEL))
    c1.slider("Kamera güveni", 0.0, 1.0, step=0.01, key="tn_guven")
    c2.toggle("Metal sensörü metal algıladı", key="tn_metal")
    if st.button("Atığı makineye at", type="primary", icon=":material/move_to_inbox:"):
        reading = machine.SensorReading(
            st.session_state.tn_tur, st.session_state.tn_agirlik, st.session_state.tn_kamera,
            st.session_state.tn_guven, st.session_state.tn_metal, st.session_state.pop("tn_senaryo", None))
        try:
            with get_session() as s:
                st.session_state.tn_sonuc = machine.deposit(s, reading, uid, machine_code=code)
            st.rerun()
        except ServiceError as e:
            show_error(e)
    with get_session() as s:
        st.caption(f"Senin bakiyen (elle attıkların): {money(machine.balance(s, uid))}")
        kar = cfg.get(s, "kar_payi")
    if st.session_state.get("tn_sonuc") is not None:
        st.markdown("**Son elle attığın atığın sonucu**")
        _show_result(st.session_state.tn_sonuc, kar)


def _show_result(res: machine.DepositResult, kar: float) -> None:
    label = DEPOSIT_DECISIONS[res.decision]
    box = {"kabul": st.success, "guvenli_bolme": st.warning, "red": st.error, "inceleme": st.info}[res.decision]
    icon = {"kabul": ":material/check_circle:", "guvenli_bolme": ":material/shield:", "red": ":material/block:",
            "inceleme": ":material/hourglass_top:"}
    box(f"**{label}**  \n" + "  \n".join(res.reasons), icon=icon[res.decision])
    for c in res.checks:
        mark = ":material/check:" if c.ok else ":material/close:"
        st.markdown(f"{mark} **{c.name}**: {c.detail}")
    if res.value_lines:
        top = sorted(res.value_lines, key=lambda x: x["alt_deger"], reverse=True)[:4]
        st.markdown("**Tahmini değerli materyal** (alt sınır): " + ", ".join(
            f"{x['materyal']} {format_grams(x['miktar_g'])}" for x in top))
    if res.decision == "kabul":
        st.markdown("**Ödeme hesabı**")
        st.dataframe(pd.DataFrame([
            {"Adım": f"Materyal değeri ({num(res.payable_weight_g, 0)} g sayıldı, bileşimin alt sınırıyla)", f"Tutar ({CUR})": res.value_low},
            {"Adım": "× geri kazanım oranı", f"Tutar ({CUR})": res.recoverable_value},
            {"Adım": "− işleme ve taşıma maliyeti", f"Tutar ({CUR})": -res.processing_cost},
            {"Adım": "= Net değer", f"Tutar ({CUR})": res.net_value},
            {"Adım": "Sana ödenen" + (" (üst sınır uygulandı)" if res.capped else f" (%{(1 - kar) * 100:.0f})"), f"Tutar ({CUR})": res.payout},
            {"Adım": "İşletmede kalan", f"Tutar ({CUR})": res.operator_profit},
        ]), hide_index=True, width="stretch",
            column_config={f"Tutar ({CUR})": st.column_config.NumberColumn(format="%.3f")})
        with st.expander("Materyal ayrıntısı"):
            st.dataframe(pd.DataFrame(res.value_lines).rename(columns={
                "materyal": "Materyal", "miktar_g": "Miktar (g)", "fiyat_kg": f"Fiyat ({CUR}/kg)",
                "alt_deger": f"Değer ({CUR})", "geri_kazanim_orani": "Geri kazanım oranı", "oran_kaynagi": "Oran kaynağı",
            }), hide_index=True, width="stretch")
        st.caption("Değerler yaklaşık tahmindir; ödeme sanal bakiyedir, gerçek para değildir.")


def _history(uid: int, code: str) -> None:
    with get_session() as s:
        hist = machine.history(s, None, limit=15, machine_code=code)
        rows = [{
            "No": d.id, "Tarih": d.created_at.strftime("%d.%m %H:%M"),
            "Kişi": d.citizen_name or (d.user.username if d.user else "—"),
            "Tür": d.declared_category.name_tr, "Ağırlık (g)": d.weight_g, "Karar": DEPOSIT_DECISIONS[d.decision],
            f"Ödeme ({CUR})": d.payout, "Gerekçe": d.reasons.replace("\n", " "),
            "Senaryo (simülasyon)": machine.VISIT_SCENARIOS.get(d.scenario, "elle girildi") if d.scenario else "elle girildi",
        } for d in hist]
        st_ = machine.stats(s, None, machine_code=code)
    st.markdown("#### Bu makinenin son işlemleri")
    k = st.columns(4)
    k[0].metric("Toplam işlem", st_["islem"])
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
            k = st.columns(4)
            k[0].metric("Hile durduruldu", f"%{r['hile_durdurma_orani'] * 100:.1f}",
                        help=f"Makinenin kendi reddettiği: %{r['hile_yakalama_orani'] * 100:.1f}; kalanı operatör incelemesine düştü.")
            k[1].metric("Hileye ödeme yapıldı", f"%{r['hileye_odeme_orani'] * 100:.1f}",
                        help=f"Hile sayesinde fazladan ödenen toplam: {money(r['fazla_odeme_tl'])}")
            k[2].metric("Dürüst kişiye haksız red", f"%{r['durusta_haksiz_suphe_orani'] * 100:.1f}")
            k[3].metric("Dürüst kişi inceleme bekledi", f"%{r['durust_inceleme_orani'] * 100:.1f}")
            st.dataframe(pd.DataFrame(r["senaryolar"]).rename(columns={
                "senaryo": "Senaryo", "adet": "Adet", "kabul": "Kabul", "inceleme": "İnceleme",
                "fazla_odeme_tl": f"Fazla ödeme ({CUR})", "red_suphe": "Red (şüphe)",
                "red_deger": "Red (değersiz/veri yok)"}), hide_index=True, width="stretch")
            st.caption("Az miktarda eklenen ağırlık (tipik değerin 1,5 katına kadar) yakalanmayabilir; bu yüzden ödeme en fazla tipik "
                       "ağırlığın 1,25 katı üzerinden yapılır ve hilenin kazancı küçük kalır.")
