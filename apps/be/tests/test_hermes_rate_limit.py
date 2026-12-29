"""Hermes(LLM 공급자) rate limit(HTTP 429) 처리 회귀 테스트.

실제 장애: Hermes가 공급자 429를 3번 받은 뒤 안내문을 stdout에 쓰고 exit 2로 종료했고,
수집기는 이를 영구 실패(attempts 소모)로 기록해 매 실행이 failed로 끝났다.
"""

import json
import sqlite3
import subprocess

import pytest

import collect
import collect_x
import main
from init_db import init_db
from migrate_db import migrate_db

RATE_LIMIT_STDOUT = (
    "NVIDIA NIM rate-limited every one of 3 attempts — it looks temporarily unavailable.\n"
    'Provider said: HTTP 429: {"status":429,"title":"Too Many Requests"}\n'
)
SURVEY_JSON = json.dumps(
    {"is_survey": True, "surveys": [{"title": "설문", "survey_url": "https://forms.gle/x"}]}
)


def _proc(returncode, stdout="", stderr=""):
    return subprocess.CompletedProcess(args=["hermes"], returncode=returncode, stdout=stdout, stderr=stderr)


def _scripted_run(monkeypatch, responses):
    """collect.subprocess.run이 responses를 순서대로 돌려주게 하고, 호출 횟수를 기록한다."""
    calls = []

    def fake_run(cmd, *args, **kwargs):
        calls.append(cmd)
        return responses[len(calls) - 1]

    monkeypatch.setattr(collect.subprocess, "run", fake_run)
    return calls


# --- run_hermes ---
def test_run_hermes_never_starts_hermes_agent(monkeypatch):
    # 프롬프트는 argv가 아닌 stdin으로, 도구 없는 브리지에만 전달한다.
    seen = {}

    def fake_run(cmd, *args, **kwargs):
        seen.update(cmd=cmd, input=kwargs.get("input"))
        return _proc(0, "ok")

    monkeypatch.setattr(collect.subprocess, "run", fake_run)
    collect.run_hermes("untrusted post")
    assert seen == {"cmd": ["python3", "-I", str(collect.LLM_BRIDGE)], "input": "untrusted post"}
    assert collect.LLM_BRIDGE.is_file()
    assert "tools=" not in collect.LLM_BRIDGE.read_text(encoding="utf-8")


def test_run_hermes_retries_rate_limit_then_succeeds(monkeypatch):
    calls = _scripted_run(monkeypatch, [_proc(2, RATE_LIMIT_STDOUT), _proc(0, "ok")])
    slept = []
    assert collect.run_hermes("p", retry_delays=(30, 90), sleep=slept.append) == "ok"
    assert len(calls) == 2
    assert slept == [30]


def test_run_hermes_raises_after_retries_exhausted(monkeypatch):
    calls = _scripted_run(monkeypatch, [_proc(2, RATE_LIMIT_STDOUT)] * 3)
    slept = []
    with pytest.raises(collect.HermesRateLimitError):
        collect.run_hermes("p", retry_delays=(30, 90), sleep=slept.append)
    assert len(calls) == 3
    assert slept == [30, 90]


def test_run_hermes_non_rate_limit_error_is_not_retried(monkeypatch):
    calls = _scripted_run(monkeypatch, [_proc(2, "", "usage: hermes [-h]")])
    with pytest.raises(subprocess.CalledProcessError):
        collect.run_hermes("p", retry_delays=(30,), sleep=lambda s: None)
    assert len(calls) == 1


def test_run_hermes_success_output_mentioning_429_is_not_an_error(monkeypatch):
    _scripted_run(monkeypatch, [_proc(0, "게시물: Too Many Requests 밈 설문")])
    assert "Too Many" in collect.run_hermes("p")


# --- extract_surveys ---
def test_extract_surveys_retries_once_on_non_json(monkeypatch):
    calls = _scripted_run(monkeypatch, [_proc(0, "설명만 있고 JSON 없음"), _proc(0, SURVEY_JSON)])
    items = collect.extract_surveys("https://x.com/u/status/1", "본문")
    assert len(calls) == 2
    assert items[0]["title"] == "설문"


