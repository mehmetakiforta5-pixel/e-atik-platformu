"""Akıllı toplama makinesinin şeması ve çalışma animasyonu (SVG + JavaScript).

Animasyon yalnızca görseldir: kararlar ewaste/services/machine.py içinde verilir,
burada o kararın adım adım nasıl ilerlediği canlandırılır.
"""

import json

from ui import THEMES, current_theme

COLORS = {
    "acik": {"bg": "#FFFFFF", "body": "#EEF3EF", "line": "#9DB3A5", "text": "#17221C", "muted": "#4F5E55",
             "screen": "#0F1A16", "screenText": "#8FE0B8"},
    "koyu": {"bg": "#13201C", "body": "#1A2924", "line": "#3E5A4E", "text": "#E6EEEA", "muted": "#9DB0A7",
             "screen": "#07100D", "screenText": "#8FE0B8"},
}

SHORT = {"cep_telefonu": "Telefon", "telefon_devre_karti": "Kart", "bilgisayar_anakarti": "Anakart",
         "elektronik_devre_karti": "Kart", "dizustu_bilgisayar": "Laptop", "masaustu_bilgisayar": "PC",
         "tablet": "Tablet", "sabit_disk": "HDD", "batarya_li_ion": "Pil", "sarj_cihazi": "Şarj",
         "kablo": "Kablo", "kucuk_ev_aleti": "Alet", "diger": "Atık"}


