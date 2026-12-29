#!/usr/bin/env python3
"""딸깍 설문과 X 게시물을 같은 잠금과 시간 예산으로 수집한다."""

import argparse
import fcntl
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import collect
import collect_ddalkak
import settings
from migrate_db import backfill_deadlines
from public_catalog import KST, deadline_end
from survey_meta import survey_url_key

BASE_DIR = Path(__file__).resolve().parent
NODE_BIN = os.environ.get("NODE_BIN") or "/root/.hermes/tools/node-26.12.1-linux-x64/bin/node"
X_SEARCH_SCRIPT = BASE_DIR / "scripts" / "x_search.mjs"

DATA_DIR = settings.DATA_DIR
CACHE_PATH = DATA_DIR / "x_cache.json"
RAW_DIR = DATA_DIR / "x_raw"
LOCK_PATH = DATA_DIR / "collect_x.lock"

PRIORITY_ACCOUNTS = ("gwonjae17524805", "G4o4rkDv4UMEZRA", "jangkku920", "asyoopupa")
ACCOUNT_TWEET_LIMIT = 20
FOLLOWING_LIMIT = 50
MAX_POST_AGE_DAYS = 14

# 앞에서부터 검색한다: 시간 예산이 모자라도 저장 비율이 높았던 키워드가 먼저 실행된다.
KEYWORDS = ("설문 참여", "설문조사 사례비", "설문조사", "설문 부탁", "설문 기프티콘", "구글폼 설문")
SEARCH_LIMIT = 20
MAX_FAILED_ATTEMPTS = 3
# Hermes LLM 공급자 rate limit(HTTP 429) 시 재시도 대기(초). 모두 실패하면 이번 실행의
# 남은 분석을 중단하고, 해당 게시물은 캐시에 기록하지 않아 다음 실행에서 다시 분석한다.
HERMES_RETRY_DELAYS = (30, 90)
SEARCH_TIMEOUT_SEC = 60
# X 호출(소스) 사이 간격(초). XActions 문서 권장(요청 간 2초 이상): 한 세션이 작업별로
# 15분에 약 50회 GraphQL 호출이 가능하며, 연속 호출 버스트는 Cloudflare 봇 감지(403)를 부른다.
X_REQUEST_INTERVAL_SEC = 2.0
# 실행 1회의 작업 시간 예산(초). 넘으면 새 X 조회·AI 분석을 시작하지 않고 정상 종료한다.
# 남은 게시물은 캐시에 기록하지 않으므로 다음 실행에서 이어서 처리된다.
RUN_TIME_BUDGET_SEC = 600
# 남은 시간이 이보다 적으면 rate limit 재시도 대기(30s/90s)를 생략해 예산 초과를 줄인다.
MIN_REMAINING_FOR_RETRY_SEC = 120

_STATUS_ID_RE = re.compile(r"/status/(\d+)")
_SECRET_PATTERNS = (
    re.compile(r"(auth_token|ct0)=[^;\s\"']+", re.IGNORECASE),
    re.compile(r"(bearer\s+)[A-Za-z0-9%._-]+", re.IGNORECASE),
    re.compile(r"((?:cookie|x-csrf-token|authorization)\s*[:=]\s*)[^\r\n]+", re.IGNORECASE),
)


def redact_secrets(text: object) -> str:
    """Mask session cookies, tokens, and auth headers in error/log strings."""
    msg = str(text or "")
    for pattern in _SECRET_PATTERNS:
        msg = pattern.sub(r"\1[REDACTED]", msg)
    for env_key in ("XACTIONS_SESSION_COOKIE", "XACTIONS_CSRF_TOKEN"):
        secret = os.environ.get(env_key)
        if secret:
            msg = msg.replace(secret, "[REDACTED]")
    return msg


def format_safe_error(exc: Exception, source_text: str = "") -> str:
    """Format an exception without exposing post text, Hermes output, or secrets."""
    exc_name = type(exc).__name__
    if isinstance(exc, subprocess.CalledProcessError):
        return f"{exc_name}: command failed with exit status {exc.returncode}"
    if isinstance(exc, subprocess.TimeoutExpired):
        return f"{exc_name}: command timed out after {exc.timeout}s"
    if isinstance(exc, json.JSONDecodeError):
        return f"{exc_name}: {exc.msg} (line {exc.lineno}, col {exc.colno})"

    msg = redact_secrets(exc)
    if source_text and source_text in msg:
        msg = msg.replace(source_text, "[REDACTED_TEXT]")
    msg = " ".join(msg.split())
    if len(msg) > 200:
        msg = msg[:197] + "..."
    return f"{exc_name}: {msg}" if msg else exc_name