def test_extract_surveys_gives_up_after_second_non_json(monkeypatch):
    _scripted_run(monkeypatch, [_proc(0, "no json"), _proc(0, "still no json")])
    with pytest.raises(json.JSONDecodeError):
        collect.extract_surveys("https://x.com/u/status/1", "본문")


# --- collect_x: 일시적 장애는 실패가 아니라 다음 실행으로 연기 ---
@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    db_path = tmp_path / "test_surveys.db"
    monkeypatch.setattr(collect, "DB_PATH", db_path)
    with sqlite3.connect(db_path) as conn:
        init_db(conn)
        migrate_db(conn)
    return db_path, tmp_path / "data"


def _search_returning(monkeypatch, post_ids):
    items = [
        {"id": pid, "text": "설문 참여", "username": "t", "permanentUrl": f"https://x.com/t/status/{pid}"}
        for pid in post_ids
    ]
    monkeypatch.setattr(
        collect_x,
        "run_x_search",
        lambda kw, limit=10: {"ok": True, "items": items} if kw == "설문조사" else {"ok": True, "items": []},
    )


def _run(db_path, data_dir):
    return collect_x.run_collection(accounts=(), include_following=False, data_dir=data_dir, db_path=db_path)


def test_rate_limit_defers_remaining_posts_without_caching(isolated_env, monkeypatch):
    db_path, data_dir = isolated_env
    _search_returning(monkeypatch, ["301", "302", "303"])
    seen = []

    def fake_extract(url, text, *, retry_delays=()):
        seen.append(url)
        assert retry_delays == collect_x.HERMES_RETRY_DELAYS
        if url.endswith("/301"):
            return []
        raise collect.HermesRateLimitError("Hermes provider rate-limited (HTTP 429) after 3 attempt(s)")

    monkeypatch.setattr(collect, "extract_surveys", fake_extract)
    code, summary = _run(db_path, data_dir)

    assert code == 0  # 일부는 분석됐고, 나머지는 다음 실행에서 재시도
    assert summary["rate_limited"] is True
    assert summary["analyzed"] == 1 and summary["not_survey"] == 1
    assert summary["failed"] == 0
    assert summary["deferred"] == 2
    assert len(seen) == 2  # 302에서 막힌 뒤 303은 호출하지 않는다

    cache = json.loads((data_dir / "x_cache.json").read_text(encoding="utf-8"))
    assert cache["301"]["status"] == "not_survey"
    assert "302" not in cache and "303" not in cache  # attempts를 소모하지 않는다


def test_rate_limit_with_nothing_analyzed_exits_nonzero(isolated_env, monkeypatch):
    db_path, data_dir = isolated_env
    _search_returning(monkeypatch, ["401", "402"])

    def always_limited(url, text, **kw):
        raise collect.HermesRateLimitError("rate-limited")

    monkeypatch.setattr(collect, "extract_surveys", always_limited)
    code, summary = _run(db_path, data_dir)
    assert code == 1
    assert summary["analyzed"] == 0 and summary["deferred"] == 2 and summary["failed"] == 0


# --- API: 429는 503 + Retry-After ---
@pytest.fixture()
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("SURVEY_ADMIN_USERNAME", "fixture-admin")
    monkeypatch.setenv("SURVEY_ADMIN_PASSWORD", "fixture-password")
    db_path = tmp_path / "api.db"
    monkeypatch.setattr(collect, "DB_PATH", db_path)
    monkeypatch.setattr(main, "DB_PATH", db_path)
    with sqlite3.connect(db_path) as conn:
        init_db(conn)
        migrate_db(conn)
    with TestClient(main.app) as c:
        c.auth = ("fixture-admin", "fixture-password")
        yield c


def test_api_collect_rate_limited_returns_503(client, monkeypatch):
    calls = _scripted_run(monkeypatch, [_proc(2, RATE_LIMIT_STDOUT)])
    res = client.post("/api/admin/collect", json={"source_url": "https://x.com/s/9", "source_text": "본문"})
    assert res.status_code == 503
    assert res.headers["retry-after"] == "60"
    assert len(calls) == 1  # API 요청은 대기·재시도하지 않는다
    assert client.get("/api/surveys").json()["total"] == 0
