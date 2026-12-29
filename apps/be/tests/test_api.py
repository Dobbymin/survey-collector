import json
import sqlite3
from pathlib import Path

import collect
import main
from conftest import make_survey
from migrate_db import migrate_db


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


# --- AI Agent 작업 지침(/api/agent-instructions) ---
def test_agent_instructions_shape(client):
    res = client.get("/api/agent-instructions")
    assert res.status_code == 200
    body = res.json()
    assert body["version"] == 8
    assert body["eligible_statuses"] == ["NOT_STARTED"]
    for key in ("summary", "steps", "rules", "api", "skip_statuses"):
        assert key in body


def test_agent_requests_match_shared_static_file(client):
    source = json.loads((Path(main.__file__).with_name("agent_requests.json")).read_text(encoding="utf-8"))
    body = client.get("/api/agent-instructions").json()
    assert {key: body[key] for key in source} == source
    assert source["request"] != source["soon_request"]
    assert "마감 전 설문 중" in source["request"]
    assert "한국 시간 기준 오늘 또는 내일 마감" in source["soon_request"]
    for prompt in (source["request"], source["soon_request"]):
        assert prompt.startswith(source["document_url"])
        assert "별도 제출 확인 없이 바로 응모" in prompt
        assert "같은 응모 세션에서 재사용" in prompt
        assert "부족한 필수 정보는 모아서 한 번에" in prompt
        assert "스스로 판단해서 자세하고 자연스러운 한국어" in prompt
        assert "실제 경험이나 사실은 지어내지 마" in prompt
        assert "내가 승인한 설문만 제출" not in prompt
    assert client.get("/agent.md").status_code == 200


def test_agent_instructions_steps_cover_full_procedure(client):
    steps = client.get("/api/agent-instructions").json()["steps"]
    assert [s["n"] for s in steps] == [1, 2, 3, 4, 5]
    joined = " ".join(s["detail"] for s in steps)
    for required in ("자격", "CAPTCHA", "별도 제출 확인 없이 바로 응모", "자동 참여 금지", "참여 완료", "재제출"):
        assert required in joined
    assert "PATCH /api/" not in joined


def test_agent_instructions_rules_match_participation_statuses(client):
    body = client.get("/api/agent-instructions").json()
    assert body["api"]["participation_statuses"] == ["NOT_STARTED", "COMPLETED"]
    assert set(body["skip_statuses"]) == {"COMPLETED"}
    do_text = " ".join(body["rules"]["do"])
    dont = " ".join(body["rules"]["dont"])
    assert "별도 제출 확인 없이 바로 응모" in do_text
    assert "반복 질문 없이 재사용" in do_text
    assert "부족한 내용을 모아 한 번에" in do_text
    assert "답변을 기다리는 설문만 보류하고 다른 설문을 계속 진행" in do_text
    assert "요청 범위를 벗어나" in do_text
    assert "일반적인 주관식 의견과 개선 제안은 개별 질문을 하지 말고 직접 작성" in do_text
    assert "상투적인 AI 말투, 과장, 반복은 피하고 자연스러운 한국어" in do_text
    assert "실제 이용 경험, 자격, 개인정보와 사실은 지어내지 않는다" in do_text
    assert "한 번에 승인받는다" not in do_text
    assert "결과가 불명확한 설문을 재제출하지 않는다" in dont
    assert "사용자가 요청하지 않은 설문에 응모" in dont
    assert "참여 완료" in dont
    assert "허위 개인정보를 입력하지 않는다" in dont


def test_public_agent_document_direct_participation_policy(client):
    body = client.get("/api/agent-instructions").json()
    document = client.get("/agent.md").text
    for step in body["steps"]:
        assert step["detail"] in document
    assert "별도 제출 확인 없이 바로 응모" in document
    assert "한 번에 승인받는다" not in document
    assert "자동 참여 금지 설문은 제외" in document
    assert "결과 불명 시 재제출하지 말고" in document


def test_list_response_shape(client):
    make_survey(client, "https://x.com/s/1", "설문 A")
    res = client.get("/api/surveys")
    body = res.json()
    assert res.status_code == 200
    assert set(body.keys()) == {"items", "total", "page", "limit"}
    item = body["items"][0]
    for key in ("id", "source_url", "title", "description", "survey_url",
                "deadline", "collected_at", "progress"):
        assert key in item
    assert "participation_status" not in item


