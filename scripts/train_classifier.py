"""Sınıflandırıcıyı veritabanındaki tüm eğitim örnekleriyle (başlangıç + kullanıcı onaylı) yeniden eğitir.

Kullanım:
    python scripts/train_classifier.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ewaste.ai import classifier  # noqa: E402
from ewaste.db import get_session, init_db  # noqa: E402


def main() -> None:
    init_db()
    with get_session() as s:
        r = classifier.train(s)
    print(f"Eğitildi: {r.n_samples} örnek ({r.n_user_confirmed} kullanıcı onaylı), {r.n_classes} kategori.")
    print(f"Model dosyası: {r.path}")


if __name__ == "__main__":
    main()
