"""Akıllı toplama makinesinin ÇALIŞAN ŞEMASI (mavi baskı teknik çizim) ve "içeride ne yaşıyor" bölümü.

Şema yalnızca görseldir: kararı ewaste/services/machine.py verir. Burada makinenin son işlediği
atığın gerçek simülasyon değerleri (kişi, ağırlık, kamera, metal, karar, ödeme) 10 saniyelik bir
animasyonla canlandırılır. Animasyon SVG'nin kendi animasyon özelliğiyle (SMIL) çalışır.
"""

from html import escape

from ewaste import config
from ewaste.services import machine

DUR = 10  # saniye
E = 0.006

BG, GRID, INK, MUTED = "#0B2140", "#143459", "#E6F0FF", "#9DB7DA"
LINE, DIM, CYAN, AMBER, RED, OK = "#CFE3FF", "#3F6EA8", "#5CE1FF", "#FFB547", "#FF8A80", "#5CFFB0"
PART = "#7FA6D6"
CUR = config.CURRENCY

SHORT = {"cep_telefonu": "Telefon", "telefon_devre_karti": "Telefon kartı", "bilgisayar_anakarti": "Anakart",
         "elektronik_devre_karti": "Devre kartı", "dizustu_bilgisayar": "Dizüstü", "masaustu_bilgisayar": "Masaüstü PC",
         "tablet": "Tablet", "sabit_disk": "Sabit disk", "batarya_li_ion": "Pil", "sarj_cihazi": "Şarj aleti",
         "kablo": "Kablo", "kucuk_ev_aleti": "Ev aleti", "diger": "Elektronik"}
REJECT_SHORT = {"kamera_yok": "elektronik değil", "yanlis_beyan": "yanlış beyan", "metal_yok": "metal yok",
                "agirlik": "ağırlık", "cok_sik": "çok sık", "limit": "saatlik sınır", "veri_yok": "veri yok",
                "degersiz": "değersiz", "operator_red": "operatör reddetti", "dolu": "bölme dolu"}

PATH_START = [(0, "22 214"), (0.05, "22 214"), (0.12, "80 214"), (0.17, "132 291"), (0.22, "220 291"),
              (0.33, "220 291"), (0.40, "320 291"), (0.53, "320 291"), (0.58, "400 291"), (0.66, "400 291")]
PATHS = {
    "kabul": PATH_START + [(0.72, "476 326"), (0.80, "512 506"), (1, "512 506")],
    "guvenli_bolme": PATH_START + [(0.71, "476 330"), (0.75, "452 420"), (0.80, "380 458"), (0.86, "327 506"), (1, "327 506")],
    "inceleme": PATH_START + [(0.74, "440 291"), (1, "440 291")],  # bandın sonunda operatörü bekler
    "red": PATH_START + [(0.74, "300 291"), (0.80, "112 291"), (0.84, "100 330"), (0.90, "159 506"), (1, "159 506")],
}
SHAPES = {
    "phone": f'<rect x="-17" y="-10" width="34" height="20" rx="4" fill="{AMBER}"/><rect x="-12" y="-6" width="20" height="12" rx="2" fill="#FFE2A8" opacity=".7"/>',
    "rock": f'<path d="M-18 6 L-12 -9 L2 -12 L16 -5 L18 8 L4 11 Z" fill="{AMBER}"/><path d="M-6 -4 L4 -2 M-2 4 L8 3" stroke="#8A5A12" stroke-width="1.5"/>',
    "battery": f'<rect x="-14" y="-7" width="26" height="14" rx="3" fill="{AMBER}"/><rect x="12" y="-3" width="4" height="6" rx="1" fill="{AMBER}"/><path d="M-8 0 H-2 M-5 -3 V3" stroke="#8A5A12" stroke-width="1.6"/>',
    "cable": f'<circle r="12" fill="none" stroke="{AMBER}" stroke-width="5"/><circle r="5" fill="none" stroke="{AMBER}" stroke-width="3"/><path d="M10 6 L20 10" stroke="{AMBER}" stroke-width="4" stroke-linecap="round"/>',
}
PH = [(0.02, 0.17), (0.17, 0.37), (0.38, 0.55), (0.56, 0.67), (0.67, 0.80), (0.80, 0.97)]
STEP_TITLES = ["Giriş · beyan", "Tartım", "Kamera · yapay zekâ", "Metal sensörü", "Karar", "Ödeme"]


def tr_money(x: float) -> str:
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def tr_weight(g: float) -> str:
    return f"{tr_money(g / 1000)} kg" if g >= 1000 else f"{g:.0f} g"


