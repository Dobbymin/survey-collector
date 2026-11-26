import sqlite3
from pathlib import Path

from collect import normalize_deadline

DB_PATH = Path(__file__).resolve().parent / "surveys.db"

# 기존 데이터는 절대 건드리지 않는다: 존재하지 않는 컬럼만 ADD COLUMN 한다.
new_columns = {
    "source_author": "TEXT",
    "source_posted_at": "TEXT",
    "confidence": "REAL",
    "status": "TEXT NOT NULL DEFAULT 'active'",
    "updated_at": "TEXT",
    "participation_status": "TEXT NOT NULL DEFAULT 'NOT_STARTED'",
    "pickle_instruction": "TEXT",
    "participation_notes": "TEXT",
    "participation_started_at": "TEXT",
    "participation_completed_at": "TEXT",
    "deadline_sort": "TEXT",
    # 3단계 메타데이터: 기존 데이터는 임의 추측 없이 NULL(미확인)로 둔다.
    # INTEGER tri-state: 1=필요, 0=불필요, NULL=미확인
    "requires_login": "INTEGER",
    "requires_sns_post": "INTEGER",
    "sns_post_details": "TEXT",
    "eligibility": "TEXT",
    "personal_data_required": "INTEGER",
    "reward": "TEXT",
}

new_indexes = {
    "idx_surveys_collected_at": (
        "CREATE INDEX IF NOT EXISTS idx_surveys_collected_at ON surveys(collected_at)"
    ),
    "idx_surveys_deadline": (
        "CREATE INDEX IF NOT EXISTS idx_surveys_deadline ON surveys(deadline)"
    ),
    "idx_surveys_participation_status": (
        "CREATE INDEX IF NOT EXISTS idx_surveys_participation_status ON surveys(participation_status)"
    ),
    "idx_surveys_deadline_status": (
        "CREATE INDEX IF NOT EXISTS idx_surveys_deadline_status ON surveys(participation_status, deadline)"
    ),
}


def migrate_db(conn: sqlite3.Connection) -> None:
    existing = {row[1] for row in conn.execute("PRAGMA table_info(surveys)").fetchall()}

    for name, definition in new_columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE surveys ADD COLUMN {name} {definition}")
            print(f"Added column: {name}")

    # deadline_sort 백필: 원본 deadline은 건드리지 않고 파생 컬럼만 채운다.
    # 해석 불가 행은 None으로 다시 기록(사실상 no-op)되므로 재실행에도 멱등하다.
    rows = conn.execute(
        "SELECT id, deadline FROM surveys WHERE deadline_sort IS NULL"
    ).fetchall()
    for survey_id, deadline in rows:
        conn.execute(
            "UPDATE surveys SET deadline_sort = ? WHERE id = ?",
            (normalize_deadline(deadline), survey_id),
        )
    if rows:
        print(f"Backfilled deadline_sort for {len(rows)} row(s)")

    for sql in new_indexes.values():
        conn.execute(sql)


if __name__ == "__main__":
    with sqlite3.connect(DB_PATH) as conn:
        migrate_db(conn)
    print("Database migration completed.")
