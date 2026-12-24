"""Değerlendirme betiklerinin ortak parçası: geçici veritabanı kurar, gerçek veritabanınıza DOKUNMAZ."""

import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ewaste import config, db  # noqa: E402

EVAL_DIR = config.DATA_DIR / "degerlendirme"


def temp_db(train: bool = False) -> None:
    from ewaste.ai import classifier
    from ewaste.seed import seed_all

    tmp = Path(tempfile.mkdtemp(prefix="ewaste_eval_"))
    db.configure(f"sqlite:///{(tmp / 'eval.db').as_posix()}")
    config.MODELS_DIR, config.CLASSIFIER_PATH = tmp, tmp / "clf.joblib"
    db.init_db()
    with db.get_session() as s:
        seed_all(s)
        if train:
            classifier.train(s)


def header(title: str, command: str) -> list[str]:
    try:
        ver = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=config.BASE_DIR, capture_output=True,
                             text=True, check=True).stdout.strip()
    except Exception:
        ver = "bilinmiyor"
    from ewaste import __version__

    return [f"# {title}", "", f"> Bu dosya elle yazılmaz. Üreten komut: `{command}`  ",
            f"> Tarih: {datetime.now():%Y-%m-%d %H:%M} · sürüm {__version__} · temel commit {ver}", ""]


def write(name: str, lines: list[str]) -> None:
    out = config.BASE_DIR / "docs" / name
    text = "\n".join(lines) + "\n"
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"Kaydedildi: {out}")