def test_list_search(client):
    make_survey(client, "https://x.com/s/1", "만족도 조사")
    make_survey(client, "https://x.com/s/2", "인터뷰 모집")

    assert client.get("/api/surveys", params={"search": "만족도"}).json()["total"] == 1
    assert client.get("/api/surveys", params={"search": "없는검색어"}).json()["total"] == 0


def test_list_never_filters_by_private_status(client):
    first = make_survey(client, "https://example.test/post/1", "설문 A")
    make_survey(client, "https://example.test/post/2", "설문 B")
    with sqlite3.connect(collect.DB_PATH) as conn:
        conn.execute("UPDATE surveys SET participation_status='COMPLETED' WHERE id=?", (first,))
    assert client.get("/api/surveys", params={"status":"COMPLETED"}).json()["total"] == 2


def test_list_sort_deadline_nulls_last(client):
    make_survey(client, "https://x.com/s/1", "설문 A", deadline="2999-12-04")
    make_survey(client, "https://x.com/s/2", "설문 B", deadline="2999-01-01")
    id3 = make_survey(client, "https://x.com/s/3", "설문 C")
    with sqlite3.connect(collect.DB_PATH) as conn:
        # deadline_sort는 deadline의 파생 컬럼이므로 함께 NULL로 만든다.
        conn.execute(
            "UPDATE surveys SET deadline = NULL, deadline_sort = NULL WHERE id = ?",
            (id3,),
        )

    items = client.get("/api/surveys", params={"sort": "deadline"}).json()["items"]
    assert [item["id"] for item in items] == [2, 1, 3]


def test_get_survey_detail(client):
    make_survey(client, "https://x.com/s/1", "설문 A", survey_url="https://forms.gle/x")
    body = client.get("/api/surveys/1").json()
    assert body["title"] == "설문 A"
    assert body["survey_url"] == "https://forms.gle/x"
    assert "participation_notes" not in body


def test_get_survey_404(client):
    assert client.get("/api/surveys/999").status_code == 404


def test_delete_survey(client):
    sid = make_survey(client, "https://x.com/s/del1", "삭제 대상")
    res = client.delete(f"/api/admin/surveys/{sid}")
    assert res.status_code == 200
    assert res.json() == {"deleted": True, "id": sid}
    assert client.get(f"/api/surveys/{sid}").status_code == 404
    assert client.delete(f"/api/admin/surveys/{sid}").status_code == 404


def test_old_public_status_cannot_overwrite_legacy_record(client):
    survey_id = make_survey(client, "https://example.test/post/1", "설문 A")
    with sqlite3.connect(collect.DB_PATH) as conn:
        conn.execute("UPDATE surveys SET participation_status='COMPLETED', participation_notes='legacy private note', participation_started_at='2026-01-01', participation_completed_at='2026-01-02', updated_at='2026-01-03' WHERE id=?", (survey_id,))
    before = client.get(f"/api/admin/surveys/{survey_id}").json()
    for value in ("NOT_STARTED", "IN_PROGRESS", "COMPLETED", "INELIGIBLE", "EXPIRED", "FAILED", "DONE"):
        assert client.patch(f"/api/surveys/{survey_id}/status", json={"participation_status": value, "participation_notes":"changed"}).status_code == 410
    assert client.get(f"/api/admin/surveys/{survey_id}").json() == before
    assert "participation_notes" not in client.get(f"/api/surveys/{survey_id}").json()
    stats = client.get("/api/stats").json()
    assert stats == {"total":1, "valid_ids":[survey_id], "open_count":0, "closed_count":0, "unknown_deadline_count":1}


def test_instruction_404_without_hermes_call(client):
    assert client.post("/api/admin/surveys/999/instruction").status_code == 404


# --- Hermes 지시문 생성 실패 모드: 기존 지시문·DB 데이터 유지 검증 ---
def seed_instruction(client, survey_id):
    with sqlite3.connect(collect.DB_PATH) as conn:
        conn.execute(
            "UPDATE surveys SET pickle_instruction = '기존 지시문', updated_at = '2026-01-01 00:00:00' WHERE id = ?",
            (survey_id,),
        )