def extract_post_id(url: object) -> str | None:
    """Extract numeric X status ID from a URL containing /status/<id>."""
    if not isinstance(url, str):
        return None
    match = _STATUS_ID_RE.search(url)
    return match.group(1) if match else None


def resolve_post_id(item: dict) -> str | None:
    """Prefer item['id'], falling back to /status/<id> in permanentUrl."""
    raw_id = item.get("id")
    if raw_id is not None and str(raw_id).strip():
        return str(raw_id).strip()
    return extract_post_id(item.get("permanentUrl"))


def load_existing_post_ids(db_path: Path) -> set[str]:
    """Load post IDs already stored in surveys.source_url."""
    if not db_path.exists():
        return set()
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT source_url FROM surveys").fetchall()
    return {pid for (url,) in rows if (pid := extract_post_id(url))}


def load_existing_survey_urls(db_path: Path) -> set[str]:
    """Load duplicate-detection keys (survey_meta.survey_url_key) of stored survey URLs."""
    if not db_path.exists():
        return set()
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT survey_url FROM surveys WHERE survey_url IS NOT NULL").fetchall()
    return {key for (url,) in rows if (key := survey_url_key(url))}


def load_cache(cache_path: Path) -> dict[str, dict]:
    """Load analysis cache JSON, returning an empty dict if missing."""
    if not cache_path.exists():
        return {}
    with cache_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, dict) else {}


