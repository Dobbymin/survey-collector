"""실행 1회 시간 예산(기본 10분) 회귀 테스트."""

import json
import sqlite3

import pytest

import collect
import collect_x
from init_db import init_db
from migrate_db import migrate_db


@pytest.fixture()
def env(tmp_path, monkeypatch):
    db_path = tmp_path / "t.db"
    monkeypatch.setattr(collect, "DB_PATH", db_path)
    with sqlite3.connect(db_path) as conn:
        init_db(conn)
        migrate_db(conn)
    return db_path, tmp_path / "data"


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def _items(*ids):
    return [{"id": i, "text": "설문 참여", "username": "t", "permanentUrl": f"https://x.com/t/status/{i}"} for i in ids]


def test_budget_exhausted_mid_analysis_defers_rest_and_skips_sources(env, monkeypatch):
    db_path, data_dir = env
    clock = FakeClock()
    fetched = []

    def search(kw, limit=10):
        fetched.append(kw)
        return {"ok": True, "items": _items("501", "502", "503")} if kw == "설문조사" else {"ok": True, "items": []}

    analyzed = []

    def extract(url, text, **kw):
        analyzed.append(url)
        clock.now += 601  # 첫 분석이 예산을 다 써버린다
        return []

    monkeypatch.setattr(collect_x, "run_x_search", search)
    monkeypatch.setattr(collect, "extract_surveys", extract)
    code, summary = collect_x.run_collection(
        accounts=(), include_following=False, data_dir=data_dir, db_path=db_path,
        time_budget_sec=600, clock=clock,
    )

    assert code == 0  # 시간 초과 종료는 실패가 아니다
    assert summary["timed_out"] is True
    assert len(analyzed) == 1 and summary["deferred"] == 2
    assert fetched == ["설문조사"]  # 남은 키워드 소스는 시작하지 않는다
    assert summary["skipped_sources_by_time"] == len(collect_x.KEYWORDS) - 1
    cache = json.loads((data_dir / "x_cache.json").read_text(encoding="utf-8"))
    assert set(cache) == {"501"}  # 미분석 게시물은 다음 실행에서 처리


def test_low_remaining_time_skips_rate_limit_retry_waits(env, monkeypatch):
    db_path, data_dir = env
    clock = FakeClock()
    clock.now = 0.0
    seen_delays = []
    monkeypatch.setattr(collect_x, "run_x_search",
                        lambda kw, limit=10: {"ok": True, "items": _items("601")} if kw == "설문조사" else {"ok": True, "items": []})

    def extract(url, text, *, retry_delays=()):
        seen_delays.append(retry_delays)
        return []

    monkeypatch.setattr(collect, "extract_surveys", extract)
    # 예산 100초 → 남은 시간이 MIN_REMAINING_FOR_RETRY_SEC(120)보다 적다
    collect_x.run_collection(accounts=(), include_following=False, data_dir=data_dir, db_path=db_path,
                             time_budget_sec=100, clock=clock)
    assert seen_delays == [()]


def test_cli_time_budget_default_and_override():
    assert collect_x.parse_args([]).time_budget == 600
    assert collect_x.parse_args(["--time-budget", "0"]).time_budget == 0
