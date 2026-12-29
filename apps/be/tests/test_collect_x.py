import fcntl
import json
import os
import sqlite3
from http.client import IncompleteRead
from pathlib import Path

import pytest

import collect
import collect_ddalkak
import collect_x
from init_db import init_db
from migrate_db import migrate_db


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    db_path = tmp_path / "test_surveys.db"
    data_dir = tmp_path / "data"
    monkeypatch.setattr(collect, "DB_PATH", db_path)
    with sqlite3.connect(db_path) as conn:
        init_db(conn)
        migrate_db(conn)
    return db_path, data_dir


def _tweet(
    post_id: str,
    text: str = "설문 참여 링크입니다",
    full_text: str | None = None,
    time_parsed: str | None = None,
) -> dict:
    item = {
        "id": post_id,
        "text": text,
        "username": "tester",
        "permanentUrl": f"https://x.com/tester/status/{post_id}",
    }
    if full_text is not None:
        item["fullText"] = full_text
    if time_parsed is not None:
        item["timeParsed"] = time_parsed
    return item


def _kw_only(**kwargs):
    return {"accounts": (), "include_following": False, **kwargs}


def test_ddalkak_and_x_share_duplicate_keys(isolated_env, monkeypatch):
    db_path, data_dir = isolated_env
    event = {
        "entryType": "survey", "page": "https://ddalkak.work/events/new", "title": "만족도 조사",
        "endsAt": "2999-12-31", "endsAtTime": "18:00", "host": {"name": "기관"},
        "requires": dict.fromkeys(("login", "snsAccount", "identityVerification", "captcha", "appInstall"), False),
        "agentPolicy": "unspecified", "eligibility": None, "piiFields": ["이름"], "prizes": [],
    }
    events = [dict(event, page=f"https://ddalkak.work/events/{name}") for name in ("old", "new", "another")]
    events.extend([dict(event, entryType="quiz"), dict(event, endsAt="2000-01-01", page="expired")])
    collect.save_survey("https://x.com/t/status/1", "본문", {
        "title": "기존", "survey_url": "https://form.naver.com/response/abcdef?utm_source=x"
    })

    def fetch(url):
        if url.endswith("events.json"):
            return json.dumps({"events": events})
        form = "abcdef" if url.endswith("old") else "ghijkl"
        return f'<a href="https://m.form.naver.com/response/{form}">응모 페이지 열기</a>'

    monkeypatch.setattr(collect_ddalkak, "fetch", fetch)
    monkeypatch.setattr(collect_x, "run_x_search", lambda *args: {"ok": True, "items": [_tweet("2")]})
    monkeypatch.setattr(collect, "extract_surveys", lambda *args, **kwargs: [
        {"title": "X 중복", "survey_url": "https://form.naver.com/response/ghijkl"}
    ])
    args = _kw_only(data_dir=data_dir, db_path=db_path, include_ddalkak=True, keywords=("설문",))
    for dry, saved, duplicates, updates in ((True, 0, 2, 1), (False, 1, 2, 1), (False, 0, 3, 0)):
        code, summary = collect_x.run_collection(**args, dry_run=dry)
        assert code == 0
        assert summary["ddalkak"]["saved"] == saved
        assert summary["ddalkak"]["duplicates"] == duplicates
        assert summary["ddalkak"]["deadline_updates"] == updates
        assert summary["ddalkak"]["expired"] == 1
        assert summary["saved"] == 0
        with sqlite3.connect(db_path) as conn:
            rows = conn.execute("SELECT title,deadline,deadline_sort FROM surveys ORDER BY id").fetchall()
            assert rows == ([("기존", None, None)] if dry else [
                ("기존", "2999-12-31 18:00", "2999-12-31"),
                ("만족도 조사", "2999-12-31 18:00", "2999-12-31"),
            ])


