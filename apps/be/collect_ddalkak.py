"""딸깍 공개 목록의 설문과 상세 페이지의 참여 링크를 수집한다."""

import json
import re
import sqlite3
import urllib.request
from datetime import datetime
from html import unescape
from http.client import HTTPException
from urllib.parse import urlsplit

import collect
from migrate_db import stored_deadline_date
from public_catalog import KST, date_only_deadline, deadline_end, safe_url
from survey_meta import survey_url_key

ORIGIN = "https://ddalkak.work"


def fetch(url):
    with urllib.request.urlopen(url, timeout=8) as response:
        return response.read(2_000_000).decode("utf-8")


def participation_url(page):
    if not re.fullmatch(r"https://ddalkak\.work/events/[a-zA-Z0-9_-]+", page):
        raise ValueError("잘못된 딸깍 상세 주소")
    # shortcut: 현재 상세 페이지의 응모 버튼 형식에 의존한다. 공식 JSON에 참여 URL이 추가되면 교체한다.
    match = re.search(r'<a\s+[^>]*?href="([^"]+)"[^>]*>\s*응모 페이지 열기\s*</a>', fetch(page))
    url = collect.resolve_short_url(unescape(match[1])) if match else None
    if not safe_url(url) or not collect.is_valid_external_survey_url(url):
        raise ValueError("설문 참여 링크 확인 실패")
    return url


def survey_data(event, deadline, url):
    requirements = event["requires"]
    sns = requirements["snsAccount"]
    conditions = ["SNS 계정 필요"] if sns else []
    for key, label in (("identityVerification", "본인인증 필요"), ("captcha", "보안문자 필요"),
                       ("appInstall", "앱 설치 필요")):
        if requirements[key]:
            conditions.append(label)
    if event["agentPolicy"] == "forbidden":
        conditions.append("자동 응모 금지")
    prizes = [item["name"] for item in event["prizes"]]
    return {
        "title": event["title"],
        "description": " / ".join([event["host"]["name"], *conditions]),
        "survey_url": url,
        "deadline": deadline,
        "eligibility": event["eligibility"],
        "requires_login": requirements["login"] or requirements["identityVerification"],
        "requires_sns_post": sns,
        "personal_data_required": bool(event["piiFields"]),
        "has_reward": bool(prizes),
        "reward": ", ".join(prizes),
    }


def complete_x_deadline(db_path, key, day, deadline, dry_run):
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT id, source_url, deadline, deadline_sort, source_posted_at, collected_at FROM surveys "
            "WHERE survey_url_key = ? AND status != 'duplicate'", (key,)
        ).fetchone()
        if not row or urlsplit(row[1]).hostname not in collect._X_HOSTS:
            return False
        survey_id, _, raw, known_day, posted, collected = row
        parsed_day = known_day or stored_deadline_date(raw, posted, collected)
        missing = not raw or re.fullmatch(
            r"(?:(?:마감일?|기간)\s*[:：]?\s*)?(?:미정|미확인|미기재|없음|알 수 없음|추후 공지|TBD|unknown|null|[-?])?",
            raw.strip(), re.IGNORECASE,
        )
        # 날짜를 확인할 수 없는 원문은 미정으로 간주하지 않는다.
        if not missing and (not parsed_day or not date_only_deadline(raw)):
            return False
        if parsed_day and (parsed_day != day or deadline == day):
            return False
        if dry_run:
            return True
        # 수집 도중 운영자가 바꾼 마감일은 덮어쓰지 않는다.
        updated = conn.execute(
            "UPDATE surveys SET deadline = ?, deadline_sort = ? "
            "WHERE id = ? AND survey_url_key = ? AND deadline IS ? AND deadline_sort IS ?",
            (deadline, day, survey_id, key, raw, known_day),
        )
        return updated.rowcount == 1


def collect_surveys(db_path, existing_keys, remaining, dry_run):
    result = {"saved": 0, "would_save": 0, "duplicates": 0, "deadline_updates": 0, "expired": 0, "errors": []}
    with sqlite3.connect(db_path) as conn:
        known = {row[0] for row in conn.execute(
            "SELECT source_url FROM surveys WHERE source_url LIKE 'https://ddalkak.work/events/%'"
        )}
    try:
        events = json.loads(fetch(ORIGIN + "/events.json"))["events"]
        if not isinstance(events, list):
            raise ValueError("딸깍 목록 형식 오류")
    except (OSError, HTTPException, ValueError, KeyError, TypeError) as exc:
        result["errors"].append(type(exc).__name__)
        return result

    updated_keys = set()
    for event in events:
        if remaining() <= 0:
            result["errors"].append("수집 시간 초과")
            break
        try:
            if event["entryType"] != "survey":
                continue
            page = event["page"]
            if page in known:
                result["duplicates"] += 1
                continue
            day = event["endsAt"]
            deadline = f"{day} {event['endsAtTime']}" if event["endsAtTime"] else day
            end = deadline_end(deadline, day)
            if end is None:
                raise ValueError("마감일 형식 오류")
            if end <= datetime.now(KST):
                result["expired"] += 1
                continue
            url = participation_url(page)
            key = survey_url_key(url)
            if not key:
                raise ValueError("잘못된 참여 URL")
            if key in existing_keys:
                result["duplicates"] += 1
                if complete_x_deadline(db_path, key, day, deadline, dry_run):
                    updated_keys.add(key)
                    result["deadline_updates"] = len(updated_keys)
                continue
            data = survey_data(event, deadline, url)
            if not data["title"].strip():
                raise ValueError("설문 제목 누락")
            if not dry_run:
                collect.save_survey(page, json.dumps(event, ensure_ascii=False), data, db_path=db_path)
                result["saved"] += 1
            result["would_save"] += 1
            existing_keys.add(key)
            known.add(page)
        except collect.DuplicateSurveyError:
            result["duplicates"] += 1
        except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error) as exc:
            result["errors"].append(type(exc).__name__)
    return result