def get_row(client, survey_id):
    return client.get(f"/api/admin/surveys/{survey_id}").json()


def test_instruction_runtime_failure_preserves_existing(client, monkeypatch):
    survey_id = make_survey(client, "https://x.com/s/20", "설문 실패1")
    seed_instruction(client, survey_id)

    def boom(survey):
        raise RuntimeError("hermes exploded")

    monkeypatch.setattr(main, "generate_pickle_instruction", boom)
    res = client.post(f"/api/admin/surveys/{survey_id}/instruction")
    assert res.status_code == 502
    body = get_row(client, survey_id)
    assert body["pickle_instruction"] == "기존 지시문"
    assert body["updated_at"] == "2026-01-01 00:00:00"


def test_instruction_timeout_preserves_existing(client, monkeypatch):
    import subprocess

    survey_id = make_survey(client, "https://x.com/s/21", "설문 실패2")
    seed_instruction(client, survey_id)

    def slow(survey):
        raise subprocess.TimeoutExpired(cmd="hermes", timeout=180)

    monkeypatch.setattr(main, "generate_pickle_instruction", slow)
    res = client.post(f"/api/admin/surveys/{survey_id}/instruction")
    assert res.status_code == 504
    body = get_row(client, survey_id)
    assert body["pickle_instruction"] == "기존 지시문"
    assert body["updated_at"] == "2026-01-01 00:00:00"


def test_instruction_empty_output_preserves_existing(client, monkeypatch):
    survey_id = make_survey(client, "https://x.com/s/22", "설문 실패3")
    seed_instruction(client, survey_id)
    monkeypatch.setattr(main, "generate_pickle_instruction", lambda survey: "")
    res = client.post(f"/api/admin/surveys/{survey_id}/instruction")
    assert res.status_code == 502
    body = get_row(client, survey_id)
    assert body["pickle_instruction"] == "기존 지시문"


def test_instruction_hermes_missing_executes_real_failure_path(client, monkeypatch):
    # stub이 아니라 실제 subprocess 실행(PATH에서 hermes 제거)으로 FileNotFoundError를 유발한다.
    import os

    survey_id = make_survey(client, "https://x.com/s/23", "설문 실패4")
    seed_instruction(client, survey_id)

    monkeypatch.setattr(collect, "_hermes_python", lambda: "hermes")
    real_run = collect.subprocess.run

    def run_without_hermes(*args, **kwargs):
        env = kwargs.pop("env", None) or os.environ.copy()
        env["PATH"] = "/nonexistent"
        return real_run(*args, env=env, **kwargs)

    monkeypatch.setattr(collect.subprocess, "run", run_without_hermes)
    res = client.post(f"/api/admin/surveys/{survey_id}/instruction")
    assert res.status_code == 502
    body = get_row(client, survey_id)
    assert body["pickle_instruction"] == "기존 지시문"


# --- 수집(AI 추출) 실패 모드 ---
def test_collect_invalid_json_returns_502_and_saves_nothing(client, monkeypatch):
    def fake_run(*args, **kwargs):
        return collect.subprocess.CompletedProcess(args=args[0], returncode=0,
                                                   stdout="이것은 JSON이 아닙니다", stderr="")

    monkeypatch.setattr(collect.subprocess, "run", fake_run)
    res = client.post(
        "/api/admin/collect",
        json={"source_url": "https://x.com/s/30", "source_text": "본문"},
    )
    assert res.status_code == 502
    assert client.get("/api/surveys").json()["total"] == 0


def test_collect_timeout_returns_504_and_saves_nothing(client, monkeypatch):
    import subprocess

    def slow_run(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="hermes", timeout=180)

    monkeypatch.setattr(collect.subprocess, "run", slow_run)
    res = client.post(
        "/api/admin/collect",
        json={"source_url": "https://x.com/s/31", "source_text": "본문"},
    )
    assert res.status_code == 504
    assert client.get("/api/surveys").json()["total"] == 0


