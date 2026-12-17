"""Restart-safe cache of public publication records used by the local MCP."""
from datetime import datetime, timezone
from contextlib import closing, contextmanager
import os
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parent
SCHEMA = """
    CREATE TABLE IF NOT EXISTS publications (
        topic TEXT NOT NULL, source TEXT NOT NULL, title TEXT NOT NULL,
        abstract TEXT NOT NULL, retrieved_at TEXT NOT NULL,
        PRIMARY KEY(topic, source)
    )
"""


def backend():
    name = os.getenv("ONCO_DATABASE", "sqlite")
    if name not in ("sqlite", "postgres"):
        raise OSError("ONCO_DATABASE için sqlite veya postgres seçin.")
    return name


def path():
    return Path(os.getenv("ONCO_LITERATURE_DB", ROOT / ".onco-data" / "literature.sqlite"))


@contextmanager
def connect(name):
    if name == "sqlite":
        db_path = path()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(db_path, timeout=5)) as conn, conn:
            conn.execute(SCHEMA)
            yield conn
        return

    try:
        import psycopg
    except ImportError as error:
        raise OSError("PostgreSQL sürücüsü bulunamadı.") from error
    try:
        # The connection reads PGHOST, PGPORT, PGUSER, PGDATABASE and PGPASSWORD.
        with psycopg.connect(connect_timeout=5, prepare_threshold=None) as conn, conn.cursor() as cursor:
            # Serialize first-time table creation across MCP worker processes.
            if not cursor.execute("SELECT to_regclass('publications')").fetchone()[0]:
                cursor.execute("SELECT pg_advisory_xact_lock(1329173312)")
                cursor.execute(SCHEMA)
            yield cursor
    except psycopg.Error as error:
        raise OSError("PostgreSQL yayın arşivine erişilemedi.") from error


def save(topic, records):
    current = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = [(topic, r["source"], r["title"], r["text"], current) for r in records]
    if not rows:
        return
    name = backend()
    placeholders = ",".join(["%s" if name == "postgres" else "?"] * 5)
    with connect(name) as db:
        db.executemany(f"""INSERT INTO publications VALUES ({placeholders})
            ON CONFLICT(topic,source) DO UPDATE SET title=excluded.title,
            abstract=excluded.abstract,retrieved_at=excluded.retrieved_at""", rows)


def load(topic):
    name = backend()
    if name == "sqlite" and not path().is_file():
        return []
    placeholder = "%s" if name == "postgres" else "?"
    with connect(name) as db:
        rows = db.execute(f"""SELECT title, abstract, source, retrieved_at FROM publications
            WHERE topic={placeholder} ORDER BY retrieved_at DESC, source LIMIT 12""",(topic,)).fetchall()
    return [{"title":title, "text":text, "source":source, "retrieved_at":date,
             "origin":"Kaydedilen yayın kaydı"} for title, text, source, date in rows]
