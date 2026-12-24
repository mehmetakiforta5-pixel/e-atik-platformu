"""RAG asistanını 20 soruyla, karar açıklamalarını 20 işlemle ölçer.

Kullanım:
    python scripts/evaluate_agents.py            # anahtarsız, kural modu
    python scripts/evaluate_agents.py --gemini   # EWASTE_GEMINI_API_KEY tanımlıysa Gemini ile
"""

import argparse
import csv
import random

from _ortak import EVAL_DIR, header, temp_db, write

from ewaste.ai import agents, guard, llm, rag
from ewaste.db import get_session
from ewaste.models import MachineDeposit
from ewaste.services import assistant, machine


def eval_rag(s, use_llm, name="rag_sorulari.csv"):
    with open(EVAL_DIR / name, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    ids = {c.id for c in rag.load_chunks(s)}
    out = []
    for r in rows:
        hits = rag.search(s, r["soru"], 3)
        got = [h.chunk.id for h in hits]
        exp = set(r["beklenen_parca"].split(";"))
        ans = assistant.answer(s, r["soru"], None, False, use_llm=use_llm)
        if exp == {"YOK"}:
            out.append({**r, "konu_disi": True, "ok": not ans.source.startswith("belge"), "cekinceli": "emin değilim" in ans.text, "skor": hits[0].score, "ilk": got[0]})
            continue
        assert exp <= ids, f"Bilinmeyen parça: {exp - ids}"
        facts = [x for x in r["cevapta_gecmeli"].split(";") if x]
        out.append({**r, "konu_disi": False, "h1": got[0] in exp, "h3": bool(exp & set(got)), "ilk": got[0],
                    "skor": hits[0].score, "kaynakli": "Kaynak" in ans.text and ans.source.startswith("belge"),
                    "emin": "emin değilim" not in ans.text,
                    "bilgi": any(x.lower() in ans.text.lower() for x in facts)})
    return out


def eval_explanations(s, use_llm):
    """Her karar türünden dengeli 20 işlem üretir; açıklamadaki her sayının sistemde olup olmadığını denetler."""
    rng, picked, count = random.Random(20), [], {}
    while len(picked) < 20:
        v = machine.visit(s, None, rng=rng, machine_code="KN-01")
        d = s.get(MachineDeposit, v.result.deposit_id)
        key = d.reject_code or d.decision
        if count.get(key, 0) < 3:
            count[key] = count.get(key, 0) + 1
            picked.append(d)
    names = {"kabul": "kabul", "red": "geri verildi", "inceleme": "inceleme", "guvenli_bolme": "güvenli bölme"}
    out = []
    for d in picked:
        before = (d.decision, d.payout, d.proposed_payout)
        r = agents.explain_deposit(s, d.id, use_llm=use_llm)
        facts = [x for st in r.steps for x in guard.numbers_of(st["sonuc"])]
        body = r.text.split("**Dayandığı kural:**")[0]
        out.append({"no": d.id, "karar": d.reject_code or d.decision, "sayi": len(guard.numbers_in(body)),
                    "yanlis": guard.unsupported_numbers(body, facts), "karar_dogru": names[d.decision] in body.lower(),
                    "kaynak": r.data["kaynak"], "degismedi": before == (d.decision, d.payout, d.proposed_payout), "beyin": r.brain,
                    "metin": body.replace("\n", " ")})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gemini", action="store_true")
    a = ap.parse_args()
    if a.gemini and not llm.available():
        raise SystemExit("EWASTE_GEMINI_API_KEY tanımlı değil.")
    temp_db()
    with get_session() as s:
        q, dev = eval_rag(s, a.gemini), eval_rag(s, False, "rag_gelistirme.csv")
        e = eval_explanations(s, a.gemini)
        s.rollback()
    inn, off = [r for r in q if not r["konu_disi"]], [r for r in q if r["konu_disi"]]

    dinn, doff = [r for r in dev if not r["konu_disi"]], [r for r in dev if r["konu_disi"]]

    def n(k, rows=None):
        rows = inn if rows is None else rows
        return f"{sum(bool(r[k]) for r in rows)} / {len(rows)}"

    mark = {True: "✓", False: "✗"}
    lines = header("RAG ve ajan değerlendirmesi", "python scripts/evaluate_agents.py" + (" --gemini" if a.gemini else ""))
    lines += [f"Mod: **{'Gemini' if a.gemini else 'kural (LLM kapalı)'}**.", "", "## 1. RAG: 20 soru + 8 konu dışı soru", "",
              "Arama ayarları **geliştirme** sorularına bakılarak yapıldı, sonra donduruldu. **Son test** soruları bundan sonra "
              "yazıldı ve ayar için kullanılmadı; raporda bu sütun esas alınmalıdır.", "",
              "Açık not: son testin ilk çalıştırmasında beklenen bilgi 12 / 20 cevapta vardı. Bunun ardından tek bir değişiklik "
              "yapıldı: iki bölümün puanı yakınsa ikisi de gösteriliyor. Arama sıralaması ve eşikler değişmedi. Tam bağımsız bir "
              "sonuç için ekip dışından birinin yazacağı yeni sorular gerekir.", "",
              "| Ölçüt | Son test | Geliştirme |", "|---|---|---|",
              f"| Doğru belge parçası ilk sırada geldi | {n('h1')} | {n('h1', dinn)} |",
              f"| Doğru belge parçası ilk üçte geldi | {n('h3')} | {n('h3', dinn)} |",
              f"| Asistan kaynak göstererek cevap verdi | {n('kaynakli')} | {n('kaynakli', dinn)} |",
              f"| Cevapta beklenen bilgi var | {n('bilgi')} | {n('bilgi', dinn)} |",
              f"| Konu dışı soruda belge göstermedi | {n('ok', off)} | {n('ok', doff)} |", "",
              "| No | Soru | İlk gelen parça | Benzerlik | İlk sıra | İlk üç | Kaynak | Bilgi |", "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r['no']} | {r['soru']} | {r['ilk']} | {r['skor']:.2f} | {mark[r['h1']]} | {mark[r['h3']]} | {mark[r['kaynakli']]} | {mark[r['bilgi']]} |"
              for r in inn]
    lines += ["", "**Konu dışı sorular** (cevap verilmemeli):", "", "| No | Soru | En yüksek benzerlik | Belge göstermedi |", "|---|---|---|---|"]
    lines += [f"| {r['no']} | {r['soru']} | {r['skor']:.2f} | {mark[r['ok']]} |" for r in off]
    lines += ["", "## 2. Doğrulama ajanı: 20 karar açıklaması", "", "| Ölçüt | Sonuç |", "|---|---|",
              f"| Açıklamalardaki sayılar | {sum(x['sayi'] for x in e)} |",
              f"| Sistemde karşılığı olmayan sayı | {sum(len(x['yanlis']) for x in e)} |",
              f"| Karar doğru aktarıldı | {sum(x['karar_dogru'] for x in e)} / {len(e)} |",
              f"| Dayandığı kural belgesi gösterildi | {sum(bool(x['kaynak']) for x in e)} / {len(e)} |",
              f"| Ajan karar veya tutarı değiştirmedi | {sum(x['degismedi'] for x in e)} / {len(e)} |", "",
              "| Durum | Açıklama | Gösterilen kural |", "|---|---|---|"]
    lines += [f"| {x['karar']} | {x['metin']} | {x['kaynak']} |" for x in e]
    lines += ["", "## Sınırlılıklar", "",
              "- Soruları ve belgeleri aynı araç (yapay zekâ) yazdı; gerçek kullanıcı soruları daha farklı ve zor olabilir.",
              "- Kural modunda açıklamalar şablondan üretilir, bu yüzden sayıların doğru çıkması beklenen sonuçtur. Bu ölçüm asıl "
              "Gemini modunda anlamlıdır; Gemini'nin denetimden geçmeyen cevapları zaten kullanılmaz.",
              "- Benzerlik eşiği (0,13) sezgiseldir."]
    write("RAG_AJAN_DEGERLENDIRME" + ("_GEMINI" if a.gemini else "") + ".md", lines)


if __name__ == "__main__":
    main()
