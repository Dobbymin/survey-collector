import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "surveys.db"

with sqlite3.connect(DB_PATH) as conn:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS surveys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_url TEXT NOT NULL UNIQUE,
            source_text TEXT NOT NULL,
            title TEXT,
            description TEXT,
            survey_url TEXT,
            deadline TEXT,
            collected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)

print(f"Database initialized: {DB_PATH}")