@pytest.mark.parametrize("raw, incoming, expected", [
    ("12/31(목)", "2026-12-31 18:00", "2026-12-31 18:00"),
    ("12/31", "2026-12-31", "12/31"),
    ("12/31 오후 6시까지", "2026-12-31 19:00", "12/31 오후 6시까지"),
    ("12/31 24:00", "2026-12-31 18:00", "12/31 24:00"),
    ("2026-12-31T18:00:00", "2026-12-31 19:00", "2026-12-31T18:00:00"),
    ("12/31 18:00 KST", "2026-12-31 19:00", "12/31 18:00 KST"),
    ("화요일 저녁 여섯 시까지", "2026-12-31 19:00", "화요일 저녁 여섯 시까지"),
    ("수요일까지", "2026-12-31 19:00", "수요일까지"),
    ("오늘(화)", "2026-12-31 19:00", "오늘(화)"),
    ("2026/12/30.", "2026-12-31 19:00", "2026/12/30."),
    ("12/30", "2026-12-31 18:00", "12/30"),
    ("마감일 미정", "2026-12-31", "2026-12-31"),
])
def test_ddalkak_fills_only_missing_x_deadline(isolated_env, raw, incoming, expected):
    from datetime import date
    from survey_meta import survey_url_key

    db_path, _ = isolated_env
    url = "https://form.naver.com/response/abcdef"
    collect.save_survey(
        "https://x.com/tester/status/1", "원문", {"survey_url": url, "deadline": raw},
        reference_date=date(2026, 12, 29),
    )
    with sqlite3.connect(db_path) as conn:
        conn.execute("UPDATE surveys SET participation_status='COMPLETED'")
    args = (db_path, survey_url_key(url), "2026-12-31", incoming)
    assert collect_ddalkak.complete_x_deadline(*args, dry_run=False) == (raw != expected)
    assert not collect_ddalkak.complete_x_deadline(*args, dry_run=False)
    with sqlite3.connect(db_path) as conn:
        assert conn.execute(
            "SELECT deadline,source_text,participation_status FROM surveys"
        ).fetchall() == [(expected, "원문", "COMPLETED")]


def test_ddalkak_uses_later_time_and_post_date_in_dry_run(isolated_env, monkeypatch):
    db_path, _ = isolated_env
    url = "https://form.naver.com/response/abcdef"
    collect.save_survey(
        "https://x.com/t/status/1", "본문", {"survey_url": url, "deadline": "오늘"},
        source_posted_at="2999-12-30T01:00:00Z",
    )
    events = [
        {"entryType": "survey", "page": f"https://ddalkak.work/events/{index}",
         "endsAt": "2999-12-31", "endsAtTime": clock}
        for index, clock in enumerate((None, "18:00"))
    ]
    monkeypatch.setattr(collect_ddalkak, "fetch", lambda _: json.dumps({"events": events}))
    monkeypatch.setattr(collect_ddalkak, "participation_url", lambda _: url)
    keys = collect_x.load_existing_survey_urls(db_path)
    args = (db_path, keys, lambda: 60)
    assert collect_ddalkak.collect_surveys(*args, dry_run=True)["deadline_updates"] == 0
    with sqlite3.connect(db_path) as conn:
        conn.execute("UPDATE surveys SET deadline='2999-12-31', deadline_sort='2999-12-31'")
    for dry_run in (True, False):
        assert collect_ddalkak.collect_surveys(*args, dry_run=dry_run)["deadline_updates"] == 1
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT deadline FROM surveys").fetchone() == ("2999-12-31 18:00",)


@pytest.mark.parametrize("failure", ["invalid", IncompleteRead(b"partial")])
def test_ddalkak_failure_does_not_block_x(isolated_env, monkeypatch, failure):
    db_path, data_dir = isolated_env

    def fetch(url):
        if isinstance(failure, Exception):
            raise failure
        return failure

    monkeypatch.setattr(collect_ddalkak, "fetch", fetch)
    monkeypatch.setattr(collect_x, "run_x_search", lambda *args: {"ok": True, "items": [_tweet("1")]})
    monkeypatch.setattr(collect, "extract_surveys", lambda *args, **kwargs: [
        {"title": "X 설문", "survey_url": "https://form.naver.com/response/abcdef"}
    ])
    code, summary = collect_x.run_collection(**_kw_only(
        data_dir=data_dir, db_path=db_path, include_ddalkak=True, keywords=("설문",)
    ))
    assert code == 1 and summary["ddalkak"]["errors"]
    assert summary["saved"] == 1