# ------------------------------------------------------------------ veri -> sahne
def scene_from_deposit(dep, camera_threshold: float = 0.6, top_materials: list[str] | None = None) -> dict:
    """Veritabanındaki bir makine işleminden (MachineDeposit) şema için sahne bilgisi üretir."""
    code = dep.declared_category.code
    declared = SHORT.get(code, dep.declared_category.name_tr)
    rc = dep.reject_code if dep.decision == "red" else None
    w = dep.weight_g
    review = dep.decision == "inceleme"
    wbad = rc == "agirlik" or (review and "agirlik_yuksek" in (dep.review_code or ""))
    conf = round(dep.camera_confidence * 100)
    if dep.camera_label == machine.NOT_EWASTE:
        cam, cam_ok = f"Elektronik değil %{conf}", False
        shape = "rock"
    else:
        seen = SHORT.get(dep.camera_label, dep.camera_label)
        if dep.camera_confidence < camera_threshold:
            cam, cam_ok = f"Emin değil %{conf}", False
        else:
            cam, cam_ok = f"{seen} %{conf}", dep.camera_label == code
        shape = "battery" if code == "batarya_li_ion" else ("cable" if code in ("kablo", "sarj_cihazi") else "phone")
    if rc in ("kamera_yok", "yanlis_beyan"):
        cam_ok = False
    if dep.decision == "kabul":
        decision, dcol, pay = "KABUL", OK, f"+{tr_money(dep.payout)} {CUR}"
        result = ("coin", f"+{tr_money(dep.payout)} {CUR}")
        target, flap = 2, -32
    elif dep.decision == "guvenli_bolme":
        decision, dcol, pay = "GÜVENLİ KUTU", AMBER, "ödeme yok"
        result = ("pil", "Güvenli kutu")
        target, flap = 1, 32
    elif review:
        decision, dcol, pay = "İNCELEME", CYAN, "operatör bekleniyor"
        result = ("bekle", "Operatör bekleniyor")
        target, flap = -1, 0
    else:
        decision, dcol, pay = f"RET · {REJECT_SHORT.get(rc, 'red')}", RED, f"0,00 {CUR}"
        result = ("ret", "RET · iade edildi")
        target, flap = 0, 0
    who = dep.citizen_name or (dep.user.username if dep.user else "Kullanıcı")
    return {
        "id": dep.id, "who": who, "declared": declared, "decision_raw": dep.decision, "reject_code": rc,
        "reasons": dep.reasons or "", "shape": shape, "path": PATHS[dep.decision], "flap": flap,
        "weights": [tr_weight(w * 0.28), tr_weight(w * 0.65), tr_weight(w)], "weight_text": tr_weight(w),
        "wbad": wbad, "cam": cam, "cam_ok": cam_ok, "metal": bool(dep.metal_detected),
        "vals": [declared.lower(), tr_weight(w) + (" · fazla" if wbad else ""), cam,
                 "Metal var" if dep.metal_detected else "Metal yok", decision, pay],
        "bad": [False, wbad, not cam_ok, not dep.metal_detected, dep.decision == "red", False],
        "decision": decision, "dcol": dcol, "result": result, "target": target,
        "payout": dep.payout, "proposed": dep.proposed_payout or 0.0, "time": dep.created_at.strftime("%d.%m.%Y %H:%M:%S"),
        "top_materials": top_materials or [],
    }


# ------------------------------------------------------------------ SMIL yardımcıları
def _pts(points):
    return ";".join(f"{t:.3f}" for t, _ in points), ";".join(str(v) for _, v in points)


def _anim(attr, points):
    kt, vals = _pts(points)
    return (f'<animate attributeName="{attr}" dur="{DUR}s" repeatCount="indefinite" calcMode="linear" '
            f'keyTimes="{kt}" values="{vals}"/>')


def _anim_tr(kind, points):
    kt, vals = _pts(points)
    return (f'<animateTransform attributeName="transform" type="{kind}" dur="{DUR}s" repeatCount="indefinite" '
            f'calcMode="linear" keyTimes="{kt}" values="{vals}"/>')


def _win(a, b, off="0", on="1"):
    pts = [(0, off) if a > 0 else (0, on)]
    if a > 0:
        pts += [(a, off), (a + E, on)]
    pts += [(b - E, on), (b, off), (1, off)] if b < 1 else [(1, on)]
    out = []
    for t, v in pts:
        if out and t <= out[-1][0]:
            continue
        out.append((t, v))
    return out


def _show(a, b=0.97, attr="opacity", off="0", on="1"):
    return _anim(attr, _win(a, b, off, on))


