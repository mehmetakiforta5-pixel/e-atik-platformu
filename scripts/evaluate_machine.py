"""Makine karar kurallarını ölçer: düzeltme öncesi/sonrası, yeni sentetik senaryolar ve elle yazılmış senaryolar.

Kullanım:  python scripts/evaluate_machine.py
"""

import csv

from _ortak import EVAL_DIR, header, temp_db, write

from ewaste.db import get_session
from ewaste.services import machine as m


def _rows(name):
    path = EVAL_DIR / name
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _reading(r, scenario=None, true_w=None):
    return m.SensorReading(r["beyan"], float(r["agirlik_g"]), r["kamera"], float(r["kamera_guveni"]),
                           r["metal"] == "1", scenario, true_weight_g=true_w)


def _pct(x):
    return f"%{x * 100:.1f}".replace(".", ",")


def _tl(x):
    return f"{x:,.0f} TL".replace(",", ".")


def old_metrics(rows):
    fraud = [r for r in rows if r["senaryo"] not in m.HONEST]
    honest = [r for r in rows if r["senaryo"] in m.HONEST]
    paid = [r for r in fraud if r["v05_karar"] == "kabul"]
    extra = sum(float(r["v05_fazla_odeme_tl"] or 0) if r["senaryo"] == "agirlik_hilesi" else float(r["v05_odeme_tl"]) for r in paid)
    caught = sum(r["v05_ret_turu"] == "suphe" for r in fraud) / len(fraud)
    weight = [r for r in fraud if r["senaryo"] == "agirlik_hilesi"]
    return {"hile_yakalama_orani": caught, "hile_durdurma_orani": caught, "hileye_odeme_orani": len(paid) / len(fraud),
            "fazla_odeme_tl": extra, "agirlik": (sum(r["v05_karar"] == "kabul" for r in weight), len(weight)),
            "durusta_haksiz_suphe_orani": sum(r["v05_ret_turu"] == "suphe" for r in honest) / len(honest),
            "durust_inceleme_orani": 0.0}


def scenario_table(session, name):
    rows, out, ok = _rows(name), [], 0
    for r in rows:
        res = m.evaluate(session, _reading(r), check_rate_limit=False)
        good = res.decision in r["beklenen"].split("|")
        ok += good
        out.append(f"| {r['no']} | {r['aciklama']} | {r['beklenen'].replace('|', ' veya ')} | {res.decision} | {'✓' if good else '✗'} |")
    return ok, len(rows), out