def build_html(data: dict | None) -> str:
    """data None ise makine boşta bekler; doluysa animasyon oynar.

    data: person, item_code, weight_g, checks[{name, ok, detail}], decision, decision_label, payout_text
    """
    c = COLORS[current_theme()]
    primary = THEMES[current_theme()]["primaryColor"]
    payload = json.dumps(data or {}, ensure_ascii=False).replace("</", "<\\/")
    item = SHORT.get((data or {}).get("item_code", ""), "Atık")
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:{c['bg']};font-family:system-ui,-apple-system,'Segoe UI',sans-serif;color:{c['text']}}}
svg text{{font-family:inherit}}
.lbl{{font-size:12px;fill:{c['muted']}}}
.num{{font-size:11px;font-weight:700;fill:{c['bg']}}}
button{{font:inherit;font-size:13px;padding:6px 14px;border-radius:8px;border:1px solid {c['line']};
background:{c['body']};color:{c['text']};cursor:pointer}}
</style></head><body>
<svg viewBox="0 0 900 430" width="100%" role="img" aria-label="Akıllı toplama makinesi şeması">
  <!-- kişi -->
  <g id="person" transform="translate(55,200)">
    <circle cx="0" cy="0" r="16" fill="{c['line']}"/>
    <rect x="-18" y="20" width="36" height="58" rx="14" fill="{c['line']}"/>
    <text id="pname" x="0" y="100" text-anchor="middle" font-size="13" font-weight="600" fill="{c['text']}"></text>
    <text id="pbal" x="0" y="118" text-anchor="middle" font-size="12" fill="{primary}"></text>
  </g>
  <!-- gövde -->
  <rect x="140" y="55" width="720" height="345" rx="22" fill="{c['body']}" stroke="{c['line']}" stroke-width="2"/>
  <!-- durum ışıkları -->
  <circle id="l_g" cx="185" cy="85" r="9" fill="{c['line']}"/>
  <circle id="l_y" cx="210" cy="85" r="9" fill="{c['line']}"/>
  <circle id="l_r" cx="235" cy="85" r="9" fill="{c['line']}"/>
  <!-- 1 giriş kapağı -->
  <rect x="140" y="215" width="16" height="70" fill="{c['bg']}" stroke="{c['line']}"/>
  <rect id="door" x="140" y="215" width="16" height="70" fill="{c['line']}"/>
  <!-- 2 konveyör bant -->
  <rect x="160" y="280" width="470" height="14" rx="7" fill="{c['line']}"/>
  <g fill="{c['bg']}" stroke="{c['line']}">
    <circle cx="170" cy="287" r="6"/><circle cx="250" cy="287" r="6"/><circle cx="330" cy="287" r="6"/>
    <circle cx="410" cy="287" r="6"/><circle cx="490" cy="287" r="6"/><circle cx="570" cy="287" r="6"/>
    <circle cx="620" cy="287" r="6"/>
  </g>
  <!-- 3 terazi -->
  <rect x="245" y="296" width="110" height="10" fill="{c['muted']}"/>
  <rect x="265" y="310" width="70" height="26" rx="5" fill="{c['screen']}"/>
  <text id="scale" x="300" y="328" text-anchor="middle" font-size="13" font-weight="700" fill="{c['screenText']}">0 g</text>
  <!-- 4 kamera -->
  <rect x="420" y="70" width="44" height="30" rx="6" fill="{c['muted']}"/>
  <circle cx="442" cy="100" r="9" fill="{c['screen']}" stroke="{c['line']}" stroke-width="2"/>
  <polygon id="beam" points="442,108 400,278 484,278" fill="{primary}" opacity="0"/>
  <!-- 5 metal sensörü -->
  <path id="coil" d="M500 280 v-50 a30 30 0 0 1 60 0 v50" fill="none" stroke="{c['muted']}" stroke-width="7"/>
  <!-- 6 kontrol ünitesi -->
  <rect x="640" y="72" width="205" height="162" rx="10" fill="{c['screen']}"/>
  <text x="652" y="92" font-size="11" fill="{c['muted']}">KONTROL ÜNİTESİ · YAPAY ZEKÂ</text>
  <g id="screen" font-size="12" fill="{c['screenText']}"></g>
  <!-- 7 ayrıştırma kapağı -->
  <line id="flap" x1="632" y1="287" x2="672" y2="287" stroke="{c['muted']}" stroke-width="6" stroke-linecap="round"/>
  <!-- 8 bölmeler -->
  <rect x="650" y="300" width="90" height="85" rx="8" fill="{c['bg']}" stroke="{c['line']}" stroke-width="2"/>
  <text x="695" y="398" text-anchor="middle" class="lbl" font-size="11">Değerli atık</text>
  <rect x="755" y="300" width="90" height="85" rx="8" fill="{c['bg']}" stroke="{c['line']}" stroke-width="2"/>
  <text x="800" y="398" text-anchor="middle" class="lbl" font-size="11">Güvenli bölme</text>
  <text id="iade" x="190" y="240" class="lbl" opacity="0">← İADE</text>
  <!-- numaralı etiketler -->
  <g>
    <circle cx="148" cy="205" r="9" fill="{primary}"/><text x="148" y="209" text-anchor="middle" class="num">1</text>
    <text x="160" y="204" class="lbl">Giriş kapağı</text>
    <circle cx="200" cy="350" r="9" fill="{primary}"/><text x="200" y="354" text-anchor="middle" class="num">2</text>
    <text x="212" y="355" class="lbl">Bant</text>
    <circle cx="353" cy="323" r="9" fill="{primary}"/><text x="353" y="327" text-anchor="middle" class="num">3</text>
    <text x="365" y="328" class="lbl">Terazi</text>
    <circle cx="476" cy="80" r="9" fill="{primary}"/><text x="476" y="84" text-anchor="middle" class="num">4</text>
    <text x="488" y="85" class="lbl">Kamera</text>
    <circle cx="575" cy="215" r="9" fill="{primary}"/><text x="575" y="219" text-anchor="middle" class="num">5</text>
    <text x="545" y="200" class="lbl">Metal sensörü</text>
    <circle cx="630" cy="72" r="9" fill="{primary}"/><text x="630" y="76" text-anchor="middle" class="num">6</text>
    <circle cx="652" cy="270" r="9" fill="{primary}"/><text x="652" y="274" text-anchor="middle" class="num">7</text>
    <text x="580" y="262" class="lbl">Ayrıştırma</text>
    <circle cx="850" cy="300" r="9" fill="{primary}"/><text x="850" y="304" text-anchor="middle" class="num">8</text>
  </g>
  <!-- atık -->
  <g id="item" transform="translate(80,252)" opacity="0">
    <rect x="-26" y="-14" width="52" height="28" rx="6" fill="{primary}"/>
    <text x="0" y="5" text-anchor="middle" font-size="12" font-weight="700" fill="{c['bg']}">{item}</text>
  </g>
  <!-- ödeme -->
  <text id="coin" x="720" y="250" text-anchor="middle" font-size="18" font-weight="800" fill="{primary}" opacity="0"></text>
</svg>
<div style="display:flex;gap:10px;align-items:center;padding:4px 8px">
  <button id="replay" type="button">Tekrar oynat</button>
  <span style="font-size:12px;color:{c['muted']}">Simülasyon: gerçek makine yoktur.</span>
</div>
<script>
const D = {payload};
const NS = "http://www.w3.org/2000/svg";
const $ = id => document.getElementById(id);
const sleep = ms => new Promise(r => setTimeout(r, ms));
let pos = {{x: 80, y: 252}};