# --- normalize_url 회귀 ---
def test_normalize_url_variants():
    from collect import normalize_url

    assert normalize_url(None) is None
    assert normalize_url("") is None
    assert normalize_url("[참여](https://forms.gle/abc)") == "https://forms.gle/abc"
    assert normalize_url("https://forms.gle/x.") == "https://forms.gle/x"
    assert normalize_url("참여 링크: https://forms.gle/y)") == "https://forms.gle/y"
    assert normalize_url("URL 없음") == "URL 없음"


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


# --- 마감일 정규화(deadline_sort) ---
def test_normalize_deadline_supported_formats():
    from collect import normalize_deadline

    assert normalize_deadline("2026-12-04") == "2026-12-04"
    assert normalize_deadline("2026년 12월 4일") == "2026-12-04"
    assert normalize_deadline("2026/12/4") == "2026-12-04"
    assert normalize_deadline("2026.12.4") == "2026-12-04"


def test_normalize_deadline_single_digit_month_day():
    from collect import normalize_deadline

    assert normalize_deadline("2026년 1월 2일") == "2026-01-02"
    assert normalize_deadline("2026년1월2일") == "2026-01-02"
    assert normalize_deadline("2026/1/2") == "2026-01-02"
    assert normalize_deadline("2026.1.2.") == "2026-01-02"


def test_normalize_deadline_leap_year():
    from collect import normalize_deadline

    assert normalize_deadline("2024-02-29") == "2024-02-29"
    assert normalize_deadline("2024년 2월 29일") == "2024-02-29"
    assert normalize_deadline("2023-02-29") is None  # 윤년 아님


def test_normalize_deadline_rejects_invalid_calendar_dates():
    from collect import normalize_deadline

    assert normalize_deadline("2026-13-01") is None  # 13월
    assert normalize_deadline("2026-00-10") is None
    assert normalize_deadline("2026-02-30") is None
    assert normalize_deadline("2026년 4월 31일") is None


def test_normalize_deadline_rejects_dates_without_year():
    from collect import normalize_deadline

    assert normalize_deadline("12월 4일") is None
    assert normalize_deadline("2026-12") is None


def test_normalize_deadline_with_suffix_and_reference_date():
    from datetime import date
    from collect import normalize_deadline

    assert normalize_deadline("2026년 12월 6일(일)") == "2026-12-06"
    assert normalize_deadline("2026-12-06 18:00") == "2026-12-06"
    ref = date(2026, 11, 26)
    assert normalize_deadline("12.7 18:00", reference_date=ref) == "2026-12-07"
    assert normalize_deadline("12.2", reference_date=ref) == "2026-12-02"
    assert normalize_deadline("12월 7일 18시", reference_date=ref) == "2026-12-07"
    assert normalize_deadline("9/30 (월)", reference_date=ref) == "2026-09-30"
    assert normalize_deadline("1/5", reference_date=ref) == "2027-01-05"
    assert normalize_deadline("2026. 12. 16") == "2026-12-16"
    assert normalize_deadline("~12/31", reference_date=ref) == "2026-12-31"
    assert normalize_deadline("오늘 24:00", reference_date=ref) == "2026-11-26"


def test_is_valid_external_survey_url():
    from collect import is_valid_external_survey_url

    assert is_valid_external_survey_url("https://forms.gle/abc") is True
    assert is_valid_external_survey_url("https://x.com/user/status/1") is False
    assert is_valid_external_survey_url("https://twitter.com/user/status/1") is False
    assert is_valid_external_survey_url("") is False
    assert is_valid_external_survey_url(None) is False


def test_extract_surveys_splits_multiple_items(monkeypatch):
    hermes_json = """
    {
      "is_survey": true,
      "surveys": [
        {"title": "설문 1", "survey_url": "https://forms.gle/a", "deadline": "12월 5일"},
        {"title": "설문 2", "survey_url": "https://forms.gle/b", "deadline": "12월 6일"}
      ]
    }
    """
    monkeypatch.setattr(
        collect.subprocess,
        "run",
        lambda *a, **kw: collect.subprocess.CompletedProcess(args=a[0], returncode=0, stdout=hermes_json, stderr=""),
    )
    items = collect.extract_surveys("https://x.com/u/status/1", "모음")
    assert len(items) == 2
    assert [i["title"] for i in items] == ["설문 1", "설문 2"]
    assert all(i["is_survey"] is True for i in items)