def save_cache_atomic(cache_path: Path, cache: dict[str, dict]) -> None:
    """Atomically write cache JSON via temp file, flush, fsync, and os.replace."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=cache_path.parent,
            prefix=".x_cache_",
            suffix=".tmp",
            delete=False,
        ) as fh:
            tmp_path = Path(fh.name)
            json.dump(cache, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, cache_path)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def rotate_accounts(accounts: list[str], start: object) -> list[str]:
    """Rotate so that `start` comes first; unknown or missing start keeps the order."""
    if start not in accounts:
        return accounts
    i = accounts.index(start)
    return accounts[i:] + accounts[:i]


def should_skip_cached(entry: dict | None) -> bool:
    """Return True for saved, not_survey, or failed entries at max attempts."""
    if not entry:
        return False
    status = entry.get("status")
    if status in ("saved", "not_survey"):
        return True
    if status == "failed":
        return int(entry.get("attempts") or 0) >= MAX_FAILED_ATTEMPTS
    return False


def _run_x_script(args: list[str], fail_label: str) -> dict:
    """Invoke x_search.mjs via absolute Node path and return parsed JSON output."""
    proc = subprocess.run(
        [NODE_BIN, str(X_SEARCH_SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=SEARCH_TIMEOUT_SEC,
        check=False,
    )
    stdout = (proc.stdout or "").strip()
    if not stdout:
        err_msg = redact_secrets(proc.stderr or f"x_search.mjs exited with {proc.returncode}")
        return {"ok": False, "error": err_msg, "status": None}

    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        return {
            "ok": False,
            "error": redact_secrets(f"Invalid JSON from x_search.mjs: {exc}"),
            "status": None,
        }

    if not isinstance(payload, dict):
        return {"ok": False, "error": "Unexpected non-object JSON from x_search.mjs", "status": None}
    if not payload.get("ok"):
        payload["error"] = redact_secrets(payload.get("error") or proc.stderr or fail_label)
    return payload


def run_x_search(keyword: str, limit: int = SEARCH_LIMIT) -> dict:
    """Search X tweets by keyword."""
    return _run_x_script([keyword, str(limit)], "Search failed")


def run_x_user_tweets(username: str, limit: int = ACCOUNT_TWEET_LIMIT) -> dict:
    """Fetch recent tweets and thread replies from a specific X account."""
    return _run_x_script(["--user", username, str(limit)], f"User fetch failed: {username}")


def run_x_following(limit: int = FOLLOWING_LIMIT) -> dict:
    """Fetch usernames followed by the authenticated X account."""
    return _run_x_script(["--following", str(limit)], "Following fetch failed")


def parse_tweet_posted_at(item: dict) -> datetime | None:
    """Parse tweet creation timestamp into a timezone-aware UTC datetime."""
    raw_time = item.get("timeParsed")
    if isinstance(raw_time, str) and raw_time.strip():
        try:
            dt = datetime.fromisoformat(raw_time.strip().replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            pass

    raw_ts = item.get("timestamp")
    if isinstance(raw_ts, (int, float)) and raw_ts > 0:
        seconds = raw_ts / 1000.0 if raw_ts > 1e11 else float(raw_ts)
        return datetime.fromtimestamp(seconds, tz=timezone.utc)

    raw_created = item.get("createdAt")
    if isinstance(raw_created, str) and raw_created.strip():
        for fmt in ("%a %b %d %H:%M:%S %z %Y",):
            try:
                return datetime.strptime(raw_created.strip(), fmt)
            except ValueError:
                pass
        try:
            dt = datetime.fromisoformat(raw_created.strip().replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            pass

    return None


def is_post_too_old(
    posted_at: datetime | None,
    now: datetime | None = None,
    max_age_days: int = MAX_POST_AGE_DAYS,
) -> bool:
    """Return True when posted_at is older than max_age_days."""
    if posted_at is None:
        return False
    ref = now or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    dt = posted_at if posted_at.tzinfo else posted_at.replace(tzinfo=timezone.utc)
    return (ref - dt) > timedelta(days=max_age_days)


def archive_raw_results(raw_dir: Path, run_stamp: str, idx: int, keyword: str, items: list) -> None:
    """Persist raw search items per keyword for traceability."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_path = raw_dir / f"{run_stamp}_{idx}.json"
    out_path.write_text(
        json.dumps(
            {
                "keyword": keyword,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "items": items,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _build_target_accounts(
    priority_accounts: tuple[str, ...],
    include_following: bool,
    following_limit: int,
    errors: list[dict],
) -> tuple[list[str], bool]:
    """Merge priority accounts and authenticated following list in deduplicated order."""
    ordered: list[str] = []
    seen_lower: set[str] = set()
    auth_error = False

    def _add(name: object) -> None:
        if not isinstance(name, str):
            return
        clean = name.strip().lstrip("@")
        if clean and clean.lower() not in seen_lower:
            seen_lower.add(clean.lower())
            ordered.append(clean)

    for acct in priority_accounts:
        _add(acct)

    if include_following:
        try:
            res = run_x_following(following_limit)
        except Exception as exc:
            err_text = redact_secrets(exc)
            errors.append({"keyword": "following", "error": err_text})
            if "ProductDisabled" in err_text:
                auth_error = True
            return ordered, auth_error

        if not res.get("ok"):
            err_text = redact_secrets(res.get("error") or "Following fetch failed")
            errors.append({"keyword": "following", "error": err_text})
            if "ProductDisabled" in err_text:
                auth_error = True
            return ordered, auth_error

        for acct in res.get("accounts") or []:
            _add(acct)

    return ordered, auth_error


def run_collection(
    *,
    keywords: tuple[str, ...] = KEYWORDS,
    limit: int = SEARCH_LIMIT,
    accounts: tuple[str, ...] = PRIORITY_ACCOUNTS,
    include_following: bool = True,
    include_ddalkak: bool = False,
    account_limit: int = ACCOUNT_TWEET_LIMIT,
    following_limit: int = FOLLOWING_LIMIT,
    max_age_days: int = MAX_POST_AGE_DAYS,
    data_dir: Path = DATA_DIR,
    db_path: Path | None = None,
    dry_run: bool = False,
    max_analyze: int | None = None,
    time_budget_sec: float | None = RUN_TIME_BUDGET_SEC,
    clock=time.monotonic,
) -> tuple[int, dict]:
    """Run one locked collection pass. Returns (exit_code, summary).

    time_budget_sec: None 또는 0 이하면 무제한.
    """
    deadline = clock() + time_budget_sec if time_budget_sec and time_budget_sec > 0 else None

    def remaining() -> float:
        return float("inf") if deadline is None else deadline - clock()
    target_db = db_path if db_path is not None else collect.DB_PATH
    effective_max_analyze = (1 if max_analyze is None else max_analyze) if dry_run else None
    if effective_max_analyze is not None and effective_max_analyze < 1:
        raise ValueError("max_analyze must be >= 1")

    summary = {
        "dry_run": dry_run,
        "max_analyze": effective_max_analyze,
        "locked": False,
        "searched": 0,
        "analyzed": 0,
        "would_save": 0,
        "skipped_db": 0,
        "skipped_cache": 0,
        "skipped_dup": 0,
        "skipped_old": 0,
        "skipped_expired": 0,
        "skipped_invalid": 0,
        "skipped_dup_url": 0,
        "skipped_by_limit": 0,
        "saved": 0,
        "not_survey": 0,
        "failed": 0,
        "deferred": 0,
        "rate_limited": False,
        "timed_out": False,
        "skipped_sources_by_time": 0,
        "last_error": None,
        "keyword_errors": [],
        "auth_error": False,
    }

    tmp_dry_dir: tempfile.TemporaryDirectory[str] | None = None
    if dry_run:
        # Keep default data/x_cache.json and data/x_raw/ untouched during dry-run.
        tmp_dry_dir = tempfile.TemporaryDirectory(prefix="collect_x_dry_run_")
        runtime_dir = Path(tmp_dry_dir.name)
    else:
        runtime_dir = data_dir
        runtime_dir.mkdir(parents=True, exist_ok=True)

    lock_path = runtime_dir / "collect_x.lock"
    cache_path = runtime_dir / "x_cache.json"
    raw_dir = runtime_dir / "x_raw"
    state_path = runtime_dir / "x_state.json"

    try:
        with lock_path.open("a+", encoding="utf-8") as lock_fh:
            try:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                summary["locked"] = True
                print("collect_x: already running, exiting immediately.", file=sys.stderr)
                return 0, summary

            try:
                existing_post_ids = load_existing_post_ids(target_db)
                existing_survey_urls = load_existing_survey_urls(target_db)
                cache = load_cache(cache_path)
                seen_ids: set[str] = set()
                now_utc = datetime.now(timezone.utc)
                run_stamp = now_utc.strftime("%Y%m%dT%H%M%SZ")

                if include_ddalkak:
                    if not dry_run:
                        with sqlite3.connect(target_db) as conn:
                            backfill_deadlines(conn)
                    summary["ddalkak"] = collect_ddalkak.collect_surveys(
                        target_db, existing_survey_urls, remaining, dry_run
                    )

                target_accounts, following_auth_err = _build_target_accounts(
                    accounts, include_following, following_limit, summary["keyword_errors"]
                )
                if following_auth_err:
                    summary["auth_error"] = True

                # 지난 실행에서 끝내지 못한 계정부터 시작해, 뒤쪽 계정이 계속 밀리지 않게 한다.
                target_accounts = rotate_accounts(
                    target_accounts, load_cache(state_path).get("next_account")
                )
                sources: list[tuple[str, callable]] = [
                    (kw, lambda k=kw: run_x_search(k, limit))
                    for kw in keywords
                ] + [
                    (f"@{acct}", lambda a=acct: run_x_user_tweets(a, account_limit))
                    for acct in target_accounts
                ]
                unfinished: set[int] = set()  # 시간·rate limit 때문에 끝내지 못한 소스 번호

                for idx, (source_label, fetcher) in enumerate(sources, start=1):
                    if remaining() <= 0:
                        summary["timed_out"] = True
                        summary["skipped_sources_by_time"] = len(sources) - idx + 1
                        unfinished.add(idx)
                        break
                    if idx > 1 and X_REQUEST_INTERVAL_SEC > 0:
                        time.sleep(X_REQUEST_INTERVAL_SEC)
                    try:
                        res = fetcher()
                    except Exception as exc:
                        err_text = redact_secrets(exc)
                        summary["keyword_errors"].append({"keyword": source_label, "error": err_text})
                        if "ProductDisabled" in err_text:
                            summary["auth_error"] = True
                        continue

                    if not res.get("ok"):
                        err_text = redact_secrets(res.get("error") or "Unknown search error")
                        summary["keyword_errors"].append({"keyword": source_label, "error": err_text})
                        if "ProductDisabled" in err_text:
                            summary["auth_error"] = True
                        continue

                    items = res.get("items") or []
                    summary["searched"] += len(items)
                    if not dry_run:
                        archive_raw_results(raw_dir, run_stamp, idx, source_label, items)

                    for item in items:
                        post_id = resolve_post_id(item)
                        if not post_id:
                            continue
                        if post_id in seen_ids:
                            summary["skipped_dup"] += 1
                            continue
                        seen_ids.add(post_id)

                        if post_id in existing_post_ids:
                            summary["skipped_db"] += 1
                            continue

                        prev_entry = cache.get(post_id)
                        if should_skip_cached(prev_entry):
                            summary["skipped_cache"] += 1
                            continue

                        posted_at = parse_tweet_posted_at(item)
                        if is_post_too_old(posted_at, now=now_utc, max_age_days=max_age_days):
                            summary["skipped_old"] += 1
                            continue

                        source_url = (item.get("permanentUrl") or "").strip()
                        source_text = (item.get("fullText") or item.get("text") or "").strip()
                        if not source_url or not source_text:
                            continue

                        if effective_max_analyze is not None and summary["analyzed"] >= effective_max_analyze:
                            summary["skipped_by_limit"] += 1
                            continue

                        if summary["rate_limited"]:
                            # 공급자가 막힌 상태: 더 두드리지 않고 다음 실행으로 미룬다(캐시 미기록).
                            summary["deferred"] += 1
                            unfinished.add(idx)
                            continue

                        if remaining() <= 0:
                            # 시간 예산 소진: 분석하지 않고 다음 실행으로 미룬다(캐시 미기록).
                            summary["timed_out"] = True
                            summary["deferred"] += 1
                            unfinished.add(idx)
                            continue

                        prev_attempts = int((prev_entry or {}).get("attempts") or 0)
                        summary["analyzed"] += 1
                        posted_date = (posted_at or now_utc).astimezone(KST).date()
                        posted_iso = posted_at.isoformat() if posted_at else None
                        author = (item.get("username") or "").strip() or None

                        try:
                            retry_delays = (
                                HERMES_RETRY_DELAYS if remaining() > MIN_REMAINING_FOR_RETRY_SEC else ()
                            )
                            surveys = collect.extract_surveys(
                                source_url, source_text, retry_delays=retry_delays
                            )
                            valid_surveys = []
                            expired_in_post = 0
                            invalid_in_post = 0
                            dup_url_in_post = 0
                            for s in surveys:
                                resolved_url = collect.resolve_short_url(s.get("survey_url"))
                                s["survey_url"] = resolved_url
                                title_ok = isinstance(s.get("title"), str) and bool(s["title"].strip())
                                if not title_ok or not collect.is_valid_external_survey_url(resolved_url):
                                    invalid_in_post += 1
                                    continue
                                url_key = survey_url_key(resolved_url)
                                if url_key in existing_survey_urls:
                                    dup_url_in_post += 1
                                    continue
                                dl_sort = collect.normalize_deadline(s.get("deadline"), reference_date=posted_date)
                                end = deadline_end(s.get("deadline"), dl_sort)
                                now_kst = datetime.now(KST)
                                if (end and end <= now_kst) or (dl_sort and dl_sort < now_kst.date().isoformat()):
                                    expired_in_post += 1
                                else:
                                    valid_surveys.append(s)
                                    # 같은 실행·같은 게시물 안의 중복도 막는다 (dry-run 포함).
                                    if url_key:
                                        existing_survey_urls.add(url_key)

                            if valid_surveys:
                                summary["would_save"] += len(valid_surveys)
                                if not dry_run:
                                    for s_idx, s in enumerate(valid_surveys, start=1):
                                        row_url = source_url if s_idx == 1 else f"{source_url}#survey-{s_idx}"
                                        try:
                                            collect.save_survey(
                                                row_url,
                                                source_text,
                                                s,
                                                source_author=author,
                                                source_posted_at=posted_iso,
                                                reference_date=posted_date,
                                                db_path=target_db,
                                            )
                                        except collect.DuplicateSurveyError:
                                            # DB 수준 최종 방어(동시 수동 수집 등). 저장하지 않는다.
                                            summary["skipped_dup_url"] += 1
                                            continue
                                        summary["saved"] += 1
                                    existing_post_ids.add(post_id)
                                cache[post_id] = {
                                    "status": "saved",
                                    "attempts": prev_attempts + 1,
                                    "source_url": source_url,
                                    "keyword": source_label,
                                    "updated_at": _now_iso(),
                                    "last_error": None,
                                }
                            else:
                                if expired_in_post > 0:
                                    summary["skipped_expired"] += 1
                                elif dup_url_in_post > 0:
                                    summary["skipped_dup_url"] += 1
                                elif invalid_in_post > 0:
                                    summary["skipped_invalid"] += 1
                                else:
                                    summary["not_survey"] += 1
                                cache[post_id] = {
                                    "status": "not_survey",
                                    "attempts": prev_attempts + 1,
                                    "source_url": source_url,
                                    "keyword": source_label,
                                    "updated_at": _now_iso(),
                                    "last_error": None,
                                }
                        except collect.HermesRateLimitError as exc:
                            # 일시적 장애: 실패 횟수(attempts)를 소모하지 않도록 캐시에 기록하지 않는다.
                            summary["analyzed"] -= 1
                            summary["deferred"] += 1
                            summary["rate_limited"] = True
                            unfinished.add(idx)
                            summary["last_error"] = format_safe_error(exc, source_text)
                            continue
                        except Exception as exc:
                            safe_err = format_safe_error(exc, source_text)
                            cache[post_id] = {
                                "status": "failed",
                                "attempts": prev_attempts + 1,
                                "source_url": source_url,
                                "keyword": source_label,
                                "updated_at": _now_iso(),
                                "last_error": safe_err,
                            }
                            summary["failed"] += 1
                            summary["last_error"] = safe_err

                        save_cache_atomic(cache_path, cache)

                # 키워드는 매번 처음부터 돌므로 계정 위치만 기록한다. 끝내지 못한 계정이 없으면 그대로 둔다.
                first_account_idx = len(keywords) + 1
                pending = [i for i in unfinished if i >= first_account_idx]
                if pending:
                    resume = target_accounts[min(pending) - first_account_idx]
                    save_cache_atomic(state_path, {"next_account": resume})

                all_failed = len(sources) > 0 and len(summary["keyword_errors"]) >= len(sources)
                # rate limit 자체는 실패가 아니다(다음 실행에서 재시도). 단, 이번 실행에서 분석을
                # 하나도 못 했다면 공급자 장애가 지속되는 것이므로 실패로 알린다.
                rate_limited_out = summary["rate_limited"] and summary["analyzed"] == 0
                exit_code = (
                    1
                    if (summary["auth_error"] or all_failed or summary["failed"] > 0 or rate_limited_out
                        or summary.get("ddalkak", {}).get("errors"))
                    else 0
                )
                print(json.dumps(summary, ensure_ascii=False))
                return exit_code, summary
            finally:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
    finally:
        if tmp_dry_dir is not None:
            tmp_dry_dir.cleanup()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Collect ddalkak surveys and X posts into Survey Collector.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run search and AI extraction without modifying surveys.db or default cache/raw.",
    )
    parser.add_argument(
        "--max-analyze",
        type=int,
        default=None,
        help="Maximum posts to analyze with Hermes during --dry-run (default: 1, >= 1).",
    )
    parser.add_argument(
        "--time-budget",
        type=float,
        default=RUN_TIME_BUDGET_SEC,
        help=f"Stop starting new X fetches / AI analyses after this many seconds "
        f"(default: {RUN_TIME_BUDGET_SEC}; 0 = unlimited).",
    )
    args = parser.parse_args(argv)
    if args.max_analyze is not None and not args.dry_run:
        parser.error("--max-analyze requires --dry-run")
    if args.max_analyze is not None and args.max_analyze < 1:
        parser.error("--max-analyze must be >= 1")
    if args.dry_run and args.max_analyze is None:
        args.max_analyze = 1
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    exit_code, _ = run_collection(
        include_ddalkak=True, dry_run=args.dry_run, max_analyze=args.max_analyze, time_budget_sec=args.time_budget
    )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
