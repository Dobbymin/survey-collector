import sqlite3
from datetime import datetime
from fastapi.testclient import TestClient
import collect
import main
from conftest import make_survey
from public_catalog import KST, deadline_end, public_rows, recommended, qualifies, render_document


def test_public_projection_and_admin_auth(client, monkeypatch):
    sid = make_survey(client, "https://example.test/post/1", "공개 설문")
    with sqlite3.connect(collect.DB_PATH) as conn:
        conn.execute("UPDATE surveys SET source_text='PRIVATE_SOURCE', participation_notes='PRIVATE_NOTE', pickle_instruction='PRIVATE_INSTRUCTION', participation_status='COMPLETED' WHERE id=?", (sid,))
    public = TestClient(main.app)
    for path in ("/api/surveys", f"/api/surveys/{sid}", "/api/stats", "/agent.md"):
        res = public.get(path)
        assert res.status_code == 200
        assert "PRIVATE_" not in res.text
        assert "participation_status" not in res.text
    assert public.get("/api/surveys?search=PRIVATE_SOURCE").json()["total"] == 0
    def forbidden(*a, **kw):
        raise AssertionError("unauthenticated Hermes call")
    monkeypatch.setattr(main, "extract_survey", forbidden)
    monkeypatch.setattr(main, "generate_pickle_instruction", forbidden)
    for method, path in (("post", "/api/admin/collect"), ("post", f"/api/admin/surveys/{sid}/instruction"), ("delete", f"/api/admin/surveys/{sid}"), ("get", f"/api/admin/surveys/{sid}")):
        assert getattr(public, method)(path).status_code == 401
    assert public.post("/api/collect", json={}).status_code == 404
    assert public.delete(f"/api/surveys/{sid}").status_code == 405
    assert public.patch(f"/api/surveys/{sid}/status", json={"participation_status":"NOT_STARTED"}).status_code == 410
    assert client.delete(f"/api/admin/surveys/{sid}", headers={"Origin":"https://other.example"}).status_code == 403
    saved = client.get(f"/api/admin/surveys/{sid}").json()
    assert saved["participation_notes"] == "PRIVATE_NOTE" and saved["pickle_instruction"] == "PRIVATE_INSTRUCTION"
    monkeypatch.delenv("SURVEY_ADMIN_PASSWORD")
    assert client.get("/api/admin/session").status_code == 503


def test_document_complete_and_filters(client):
    with sqlite3.connect(collect.DB_PATH) as conn:
        for i in range(110):
            conn.execute("INSERT INTO surveys (source_url,source_text,title,description,deadline,deadline_sort,requires_login,requires_sns_post,has_reward) VALUES (?,?,?,?,?,?,?,?,?)",
                         (f"https://example.test/post/{i}", "PRIVATE_SOURCE", f"항목 {i} #\n[외부](javascript:alert(1))", "설명", "2999-12-31", "2999-12-31", 0, 0, 0))
        conn.execute("UPDATE surveys SET status='duplicate' WHERE id=110")
        conn.execute("UPDATE surveys SET requires_login=1 WHERE id=109")
        conn.execute("UPDATE surveys SET requires_sns_post=NULL WHERE id=108")
        conn.execute("UPDATE surveys SET deadline=NULL, deadline_sort=NULL, survey_url='javascript:alert(1)' WHERE id=107")
        conn.execute("UPDATE surveys SET deadline='2000-01-01',deadline_sort='2000-01-01' WHERE id=106")
    data = client.get("/api/surveys?scope=recommended&limit=100").json()
    assert data["total"] == 105 and len(data["items"]) == 100
    assert len(client.get("/api/surveys?scope=recommended&limit=100&page=2").json()["items"]) == 5
    stats = client.get("/api/stats").json()
    assert stats["total"] == len(stats["valid_ids"]) == 109 and 110 not in stats["valid_ids"]
    res = client.get("/agent.md")
    assert res.status_code == 200 and res.headers["content-type"] == "text/markdown; charset=utf-8"
    assert "전체 108건" in res.text and "기본 추천 (로그인·SNS 불필요) (105건)" in res.text
    assert "PRIVATE_" not in res.text and "(javascript:" not in res.text
    assert "/#/surveys/110)" not in res.text and "/#/surveys/106)" not in res.text
    assert "/#/surveys/107)" in res.text


