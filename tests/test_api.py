import sqlite3

import collect
from conftest import make_survey
from migrate_db import migrate_db


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_list_response_shape(client):
    make_survey(client, "https://x.com/s/1", "설문 A")
    res = client.get("/api/surveys")
    body = res.json()
    assert res.status_code == 200
    assert set(body.keys()) == {"items", "total", "page", "limit"}
    item = body["items"][0]
    for key in ("id", "source_url", "title", "description", "survey_url",
                "deadline", "collected_at", "status", "participation_status"):
        assert key in item
    assert item["participation_status"] == "NOT_STARTED"


def test_list_search(client):
    make_survey(client, "https://x.com/s/1", "만족도 조사")
    make_survey(client, "https://x.com/s/2", "인터뷰 모집")

    assert client.get("/api/surveys", params={"search": "만족도"}).json()["total"] == 1
    assert client.get("/api/surveys", params={"search": "없는검색어"}).json()["total"] == 0


def test_list_filter_status(client):
    id1 = make_survey(client, "https://x.com/s/1", "설문 A")
    make_survey(client, "https://x.com/s/2", "설문 B")
    res = client.patch(f"/api/surveys/{id1}/status", json={"participation_status": "IN_PROGRESS"})
    assert res.status_code == 200

    filtered = client.get("/api/surveys", params={"status": "IN_PROGRESS"}).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["id"] == id1


def test_list_filter_invalid_status(client):
    assert client.get("/api/surveys", params={"status": "HACKED"}).status_code == 422


def test_list_sort_deadline_nulls_last(client):
    make_survey(client, "https://x.com/s/1", "설문 A", deadline="2026-12-04")
    make_survey(client, "https://x.com/s/2", "설문 B", deadline="2026-01-01")
    id3 = make_survey(client, "https://x.com/s/3", "설문 C")
    with sqlite3.connect(collect.DB_PATH) as conn:
        conn.execute("UPDATE surveys SET deadline = NULL WHERE id = ?", (id3,))

    items = client.get("/api/surveys", params={"sort": "deadline"}).json()["items"]
    assert [item["id"] for item in items] == [2, 1, 3]


def test_get_survey_detail(client):
    make_survey(client, "https://x.com/s/1", "설문 A", survey_url="https://forms.gle/x")
    body = client.get("/api/surveys/1").json()
    assert body["title"] == "설문 A"
    assert body["survey_url"] == "https://forms.gle/x"
    assert body["participation_notes"] is None


def test_get_survey_404(client):
    assert client.get("/api/surveys/999").status_code == 404


def test_patch_status_in_progress(client):
    survey_id = make_survey(client, "https://x.com/s/1", "설문 A")
    res = client.patch(
        f"/api/surveys/{survey_id}/status",
        json={"participation_status": "IN_PROGRESS"},
    )
    body = res.json()
    assert res.status_code == 200
    assert body["participation_status"] == "IN_PROGRESS"
    assert body["participation_started_at"] is not None
    assert body["updated_at"] is not None


def test_patch_status_completed(client):
    survey_id = make_survey(client, "https://x.com/s/1", "설문 A")
    body = client.patch(
        f"/api/surveys/{survey_id}/status",
        json={"participation_status": "COMPLETED", "participation_notes": "제출 확인함"},
    ).json()
    assert body["participation_completed_at"] is not None
    assert body["participation_notes"] == "제출 확인함"


def test_patch_status_invalid_value(client):
    survey_id = make_survey(client, "https://x.com/s/1", "설문 A")
    res = client.patch(
        f"/api/surveys/{survey_id}/status",
        json={"participation_status": "DONE"},
    )
    assert res.status_code == 422


def test_patch_requires_status_or_notes(client):
    survey_id = make_survey(client, "https://x.com/s/1", "설문 A")
    assert client.patch(f"/api/surveys/{survey_id}/status", json={}).status_code == 422


def test_patch_notes_only_keeps_status(client):
    survey_id = make_survey(client, "https://x.com/s/1", "설문 A")
    body = client.patch(
        f"/api/surveys/{survey_id}/status",
        json={"participation_notes": "Pickle에게 전달함"},
    ).json()
    assert body["participation_status"] == "NOT_STARTED"
    assert body["participation_notes"] == "Pickle에게 전달함"


def test_patch_missing_survey(client):
    res = client.patch("/api/surveys/999/status", json={"participation_status": "FAILED"})
    assert res.status_code == 404


def test_stats_counts_and_legacy_keys(client):
    id1 = make_survey(client, "https://x.com/s/1", "설문 A")
    make_survey(client, "https://x.com/s/2", "설문 B")
    make_survey(client, "https://x.com/s/3", "설문 C")
    client.patch(f"/api/surveys/{id1}/status", json={"participation_status": "COMPLETED"})

    body = client.get("/api/stats").json()
    assert body["total"] == 3
    assert body["active"] == 3  # 레거시 status 컬럼 집계
    assert body["completed"] == 1
    assert body["not_started"] == 2
    assert body["in_progress"] == 0
    assert body["ineligible"] == 0
    assert body["expired"] == 0
    assert body["failed"] == 0


def test_instruction_404_without_hermes_call(client):
    assert client.post("/api/surveys/999/instruction").status_code == 404


def test_migration_is_idempotent_and_preserves_data(tmp_path):
    db_path = tmp_path / "mig.db"
    with sqlite3.connect(db_path) as conn:
        from init_db import init_db
        init_db(conn)
        conn.execute(
            "INSERT INTO surveys (source_url, source_text, title) VALUES (?, ?, ?)",
            ("https://x.com/s/1", "본문", "원본 제목"),
        )
        migrate_db(conn)
        migrate_db(conn)  # 두 번 실행해도 오류 없음

        columns = [row[1] for row in conn.execute("PRAGMA table_info(surveys)")]
        assert len(columns) == len(set(columns))
        assert "participation_status" in columns

        row = conn.execute(
            "SELECT title, source_text, participation_status FROM surveys WHERE id = 1"
        ).fetchone()
        assert row == ("원본 제목", "본문", "NOT_STARTED")
