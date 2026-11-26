import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "surveys.db"

new_columns = {
    "source_author": "TEXT",
    "source_posted_at": "TEXT",
    "confidence": "REAL",
    "status": "TEXT NOT NULL DEFAULT 'active'",
    "updated_at": "TEXT",
}

with sqlite3.connect(DB_PATH) as conn:
    existing = {
        row[1]
        for row in conn.execute("PRAGMA table_info(surveys)").fetchall()
    }

    for name, definition in new_columns.items():
        if name not in existing:
            conn.execute(
                f"ALTER TABLE surveys ADD COLUMN {name} {definition}"
            )
            print(f"Added column: {name}")

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_surveys_collected_at
        ON surveys(collected_at)
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_surveys_deadline
        ON surveys(deadline)
    """)

print("Database migration completed.")