def test_kst_boundaries_and_unknown():
    assert deadline_end("2026-12-29", "2026-12-29") == datetime(2026,12,30,tzinfo=KST)
    assert deadline_end("2026년 12월 29일 19시 30분까지", "2026-12-29") == datetime(2026,12,29,19,30,tzinfo=KST)
    assert deadline_end("2026-12-29 19:00", "2026-12-29") == datetime(2026,12,29,19,tzinfo=KST)
    assert deadline_end("2026-12-29 99:30", "2026-12-29") is None
    assert deadline_end("2026-12-29 19", "2026-12-29") is None
    assert deadline_end("추후 공지", "2026-12-29") is None
    row={"progress":"OPEN","requires_login":0,"requires_sns_post":0,"deadline_sort":"2026-12-30"}
    assert qualifies(row,"soon",datetime(2026,12,29,23,59,tzinfo=KST))
    assert not recommended({**row, "requires_sns_post":None})


def test_korean_meridiem_and_legacy_backfill(client):
    from migrate_db import migrate_db

    assert deadline_end("12/31 오전 12시", "2026-12-31") == datetime(2026, 12, 31, tzinfo=KST)
    assert collect.normalize_deadline("2026년 12월 31일오후 6시까지") == "2026-12-31"
    assert deadline_end("12월 31일오후 6시까지", "2026-12-31") == datetime(2026, 12, 31, 18, tzinfo=KST)
    assert deadline_end("오늘 오후 12시 30분", "2026-12-31") == datetime(2026, 12, 31, 12, 30, tzinfo=KST)
    assert deadline_end("12/31 오후 13시", "2026-12-31") is None
    with sqlite3.connect(collect.DB_PATH) as conn:
        conn.execute(
            "INSERT INTO surveys (source_url,source_text,deadline,source_posted_at) VALUES (?,?,?,?)",
            ("https://x.com/test/status/1", "본문", "12/31 오후 6시까지", "2026-12-29T00:00:00Z"),
        )
        migrate_db(conn)
        migrate_db(conn)
    row = client.get("/api/surveys").json()["items"][0]
    assert row["deadline_at"] == "2026-12-31T18:00:00+09:00"
    assert row["deadline"] == "12/31 오후 6시까지"


def test_hermes_children_exclude_admin_credentials(monkeypatch):
    monkeypatch.setenv("SURVEY_ADMIN_PASSWORD", "synthetic-secret")
    monkeypatch.setenv("SURVEY_ADMIN_USERNAME", "fixture")
    assert "SURVEY_ADMIN_PASSWORD" not in collect._hermes_env()
    assert "SURVEY_ADMIN_USERNAME" not in collect._hermes_env()


def test_shared_deadline_projection_at_explicit_time(client):
    sid = make_survey(client, "https://example.test/test/deadline", "경계", deadline="2026-12-29 19:00")
    with sqlite3.connect(collect.DB_PATH) as conn:
        conn.row_factory=sqlite3.Row
        conn.execute("UPDATE surveys SET requires_login=0, requires_sns_post=0 WHERE id=?", (sid,))
        before = public_rows(conn, datetime(2026,12,29,18,59,59,tzinfo=KST))
        after = public_rows(conn, datetime(2026,12,29,19,0,1,tzinfo=KST))
        assert recommended(before[0]) and after[0]["progress"] == "CLOSED"
        assert "전체 1건" in render_document(before, datetime(2026,12,29,18,59,59,tzinfo=KST))
        assert "전체 0건" in render_document(after, datetime(2026,12,29,19,0,1,tzinfo=KST))
