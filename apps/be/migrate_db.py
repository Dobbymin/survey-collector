import argparse
import sqlite3
from datetime import datetime

from collect import normalize_deadline, resolve_short_url, _SHORT_URL_HOSTS
from settings import DB_PATH
from public_catalog import KST
from survey_meta import derive_has_reward, dump_platforms, normalize_sns_platforms, survey_url_key
from urllib.parse import urlparse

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
    # 중복 판별 키(survey_meta.survey_url_key). UNIQUE 인덱스로 같은 설문 중복 저장을 막는다.
    "survey_url_key": "TEXT",
    # 보상 여부: 항상 1/0 (백필 시 reward 텍스트 유무로 확정)
    "has_reward": "INTEGER",
    # 필요한 SNS/유튜브 플랫폼 JSON 배열 (survey_meta.SNS_PLATFORMS)
    "sns_platforms": "TEXT",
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
    "idx_surveys_survey_url_key": (
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_surveys_survey_url_key ON surveys(survey_url_key) "
        "WHERE survey_url_key IS NOT NULL"
    ),
    "idx_surveys_requires_login": (
        "CREATE INDEX IF NOT EXISTS idx_surveys_requires_login ON surveys(requires_login)"
    ),
}


def _backfill_survey_url_keys(conn: sqlite3.Connection) -> list[tuple[int, int, str]]:
    """키가 없는 행에 survey_url_key를 채운다. 이미 같은 키를 가진 행이 있으면(기존 중복)
    나중 행의 키는 비워 두고 (중복 id, 원본 id, 키)로 보고한다. 데이터는 삭제하지 않는다."""
    taken = {k: i for i, k in conn.execute(
        "SELECT id, survey_url_key FROM surveys WHERE survey_url_key IS NOT NULL")}
    duplicates = []
    rows = conn.execute(
        "SELECT id, survey_url FROM surveys WHERE survey_url_key IS NULL AND status != 'duplicate' ORDER BY id"
    ).fetchall()
    for survey_id, url in rows:
        key = survey_url_key(url)
        if key is None:
            continue
        if key in taken:
            duplicates.append((survey_id, taken[key], key))
            continue
        conn.execute("UPDATE surveys SET survey_url_key = ? WHERE id = ?", (key, survey_id))
        taken[key] = survey_id
    return duplicates


def resolve_short_survey_urls(conn: sqlite3.Connection) -> int:
    """저장된 단축 URL(forms.gle 등)을 최종 URL로 바꾸고 키를 다시 계산한다 (네트워크 사용)."""
    rows = conn.execute("SELECT id, survey_url FROM surveys WHERE survey_url IS NOT NULL").fetchall()
    changed = 0
    for survey_id, url in rows:
        if urlparse(url).netloc.lower() not in _SHORT_URL_HOSTS:
            continue
        resolved = resolve_short_url(url)
        if resolved and resolved != url:
            conn.execute(
                "UPDATE surveys SET survey_url = ?, survey_url_key = NULL WHERE id = ?",
                (resolved, survey_id),
            )
            changed += 1
    return changed


def stored_deadline_date(deadline, posted, collected):
    for value in (posted, collected):
        if not value:
            continue
        try:
            stamp = datetime.fromisoformat(value)
        except ValueError:
            continue
        reference = (stamp.astimezone(KST) if stamp.tzinfo else stamp).date()
        return normalize_deadline(deadline, reference_date=reference)
    return normalize_deadline(deadline)


def backfill_deadlines(conn: sqlite3.Connection) -> None:
    rows = conn.execute(
        "SELECT id, deadline, source_posted_at, collected_at FROM surveys "
        "WHERE deadline_sort IS NULL AND deadline IS NOT NULL"
    ).fetchall()
    for survey_id, deadline, posted, collected in rows:
        normalized = stored_deadline_date(deadline, posted, collected)
        if normalized:
            conn.execute(
                "UPDATE surveys SET deadline_sort = ? WHERE id = ? AND deadline_sort IS NULL",
                (normalized, survey_id),
            )


def migrate_db(conn: sqlite3.Connection) -> None:
    existing = {row[1] for row in conn.execute("PRAGMA table_info(surveys)").fetchall()}

    for name, definition in new_columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE surveys ADD COLUMN {name} {definition}")
            print(f"Added column: {name}")

    backfill_deadlines(conn)

    # has_reward 백필: reward 텍스트가 있으면 1, 없으면 0 (게시물에 보상 언급 없음).
    for survey_id, reward in conn.execute(
        "SELECT id, reward FROM surveys WHERE has_reward IS NULL"
    ).fetchall():
        conn.execute(
            "UPDATE surveys SET has_reward = ? WHERE id = ?",
            (derive_has_reward(None, reward), survey_id),
        )

    # sns_platforms 백필: 기존 sns_post_details 자유 텍스트에서 플랫폼을 추출한다.
    for survey_id, details, requires_sns in conn.execute(
        "SELECT id, sns_post_details, requires_sns_post FROM surveys WHERE sns_platforms IS NULL"
    ).fetchall():
        platforms = normalize_sns_platforms(None, details)
        if not platforms and requires_sns == 1:
            platforms = ["other"]
        conn.execute(
            "UPDATE surveys SET sns_platforms = ? WHERE id = ?", (dump_platforms(platforms), survey_id)
        )

    duplicates = _backfill_survey_url_keys(conn)
    for dup_id, original_id, key in duplicates:
        # 삭제하지 않는다: 키를 비운 채 status='duplicate'로 표시해 목록·통계에서만 제외한다.
        conn.execute("UPDATE surveys SET status = 'duplicate' WHERE id = ?", (dup_id,))
        print(f"Existing duplicate marked (status=duplicate): id={dup_id} duplicates id={original_id} ({key})")

    for sql in new_indexes.values():
        conn.execute(sql)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Non-destructive survey DB migration.")
    parser.add_argument(
        "--resolve-short-urls",
        action="store_true",
        help="Also resolve stored short survey URLs (forms.gle, naver.me, bit.ly) for duplicate keys (network).",
    )
    args = parser.parse_args()
    with sqlite3.connect(DB_PATH) as conn:
        if args.resolve_short_urls:
            migrate_db(conn)  # 컬럼이 먼저 있어야 한다
            print(f"Resolved short survey URLs: {resolve_short_survey_urls(conn)}")
        migrate_db(conn)
    print("Database migration completed.")