def test_dedup_by_post_id_ignoring_query_string(isolated_env, monkeypatch):
    db_path, data_dir = isolated_env
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO surveys (source_url, source_text) VALUES (?, ?)",
            ("https://x.com/asyoopupa/status/111222333?a=5z7mAohPPeu&s=20", "기존 본문"),
        )

    monkeypatch.setattr(
        collect_x,
        "run_x_search",
        lambda kw, limit=10: {"ok": True, "items": [_tweet("111222333")]} if kw == "설문조사" else {"ok": True, "items": []},
    )
    called = []
    monkeypatch.setattr(collect, "extract_surveys", lambda url, text, **kw: called.append(url) or [])

    code, summary = collect_x.run_collection(**_kw_only(data_dir=data_dir, db_path=db_path))
    assert code == 0
    assert summary["skipped_db"] == 1
    assert called == []


def test_cache_skip_saved_not_survey_and_failed_max_attempts(isolated_env, monkeypatch):
    db_path, data_dir = isolated_env
    data_dir.mkdir(parents=True)
    cache = {
        "101": {"status": "saved", "attempts": 1},
        "102": {"status": "not_survey", "attempts": 1},
        "103": {"status": "failed", "attempts": 3},
        "104": {"status": "failed", "attempts": 2},
    }
    (data_dir / "x_cache.json").write_text(json.dumps(cache), encoding="utf-8")

    items = [_tweet("101"), _tweet("102"), _tweet("103"), _tweet("104", full_text="새 본문")]
    monkeypatch.setattr(
        collect_x,
        "run_x_search",
        lambda kw, limit=10: {"ok": True, "items": items} if kw == "설문조사" else {"ok": True, "items": []},
    )

    analyzed = []
    monkeypatch.setattr(
        collect,
        "extract_surveys",
        lambda url, text, **kw: analyzed.append((url, text))
        or [{"is_survey": True, "title": "설문", "survey_url": "https://forms.gle/ok104"}],
    )

    code, summary = collect_x.run_collection(**_kw_only(data_dir=data_dir, db_path=db_path))
    assert code == 0
    assert summary["skipped_cache"] == 3
    assert summary["saved"] == 1
    assert analyzed == [("https://x.com/tester/status/104", "새 본문")]

    updated_cache = json.loads((data_dir / "x_cache.json").read_text(encoding="utf-8"))
    assert updated_cache["104"]["status"] == "saved"
    assert updated_cache["104"]["attempts"] == 3


def test_dedup_across_keywords(isolated_env, monkeypatch):
    db_path, data_dir = isolated_env
    monkeypatch.setattr(
        collect_x,
        "run_x_search",
        lambda kw, limit=10: {"ok": True, "items": [_tweet("555")]},
    )
    calls = []
    monkeypatch.setattr(collect, "extract_surveys", lambda url, text, **kw: calls.append(url) or [])

    code, summary = collect_x.run_collection(**_kw_only(data_dir=data_dir, db_path=db_path))
    assert code == 0
    assert summary["searched"] == len(collect_x.KEYWORDS)
    assert summary["skipped_dup"] == len(collect_x.KEYWORDS) - 1
    assert summary["not_survey"] == 1
    assert len(calls) == 1


