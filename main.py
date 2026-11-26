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


@app.get("/api/surveys")
def list_surveys(
    search: str = Query(default="", max_length=200),
    status: str = Query(default="", max_length=20),
    sort: Literal["recent", "deadline", "deadline_desc"] = Query(default="recent"),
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
                   deadline, deadline_sort, collected_at, status, participation_status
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
