"""SQLite storage for jobs, profile and app state."""
import json
import sqlite3
import threading
from contextlib import contextmanager

from .config import DB_PATH

_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    company TEXT,
    title TEXT NOT NULL,
    location TEXT,
    region TEXT,
    categories TEXT,          -- JSON list
    level TEXT,
    description TEXT,
    tech_stack TEXT,          -- JSON list
    url TEXT NOT NULL,
    posted_at TEXT,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    match_score INTEGER,
    seen INTEGER DEFAULT 0,
    status TEXT DEFAULT 'new', -- new | saved | applied | interview | offer | rejected | hidden
    notes TEXT DEFAULT '',
    dedupe_key TEXT
);
CREATE INDEX IF NOT EXISTS idx_jobs_dedupe ON jobs(dedupe_key);
CREATE INDEX IF NOT EXISTS idx_jobs_first_seen ON jobs(first_seen);
CREATE TABLE IF NOT EXISTS kv (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


@contextmanager
def get_conn():
    with _lock:
        conn = connect()
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)


def kv_get(key: str, default=None):
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def kv_set(key: str, value):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO kv(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(value)),
        )


def row_to_job(row: sqlite3.Row, full: bool = False) -> dict:
    d = dict(row)
    d["categories"] = json.loads(d.get("categories") or "[]")
    d["tech_stack"] = json.loads(d.get("tech_stack") or "[]")
    d["seen"] = bool(d.get("seen"))
    d.pop("dedupe_key", None)
    if not full:
        desc = d.pop("description", "") or ""
        d["snippet"] = desc[:280]
    return d