def test_normalize_deadline_rejects_multi_date_sentences():
    from collect import normalize_deadline

    assert normalize_deadline("2026-12-01부터 2026-12-31까지") is None
    assert normalize_deadline("11월 30일 또는 12월 5일 마감") is None


def test_normalize_deadline_rejects_none_empty_unparseable():
    from collect import normalize_deadline

    assert normalize_deadline(None) is None
    assert normalize_deadline("") is None
    assert normalize_deadline("   ") is None
    assert normalize_deadline("마감일 미정") is None


LEGACY_SCHEMA_SQL = """
    CREATE TABLE surveys (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_url TEXT NOT NULL UNIQUE,
        source_text TEXT NOT NULL,
        title TEXT,
        description TEXT,
        survey_url TEXT,
        deadline TEXT,
        collected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
"""


def test_migration_backfills_deadline_sort_idempotent(tmp_path):
    # deadline_sort가 없는 구버전 스키마를 시뮬레이션한다.
    db_path = tmp_path / "legacy.db"
    legacy_rows = [
        ("https://x.com/d/1", "2026년 12월 4일", "2026-12-04"),
        ("https://x.com/d/2", "2026-12-31", "2026-12-31"),
        ("https://x.com/d/3", "2026/11/20", "2026-11-20"),
        ("https://x.com/d/4", "2026.10.5", "2026-10-05"),
        ("https://x.com/d/5", "마감일 미정", None),
        ("https://x.com/d/6", "2026-02-30", None),  # 잘못된 달력 날짜
    ]
    with sqlite3.connect(db_path) as conn:
        conn.execute(LEGACY_SCHEMA_SQL)
        for source_url, deadline, _ in legacy_rows:
            conn.execute(
                "INSERT INTO surveys (source_url, source_text, title, deadline) VALUES (?, ?, ?, ?)",
                (source_url, "본문", f"설문 {source_url[-1]}", deadline),
            )
        before = conn.execute(
            "SELECT id, deadline FROM surveys ORDER BY id"
        ).fetchall()

        migrate_db(conn)
        # 두 번 실행(멱등성): 값이 변하지 않아야 한다.
        migrate_db(conn)

        columns = [row[1] for row in conn.execute("PRAGMA table_info(surveys)")]
        assert "deadline_sort" in columns

        after = conn.execute(
            "SELECT id, deadline FROM surveys ORDER BY id"
        ).fetchall()
        assert before == after  # 원본 deadline 보존

        sorts = conn.execute(
            "SELECT source_url, deadline_sort FROM surveys ORDER BY id"
        ).fetchall()
        assert sorts == [
            ("https://x.com/d/1", "2026-12-04"),
            ("https://x.com/d/2", "2026-12-31"),
            ("https://x.com/d/3", "2026-11-20"),
            ("https://x.com/d/4", "2026-10-05"),
            ("https://x.com/d/5", None),
            ("https://x.com/d/6", None),
        ]


def seed_deadline_surveys(client):
    """정렬 검증용: 서로 다른 형식 + 해석 불가 마감일 4건."""
    make_survey(client, "https://x.com/s/40", "ISO", deadline="2999-12-31")
    make_survey(client, "https://x.com/s/41", "한글", deadline="2999년 12월 4일")
    make_survey(client, "https://x.com/s/42", "슬래시", deadline="2999/11/20")
    make_survey(client, "https://x.com/s/43", "미정", deadline="마감일 미정")


def test_list_sort_deadline_mixed_formats_asc(client):
    seed_deadline_surveys(client)
    items = client.get("/api/surveys", params={"sort": "deadline"}).json()["items"]
    assert [item["deadline_sort"] for item in items] == [
        "2999-11-20", "2999-12-04", "2999-12-31", None,
    ]
    # API 응답에 deadline_sort 필드가 추가되었는지도 함께 확인
    assert "deadline_sort" in items[0]


def test_list_sort_deadline_desc_nulls_last(client):
    seed_deadline_surveys(client)
    items = client.get("/api/surveys", params={"sort": "deadline_desc"}).json()["items"]
    assert [item["deadline_sort"] for item in items] == [
        "2999-12-31", "2999-12-04", "2999-11-20", None,
    ]


