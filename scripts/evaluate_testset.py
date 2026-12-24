"""Sınıflandırıcıyı eğitimde hiç kullanılmayan adlarla ölçer; eğitim verisine çok benzeyen adları önce ayıklar.

Kullanım:
    python scripts/evaluate_testset.py                       # data/degerlendirme/ara_test_seti.csv
    python scripts/evaluate_testset.py --dosya kilitli_test_seti.csv   # gerçek kişilerden ad toplanırsa
"""

import argparse
import csv
import hashlib

from _ortak import EVAL_DIR, header, temp_db, write
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, classification_report, f1_score

from ewaste.ai import classifier
from ewaste.db import get_session
from ewaste.services.materials import normalize_text

SIMILAR = 0.80  # harf grubu benzerliği bunun üstündeyse "neredeyse aynı" sayılır


def split_duplicates(texts: list[str], train: list[str]) -> tuple[list[int], list[tuple[int, str, float]]]:
    """(kalanların sıra numaraları, ayıklananlar: (sıra, benzediği ad, benzerlik))"""
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), preprocessor=normalize_text)
    tr = vec.fit_transform(train)
    sims = (vec.transform(texts) @ tr.T).toarray()
    keep, drop, seen = [], [], set()
    for i, t in enumerate(texts):
        j, key = int(sims[i].argmax()), " ".join(sorted(normalize_text(t).split()))
        if key in seen:
            drop.append((i, "(test setinde tekrar)", 1.0))
        elif sims[i, j] >= SIMILAR:
            drop.append((i, train[j], float(sims[i, j])))
        else:
            keep.append(i)
        seen.add(key)
    return keep, drop


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dosya", default="ara_test_seti.csv")
    name = ap.parse_args().dosya
    path = EVAL_DIR / name
    if not path.exists():
        raise SystemExit(f"{name} yok (bkz. data/degerlendirme/OKU.md).")
    with open(path, encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("ad") or "").strip()]
    if not rows:
        raise SystemExit(f"{name} boş. Gerçek kişilerden toplanan adları ekleyin (bkz. data/degerlendirme/OKU.md).")
    temp_db(train=True)
    with get_session() as s:
        train, labels, _ = classifier.load_training_data(s)
        bad = {r["kategori"] for r in rows} - set(labels)
        if bad:
            raise SystemExit(f"Bilinmeyen kategori kodu: {', '.join(sorted(bad))}")
        keep, drop = split_duplicates([r["ad"] for r in rows], train)
        res = [classifier.classify(s, rows[i]["ad"]) for i in keep]
    y, p = [rows[i]["kategori"] for i in keep], [r.best.category_code for r in res]
    sure = [(a, b) for a, b, r in zip(y, p, res) if r.is_confident]
    real = name == "kilitli_test_seti.csv"
    lines = header("Sınıflandırıcı: " + ("kilitli test seti" if real else "ara test seti"),
                   f"python scripts/evaluate_testset.py --dosya {name}")
    if not real:
        lines += ["**Bu gerçek kullanıcı verisi değildir.** Adları yapay zekâ (Claude) yazdı. Eğitimde kullanılmaz; "
                  "parmak izi dosyanın değişmediğini gösterir.", ""]
    lines += ["| Ölçüt | Sonuç |", "|---|---|", f"| Dosyadaki ad | {len(rows)} |",
              f"| Eğitim verisine çok benzediği için ayıklanan | {len(drop)} |", f"| Ölçülen ad | {len(keep)} |",
              f"| Doğruluk | {accuracy_score(y, p):.3f} |",
              f"| Makro F1 (hedef 0,80) | {f1_score(y, p, average='macro'):.3f} |",
              f"| Modelin emin olduğu adlar | {len(sure)} ({len(sure) / len(keep):.0%}) |",
              f"| Emin olduğunda doğruluk | {sum(a == b for a, b in sure) / len(sure) if sure else 0:.3f} |",
              f"| Dosya parmak izi (SHA-256) | `{hashlib.sha256(path.read_bytes()).hexdigest()[:16]}` |", ""]
    if drop:
        lines += ["**Ayıklanan adlar:** " + "; ".join(f"{rows[i]['ad']} ≈ {t} ({x:.2f})" for i, t, x in drop), ""]
    wrong = [(rows[i]["ad"], a, b) for i, a, b in zip(keep, y, p) if a != b]
    lines += ["**Yanlış sınıflandırılanlar**", "", "| Ad | Doğrusu | Tahmin |", "|---|---|---|", *[f"| {a} | {b} | {c} |" for a, b, c in wrong],
              "", "```", classification_report(y, p, zero_division=0), "```"]
    write("SINIFLANDIRICI_" + ("KILITLI" if real else "ARA") + "_TEST.md", lines)


if __name__ == "__main__":
    main()