def test_zero_results_vs_search_errors_and_auth_error(isolated_env, monkeypatch):
    db_path, data_dir = isolated_env

    # 0 results across all keywords -> exit 0
    monkeypatch.setattr(collect_x, "run_x_search", lambda kw, limit=10: {"ok": True, "items": []})
    code, summary = collect_x.run_collection(**_kw_only(data_dir=data_dir, db_path=db_path))
    assert code == 0
    assert summary["searched"] == 0
    assert summary["keyword_errors"] == []

    # 1 keyword fails with ProductDisabled -> continues others, returns exit 1
    def search_with_auth_err(kw, limit=10):
        if kw == "설문조사":
            return {"ok": False, "error": "InvalidArgument: ProductDisabled", "status": 200}
        return {"ok": True, "items": []}

    monkeypatch.setattr(collect_x, "run_x_search", search_with_auth_err)
    code, summary = collect_x.run_collection(**_kw_only(data_dir=data_dir, db_path=db_path))
    assert code == 1
    assert summary["auth_error"] is True
    assert len(summary["keyword_errors"]) == 1

    # All 3 keywords fail -> returns exit 1
    monkeypatch.setattr(
        collect_x,
        "run_x_search",
        lambda kw, limit=10: {"ok": False, "error": "network timeout", "status": None},
    )
    code, summary = collect_x.run_collection(**_kw_only(data_dir=data_dir, db_path=db_path))
    assert code == 1
    assert len(summary["keyword_errors"]) == len(collect_x.KEYWORDS)


def test_extract_success_not_survey_and_exception(isolated_env, monkeypatch):
    db_path, data_dir = isolated_env
    items = [_tweet("201"), _tweet("202"), _tweet("203")]
    monkeypatch.setattr(
        collect_x,
        "run_x_search",
        lambda kw, limit=10: {"ok": True, "items": items} if kw == "설문조사" else {"ok": True, "items": []},
    )

    def fake_extract(url, text, **kw):
        if url.endswith("/201"):
            return [{"is_survey": True, "title": "유효 설문", "survey_url": "https://forms.gle/abc"}]
        if url.endswith("/202"):
            return []
        raise RuntimeError("auth_token=secret123; bearer tok_xyz failed")

    monkeypatch.setattr(collect, "extract_surveys", fake_extract)

    code, summary = collect_x.run_collection(**_kw_only(data_dir=data_dir, db_path=db_path))
    assert code == 1
    assert summary["saved"] == 1
    assert summary["not_survey"] == 1
    assert summary["failed"] == 1
    assert summary["last_error"].startswith("RuntimeError:")

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT source_url, title FROM surveys").fetchall()
    assert rows == [("https://x.com/tester/status/201", "유효 설문")]

    cache = json.loads((data_dir / "x_cache.json").read_text(encoding="utf-8"))
    assert cache["201"]["status"] == "saved"
    assert cache["202"]["status"] == "not_survey"
    assert cache["203"]["status"] == "failed"
    assert cache["203"]["attempts"] == 1
    assert "secret123" not in cache["203"]["last_error"]
    assert "tok_xyz" not in cache["203"]["last_error"]
    assert "[REDACTED]" in cache["203"]["last_error"]