# ------------------------------------------------------------------ şema
def _svg(sc: dict | None, code: str = "E-1") -> str:
    idle = sc is None
    s = [f'<svg viewBox="0 0 960 640" xmlns="http://www.w3.org/2000/svg" role="img" '
         f'aria-label="Akıllı toplama makinesi çalışma şeması">']
    s.append(f"""<defs>
<pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse"><path d="M20 0 H0 V20" fill="none" stroke="{GRID}" stroke-width="1"/></pattern>
<pattern id="hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="#0E2A50"/><line x1="0" y1="0" x2="0" y2="8" stroke="{DIM}" stroke-width="1.4"/></pattern>
<marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10 Z" fill="{RED}"/></marker>
<filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<clipPath id="scope"><rect x="296" y="366" width="110" height="44" rx="4"/></clipPath>
</defs>""")
    s.append(f'<rect width="960" height="640" fill="{BG}"/><rect width="960" height="640" fill="url(#grid)"/>')
    s.append(f'<rect x="14" y="14" width="932" height="612" fill="none" stroke="{LINE}" stroke-width="1" opacity=".5"/>')
    s.append(f'<text x="40" y="50" font-size="22" font-weight="800" letter-spacing="1" fill="{INK}">ECO-NOKTA {escape(code)} · KESİT A-A</text>')
    s.append(f'<text x="40" y="74" font-size="12" font-family="ui-monospace, Consolas, monospace" fill="{MUTED}">'
             'çalışma şeması · atık yolu turuncu · veri yolu mavi · ölçüler temsilidir</text>')
    chip = "MAKİNE BEKLİYOR" if idle else f"İŞLEM #{sc['id']}"
    chip_col = MUTED if idle else sc["dcol"]
    s.append(f'<rect x="440" y="30" width="250" height="30" rx="15" fill="#0E2A50" stroke="{chip_col}" stroke-width="1.2"/>')
    s.append(f'<text x="458" y="50" font-size="12.5" font-weight="700" fill="{INK}"><tspan fill="{chip_col}" '
             f'font-family="ui-monospace, Consolas, monospace">{chip}</tspan>'
             + ("" if idle else f'  {escape(sc["decision"].title() if sc["decision_raw"] not in ("red", "inceleme") else ("İncelemede" if sc["decision_raw"] == "inceleme" else "Reddedildi"))}')
             + '</text>')

    g = ['<g filter="url(#glow)">']
    g.append(f'<rect x="40" y="100" width="600" height="500" rx="26" fill="url(#hatch)" stroke="{LINE}" stroke-width="1.6"/>')
    g.append(f'<path d="M40 144 V126 a26 26 0 0 1 26 -26 H614 a26 26 0 0 1 26 26 V144 Z" fill="#123563" stroke="{LINE}" stroke-width="1.6"/>')
    g.append(f'<text x="64" y="128" font-size="14" font-weight="800" letter-spacing="2" fill="{LINE}">ECO-NOKTA {escape(code)}</text>')
    g.append(f'<text x="252" y="128" font-size="12" fill="{LINE}" opacity=".75">akıllı e-atık toplama makinesi</text>')
    led_end = {"kabul": OK, "guvenli_bolme": AMBER, "red": RED, "inceleme": CYAN}.get(None if idle else sc["decision_raw"], "#3F5B80")
    led = "" if idle else _anim("fill", [(0, "#3F5B80"), (0.12, "#3F5B80"), (0.14, AMBER), (0.68, AMBER),
                                         (0.70, led_end), (0.97, led_end), (1, "#3F5B80")])
    g.append(f'<circle cx="612" cy="122" r="8" fill="#3F5B80">{led}</circle>')
    g.append(f'<text x="598" y="127" text-anchor="end" font-size="11" fill="{LINE}" opacity=".8">durum</text>')
    g.append(f'<rect x="64" y="160" width="552" height="420" rx="16" fill="#0B2445" stroke="{DIM}" stroke-width="1.5"/>')
    g.append(f'<g stroke="{MUTED}" stroke-width="1" stroke-dasharray="14 4 2 4" opacity=".55">'
             '<line x1="320" y1="150" x2="320" y2="350"/><line x1="76" y1="316" x2="500" y2="316"/>'
             '<line x1="400" y1="262" x2="400" y2="362"/></g>')
    data = [("M280 378 C 360 360, 470 270, 520 220", PH[1]), ("M344 186 C 420 150, 460 170, 492 186", PH[2]),
            ("M411 282 C 430 246, 520 250, 540 220", PH[3]), ("M570 220 C 590 270, 540 300, 484 322", PH[4]),
            ("M606 190 H690", PH[5])]
    for d, (a, b) in data:
        g.append(f'<path d="{d}" fill="none" stroke="{DIM}" stroke-width="1.4" stroke-dasharray="3 4"/>')
        if not idle:
            g.append(f'<path d="{d}" fill="none" stroke="{CYAN}" stroke-width="2.4" stroke-dasharray="8 10" opacity="0">'
                     '<animate attributeName="stroke-dashoffset" from="0" to="-36" dur=".6s" repeatCount="indefinite"/>'
                     + _show(a, b) + '</path>')
    g.append(f'<rect x="492" y="168" width="114" height="52" rx="8" fill="#0E2A50" stroke="{CYAN}" stroke-width="1.4"/>')
    if not idle:
        g.append(f'<rect x="492" y="168" width="114" height="52" rx="8" fill="{CYAN}" opacity="0">{_show(0.17, 0.80, on=".14")}</rect>')
    g.append(f'<text x="549" y="189" text-anchor="middle" font-size="10" font-weight="800" letter-spacing="1" fill="{CYAN}">KONTROL KARTI</text>'
             f'<text x="549" y="207" text-anchor="middle" font-size="10.5" fill="{MUTED}">yapay zekâ modeli</text>')
    # giriş kapağı
    g.append('<rect x="34" y="188" width="34" height="52" fill="#0B2445"/>')
    door = "" if idle else _anim_tr("rotate", [(0, "0 40 188"), (0.05, "0 40 188"), (0.09, "-75 40 188"),
                                               (0.16, "-75 40 188"), (0.21, "0 40 188"), (1, "0 40 188")])
    g.append(f'<line x1="40" y1="188" x2="40" y2="240" stroke="{AMBER}" stroke-width="5" stroke-linecap="round">{door}</line>')
    g.append(f'<path d="M64 240 L118 296" stroke="{PART}" stroke-width="2.6" stroke-linecap="round"/>')
    # bant
    g.append(f'<rect x="96" y="302" width="368" height="28" rx="14" fill="{BG}" stroke="{LINE}" stroke-width="1.6"/>')
    belt = '' if idle else '<animate attributeName="stroke-dashoffset" from="0" to="-20" dur="0.5s" repeatCount="indefinite"/>'
    g.append(f'<line x1="110" y1="303" x2="450" y2="303" stroke="#7FB2F0" stroke-width="3" stroke-dasharray="10 10">{belt}</line>')
    for cx in (110, 450):
        spin = "" if idle else (f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} 316" '
                                f'to="360 {cx} 316" dur="1.2s" repeatCount="indefinite"/>')
        g.append(f'<g><circle cx="{cx}" cy="316" r="12" fill="{PART}" stroke="{LINE}" stroke-width="1.2"/>'
                 f'<path d="M{cx-9} 316 H{cx+9} M{cx} 307 V325" stroke="{BG}" stroke-width="2.5"/>{spin}</g>')
    # terazi
    g.append(f'<rect x="168" y="332" width="14" height="18" fill="{PART}"/><rect x="258" y="332" width="14" height="18" fill="{PART}"/>')
    g.append(f'<rect x="150" y="350" width="140" height="9" rx="3" fill="{PART}"/>')
    g.append(f'<rect x="160" y="370" width="120" height="38" rx="7" fill="#061629" stroke="{PART}" stroke-width="1.5"/>')
    mono = 'font-family="ui-monospace, Consolas, monospace"'
    if idle:
        g.append(f'<text x="220" y="396" text-anchor="middle" {mono} font-size="18" font-weight="700" fill="{CYAN}">0 g</text>')
    else:
        steps = [("0 g", 0.0, 0.22)] + list(zip(sc["weights"], (0.22, 0.25, 0.28), (0.25, 0.28, 0.97)))
        for i, (txt, a, b) in enumerate(steps):
            col = RED if (sc["wbad"] and i == 3) else CYAN
            size = 18 if len(txt) <= 8 else 15
            g.append(f'<text x="220" y="396" text-anchor="middle" {mono} font-size="{size}" font-weight="700" '
                     f'fill="{col}" opacity="0">{escape(txt)}{_show(a, b)}</text>')
        if sc["wbad"]:
            g.append(f'<g opacity="0">{_show(0.30)}<rect x="160" y="416" width="120" height="22" rx="11" fill="#2A1C34" stroke="{RED}"/>'
                     f'<text x="220" y="431" text-anchor="middle" font-size="11" font-weight="700" fill="{RED}">bu tür için çok ağır</text></g>')
    # kamera
    g.append(f'<rect x="316" y="160" width="8" height="18" fill="{PART}"/>')
    g.append(f'<rect x="296" y="176" width="48" height="30" rx="7" fill="#061629" stroke="{PART}" stroke-width="1.5"/>')
    g.append(f'<circle cx="320" cy="206" r="8" fill="{CYAN}"/>')
    if not idle:
        col = CYAN if sc["cam_ok"] else RED
        g.append(f'<g opacity="0">{_show(0.40, 0.56)}<polygon points="320,212 280,300 360,300" fill="{CYAN}" opacity=".22"/>'
                 f'<line x1="286" x2="354" y1="230" y2="230" stroke="{CYAN}" stroke-width="2">'
                 '<animate attributeName="y1" values="222;298;222" dur="1s" repeatCount="indefinite"/>'
                 '<animate attributeName="y2" values="222;298;222" dur="1s" repeatCount="indefinite"/></line></g>')
        g.append(f'<g opacity="0">{_show(0.45, 0.56)}<path d="M294 284 v-10 h10 M336 274 h10 v10 M346 300 v10 h-10 M304 310 h-10 v-10" '
                 f'fill="none" stroke="{col}" stroke-width="2"/></g>')
        g.append(f'<g opacity="0">{_show(0.47)}<rect x="352" y="178" width="132" height="26" rx="13" fill="#102F57" stroke="{col}" stroke-width="1"/>'
                 f'<text x="418" y="195" text-anchor="middle" font-size="12" font-weight="700" fill="{col}">{escape(sc["cam"])}</text></g>')
    # metal sensörü + osiloskop
    g.append(f'<ellipse cx="400" cy="316" rx="11" ry="34" fill="none" stroke="{AMBER}" stroke-width="4"/>')
    g.append(f'<rect x="296" y="366" width="110" height="44" rx="4" fill="#061629" stroke="{PART}" stroke-width="1.2"/>')
    g.append(f'<text x="298" y="424" font-size="9.5" {mono} fill="{MUTED}">METAL SİNYALİ</text>')
    g.append(f'<line x1="300" y1="388" x2="402" y2="388" stroke="{DIM}" stroke-width="1.5"/>')
    if not idle and sc["metal"]:
        g.append(f'<g opacity="0">{_show(0.56, 0.68)}<ellipse cx="400" cy="316" rx="11" ry="34" fill="none" stroke="{AMBER}" stroke-width="2">'
                 '<animate attributeName="rx" values="11;30" dur="0.7s" repeatCount="indefinite"/>'
                 '<animate attributeName="ry" values="34;52" dur="0.7s" repeatCount="indefinite"/>'
                 '<animate attributeName="opacity" values="0.9;0" dur="0.7s" repeatCount="indefinite"/></ellipse></g>')
        wave = "M290 388 " + " ".join(f"q 6 {-14 if i % 2 == 0 else 14} 12 0" for i in range(20))
        g.append(f'<g clip-path="url(#scope)"><g opacity="0">{_show(0.56)}<path d="{wave}" fill="none" stroke="{AMBER}" stroke-width="2">'
                 '<animateTransform attributeName="transform" type="translate" from="0 0" to="-24 0" dur=".5s" repeatCount="indefinite"/></path></g></g>')
    if not idle:
        col = AMBER if sc["metal"] else RED
        g.append(f'<g opacity="0">{_show(0.60)}<rect x="356" y="236" width="88" height="24" rx="12" fill="#102F57" stroke="{col}" stroke-width="1"/>'
                 f'<text x="400" y="252" text-anchor="middle" font-size="11.5" font-weight="700" fill="{col}">'
                 f'{"Metal var" if sc["metal"] else "Metal yok"}</text></g>')
    # yönlendirme kapağı + pil kaydırağı
    flap = "" if idle else _anim_tr("rotate", [(0, "0 478 324"), (0.64, "0 478 324"), (0.70, f"{sc['flap']} 478 324"),
                                               (0.86, f"{sc['flap']} 478 324"), (0.92, "0 478 324"), (1, "0 478 324")])
    g.append(f'<line x1="478" y1="324" x2="478" y2="404" stroke="{CYAN}" stroke-width="6" stroke-linecap="round">{flap}</line>')
    g.append(f'<circle cx="478" cy="324" r="6" fill="{PART}"/>')
    g.append(f'<path d="M466 412 L372 462" stroke="{PART}" stroke-width="2.6" stroke-linecap="round"/>')
    # bölmeler
    bins = [(84, 150, "İade kanalı", ("#2A1C34", RED)), (252, 150, "Pil · güvenli kutu", ("#2B2A26", AMBER)),
            (420, 180, "Değerli atık", ("#0F3340", CYAN))]
    for j, (x, w, label, (fill, st)) in enumerate(bins):
        g.append(f'<path d="M{x} 470 H{x+w} L{x+w-10} 566 H{x+10} Z" fill="{fill}" stroke="{st}" stroke-width="1.6" stroke-linejoin="round"/>')
        if not idle and sc["target"] == j:
            g.append(f'<path d="M{x} 470 H{x+w} L{x+w-10} 566 H{x+10} Z" fill="{st}" opacity="0">{_show(0.82, on=".18")}</path>')
        g.append(f'<text x="{x + w / 2}" y="556" text-anchor="middle" font-size="12.5" font-weight="700" fill="{st}">{label}</text>')
    g.append(f'<path d="M84 500 H60" stroke="{RED}" stroke-width="2" marker-end="url(#arr)"/>')
    if not idle:
        g.append('<g opacity="0">' + _anim_tr("translate", sc["path"])
                 + _anim("opacity", [(0, 0), (0.03, 1), (0.93, 1), (0.99, 0), (1, 0)]) + SHAPES[sc["shape"]] + '</g>')
        kind, txt = sc["result"]
        if kind == "coin":
            body = (f'<g>{_anim_tr("translate", [(0, "0 0"), (0.82, "0 0"), (0.97, "0 -26"), (1, "0 -26")])}'
                    f'<circle cx="512" cy="452" r="13" fill="#E8A25B" stroke="#C47A2C" stroke-width="2"/>'
                    f'<text x="512" y="457" text-anchor="middle" font-size="13" font-weight="800" fill="#7A4A12">₺</text>'
                    f'<text x="534" y="457" font-size="15" font-weight="800" fill="{OK}">{escape(txt)}</text></g>')
        elif kind == "ret":
            body = (f'<rect x="96" y="444" width="126" height="26" rx="13" fill="#2A1C34" stroke="{RED}"/>'
                    f'<text x="159" y="461" text-anchor="middle" font-size="12" font-weight="800" fill="{RED}">{txt}</text>')
        elif kind == "bekle":
            body = (f'<rect x="352" y="332" width="116" height="24" rx="12" fill="#102F57" stroke="{CYAN}"/>'
                    f'<text x="410" y="348" text-anchor="middle" font-size="10.5" font-weight="800" fill="{CYAN}">{txt}</text>')
        else:
            body = (f'<rect x="246" y="436" width="110" height="26" rx="13" fill="#2B2A26" stroke="{AMBER}"/>'
                    f'<text x="301" y="453" text-anchor="middle" font-size="12" font-weight="800" fill="{AMBER}">{txt}</text>')
        g.append(f'<g opacity="0">{_show(0.82)}{body}</g>')
    badges = [(92, 176, "GİRİŞ", 108, 180, "start"), (148, 389, "TERAZİ", 130, 393, "end"),
              (270, 190, "KAMERA", 254, 194, "end"), (436, 290, "METAL", 452, 294, "start"),
              (524, 344, "YÖNLENDİRİCİ", 540, 348, "start"), (600, 486, "", 0, 0, "start")]
    for i, ((bx, by, lab, lx, ly, anc), (a, b)) in enumerate(zip(badges, PH)):
        f1 = "" if idle else _show(a, b, "fill", BG, CYAN)
        f2 = "" if idle else _show(a, b, "fill", CYAN, BG)
        g.append(f'<circle cx="{bx}" cy="{by}" r="12" fill="{BG}" stroke="{CYAN}" stroke-width="2">{f1}</circle>')
        g.append(f'<text x="{bx}" y="{by + 4.5}" text-anchor="middle" font-size="12" font-weight="800" fill="{CYAN}">{i + 1}{f2}</text>')
        if lab:
            g.append(f'<text x="{lx}" y="{ly}" text-anchor="{anc}" font-size="9.5" font-weight="700" letter-spacing="1" '
                     f'{mono} fill="{MUTED}">{lab}</text>')
    g.append('</g>')
    s += g
    s.append(f'<g stroke="{MUTED}" stroke-width="1" {mono} font-size="11" fill="{MUTED}">'
             '<line x1="40" y1="614" x2="640" y2="614"/><line x1="40" y1="606" x2="40" y2="622"/><line x1="640" y1="606" x2="640" y2="622"/>'
             '<text x="340" y="610" text-anchor="middle" stroke="none">600 mm</text>'
             '<line x1="652" y1="100" x2="652" y2="600"/><line x1="644" y1="100" x2="660" y2="100"/><line x1="644" y1="600" x2="660" y2="600"/>'
             '<text x="0" y="0" stroke="none" transform="translate(666 350) rotate(90)" text-anchor="middle">500 mm</text></g>')
    # parça listesi (canlı)
    x0, y0, w = 690, 100, 236
    s.append(f'<rect x="{x0}" y="{y0}" width="{w}" height="500" fill="#0B2445" stroke="{LINE}" stroke-width="1.2"/>')
    s.append(f'<text x="{x0 + 16}" y="{y0 + 27}" font-size="11" font-weight="800" letter-spacing="2.5" fill="{CYAN}">PARÇA LİSTESİ · CANLI</text>')
    s.append(f'<line x1="{x0}" y1="{y0 + 40}" x2="{x0 + w}" y2="{y0 + 40}" stroke="{LINE}" opacity=".6"/>')
    for i, (title, (a, b)) in enumerate(zip(STEP_TITLES, PH)):
        y = y0 + 40 + i * 50
        if not idle:
            s.append(f'<rect x="{x0 + 1}" y="{y + 1}" width="{w - 2}" height="48" fill="{CYAN}" opacity="0">{_show(a, b, on=".16")}</rect>')
        s.append(f'<line x1="{x0}" y1="{y + 50}" x2="{x0 + w}" y2="{y + 50}" stroke="{LINE}" opacity=".3"/>')
        s.append(f'<text x="{x0 + 16}" y="{y + 30}" {mono} font-size="13" font-weight="700" fill="{CYAN}">{i + 1:02d}</text>')
        s.append(f'<text x="{x0 + 50}" y="{y + 20}" font-size="12" fill="{MUTED}">{title}</text>')
        wait = "" if idle else _show(a + 0.03, off="1", on="0")
        s.append(f'<text x="{x0 + 50}" y="{y + 39}" {mono} font-size="13" fill="{DIM}">bekliyor{wait}</text>')
        if not idle:
            col = RED if sc["bad"][i] else INK
            if i == 4:
                col = sc["dcol"]
            if i == 5:
                col = OK if sc["result"][0] == "coin" else MUTED
            s.append(f'<text x="{x0 + 50}" y="{y + 39}" {mono} font-size="13" font-weight="700" fill="{col}" opacity="0">'
                     f'{escape(sc["vals"][i])}{_show(a + 0.03)}</text>')
    yb = y0 + 40 + 6 * 50
    s.append(f'<line x1="{x0}" y1="{yb}" x2="{x0 + w}" y2="{yb}" stroke="{LINE}" opacity=".6"/>')
    s.append(f'<line x1="{x0 + 92}" y1="{yb}" x2="{x0 + 92}" y2="600" stroke="{LINE}" opacity=".3"/>')
    rows = [("PROJE", "E-atık platformu"), ("ÇİZİM", "M-01 · 1:10 · Rev. A"), ("ÇİZEN", "M. A. Orta"),
            ("KONTROL", "A. M. Emir"), ("ZAMAN", "—" if idle else sc["time"]), ("ZİYARETÇİ", "—" if idle else sc["who"])]
    for i, (k, v) in enumerate(rows):
        y = yb + 20 + i * 19
        s.append(f'<text x="{x0 + 12}" y="{y}" {mono} font-size="10" fill="{DIM}">{k}</text>'
                 f'<text x="{x0 + 102}" y="{y}" {mono} font-size="10.5" font-weight="{700 if k == "ZİYARETÇİ" else 400}" '
                 f'fill="{INK if k == "ZİYARETÇİ" else MUTED}">{escape(v)}</text>')
    s.append('</svg>')
    return "".join(s)


