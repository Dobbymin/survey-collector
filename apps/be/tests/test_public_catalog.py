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
    for path in ("/api/surveys", f"/api/surveys/{sid}", "/api/stats", "/agent.md", "/event.json"):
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
    assert "/surveys/110 " not in res.text and "/surveys/106 " not in res.text
    assert "/surveys/107 " in res.text
    events = client.get("/event.json").json()
    assert events["total"] == 108 and len(events["items"]) == 108
    assert 110 not in [item["id"] for item in events["items"]] and 106 not in [item["id"] for item in events["items"]]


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

def test_event_catalog_deadlines_and_same_order(client, monkeypatch):
    import re
    from datetime import datetime
    from public_catalog import event_catalog, render_document, KST, GROUPS, document_origin

    now = datetime(2026, 12, 29, 10, 30, tzinfo=KST)

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now

    monkeypatch.setattr(main, "datetime", FixedDatetime)
    fixtures = [
        ("날짜만", "2026-12-29", "2026-12-29", 0, 0, "상품권 5,000원 (추첨)"),
        ("시각 있음", "2026년 12월 31일 오후 6시", "2026-12-31", 0, 0, None),
        ("자정", "2026-12-29 24:00", "2026-12-29", 0, 0, None),
        ("로그인", "2026-12-30", "2026-12-30", 1, 0, None),
        ("조건 미확인", "2026-12-30", "2026-12-30", None, 0, None),
        ("마감 미정", "추후 공지", None, 0, 0, None),
        ("마감", "2026-12-29 10:00", "2026-12-29", 0, 0, None),
        ("중복", "2026-12-30", "2026-12-30", 0, 0, None),
    ]
    with sqlite3.connect(collect.DB_PATH) as conn:
        for i, (title, raw, day, login, sns, reward) in enumerate(fixtures, 1):
            conn.execute(
                "INSERT INTO surveys (source_url,source_text,title,deadline,deadline_sort,requires_login,requires_sns_post,reward,has_reward,survey_url) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (f"https://example.test/source/{i}", "PRIVATE_SOURCE", title, raw, day, login, sns, reward, int(bool(reward)), "javascript:alert(1)" if i == 6 else "https://example.test/form"),
            )
        conn.execute("UPDATE surveys SET status='duplicate' WHERE id=8")
        conn.execute("UPDATE surveys SET participation_notes='PRIVATE_NOTE',pickle_instruction='PRIVATE_INSTRUCTION' WHERE id=1")
        conn.row_factory = sqlite3.Row
        rows = public_rows(conn, now)
    catalog = event_catalog(rows, now, "http://testserver")
    markdown = render_document(rows, now, "http://testserver")
    api = client.get("/event.json")
    doc = client.get("/agent.md")
    assert api.status_code == 200 and api.headers["content-type"] == "application/json"
    assert api.headers["cache-control"] == doc.headers["cache-control"] == "no-store"
    assert api.json() == catalog and doc.text == markdown
    assert catalog["as_of"] == "2026-12-29T10:30+09:00"
    assert catalog["total"] == 6
    assert catalog["counts"] == {"recommended": 3, "requires_activity": 1, "conditions_unknown": 1, "deadline_unknown": 1}
    ids = [row["id"] for row in catalog["items"]]
    assert ids == [1, 3, 2, 4, 5, 6]
    assert [int(i) for i in re.findall(r"상세: \S+/surveys/(\d+)\s", markdown)] == ids
    assert len(re.findall(r"^### \d+\.", markdown, re.M)) == len(ids)
    assert "2026-12-29 (오늘 마감)" in markdown
    assert "2026-12-29 24:00 (오늘 마감)" in markdown
    assert "2026-12-31 18:00 (D-2)" in markdown
    assert "상품권 5,000원 (추첨)" in markdown
    by_id = {item["id"]: item for item in catalog["items"]}
    assert by_id[1]["deadline_time"] is None and by_id[3]["deadline_time"] == "24:00"
    assert by_id[2]["deadline_time"] == "18:00"
    assert by_id[5]["requires_login"] is None
    assert by_id[6]["deadline_date"] is None and by_id[6]["deadline_time"] is None
    assert by_id[6]["survey_url"] is None
    assert "PRIVATE_" not in api.text + markdown and "participation_status" not in api.text
    assert "같은 목록의 JSON: http://testserver/event.json" in markdown
    assert catalog["document_url"] == "http://testserver/agent.md"
    for key, title, _ in GROUPS:
        assert f"## {title} ({catalog['counts'][key]}건)" in markdown
    assert document_origin("http://info.dobbymin.cloud/") == "https://info.dobbymin.cloud"
    assert document_origin("http://localhost:5173/") == "http://localhost:5173"
    assert document_origin("http://localhost:5173/") + "/event.json" == "http://localhost:5173/event.json"
    live_host = TestClient(main.app, base_url="http://info.dobbymin.cloud")
    assert "같은 목록의 JSON: https://info.dobbymin.cloud/event.json" in live_host.get("/agent.md").text
    assert live_host.get("/event.json").json()["document_url"] == "https://info.dobbymin.cloud/agent.md"

