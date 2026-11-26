import sqlite3
import subprocess
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from collect import extract_survey, generate_pickle_instruction, save_survey

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "surveys.db"
STATIC_DIR = BASE_DIR / "static"
DIST_DIR = BASE_DIR / "frontend" / "dist"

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

# AI Agent가 홈페이지 접속 후 따를 작업 지침. 사람이 읽는 버전은 프론트엔드가
# 이 응답을 렌더링하므로 이곳이 단일 출처(single source)다.
AGENT_INSTRUCTIONS = {
    "version": 2,
    "audience": "AI Agent",
    "summary": (
        "설문 목록에서 미완료·진행 가능한 설문을 찾아, 참여 조건을 확인하고, "
        "설문별 작업 지시문에 따라 진행하며, 실제 제출을 직접 확인한 경우에만 "
        "참여 완료로 기록한다."
    ),
    "eligible_statuses": ["NOT_STARTED"],
    "skip_statuses": {
        "COMPLETED": "이미 완료된 설문 — 다시 진행하지 않는다.",
        "IN_PROGRESS": "이미 진행 중인 설문 — 임의로 이어받지 않고 사용자에게 확인한다.",
        "INELIGIBLE": "진행 불가 판정된 설문 — 다시 진행하지 않는다.",
        "EXPIRED": "마감된 설문 — 다시 진행하지 않는다.",
        "FAILED": "실패 처리된 설문 — 사용자 확인 없이 재시도하지 않는다.",
    },
    "steps": [
        {
            "n": 1,
            "action": "지침 확인",
            "detail": "이 응답의 절차와 규칙을 따른다. 이 문서가 작업의 단일 출처다.",
        },
        {
            "n": 2,
            "action": "진행 가능한 설문 찾기",
            "detail": (
                "GET /api/surveys?status=NOT_STARTED&open=true 로 목록을 조회한다. "
                "이 조회는 마감이 지난 설문을 자동으로 제외한다(마감 미정은 포함). "
                "participation_status가 NOT_STARTED인 설문만 새로 진행한다."
            ),
        },
        {
            "n": 3,
            "action": "설문별 안내·참여 조건 확인",
            "detail": (
                "GET /api/surveys/{id} 에서 pickle_instruction(작업 지시문), "
                "survey_url, deadline 과 참여 조건 메타데이터를 확인한다: "
                "requires_login(로그인 필요 여부, null=미확인), "
                "requires_sns_post/sns_post_details(SNS 게시 조건), "
                "eligibility(참여 대상·자격), personal_data_required(개인정보 요구), "
                "reward(보상). 조건을 충족할 수 없거나 미확인 상태로 불명확하면 "
                "진행하지 말고 사용자에게 보고한다. pickle_instruction이 비어 있으면 "
                "지시문을 임의로 생성하지 말고 사용자에게 요청한다."
            ),
        },
        {
            "n": 4,
            "action": "설문 진행",
            "detail": (
                "지시문에 따라 survey_url 에서 실제로 응답한다. "
                "허위 개인정보를 입력하지 않고, 실제 정보로만 응답한다."
            ),
        },
        {
            "n": 5,
            "action": "제출 확인",
            "detail": (
                "제출 완료 화면 등 실제 제출이 이루어졌다는 증거를 직접 확인한다. "
                "확인할 수 없으면 다음 단계로 넘어가지 않는다."
            ),
        },
        {
            "n": 6,
            "action": "결과 기록",
            "detail": (
                "실제 제출을 확인한 경우에만 "
                "PATCH /api/surveys/{id}/status 를 호출한다: "
                '{"participation_status": "COMPLETED", "participation_notes": "<확인 근거>"}. '
                "확인할 수 없으면 상태를 변경하지 않고 사용자에게 보고한다."
            ),
        },
    ],
    "rules": {
        "do": [
            "participation_status가 NOT_STARTED인 설문만 새로 진행한다",
            "시작 전 requires_login, requires_sns_post, eligibility, personal_data_required, reward를 확인한다",
            "로그인이 필요한 설문은 사용자 계정 자격을 확인한 뒤 진행한다",
            "SNS 게시가 필요한 설문은 sns_post_details 조건을 사용자에게 전달한다",
            "실제 제출을 직접 확인한 경우에만 COMPLETED로 표시한다",
            "진행 결과와 확인 근거를 participation_notes에 기록한다",
            "deadline(마감일)이 이미 지난 설문은 진행 전 사용자에게 확인한다",
        ],
        "dont": [
            "COMPLETED, INELIGIBLE, EXPIRED 상태의 설문을 다시 진행하지 않는다",
            "FAILED 상태의 설문을 사용자 확인 없이 재시도하지 않는다",
            "IN_PROGRESS 설문을 임의로 이어받지 않는다",
            "마감이 지난 설문을 진행 대상에 넣지 않는다(마감 미정은 제외하지 않는다)",
            "personal_data_required가 true인 설문은 사용자 확인 없이 진행하지 않는다",
            "로그인·SNS 게시 등 참여 조건을 충족하지 못하면 진행하지 않는다",
            "실제 제출을 확인할 수 없으면 COMPLETED로 처리하지 않는다",
            "허위 개인정보를 입력하지 않는다",
            "지시문(pickle_instruction)이 없는 설문의 지시문을 임의로 생성하지 않는다",
        ],
    },
    "api": {
        "instructions": "GET /api/agent-instructions",
        "list_surveys": "GET /api/surveys?status=NOT_STARTED&open=true",
        "survey_detail": "GET /api/surveys/{id}",
        "update_status": "PATCH /api/surveys/{id}/status",
        "participation_statuses": [
            "NOT_STARTED",
            "IN_PROGRESS",
            "COMPLETED",
            "INELIGIBLE",
            "EXPIRED",
            "FAILED",
        ],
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
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
):
    if status and status not in PARTICIPATION_STATUSES:
        raise HTTPException(status_code=422, detail="Invalid participation status")

    offset = (page - 1) * limit

    with get_db() as conn:
        conditions = []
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

        if open:
            conditions.append(
                "(deadline_sort IS NULL OR deadline_sort >= date('now', 'localtime'))"
            )

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        if sort == "deadline":
            # deadline_sort(YYYY-MM-DD 파생값) 기준 실제 날짜순. NULL은 항상 마지막.
            order_by = "(deadline_sort IS NULL) ASC, COALESCE(deadline_sort, '9999-12-31') ASC, id ASC"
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
            SELECT id, source_url, title, description, survey_url,
                   deadline, deadline_sort, collected_at, status, participation_status,
                   requires_login, requires_sns_post, sns_post_details,
                   eligibility, personal_data_required, reward
            FROM surveys
            {where}
            ORDER BY {order_by}
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()

    return {
        "items": [dict(row) for row in rows],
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

    return dict(row)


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
            return dict(row)

        sets = ["updated_at = CURRENT_TIMESTAMP"]
        params: list = []

        if status_changed:
            new_status = request.participation_status
            assert new_status is not None
            sets.append("participation_status = ?")
            params.append(new_status)
            if new_status == "IN_PROGRESS":
                sets.append(
                    "participation_started_at = COALESCE(participation_started_at, CURRENT_TIMESTAMP)"
                )
            if new_status == "COMPLETED":
                sets.append("participation_completed_at = CURRENT_TIMESTAMP")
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

    return dict(row)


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
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI instruction failed: {exc}")

    if not instruction:
        raise HTTPException(status_code=502, detail="AI returned an empty instruction")

    with get_db() as conn:
        conn.execute(
            """
            UPDATE surveys
            SET pickle_instruction = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (instruction, survey_id),
        )
        row = conn.execute(
            "SELECT * FROM surveys WHERE id = ?",
            (survey_id,),
        ).fetchone()

    return dict(row)


@app.post("/api/collect")
def collect_survey(request: CollectRequest):
    try:
        data = extract_survey(
            request.source_url,
            request.source_text,
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Hermes request timed out")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI extraction failed: {exc}")

    if not data.get("is_survey"):
        return {
            "saved": False,
            "message": "설문조사 게시물로 판별되지 않았습니다.",
            "data": data,
        }

    save_survey(request.source_url, request.source_text, data)

    return {
        "saved": True,
        "message": "설문 정보가 저장되었습니다.",
        "data": data,
    }


@app.get("/api/stats")
def stats():
    with get_db() as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM surveys"
        ).fetchone()[0]

        # 기존 응답 형식 유지: status는 수집 상태 컬럼(레거시), 아래 counts는 참여 상태 집계다.
        active = conn.execute(
            "SELECT COUNT(*) FROM surveys WHERE status = 'active'"
        ).fetchone()[0]

        counts = {
            row[0]: row[1]
            for row in conn.execute(
                "SELECT participation_status, COUNT(*) FROM surveys GROUP BY participation_status"
            ).fetchall()
        }

    return {
        "total": total,
        "active": active,
        "not_started": counts.get("NOT_STARTED", 0),
        "in_progress": counts.get("IN_PROGRESS", 0),
        "completed": counts.get("COMPLETED", 0),
        "ineligible": counts.get("INELIGIBLE", 0),
        "expired": counts.get("EXPIRED", 0),
        "failed": counts.get("FAILED", 0),
    }