def main() -> None:
    temp_db()
    rows = _rows("toplu_test_v05_400.csv")
    with get_session() as s:
        old = old_metrics(rows)
        new = m.score(s, [_reading(r, r["senaryo"], float(r["gercek_agirlik_g"]) if r["gercek_agirlik_g"] else None) for r in rows])
        fresh = m.bulk_test(s, n=2000, seed=2026)
        ok, n, table = scenario_table(s, "makine_senaryolari.csv")
        eok, en, etable = scenario_table(s, "ek_senaryolar.csv")
        iok, inn, itable = scenario_table(s, "bagimsiz_senaryolar.csv")
    w = next(x for x in new["senaryolar"] if x["senaryo"] == m.SCENARIOS["agirlik_hilesi"])
    wf = next(x for x in fresh["senaryolar"] if x["senaryo"] == m.SCENARIOS["agirlik_hilesi"])
    lines = header("Makine kararlarının değerlendirmesi", "python scripts/evaluate_machine.py")
    lines += ["## 1. Düzeltme öncesi ve sonrası", "",
              "İlk iki sütun **aynı 400 senaryoyu** kullanır (v0.5'in ürettiği, tohum 42). Üçüncü sütun, yeni ağırlık verisiyle "
              "üretilen 2000 senaryodur (tohum 2026).", "",
              "| Ölçüt | Önce (v0.5) | Sonra (v0.6) | Yeni 2000 senaryo |", "|---|---|---|---|",
              f"| Hileyi makine kendisi reddetti | {_pct(old['hile_yakalama_orani'])} | {_pct(new['hile_yakalama_orani'])} | {_pct(fresh['hile_yakalama_orani'])} |",
              f"| Hile durduruldu (red + operatör incelemesi) | {_pct(old['hile_durdurma_orani'])} | {_pct(new['hile_durdurma_orani'])} | {_pct(fresh['hile_durdurma_orani'])} |",
              f"| Hileye otomatik ödeme yapıldı | {_pct(old['hileye_odeme_orani'])} | {_pct(new['hileye_odeme_orani'])} | {_pct(fresh['hileye_odeme_orani'])} |",
              f"| Ağırlık hilesinde otomatik kabul | {old['agirlik'][0]} / {old['agirlik'][1]} | {w['kabul']} / {w['adet']} | {wf['kabul']} / {wf['adet']} |",
              f"| Hile sayesinde fazladan ödenen tutar | {_tl(old['fazla_odeme_tl'])} | {_tl(new['fazla_odeme_tl'])} | {_tl(fresh['fazla_odeme_tl'])} |",
              f"| Dürüst kişiye haksız red (şüphe) | {_pct(old['durusta_haksiz_suphe_orani'])} | {_pct(new['durusta_haksiz_suphe_orani'])} | {_pct(fresh['durusta_haksiz_suphe_orani'])} |",
              f"| Dürüst kişinin incelemeye düşmesi | {_pct(0)} | {_pct(new['durust_inceleme_orani'])} | {_pct(fresh['durust_inceleme_orani'])} |",
              "", "**Nasıl okunmalı?**", "",
              "- Durdurulmayan hilelerin bir kısmı hiç ödeme almaz: atık değersiz bulunup geri verilir. Bu yüzden \"durduruldu\" ile "
              "\"ödeme yapıldı\" oranlarının toplamı %100 değildir.",
              "- Fazladan ödenen tutar: ağırlık hilesinde eklenen ağırlığın kazandırdığı fark, diğer hilelerde ödemenin tamamıdır. "
              "Önce/sonra farkının bir bölümü fiyat ve geri kazanım oranlarının da değişmesinden gelir.",
              "- **Bedeli:** dürüst kişilerin önemli bir kısmı artık operatör bekler. Bunun başlıca nedeni, test üreticisinin dürüst "
              "senaryoların yarısını bilerek \"kamera emin değil\" yapmasıdır; canlı simülasyonda bu pay daha düşüktür.",
              "- Aynı 400 senaryoda dürüst kişiye haksız red artmıştır, çünkü eski üretici \"dürüst\" kabloyu 2 kg'a, devre kartını "
              "1,2 kg'a kadar üretiyordu; yeni aralıklar bunları reddeder. Yeni üreticide oran eski düzeyindedir.",
              "- Sonuç, ekibin kendi yazdığı sentetik senaryolardaki tutarlılıktır; gerçek dünyadaki doğruluk değildir.", "",
              "## 2. Yeni kuralların senaryolara göre dağılımı (2000 senaryo)", "",
              "| Senaryo | Adet | Kabul | İnceleme | Red (şüphe) | Red (değersiz) | Fazla ödeme |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {x['senaryo']} | {x['adet']} | {x['kabul']} | {x['inceleme']} | {x['red_suphe']} | {x['red_deger']} | {_tl(x['fazla_odeme_tl'])} |"
              for x in fresh["senaryolar"]]
    lines += ["", "## 3. Elle yazılmış senaryolar", "",
              f"**{ok} / {n}** karar beklenenle aynı. Bu senaryoları yapay zekâ yazdı; kuralları yazan araçla aynı olduğu için "
              "bağımsız kanıt sayılmaz.", "", "| No | Senaryo | Beklenen | Makinenin kararı | |", "|---|---|---|---|---|", *table, "",
              "## 4. Ek senaryolar", "",
              f"**{eok} / {en}** karar beklenenle aynı. Bunları da yapay zekâ yazdı; kurallar bittikten sonra yazıldı ve sonuç görülünce "
              "ne kurallar ne de beklenen kararlar değiştirildi.", "", "| No | Senaryo | Beklenen | Makinenin kararı | |",
              "|---|---|---|---|---|", *etable, ""]
    if inn:
        lines += ["## 5. Bağımsız kişinin senaryoları", "", f"**{iok} / {inn}** karar beklenenle aynı.", "",
                  "| No | Senaryo | Beklenen | Makinenin kararı | |", "|---|---|---|---|---|", *itable]
    else:
        lines += ["Ekip dışından birinin yazdığı senaryo toplanmadı; bu bir sınırlılıktır."]
    write("MAKINE_DEGERLENDIRME.md", lines)


if __name__ == "__main__":
    main()
