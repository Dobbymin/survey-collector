import json
import re
import sqlite3
import subprocess
from datetime import date
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "surveys.db"


# deadline_sort는 deadline에서 유도되는 파생값이다. 원본 deadline은 절대 수정하지 않는다.
_DEADLINE_PATTERNS = (
    re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$"),
    re.compile(r"^(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일$"),
    re.compile(r"^(\d{4})/(\d{1,2})/(\d{1,2})$"),
    re.compile(r"^(\d{4})\.(\d{1,2})\.(\d{1,2})\.?$"),
)


def normalize_deadline(value):
    """자유 텍스트 마감일을 YYYY-MM-DD로 정규화한다.

    지정된 4가지 형식만 변환하고, 연도 없는 날짜·복수 날짜 문장·잘못된
    달력 날짜(윤년 포함)·빈 값은 해석하지 않고 None을 반환한다.
    """
    if not isinstance(value, str):
        return None

    text = value.strip()
    if not text:
        return None

    for pattern in _DEADLINE_PATTERNS:
        match = pattern.match(text)
        if match:
            year, month, day = (int(group) for group in match.groups())
            try:
                return date(year, month, day).isoformat()
            except ValueError:
                # 정규식으로는 걸러지지 않는 잘못된 달력 날짜 (2023-02-29 등)
                return None

    return None


def normalize_url(value):
    """Markdown 링크가 반환되더라도 URL만 추출한다."""
    if not value:
        return None

    match = re.search(r"\((https?://[^)\s]+)\)", value)
    if match:
        return match.group(1)

    match = re.search(r"https?://\S+", value)
    return match.group(0).rstrip(").,]") if match else value.strip()


_TRI_STATE_TRUE = frozenset({"true", "yes", "y", "1"})
_TRI_STATE_FALSE = frozenset({"false", "no", "n", "0"})


def tri_state(value):
    """AI 응답의 true/false/null을 1/0/NULL(미확인)로 변환한다.

    모호한 값은 임의로 판단하지 않고 None(미확인)을 유지한다.
    """
    if value is True:
        return 1
    if value is False:
        return 0
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in _TRI_STATE_TRUE:
            return 1
        if lowered in _TRI_STATE_FALSE:
            return 0
    return None


def extract_survey(source_url, source_text):
    prompt = f"""
다음 X 게시물이 설문조사와 관련 있는지 분석하고, 아래 JSON 형식으로만 답해.
마크다운 코드블록이나 설명은 넣지 마.
확실하지 않은 값은 null로 반환해.
survey_url에는 URL 문자열만 넣고, 마크다운 링크 형식은 사용하지 마.

{{
  "is_survey": true 또는 false,
  "title": "설문 제목 또는 null",
  "description": "설문 내용 요약 또는 null",
  "survey_url": "설문 참여 URL 또는 null",
  "deadline": "마감일 또는 null",
  "requires_login": "로그인 필요 여부: true / false / null(게시물에서 확인 불가)",
  "requires_sns_post": "SNS 게시(리트윗 등) 필요 여부: true / false / null(확인 불가)",
  "sns_post_details": "SNS 게시 플랫폼과 상세 조건 문자열 또는 null",
  "eligibility": "참여 대상·자격 조건 문자열 또는 null",
  "personal_data_required": "개인정보 제공(민감정보 포함) 요구 여부: true / false / null(확인 불가)",
  "reward": "참여 보상과 지급 조건 문자열 또는 null"
}}

게시물 URL: {source_url}
게시물 본문:
{source_text}
"""

    result = subprocess.run(
        ["hermes", "-z", prompt],
        capture_output=True,
        text=True,
        timeout=180,
        check=True,
    )

    response = result.stdout.strip()
    data = json.loads(response)

    if not isinstance(data, dict):
        raise ValueError("Hermes 응답이 JSON 객체가 아닙니다.")

    data["survey_url"] = normalize_url(data.get("survey_url"))
    for key in ("requires_login", "requires_sns_post", "personal_data_required"):
        data[key] = tri_state(data.get(key))
    return data


def generate_pickle_instruction(survey):
    """저장된 설문을 Pickle Agent에 전달할 작업 지시문으로 변환한다.

    실제 응답 생성이 아니라 지시문 작성이다. 참여는 Pickle/사용자가 수행한다.
    """
    prompt = f"""
다음 설문조사 정보를 바탕으로 Pickle AI Agent가 설문 참여 작업을 수행할 수 있게 하는 작업 지시문을 작성해.

지시문에는 다음을 포함해:
- 설문 제목과 목적 요약
- 참여 URL
- 참여 시 확인해야 할 주요 항목 (게시물 내용 기반 추정은 "추정"이라고 표시)
- 마감일
- 주의사항: 허위 개인정보를 입력하지 말고, 실제 정보로만 응답할 것
- 마지막에 실제 제출 완료 여부를 확인한 후 보고할 것

설문 제목: {survey.get("title") or "제목 없음"}
설명: {survey.get("description") or "없음"}
참여 URL: {survey.get("survey_url") or "없음"}
마감일: {survey.get("deadline") or "미정"}
원본 게시물:
{survey.get("source_text") or ""}

출력은 지시문 본문만. 코드블록이나 추가 설명은 넣지 마.
"""

    result = subprocess.run(
        ["hermes", "-z", prompt],
        capture_output=True,
        text=True,
        timeout=180,
        check=True,
    )
    return result.stdout.strip()


def save_survey(source_url, source_text, data):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO surveys (
                source_url, source_text, title, description, survey_url,
                deadline, deadline_sort,
                requires_login, requires_sns_post, sns_post_details,
                eligibility, personal_data_required, reward
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_url) DO UPDATE SET
                source_text = excluded.source_text,
                title = excluded.title,
                description = excluded.description,
                survey_url = excluded.survey_url,
                deadline = excluded.deadline,
                deadline_sort = excluded.deadline_sort,
                requires_login = excluded.requires_login,
                requires_sns_post = excluded.requires_sns_post,
                sns_post_details = excluded.sns_post_details,
                eligibility = excluded.eligibility,
                personal_data_required = excluded.personal_data_required,
                reward = excluded.reward
            """,
            (
                source_url,
                source_text,
                data.get("title"),
                data.get("description"),
                data.get("survey_url"),
                data.get("deadline"),
                normalize_deadline(data.get("deadline")),
                data.get("requires_login"),
                data.get("requires_sns_post"),
                data.get("sns_post_details"),
                data.get("eligibility"),
                data.get("personal_data_required"),
                data.get("reward"),
            ),
        )


def main():
    source_url = input("X 게시물 URL: ").strip()
    source_text = input("게시물 본문: ").strip()

    if not source_url or not source_text:
        raise SystemExit("URL과 게시물 본문을 모두 입력해야 합니다.")

    data = extract_survey(source_url, source_text)

    if not data.get("is_survey"):
        print("설문조사 게시물로 판별되지 않아 저장하지 않았습니다.")
        return

    save_survey(source_url, source_text, data)
    print("저장 완료:")
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
