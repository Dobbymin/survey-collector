import json
import re
import sqlite3
import subprocess
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "surveys.db"


def normalize_url(value):
    """Markdown 링크가 반환되더라도 URL만 추출한다."""
    if not value:
        return None

    match = re.search(r"\((https?://[^)\s]+)\)", value)
    if match:
        return match.group(1)

    match = re.search(r"https?://\S+", value)
    return match.group(0).rstrip(").,]") if match else value.strip()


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
  "deadline": "마감일 또는 null"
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
    return data


def save_survey(source_url, source_text, data):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO surveys (
                source_url, source_text, title, description, survey_url, deadline
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_url) DO UPDATE SET
                source_text = excluded.source_text,
                title = excluded.title,
                description = excluded.description,
                survey_url = excluded.survey_url,
                deadline = excluded.deadline
            """,
            (
                source_url,
                source_text,
                data.get("title"),
                data.get("description"),
                data.get("survey_url"),
                data.get("deadline"),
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
