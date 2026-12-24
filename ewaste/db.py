"""Veritabanı bağlantısı.

SQLAlchemy kullanıyoruz: Python sınıfları (models.py) ile tablolar arasında köprü kurar.
Aynı kod SQLite'ta da PostgreSQL'de de çalışır.
"""

from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from ewaste import config


class Base(DeclarativeBase):
    """Tüm tablo sınıflarının ortak atası."""


def _make_engine(url: str):
    connect_args = {}
    if url.startswith("sqlite"):
        # Streamlit birden fazla iş parçacığı kullanır; SQLite için bu ayar gerekir.
        connect_args = {"check_same_thread": False}
        if ":memory:" not in url:
            config.INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, connect_args=connect_args)

    if url.startswith("sqlite"):
        # SQLite yabancı anahtar (foreign key) kontrolünü varsayılan olarak kapatır; açıyoruz.
        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn, _record):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    return engine


engine = _make_engine(config.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def configure(url: str) -> None:
    """Testlerde farklı (geçici) bir veritabanı kullanmak için."""
    global engine
    engine = _make_engine(url)
    SessionLocal.configure(bind=engine)


def init_db() -> None:
    """Tabloları oluşturur ve eski sürümle kurulmuş veritabanına yeni sütunları ekler."""
    from ewaste import models  # noqa: F401  (tabloların tanınması için içe aktarılır)

    Base.metadata.create_all(engine)
    _add_missing_columns()
    _mark_old_simulated_rows()


def _mark_old_simulated_rows() -> None:
    """Eski sürümden kalan makine kayıtlarını ve örnek verileri 'simüle' olarak işaretler (tekrar çalışması güvenlidir)."""
    from sqlalchemy import text

    with engine.begin() as conn:
        conn.execute(text("UPDATE waste_records SET is_simulated = :t WHERE is_simulated = :f AND "
                          "(origin = 'toplama_noktasi' OR notes = 'Örnek veri')"), {"t": True, "f": False})
        conn.execute(text("UPDATE material_transactions SET is_simulated = :t WHERE is_simulated = :f "
                          "AND channel = 'makine'"), {"t": True, "f": False})


def _add_missing_columns() -> None:
    """Basit geçiş (migration): yeni sürümde eklenen sütunlar eski veritabanında yoksa ekler.

    Var olan veriler korunur; yeni sütunlar varsayılan değerle doldurulur.
    """
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            existing = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in existing:
                    continue
                ddl = f'ALTER TABLE {table.name} ADD COLUMN {col.name} {col.type.compile(engine.dialect)}'
                default = getattr(col.default, "arg", None)
                if isinstance(default, bool):
                    ddl += f" DEFAULT {int(default)}"
                elif isinstance(default, (int, float)):
                    ddl += f" DEFAULT {default}"
                elif isinstance(default, str):
                    ddl += " DEFAULT '" + default.replace("'", "''") + "'"
                conn.execute(text(ddl))


@contextmanager
def get_session():
    """`with get_session() as s:` şeklinde kullanılır; hata olursa değişiklikleri geri alır."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
