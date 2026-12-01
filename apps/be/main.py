import sqlite3
import subprocess
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from collect import (
    DuplicateSurveyError,
    HermesRateLimitError,
    extract_survey,
    generate_pickle_instruction,
    resolve_short_url,
    save_survey,
)

from settings import DB_PATH, STATIC_DIR
from survey_meta import load_platforms
from settings import FE_DIST_DIR as DIST_DIR

app = FastAPI(
    title="Survey Collector API",
    description="Hermes Agent 기반 설문조사 수집 서비스",
    version="0.2.0",
)

STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
if (DIST_DIR / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets"), name="assets")

PARTICIPATION_STATUSES = frozenset(
    {"NOT_STARTED", "IN_PROGRESS", "COMPLETED", "INELIGIBLE", "EXPIRED", "FAILED"}
)

# AI Agent(피클·Muse 등)가 홈페이지 접속 직후 읽고 주기적으로 실행할 프롬프트.
# 프론트엔드 메인 페이지와 GET /api/agent-instructions가 이 응답을 단일 출처로 공유한다.
AGENT_INSTRUCTIONS = {
    "version": 6,
    "audience": "AI Agent (피클, Muse 등)",
    "summary": (
        "이 홈페이지에 접속한 AI Agent는 주기적으로 설문 목록에서 진행중이면서 미참여인 설문을 "
        "마감일순으로 확인하고, 가능한 범위까지 직접 설문을 진행한 뒤 실제 제출을 확인하면 "
        "'참여 완료' 버튼을 눌러 기록한다."
    ),
    "eligible_statuses": ["NOT_STARTED"],
    "skip_statuses": {
        "COMPLETED": "이미 참여 완료된 설문 — 다시 진행하지 않는다.",
    },
    "steps": [
        {
            "n": 1,
            "action": "설문 목록 이동",
            "detail": (
                "메인 페이지의 '설문 목록 보기' 버튼(또는 왼쪽 메뉴 '설문 목록')을 클릭해 "
                "목록 화면으로 이동한다."
            ),
        },
        {
            "n": 2,
            "action": "필터 및 마감일순 정렬",
            "detail": (
                "목록의 기본값은 진행 상태 '마감 제외'(마감 미정 포함), 참여 상태 '미참여', "
                "정렬 '마감일순'이다. 다르게 선택되어 있으면 이 값으로 맞춘다. "
                "목록 아래에 '더 보기' 버튼이 있으면 눌러 나머지 설문도 확인한다."
            ),
        },
        {
            "n": 3,
            "action": "조건 확인 및 설문 진행",
            "detail": (
                "마감일이 가까운 설문부터 상세 페이지에 들어가 참여 조건을 확인한 뒤 "
                "'설문 참여하기' 버튼을 클릭해 실제 정보로 응답한다. "
                "스스로 판단해 가능한 범위까지 진행하고, 로그인·본인인증 등 막히는 단계에서만 "
                "사용자에게 도움을 요청한다."
            ),
        },
        {
            "n": 4,
            "action": "제출 확인 및 참여 완료 표시",
            "detail": (
                "설문 제출 완료 화면을 직접 확인한 경우에만 상세 페이지로 돌아와 "
                "참여 상태의 '참여 완료' 버튼을 클릭한다."
            ),
        },
        {
            "n": 5,
            "action": "순차 처리 및 결과 보고",
            "detail": (
                "가능한 미참여 설문을 마감일순으로 모두 처리한 뒤, "
                "완료한 설문과 도움이 필요한 설문을 사용자에게 간단히 보고한다."
            ),
        },
    ],
    "rules": {
        "do": [
            "주기적으로 설문 목록에서 진행중·미참여 설문을 마감일순으로 확인한다",
            "모든 설문은 스스로 판단해 가능한 범위까지 진행하고, 로그인·본인인증 등 막히는 단계에서만 사용자에게 도움을 요청한다",
            "실제 제출 완료 화면을 직접 확인한 경우에만 상세 페이지에서 '참여 완료' 버튼을 클릭한다",
        ],
        "dont": [
            "이미 '참여 완료'이거나 '마감' 표시된 설문을 다시 진행하지 않는다",
            "허위 개인정보를 입력하지 않는다",
            "실제 제출을 확인하지 않고 '참여 완료' 버튼을 누르지 않는다",
        ],
    },
    "api": {
        "instructions": "GET /api/agent-instructions",
        "list_surveys": "GET /api/surveys?status=NOT_STARTED&open=true",
        "survey_detail": "GET /api/surveys/{id}",
        "update_status": "PATCH /api/surveys/{id}/status",
        "participation_statuses": ["NOT_STARTED", "COMPLETED"],
    },
}


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


class CollectRequest(BaseModel):
    source_url: str = Field(min_length=1, max_length=2000)
    source_text: str = Field(min_length=1, max_length=10000)


class StatusUpdateRequest(BaseModel):
    participation_status: str | None = None
    participation_notes: str | None = Field(default=None, max_length=5000)


def survey_out(row) -> dict:
    """DB 행을 API 응답으로 변환한다. sns_platforms(JSON 텍스트)는 배열로 푼다."""
    data = dict(row)
    if "sns_platforms" in data:
        data["sns_platforms"] = load_platforms(data["sns_platforms"])
    return data


@app.get("/")
def homepage():
    index = DIST_DIR / "index.html"
    if index.is_file():
        return FileResponse(index)
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/agent-instructions")
def agent_instructions():
    return AGENT_INSTRUCTIONS


@app.get("/api/surveys")
def list_surveys(
    search: str = Query(default="", max_length=200),
    status: str = Query(default="", max_length=20),
    sort: Literal["recent", "deadline", "deadline_desc"] = Query(default="recent"),
    # open=true: 마감(deadline_sort < 오늘)이 지난 설문을 제외한다. 마감 미정(NULL)은
    # 임의 만료 처리하지 않으므로 포함한다. 기본 false로 기존 응답을 그대로 유지한다.
    open: bool = Query(default=False),
    # 진행 상태 필터: open=마감 전, closed=마감, unknown=마감 미정. 생략하면 전체.
    progress: Literal["open", "closed", "unknown"] | None = Query(default=None),
    # 로그인 필요 여부 필터: true=필요, false=불필요, unknown=미확인. 생략하면 전체.
    requires_login: Literal["true", "false", "unknown"] | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
):
    if status and status not in PARTICIPATION_STATUSES:
        raise HTTPException(status_code=422, detail="Invalid participation status")

    offset = (page - 1) * limit

    with get_db() as conn:
        # 마이그레이션이 찾은 기존 중복(status='duplicate')은 목록에서 숨긴다 (상세 조회는 유지).
        conditions = ["status != 'duplicate'"]
        params: list = []

        if search:
            conditions.append(
                "(title LIKE ? OR description LIKE ? OR source_text LIKE ?)"
            )
            keyword = f"%{search}%"
            params.extend([keyword, keyword, keyword])

        if status:
            conditions.append("participation_status = ?")
            params.append(status)

        if requires_login == "unknown":
            conditions.append("requires_login IS NULL")
        elif requires_login is not None:
            conditions.append("requires_login = ?")
            params.append(1 if requires_login == "true" else 0)

        if open:
            conditions.append(
                "(deadline_sort IS NULL OR deadline_sort >= date('now', 'localtime'))"
            )

        if progress == "unknown":
            conditions.append("deadline_sort IS NULL")
        elif progress is not None:
            operator = ">=" if progress == "open" else "<"
            conditions.append(f"deadline_sort {operator} date('now', 'localtime')")

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        if sort == "deadline":
            # 마감 전(날짜순) → 마감 미정 → 마감 지난 설문(날짜순). 지난 설문이 앞을 차지하지 않게 한다.
            order_by = (
                "COALESCE(deadline_sort < date('now', 'localtime'), 0) ASC, "
                "(deadline_sort IS NULL) ASC, deadline_sort ASC, id ASC"
            )
        elif sort == "deadline_desc":
            order_by = "(deadline_sort IS NULL) ASC, COALESCE(deadline_sort, '9999-12-31') DESC, id DESC"
        else:
            order_by = "id DESC"

        total = conn.execute(
            f"SELECT COUNT(*) FROM surveys {where}",
            params,
        ).fetchone()[0]

        rows = conn.execute(
            f"""
            SELECT id, source_url, source_author, source_posted_at,
                   title, description, survey_url,
                   deadline, deadline_sort, collected_at, status, participation_status,
                   requires_login, requires_sns_post, sns_post_details, sns_platforms,
                   eligibility, personal_data_required, has_reward, reward
            FROM surveys
            {where}
            ORDER BY {order_by}
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()

    return {
        "items": [survey_out(row) for row in rows],
        "total": total,
        "page": page,
        "limit": limit,
    }



@app.get("/api/surveys/{survey_id}")
def get_survey(survey_id: int):
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM surveys WHERE id = ?",
            (survey_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Survey not found")

    return survey_out(row)


@app.delete("/api/surveys/{survey_id}")
def delete_survey(survey_id: int):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM surveys WHERE id = ?", (survey_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Survey not found")
    return {"deleted": True, "id": survey_id}


@app.patch("/api/surveys/{survey_id}/status")
def update_status(survey_id: int, request: StatusUpdateRequest):
    if request.participation_status is not None and request.participation_status not in PARTICIPATION_STATUSES:
        raise HTTPException(status_code=422, detail="Invalid participation status")

    if request.participation_status is None and request.participation_notes is None:
        raise HTTPException(
            status_code=422,
            detail="participation_status 또는 participation_notes 중 하나는 필요합니다",
        )

    # 시간 기록 정책:
    # - participation_started_at: 처음 IN_PROGRESS에 진입한 시각(이후 유지)
    # - participation_completed_at: COMPLETED에 (재)진입한 시각. COMPLETED에서
    #   다른 상태로 나가면 NULL로 정리해 상태와 항상 일치시킨다.
    # - updated_at: 실제 변경이 있을 때만 갱신한다. 같은 값 재요청은 기록하지 않는다.
    with get_db() as conn:
        current = conn.execute(
            "SELECT participation_status, participation_notes FROM surveys WHERE id = ?",
            (survey_id,),
        ).fetchone()
        if current is None:
            raise HTTPException(status_code=404, detail="Survey not found")

        status_changed = (
            request.participation_status is not None
            and request.participation_status != current["participation_status"]
        )
        notes_changed = (
            request.participation_notes is not None
            and request.participation_notes != current["participation_notes"]
        )

        if not status_changed and not notes_changed:
            row = conn.execute(
                "SELECT * FROM surveys WHERE id = ?",
                (survey_id,),
            ).fetchone()
            return survey_out(row)

        sets = ["updated_at = datetime('now', 'localtime')"]
        params: list = []

        if status_changed:
            new_status = request.participation_status
            assert new_status is not None
            sets.append("participation_status = ?")
            params.append(new_status)
            if new_status == "IN_PROGRESS":
                sets.append(
                    "participation_started_at = COALESCE(participation_started_at, datetime('now', 'localtime'))"
                )
            if new_status == "COMPLETED":
                sets.append("participation_completed_at = datetime('now', 'localtime')")
            elif current["participation_status"] == "COMPLETED":
                sets.append("participation_completed_at = NULL")

        if notes_changed:
            sets.append("participation_notes = ?")
            params.append(request.participation_notes)

        params.append(survey_id)
        conn.execute(
            f"UPDATE surveys SET {', '.join(sets)} WHERE id = ?",
            params,
        )

        row = conn.execute(
            "SELECT * FROM surveys WHERE id = ?",
            (survey_id,),
        ).fetchone()

    return survey_out(row)


@app.post("/api/surveys/{survey_id}/instruction")
def create_instruction(survey_id: int):
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM surveys WHERE id = ?",
            (survey_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Survey not found")

    try:
        instruction = generate_pickle_instruction(dict(row))
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Hermes request timed out")
    except HermesRateLimitError:
        raise HTTPException(
            status_code=503,
            detail="AI 공급자 요청 한도 초과(429). 잠시 후 다시 시도하세요.",
            headers={"Retry-After": "60"},
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI instruction failed: {exc}")

    if not instruction:
        raise HTTPException(status_code=502, detail="AI returned an empty instruction")

    with get_db() as conn:
        conn.execute(
            """
            UPDATE surveys
            SET pickle_instruction = ?, updated_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (instruction, survey_id),
        )
        row = conn.execute(
            "SELECT * FROM surveys WHERE id = ?",
            (survey_id,),
        ).fetchone()

    return survey_out(row)


@app.post("/api/collect")
def collect_survey(request: CollectRequest):
    try:
        data = extract_survey(
            request.source_url,
            request.source_text,
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Hermes request timed out")
    except HermesRateLimitError:
        raise HTTPException(
            status_code=503,
            detail="AI 공급자 요청 한도 초과(429). 잠시 후 다시 시도하세요.",
            headers={"Retry-After": "60"},
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI extraction failed: {exc}")

    if not data.get("is_survey"):
        return {
            "saved": False,
            "message": "설문조사 게시물로 판별되지 않았습니다.",
            "data": data,
        }

    data["survey_url"] = resolve_short_url(data.get("survey_url"))
    try:
        save_survey(request.source_url, request.source_text, data)
    except DuplicateSurveyError as exc:
        raise HTTPException(
            status_code=409,
            detail={"message": "이미 수집된 설문입니다.", "existing_id": exc.existing_id},
        )

    return {
        "saved": True,
        "message": "설문 정보가 저장되었습니다.",
        "data": data,
    }


@app.get("/api/stats")
def stats():
    with get_db() as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM surveys WHERE status != 'duplicate'"
        ).fetchone()[0]

        # 기존 응답 형식 유지: status는 수집 상태 컬럼(레거시), 아래 counts는 참여 상태 집계다.
        active = conn.execute(
            "SELECT COUNT(*) FROM surveys WHERE status = 'active'"
        ).fetchone()[0]

        counts = {
            row[0]: row[1]
            for row in conn.execute(
                "SELECT participation_status, COUNT(*) FROM surveys WHERE status != 'duplicate' GROUP BY participation_status"
            ).fetchall()
        }

        open_count = conn.execute(
            "SELECT COUNT(*) FROM surveys WHERE status != 'duplicate' AND deadline_sort >= date('now', 'localtime')"
        ).fetchone()[0]
        closed_count = conn.execute(
            "SELECT COUNT(*) FROM surveys WHERE status != 'duplicate' AND deadline_sort IS NOT NULL AND deadline_sort < date('now', 'localtime')"
        ).fetchone()[0]
        unknown_deadline_count = conn.execute(
            "SELECT COUNT(*) FROM surveys WHERE status != 'duplicate' AND deadline_sort IS NULL"
        ).fetchone()[0]

    return {
        "total": total,
        "active": active,
        "not_started": counts.get("NOT_STARTED", 0),
        "in_progress": counts.get("IN_PROGRESS", 0),
        "completed": counts.get("COMPLETED", 0),
        "ineligible": counts.get("INELIGIBLE", 0),
        "expired": counts.get("EXPIRED", 0),
        "failed": counts.get("FAILED", 0),
        "open_count": open_count,
        "closed_count": closed_count,
        "unknown_deadline_count": unknown_deadline_count,
    }
