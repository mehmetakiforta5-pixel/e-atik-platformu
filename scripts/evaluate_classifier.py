"""Sınıflandırıcıyı çapraz doğrulama ile değerlendirir ve sonucu ekrana + docs/ klasörüne yazar.

Kullanım:
    python scripts/evaluate_classifier.py
"""

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ewaste import config  # noqa: E402
from ewaste.ai import classifier  # noqa: E402
from ewaste.db import get_session, init_db  # noqa: E402


def main() -> None:
    init_db()
    with get_session() as s:
        r = classifier.evaluate(s)
    lines = [
        f"# Sınıflandırıcı değerlendirmesi ({datetime.now():%Y-%m-%d %H:%M})",
        "",
        f"- Örnek sayısı: {r.n_samples}",
        f"- Yöntem: tabakalı {r.n_folds}-katlı çapraz doğrulama",
        f"- Doğruluk (accuracy): {r.accuracy:.3f}",
        f"- Makro F1: {r.macro_f1:.3f}",
        f"- Basit karşılaştırma modeli (hep en sık sınıf): {r.baseline_accuracy:.3f}",
        "",
        f"> {r.warning}",
        "",
        "```",
        r.report,
        "```",
    ]
    text = "\n".join(lines)
    print(text)
    out = config.BASE_DIR / "docs" / "siniflandirici_degerlendirme.md"
    out.write_text(text + "\n", encoding="utf-8")
    print(f"\nKaydedildi: {out}")


if __name__ == "__main__":
    main()