def test_list_sort_deadline_same_date_tiebreak_is_collection_order(client):
    # 다른 형식이지만 같은 날짜: 수집 순서(id 오름차순)로 안정적으로 정렬된다.
    make_survey(client, "https://x.com/s/50", "먼저", deadline="2999-12-04")
    make_survey(client, "https://x.com/s/51", "나중", deadline="2999.12.4")
    items = client.get("/api/surveys", params={"sort": "deadline"}).json()["items"]
    assert [item["id"] for item in items] == [1, 2]

    items_desc = client.get("/api/surveys", params={"sort": "deadline_desc"}).json()["items"]
    assert [item["id"] for item in items_desc] == [2, 1]


def test_save_survey_normalizes_deadline_on_insert_and_update(client):
    # 신규 수집 데이터 정규화
    survey_id = make_survey(
        client, "https://x.com/s/60", "정규화", deadline="2026년 12월 4일"
    )
    row = client.get(f"/api/surveys/{survey_id}").json()
    assert row["deadline"] == "2026년 12월 4일"  # 원본 보존
    assert row["deadline_sort"] == "2026-12-04"

    # 기존 설문 업데이트(재수집): deadline과 파생 컬럼이 함께 갱신된다
    collect.save_survey(
        "https://x.com/s/60",
        "테스트 본문",
        {"is_survey": True, "title": "정규화", "description": "설명",
         "survey_url": None, "deadline": "2026/11/30"},
    )
    row = client.get(f"/api/surveys/{survey_id}").json()
    assert row["deadline"] == "2026/11/30"
    assert row["deadline_sort"] == "2026-11-30"

    # 해석 불가한 값으로 변경되면 파생 컬럼은 NULL로 정리된다
    collect.save_survey(
        "https://x.com/s/60",
        "테스트 본문",
        {"is_survey": True, "title": "정규화", "description": "설명",
         "survey_url": None, "deadline": "마감일 미정"},
    )
    row = client.get(f"/api/surveys/{survey_id}").json()
    assert row["deadline"] == "마감일 미정"
    assert row["deadline_sort"] is None


# --- 3단계: 참여 조건 메타데이터 ---
def test_tri_state_conversion():
    from collect import tri_state

    assert tri_state(True) == 1
    assert tri_state(False) == 0
    assert tri_state(None) is None
    assert tri_state("true") == 1
    assert tri_state("false") == 0
    # 임의로 판단하지 않고 미확인(NULL)을 유지한다
    assert tri_state("확인 불가") is None
    assert tri_state(123) is None


def test_extract_survey_normalizes_tri_state_metadata(client, monkeypatch):
    hermes_json = """
    {
      "is_survey": true,
      "title": "메타데이터 설문",
      "description": "설명",
      "survey_url": "https://forms.gle/meta",
      "deadline": "2026-12-31",
      "requires_login": true,
      "requires_sns_post": "false",
      "sns_post_details": null,
      "eligibility": "20세 이상 대한민국 거주자",
      "personal_data_required": "unknown",
      "reward": "스타벅스 기프티콘 100명"
    }
    """

    def fake_run(*args, **kwargs):
        return collect.subprocess.CompletedProcess(args=args[0], returncode=0,
                                                   stdout=hermes_json, stderr="")

    monkeypatch.setattr(collect.subprocess, "run", fake_run)
    data = collect.extract_survey("https://x.com/s/meta", "본문")
    assert data["requires_login"] == 1
    assert data["requires_sns_post"] == 0
    assert data["personal_data_required"] is None  # 모호한 값은 미확인 유지

    collect.save_survey("https://x.com/s/meta", "본문", data)
    body = client.get("/api/surveys").json()["items"][0]
    assert body["requires_login"] == 1
    assert body["requires_sns_post"] == 0
    assert body["eligibility"] == "20세 이상 대한민국 거주자"
    assert body["reward"] == "스타벅스 기프티콘 100명"
    assert body["sns_post_details"] is None
    detail = client.get(f"/api/surveys/{body['id']}").json()
    assert detail["personal_data_required"] is None


