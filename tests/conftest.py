"""Testler için geçici veritabanı ve model.

Testler gerçek veritabanınıza (instance/ewaste.db) ve modelinize DOKUNMAZ.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ewaste import config, db  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _test_db(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("ewaste")
    db.configure(f"sqlite:///{tmp / 'test.db'}")
    config.MODELS_DIR = tmp / "models"
    config.CLASSIFIER_PATH = config.MODELS_DIR / "clf.joblib"
    db.init_db()

    from ewaste.ai import classifier
    from ewaste.seed import seed_all

    with db.get_session() as s:
        seed_all(s)
    with db.get_session() as s:
        classifier.train(s)
    yield


@pytest.fixture
def session():
    """Her test kendi işlemini açar ve sonunda geri alır (testler birbirini etkilemez)."""
    s = db.SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()