def build_html(sc: dict | None, code: str = "E-1") -> str:
    """Şemayı tek başına çalışan bir HTML sayfası olarak döndürür (st.iframe ile gösterilir)."""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;background:{BG};font-family:system-ui,-apple-system,'Segoe UI',sans-serif}}
svg{{display:block;width:100%;height:auto;max-height:620px;margin:0 auto}}
.bar{{display:flex;justify-content:center;gap:10px;padding:8px 0 10px}}
button{{font:inherit;font-size:13px;padding:6px 14px;border-radius:8px;border:1px solid {DIM};
background:#0E2A50;color:{INK};cursor:pointer}}
button:hover{{border-color:{CYAN}}}
</style></head><body>
{_svg(sc, code)}
<div class="bar"><button onclick="var s=document.querySelector('svg');s.setCurrentTime(0);s.unpauseAnimations()">Tekrar oynat</button>
<button onclick="var s=document.querySelector('svg');if(s.animationsPaused()){{s.unpauseAnimations();this.textContent='Durdur'}}else{{s.pauseAnimations();this.textContent='Devam'}}">Durdur</button></div>
</body></html>"""


# ------------------------------------------------------------------ içeride ne yaşıyor
def journey_html(sc: dict, colors: dict) -> str:
    """M6 tasarımı: atığın makinenin içindeki 5 adımlık yolculuğu, son işlemin gerçek değerleriyle."""
    bg, card, border, ink, muted, primary = (colors[k] for k in ("bg", "card", "border", "ink", "muted", "primary"))
    rc = sc["reject_code"]
    order = [("Kamera", rc in ("kamera_yok", "yanlis_beyan") or (sc["decision_raw"] == "inceleme" and not sc["cam_ok"])), ("Metal", rc == "metal_yok"),
             ("Ağırlık", sc["wbad"]), ("Sıklık", rc in ("cok_sik", "limit"))]
    checks, failed = [], False
    for name, bad in order:
        if failed:
            checks.append(f'<li class="skip">– {name} (bakılmadı)</li>')
        elif bad:
            checks.append(f'<li class="bad">✗ {name}</li>')
            failed = sc["decision_raw"] == "red"  # incelemede diğer kontroller de yapılmıştır
        else:
            checks.append(f'<li class="ok">✓ {name}</li>')
    if sc["decision_raw"] == "kabul":
        mats = ", ".join(sc["top_materials"][:3]) or "değerli metaller"
        pay_title, pay_text, pay_cls = f"+{tr_money(sc['payout'])} {CUR}", f"İçindeki {mats} tahmini değerinden.", "ok"
        result = f"Kabul edildi · {escape(sc['who'])} bakiyesine {tr_money(sc['payout'])} {CUR} eklendi"
    elif sc["decision_raw"] == "guvenli_bolme":
        pay_title, pay_text, pay_cls = "Ödeme yok", "Pil yangın riski taşır; güvenli kutuda ayrı toplanır.", "warn"
        result = "Güvenli bölmeye alındı · ödeme yapılmadı"
    elif sc["decision_raw"] == "inceleme":
        pay_title, pay_cls = "İncelemede", "warn"
        pay_text = f"Operatör onaylarsa {tr_money(sc['proposed'])} {CUR} ödenecek."
        result = "Operatör incelemesine alındı · henüz ödeme yok"
    else:
        pay_title, pay_text, pay_cls = "Geri verildi", escape(sc["reasons"].split("\n")[0]), "bad"
        result = f"Reddedildi ({REJECT_SHORT.get(rc, 'red')}) · atık iade kanalından geri verildi"
    scale_note = "Bu tür için fazla ağır." if sc["wbad"] else "Tür için beklenen aralık kontrol edilir."
    cards = [
        ("1 · GELİŞ", f"{escape(sc['who'])} atığını bırakır", f"Ekrandan türünü seçer: “{escape(sc['declared'].lower())}”.", ""),
        ("2 · TARTIM", f"Terazi {escape(sc['weight_text'])} ölçer", scale_note, "bad" if sc["wbad"] else ""),
        ("3 · TANIMA", f"Kamera: {escape(sc['cam'])}", "Yapay zekâ görüntüyü beyanla karşılaştırır.", "" if sc["cam_ok"] else "bad"),
        ("4 · KONTROL", "Hile kontrolleri", f'<ul>{"".join(checks)}</ul>', ""),
        ("5 · SONUÇ", pay_title, pay_text, pay_cls),
    ]
    html_cards = "".join(
        f'<div class="card" style="animation-delay:{i * 2}s"><span class="step">{t}</span>'
        f'<span class="title {cls}">{h}</span><span class="text">{x}</span></div>'
        for i, (t, h, x, cls) in enumerate(cards))
    bar_bg = {"kabul": primary, "guvenli_bolme": "#B7791F", "red": "#B0332A", "inceleme": "#2F6690"}[sc["decision_raw"]]
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;background:{bg};font-family:system-ui,-apple-system,'Segoe UI',sans-serif;color:{ink}}}
.wrap{{padding:4px 2px 8px}}
.grid{{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}}
.card{{background:{card};border:2px solid {border};border-radius:16px;padding:14px;display:flex;flex-direction:column;
gap:8px;min-height:150px;animation:act 10s ease-in-out infinite}}
@keyframes act{{0%,18%{{border-color:{primary};transform:translateY(-6px);box-shadow:0 10px 22px rgba(0,0,0,.12)}}
22%,100%{{border-color:{border};transform:none;box-shadow:none}}}}
.step{{font-size:11px;font-weight:800;letter-spacing:1px;color:{primary}}}
.title{{font-size:15px;font-weight:700}}
.title.ok{{color:{primary}}} .title.bad{{color:#D2483D}} .title.warn{{color:#C27A12}}
.text{{font-size:13px;line-height:1.45;color:{muted}}}
ul{{list-style:none;margin:0;padding:0;font-size:13px;line-height:1.6}}
li.ok{{color:{primary}}} li.bad{{color:#D2483D;font-weight:700}} li.skip{{color:{muted};opacity:.7}}
.track{{height:6px;background:{border};border-radius:3px;overflow:hidden;margin:14px 0 12px}}
.fill{{height:6px;background:{primary};transform-origin:left;animation:bar 10s linear infinite}}
@keyframes bar{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
.result{{background:{bar_bg};color:#fff;border-radius:14px;padding:12px 18px;font-weight:700;font-size:15px}}
@media (max-width:700px){{.grid{{grid-template-columns:1fr 1fr}}}}
</style></head><body><div class="wrap">
<div class="grid">{html_cards}</div>
<div class="track"><div class="fill"></div></div>
<div class="result">Sonuç: {result}</div>
</div></body></html>"""