def test_list_candidate_optimizations_preserve_all_filters_and_pages(client, monkeypatch):
    from itertools import product
    from datetime import datetime
    from public_catalog import KST, public_rows, qualifies

    now = datetime(2026, 12, 30, 0, 0, tzinfo=KST)
    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now
    monkeypatch.setattr(main, "datetime", FrozenDatetime)
    specs = [
        ("2026-12-29", "2026-12-29", 0, 0),
        ("2026-12-30", "2026-12-30", 0, 0),
        ("2026-12-31 09:00", "2026-12-31", 0, 0),
        ("2026-12-30", "20261230", 0, 0),
        ("invalid", "2026-12-01", 0, 0),
        ("2026-12-31", "2026-12-31", 1, 0),
        ("2026-12-31", "2026-12-31", None, 0),
        ("2026-12-31", "2026-12-31", 0, None),
        (None, None, 0, 0),
    ]
    with sqlite3.connect(collect.DB_PATH) as conn:
        for i, (raw, day, login, sns) in enumerate(specs, 1):
            conn.execute("INSERT INTO surveys (source_url,source_text,title,description,deadline,deadline_sort,requires_login,requires_sns_post,survey_url,sns_platforms) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (f"https://example.test/{i}", "private", ("Straße" if i%2 else "other"), "fixture", raw, day, login, sns, "javascript:alert(1)" if i==2 else "https://example.test/form", '["instagram"]'))
        conn.row_factory = sqlite3.Row
        rows=public_rows(conn,now)
    for scope, login, sort, search in product(
            ("recommended","soon","all","unfiltered"), (None,"true","false","unknown"),
            ("recent","deadline","deadline_desc"), ("","STRASSE")):
        expected = [row for row in rows if qualifies(row,scope,now) and (login is None or row["requires_login"]=={"true":1,"false":0,"unknown":None}[login])
                    and (not search or search.casefold() in row["title"].casefold())]
        if sort=="deadline":
            expected.sort(key=lambda row:({"OPEN":0,"UNKNOWN":1,"CLOSED":2}[row["progress"]],row["deadline_at"] or "",row["id"]))
        elif sort=="deadline_desc":
            expected.sort(key=lambda row:(row["deadline_at"] is not None,row["deadline_at"] or "",row["id"]),reverse=True)
        else:
            expected.sort(key=lambda row:row["id"],reverse=True)
        params={"scope":scope,"sort":sort,"search":search,"limit":3,"page":1}
        if login is not None:params["requires_login"]=login
        for page in (1,2):
            params["page"]=page
            response=client.get("/api/surveys",params=params).json()
            assert response=={"items":expected[(page-1)*3:page*3],"total":len(expected),"page":page,"limit":3},params

def test_list_candidate_and_page_use_same_snapshot(client, monkeypatch):
    sid = make_survey(client, "https://example.test/snapshot", "before", deadline="2999-12-31")
    with sqlite3.connect(collect.DB_PATH) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
    original = main.public_page_rows
    changed = False

    def change_between_queries(conn, candidates):
        nonlocal changed
        if not changed:
            with sqlite3.connect(collect.DB_PATH) as writer:
                writer.execute("UPDATE surveys SET title='after' WHERE id=?", (sid,))
            changed = True
        return original(conn, candidates)

    monkeypatch.setattr(main, "public_page_rows", change_between_queries)
    first = client.get("/api/surveys").json()
    assert first["total"] == 1 and first["items"][0]["title"] == "before"
    second = client.get("/api/surveys").json()
    assert second["total"] == 1 and second["items"][0]["title"] == "after"

def test_document_payload_larger_than_single_batch(client):
    with sqlite3.connect(collect.DB_PATH) as conn:
        for i in range(520):
            conn.execute("INSERT INTO surveys (source_url,source_text,title,deadline,deadline_sort,requires_login,requires_sns_post) VALUES (?,?,?,?,?,?,?)",
                         (f"https://example.test/batch/{i}", "fixture", f"item {i}", "2999-12-31", "2999-12-31", 0, 0))
    catalog=client.get("/event.json").json()
    assert catalog["total"]==520
    assert [row["id"] for row in catalog["items"]]==list(range(1,521))
    assert "### 520." in client.get("/agent.md").text

def test_public_links_plain_and_safe(client):
    from public_catalog import plain_link
    assert plain_link("https://example.test/49", "설문") == "설문: https://example.test/49"
    assert plain_link("https://example.test/a(b)?x=1&y=2", "설문") == "설문: https://example.test/a%28b%29?x=1&y=2"
    assert plain_link("javascript:alert(1)", "설문") == "설문: 링크 미확인"
    assert plain_link("https://user:pass@example.test/path", "설문") == "설문: 링크 미확인"
    assert plain_link(None, "모집 글") == "모집 글: 링크 미확인"
    sid=make_survey(client, "https://example.test/source", "link fixture", survey_url="https://example.test/form", deadline="2999-12-31")
    data=client.get("/event.json").json()
    row=next(r for r in data["items"] if r["id"]==sid)
    assert row["detail_url"]==f"http://testserver/surveys/{sid}"
    doc=client.get("/agent.md").text
    assert f"- 상세: http://testserver/surveys/{sid} / 설문: https://example.test/form / 모집 글: https://example.test/source" in doc
    assert "[상세](" not in doc and "[설문](" not in doc and "[모집 글](" not in doc


def test_spa_direct_paths_do_not_override_api_or_documents(client):
    for path in ("/", "/surveys", "/surveys/757", "/surveys/invalid", "/history", "/admin", "/dashboard"):
        response=client.get(path)
        assert response.status_code==200 and response.headers["content-type"].startswith("text/html"),path
    assert client.get("/api/surveys/invalid").status_code==422
    assert client.get("/api/does-not-exist").status_code==404
    assert client.get("/agent.md").headers["content-type"].startswith("text/markdown")
    assert client.get("/event.json").headers["content-type"]=="application/json"

def test_initial_html_fragment_uses_same_public_page_and_escapes_script(client):
    import json
    sid=make_survey(client,"https://example.test/initial","</script><!--#include virtual='/bad'-->",deadline="2999-12-31")
    with sqlite3.connect(collect.DB_PATH) as conn:
        conn.execute("UPDATE surveys SET requires_login=0, requires_sns_post=0, participation_notes='PRIVATE_NOTE' WHERE id=?", (sid,))
    actual=client.get("/internal/initial-list-data")
    assert actual.status_code==200 and actual.headers["cache-control"]=="no-store"
    assert actual.headers["content-type"].startswith("text/html")
    prefix='<script type="application/json" id="survey-initial-data">'
    assert actual.text.startswith(prefix)
    payload, markup = actual.text[len(prefix):].split("</script>", 1)
    assert markup.startswith('<template id="survey-initial-screen">')
    assert "&lt;/script&gt;" in markup and "<!--" not in markup
    assert "PRIVATE_NOTE" not in markup and "표시 1건 / 조회 1건" in markup
    assert "</script>" not in payload and "<!--" not in payload and "PRIVATE_NOTE" not in payload
    expected=client.get("/api/surveys?search=&scope=recommended&sort=deadline&limit=12&page=1").json()
    assert json.loads(payload)==expected