def test_atomic_cache_preserves_original_on_replace_failure(tmp_path, monkeypatch):
    cache_path = tmp_path / "x_cache.json"
    original = {"1": {"status": "saved", "attempts": 1}}
    collect_x.save_cache_atomic(cache_path, original)

    def fail_replace(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", fail_replace)
    with pytest.raises(OSError, match="disk full"):
        collect_x.save_cache_atomic(cache_path, {"2": {"status": "not_survey"}})

    assert json.loads(cache_path.read_text(encoding="utf-8")) == original
    leftover_tmps = list(tmp_path.glob(".x_cache_*.tmp"))
    assert leftover_tmps == []


def test_lock_contention_exits_immediately(isolated_env, monkeypatch):
    db_path, data_dir = isolated_env
    data_dir.mkdir(parents=True)
    lock_path = data_dir / "collect_x.lock"

    called = []
    monkeypatch.setattr(collect_x, "run_x_search", lambda kw, limit=10: called.append(kw))

    with lock_path.open("a+", encoding="utf-8") as held:
        fcntl.flock(held.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            code, summary = collect_x.run_collection(**_kw_only(data_dir=data_dir, db_path=db_path))
        finally:
            fcntl.flock(held.fileno(), fcntl.LOCK_UN)

    assert code == 0
    assert summary["locked"] is True
    assert called == []


def test_redact_secrets_masks_env_and_headers(monkeypatch):
    monkeypatch.setenv("XACTIONS_SESSION_COOKIE", "env_cookie_secret_999")
    monkeypatch.setenv("XACTIONS_CSRF_TOKEN", "env_ct0_secret_888")
    raw = (
        "Cookie: auth_token=abc; ct0=def\n"
        "Authorization: Bearer xyz.123\n"
        "raw=env_cookie_secret_999 ct=env_ct0_secret_888"
    )
    masked = collect_x.redact_secrets(raw)
    for secret in ("abc", "def", "xyz.123", "env_cookie_secret_999", "env_ct0_secret_888"):
        assert secret not in masked
    assert "[REDACTED]" in masked


def test_dry_run_skips_save_and_preserves_db_cache_and_raw(isolated_env, monkeypatch, capsys):
    db_path, data_dir = isolated_env
    data_dir.mkdir(parents=True)
    existing_cache = {"999": {"status": "not_survey", "attempts": 1}}
    (data_dir / "x_cache.json").write_text(json.dumps(existing_cache), encoding="utf-8")

    items = [_tweet("301", full_text="비밀본문_노출금지"), _tweet("302", full_text="비설문본문")]
    monkeypatch.setattr(
        collect_x,
        "run_x_search",
        lambda kw, limit=10: {"ok": True, "items": items} if kw == "설문조사" else {"ok": True, "items": []},
    )
    monkeypatch.setattr(
        collect,
        "extract_surveys",
        lambda url, text, **kw: [{"is_survey": True, "title": "설문", "survey_url": "https://forms.gle/ok301"}]
        if url.endswith("/301")
        else [],
    )
    save_calls = []
    monkeypatch.setattr(collect, "save_survey", lambda *a, **kw: save_calls.append(a))

    code, summary = collect_x.run_collection(
        **_kw_only(data_dir=data_dir, db_path=db_path, dry_run=True, max_analyze=2)
    )
    assert code == 0
    assert summary["dry_run"] is True
    assert summary["searched"] == 2
    assert summary["analyzed"] == 2
    assert summary["would_save"] == 1
    assert summary["saved"] == 0
    assert summary["not_survey"] == 1
    assert summary["failed"] == 0
    assert save_calls == []

    # DB, default cache, and raw dir remain untouched
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM surveys").fetchone()[0] == 0
    assert json.loads((data_dir / "x_cache.json").read_text(encoding="utf-8")) == existing_cache
    assert not (data_dir / "x_raw").exists()

    out = capsys.readouterr().out
    assert "비밀본문_노출금지" not in out
    assert "비설문본문" not in out


def test_cli_parse_args_dry_run_and_invalid_flag():
    assert collect_x.parse_args([]).dry_run is False
    assert collect_x.parse_args(["--dry-run"]).dry_run is True
    with pytest.raises(SystemExit) as exc_info:
        collect_x.parse_args(["--unknown-flag"])
    assert exc_info.value.code == 2


def test_priority_accounts_following_age_cutoff_and_multi_survey(isolated_env, monkeypatch):
    from datetime import datetime, timedelta, timezone

    db_path, data_dir = isolated_env
    now = datetime.now(timezone.utc)
    recent_iso = (now - timedelta(days=1)).isoformat()
    old_iso = (now - timedelta(days=20)).isoformat()

    monkeypatch.setattr(
        collect_x,
        "run_x_following",
        lambda limit=50: {"ok": True, "accounts": ["Gwonjae17524805", "extra_account"]},
    )
    fetched_users = []

    def fake_user_tweets(username, limit=20):
        fetched_users.append(username)
        if username == "gwonjae17524805":
            return {
                "ok": True,
                "items": [
                    _tweet("701", full_text="모음글", time_parsed=recent_iso),
                    _tweet("702", full_text="오래된 글", time_parsed=old_iso),
                ],
            }
        return {"ok": True, "items": []}

    monkeypatch.setattr(collect_x, "run_x_user_tweets", fake_user_tweets)
    monkeypatch.setattr(collect_x, "run_x_search", lambda kw, limit=10: {"ok": True, "items": []})

    def fake_extract(url, text, **kw):
        return [
            {"is_survey": True, "title": "유효1", "survey_url": "https://forms.gle/1", "deadline": "2099-12-31"},
            {"is_survey": True, "title": "유효2", "survey_url": "https://forms.gle/2", "deadline": "2099-12-30"},
            {"is_survey": True, "title": "이미마감", "survey_url": "https://forms.gle/3", "deadline": "2020-01-01"},
        ]

    monkeypatch.setattr(collect, "extract_surveys", fake_extract)

    code, summary = collect_x.run_collection(
        keywords=(),
        accounts=("gwonjae17524805",),
        include_following=True,
        data_dir=data_dir,
        db_path=db_path,
    )
    assert code == 0
    assert fetched_users == ["gwonjae17524805", "extra_account"]
    assert summary["skipped_old"] == 1
    assert summary["saved"] == 2

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT source_url, title, source_author, source_posted_at FROM surveys ORDER BY id"
        ).fetchall()
    assert len(rows) == 2
    assert rows[0][0] == "https://x.com/tester/status/701"
    assert rows[1][0] == "https://x.com/tester/status/701#survey-2"
    assert rows[0][2] == "tester"
    assert rows[0][3] is not None


def test_skips_invalid_and_duplicate_survey_urls(isolated_env, monkeypatch):
    db_path, data_dir = isolated_env
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO surveys (source_url, source_text, title, survey_url) VALUES (?, ?, ?, ?)",
            ("https://x.com/old/status/1", "기존", "기존 설문", "https://forms.gle/existing"),
        )

    items = [_tweet("801"), _tweet("802"), _tweet("803")]
    monkeypatch.setattr(
        collect_x,
        "run_x_search",
        lambda kw, limit=10: {"ok": True, "items": items} if kw == "설문조사" else {"ok": True, "items": []},
    )
    monkeypatch.setattr(collect, "resolve_short_url", lambda url: url)

    def fake_extract(url, text, **kw):
        if url.endswith("/801"):
            return [{"is_survey": True, "title": "", "survey_url": "https://x.com/foo/status/1"}]
        if url.endswith("/802"):
            return [{"is_survey": True, "title": "중복 설문", "survey_url": "https://forms.gle/existing"}]
        return [{"is_survey": True, "title": "신규 설문", "survey_url": "https://forms.gle/new803"}]

    monkeypatch.setattr(collect, "extract_surveys", fake_extract)

    code, summary = collect_x.run_collection(**_kw_only(data_dir=data_dir, db_path=db_path))
    assert code == 0
    assert summary["skipped_invalid"] == 1
    assert summary["skipped_dup_url"] == 1
    assert summary["saved"] == 1


def test_x_sources_are_paced(isolated_env, monkeypatch):
    db_path, data_dir = isolated_env
    monkeypatch.setattr(collect_x, "X_REQUEST_INTERVAL_SEC", 2.0)
    slept = []
    monkeypatch.setattr(collect_x.time, "sleep", slept.append)
    monkeypatch.setattr(collect_x, "run_x_search", lambda kw, limit=10: {"ok": True, "items": []})
    collect_x.run_collection(**_kw_only(data_dir=data_dir, db_path=db_path))
    # 키워드마다 → 첫 호출 전에는 대기하지 않고, 이후 호출마다 2초씩
    assert slept == [2.0] * (len(collect_x.KEYWORDS) - 1)