def test_surveys_without_metadata_return_nulls(client):
    # 기존 데이터 하위 호환성: 메타데이터 없는 설문은 전부 NULL(미확인)이다.
    make_survey(client, "https://x.com/s/70", "구버전 설문")
    item = client.get("/api/surveys").json()["items"][0]
    for key in ("requires_login", "requires_sns_post", "sns_post_details",
                "eligibility", "personal_data_required", "reward"):
        assert item[key] is None


def test_save_survey_updates_metadata_on_recollect(client):
    survey_id = make_survey(
        client, "https://x.com/s/71", "갱신 설문", deadline="2026-12-31",
    )
    collect.save_survey(
        "https://x.com/s/71", "테스트 본문",
        {"is_survey": True, "title": "갱신 설문", "description": "설명",
         "survey_url": None, "deadline": "2026-12-31",
         "requires_login": False, "requires_sns_post": True,
         "sns_post_details": "X 리트윗 후 인증 스크린샷 첨부",
         "eligibility": None, "personal_data_required": True,
         "reward": "커피 쿠폰"},
    )
    detail = client.get(f"/api/surveys/{survey_id}").json()
    assert detail["requires_login"] == 0
    assert detail["requires_sns_post"] == 1
    assert detail["sns_post_details"] == "X 리트윗 후 인증 스크린샷 첨부"
    assert detail["personal_data_required"] == 1
    assert detail["reward"] == "커피 쿠폰"
    assert detail["eligibility"] is None  # 재수집에서 null로 반환되면 미확인 유지


def test_open_filter_excludes_expired_but_keeps_unknown_deadline(client):
    # 마감 지난(과거 날짜), 마감 미정(NULL), 마감 임박 세 건
    make_survey(client, "https://x.com/s/80", "마감 지난 설문", deadline="2020-01-01")
    make_survey(client, "https://x.com/s/81", "마감 미정 설문")
    make_survey(client, "https://x.com/s/82", "유효 설문", deadline="2099-12-31")

    # 기본 조회(호환성): 마감 지난 것도 그대로 반환된다
    assert client.get("/api/surveys", params={"status": "NOT_STARTED"}).json()["total"] == 3
    # open=true: 마감 지난 것만 제외, 마감 미정은 임의 만료 처리하지 않고 포함
    open_items = client.get("/api/surveys", params={"status": "NOT_STARTED", "open": "true"}).json()
    assert open_items["total"] == 2
    titles = {item["title"] for item in open_items["items"]}
    assert titles == {"마감 미정 설문", "유효 설문"}


def _make_progress_surveys(client):
    for n, deadline in enumerate(("2000-01-02", None, "2999-01-01", "2000-01-01"), start=1):
        make_survey(client, f"https://x.com/p/{n}", f"p{n}", deadline=deadline)


def test_deadline_sort_puts_expired_after_open_and_unknown(client):
    _make_progress_surveys(client)
    items = client.get("/api/surveys", params={"sort": "deadline"}).json()["items"]
    assert [i["title"] for i in items] == ["p3", "p2", "p4", "p1"]


def test_progress_filter_applies_before_paging(client):
    _make_progress_surveys(client)

    def titles(progress):
        body = client.get("/api/surveys", params={"progress": progress, "sort": "deadline", "limit": 1}).json()
        return body["total"], [i["title"] for i in body["items"]]

    assert titles("open") == (1, ["p3"])
    assert titles("unknown") == (1, ["p2"])
    assert titles("closed") == (2, ["p4"])
    assert client.get("/api/surveys", params={"progress": "bad"}).status_code == 422


def test_open_filter_with_invalid_combination_still_works(client):
    # open 필터와 status/검색 조합이 기존 동작을 깨지 않는다
    make_survey(client, "https://x.com/s/83", "검색용 설문", deadline="2020-01-01")
    assert client.get("/api/surveys", params={"search": "검색용", "open": "true"}).json()["total"] == 0
    assert client.get("/api/surveys", params={"search": "검색용", "open": "false"}).json()["total"] == 1


def test_collection_timestamps_remain_available(client):
    survey_id = make_survey(client, "https://example.test/time/1", "시각")
    row = client.get(f"/api/surveys/{survey_id}").json()
    assert row["collected_at"]
    assert "participation_completed_at" not in row
