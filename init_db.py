import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "surveys.db"

SCHEMA_SQL = """
    CREATE TABLE IF NOT EXISTS surveys (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_url TEXT NOT NULL UNIQUE,
        source_text TEXT NOT NULL,
        title TEXT,
        description TEXT,
        survey_url TEXT,
        deadline TEXT,
        collected_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
        deadline_sort TEXT,
        requires_login INTEGER,
        requires_sns_post INTEGER,
        sns_post_details TEXT,
        eligibility TEXT,
        personal_data_required INTEGER,
        reward TEXT
    )
"""


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(SCHEMA_SQL)


if __name__ == "__main__":
    with sqlite3.connect(DB_PATH) as conn:
        init_db(conn)
    print(f"Database initialized: {DB_PATH}")