function moveTo(x, y, ms) {{
  const el = $("item"), from = {{...pos}}, t0 = performance.now();
  return new Promise(res => {{
    function step(t) {{
      const k = Math.min(1, (t - t0) / ms), e = k < .5 ? 2*k*k : 1 - Math.pow(-2*k + 2, 2) / 2;
      pos = {{x: from.x + (x - from.x) * e, y: from.y + (y - from.y) * e}};
      el.setAttribute("transform", `translate(${{pos.x}},${{pos.y}})`);
      k < 1 ? requestAnimationFrame(step) : res();
    }}
    requestAnimationFrame(step);
  }});
}}
function screenLine(i, text, color) {{
  const t = document.createElementNS(NS, "text");
  t.setAttribute("x", 652); t.setAttribute("y", 110 + i * 17);
  if (color) t.setAttribute("fill", color);
  t.textContent = text; $("screen").appendChild(t);
}}
function light(which) {{
  const on = {{g: "#3FBF7F", y: "#F2B266", r: "#E5484D"}};
  ["g", "y", "r"].forEach(k => $("l_" + k).setAttribute("fill", k === which ? on[k] : "{c['line']}"));
}}
function reset() {{
  pos = {{x: 80, y: 252}};
  $("item").setAttribute("transform", "translate(80,252)"); $("item").setAttribute("opacity", 0);
  $("screen").innerHTML = ""; $("scale").textContent = "0 g"; $("door").setAttribute("height", 70);
  $("beam").setAttribute("opacity", 0); $("coil").setAttribute("stroke", "{c['muted']}");
  $("coin").setAttribute("opacity", 0); $("iade").setAttribute("opacity", 0);
  $("flap").setAttribute("x2", 672); $("flap").setAttribute("y2", 287); light(null);
  $("pname").textContent = D.person || ""; $("pbal").textContent = "";
}}
async function run() {{
  reset();
  if (!D.decision) {{ screenLine(0, "Atık bekleniyor…"); return; }}
  $("replay").disabled = true;
  screenLine(0, "Hoş geldiniz.");
  $("item").setAttribute("opacity", 1);
  $("door").setAttribute("height", 8);
  await moveTo(185, 266, 700);
  $("door").setAttribute("height", 70);
  await moveTo(300, 266, 800);
  const w = D.weight_g, t0 = performance.now();
  await new Promise(res => {{ (function tick(t) {{
    const k = Math.min(1, (t - t0) / 700); $("scale").textContent = Math.round(w * k).toLocaleString("tr-TR") + " g";
    k < 1 ? requestAnimationFrame(tick) : res(); }})(t0); }});
  const checks = D.checks || [];
  let line = 1;
  const order = ["Kamera", "Metal sensörü", "Terazi", "Kullanım sınırı", "Değer"];
  for (const name of order) {{
    const ch = checks.find(c => c.name === name);
    if (!ch) continue;
    if (name === "Kamera") {{
      await moveTo(442, 266, 600);
      for (let i = 0; i < 3; i++) {{ $("beam").setAttribute("opacity", .35); await sleep(160); $("beam").setAttribute("opacity", 0); await sleep(120); }}
    }} else if (name === "Metal sensörü") {{
      await moveTo(530, 266, 500);
      $("coil").setAttribute("stroke", ch.ok ? "#3FBF7F" : "#E5484D"); await sleep(450);
    }} else {{ await sleep(350); }}
    const extra = name === "Terazi" ? ": " + Math.round(w).toLocaleString("tr-TR") + " g" : (ch.ok ? ": uygun" : "");
    screenLine(line++, (ch.ok ? "✓ " : "✗ ") + name + extra, ch.ok ? null : "#FF8A8A");
    if (!ch.ok) {{ screenLine(line++, "  " + ch.detail.slice(0, 30), "#FF8A8A"); break; }}
  }}
  await sleep(300);
  const dt = document.createElementNS(NS, "text");
  dt.setAttribute("x", 652); dt.setAttribute("y", 225); dt.setAttribute("font-size", 14); dt.setAttribute("font-weight", 800);
  dt.setAttribute("fill", D.decision === "red" ? "#FF8A8A" : (D.decision === "kabul" ? "#8FE0B8" : "#F2B266"));
  dt.textContent = D.decision_label; $("screen").appendChild(dt);
  if (D.decision === "red") {{
    light("r"); $("iade").setAttribute("opacity", 1);
    await moveTo(185, 266, 900); $("door").setAttribute("height", 8); await moveTo(95, 252, 600);
    $("door").setAttribute("height", 70);
  }} else {{
    light(D.decision === "kabul" ? "g" : "y");
    await moveTo(620, 266, 500);
    $("flap").setAttribute("x2", D.decision === "kabul" ? 655 : 690);
    $("flap").setAttribute("y2", D.decision === "kabul" ? 320 : 300);
    await sleep(200);
    if (D.decision === "kabul") {{ await moveTo(695, 350, 600); }}
    else {{ await moveTo(720, 266, 300); await moveTo(800, 350, 600); }}
    if (D.payout_text) {{
      const c = $("coin"); c.textContent = D.payout_text; c.setAttribute("opacity", 1);
      const x0 = 720, y0 = 250, t1 = performance.now();
      await new Promise(res => {{ (function fly(t) {{
        const k = Math.min(1, (t - t1) / 1100);
        c.setAttribute("x", x0 + (90 - x0) * k); c.setAttribute("y", y0 - 60 * Math.sin(Math.PI * k));
        k < 1 ? requestAnimationFrame(fly) : res(); }})(t1); }});
      c.setAttribute("opacity", 0);
      $("pbal").textContent = D.payout_text;
    }}
  }}
  $("replay").disabled = false;
}}
$("replay").addEventListener("click", run);
run();
</script></body></html>"""
