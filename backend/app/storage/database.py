import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.core.config import get_settings

_SCHEMA = """
CREATE TABLE IF NOT EXISTS lectures (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    subject TEXT,
    source_language TEXT NOT NULL DEFAULT 'auto',
    target_language TEXT NOT NULL DEFAULT 'tl',
    status TEXT NOT NULL DEFAULT 'active',
    summary TEXT
);
CREATE TABLE IF NOT EXISTS transcript_segments (
    id TEXT PRIMARY KEY,
    lecture_id TEXT NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
    start REAL NOT NULL,
    end REAL NOT NULL,
    text TEXT NOT NULL,
    refined_text TEXT,
    translated_text TEXT,
    source_language TEXT NOT NULL,
    target_language TEXT,
    translation_status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_segments_lecture ON transcript_segments(lecture_id, created_at);
CREATE TABLE IF NOT EXISTS concepts (
    lecture_id TEXT NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
    concept_id TEXT NOT NULL,
    confidence REAL NOT NULL,
    evidence TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS questions (
    id TEXT PRIMARY KEY,
    lecture_id TEXT REFERENCES lectures(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    language TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'template',
    visualization_id TEXT,
    element_id TEXT,
    intent TEXT,
    approved INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS visualizations (
    id TEXT PRIMARY KEY,
    lecture_id TEXT REFERENCES lectures(id) ON DELETE CASCADE,
    visualization_id TEXT NOT NULL,
    config TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _database_file() -> Path:
    path = Path(get_settings().database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(_database_file(), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def db_cursor() -> Iterator[sqlite3.Cursor]:
    conn = get_connection()
    try:
        yield conn.cursor()
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    conn = get_connection()
    try:
        conn.executescript(_SCHEMA)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(transcript_segments)")}
        if "refined_text" not in columns:
            conn.execute("ALTER TABLE transcript_segments ADD COLUMN refined_text TEXT")
        conn.commit()
    finally:
        conn.close()


def check_db_writable() -> None:
    with db_cursor() as cur:
        cur.execute("SELECT 1")
