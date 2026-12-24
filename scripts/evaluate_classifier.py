"""Sınıflandırıcıyı çapraz doğrulama ile değerlendirir ve sonucu ekrana + docs/ klasörüne yazar.

Kullanım:
    python scripts/evaluate_classifier.py
"""

from _ortak import header, temp_db, write

from ewaste.ai import classifier
from ewaste.db import get_session


def main() -> None:
    temp_db()  # yalnızca data/training/device_names.csv kullanılır; böylece sayı her bilgisayarda aynı çıkar
    with get_session() as s:
        r = classifier.evaluate(s)
    lines = [
        *header("Sınıflandırıcı değerlendirmesi (çapraz doğrulama)", "python scripts/evaluate_classifier.py"),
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
    write("siniflandirici_degerlendirme.md", lines)


if __name__ == "__main__":
    main()
