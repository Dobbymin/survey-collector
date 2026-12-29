import json
import sqlite3
import subprocess
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from datetime import datetime
from fastapi.responses import FileResponse, JSONResponse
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
from admin_auth import require_admin
from initial_screen import render_initial_screen
from public_catalog import AGENT_INSTRUCTIONS, KST, public_rows, public_candidates, public_page_rows, public_document_rows, LIST_FIELDS, STATS_FIELDS, qualifies, render_document, event_catalog, document_origin

app = FastAPI(
    title="Survey Collector API",
    description="Hermes Agent 기반 설문조사 수집 서비스",
    version="0.2.0",
)

STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
if (DIST_DIR / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets"), name="assets")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


class CollectRequest(BaseModel):
    source_url: str = Field(min_length=1, max_length=2000)
    source_text: str = Field(min_length=1, max_length=10000)


def survey_out(row) -> dict:
    """DB 행을 API 응답으로 변환한다. sns_platforms(JSON 텍스트)는 배열로 푼다."""
    data = dict(row)
    if "sns_platforms" in data:
        data["sns_platforms"] = load_platforms(data["sns_platforms"])
    return data


@app.get("/", response_class=FileResponse)
@app.get("/surveys", response_class=FileResponse, include_in_schema=False)
@app.get("/surveys/{survey_id}", response_class=FileResponse, include_in_schema=False)
@app.get("/history", response_class=FileResponse, include_in_schema=False)
@app.get("/admin", response_class=FileResponse, include_in_schema=False)
@app.get("/dashboard", response_class=FileResponse, include_in_schema=False)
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


@app.get("/agent.md")
def agent_document(request: Request):
    now = datetime.now(KST)
    with get_db() as conn:
        conn.execute("BEGIN")
        rows = public_document_rows(conn, now)
    return Response(render_document(rows, now, document_origin(str(request.base_url))), media_type="text/markdown", headers={"Cache-Control": "no-store"})


@app.get("/event.json")
def event_json(request: Request):
    now = datetime.now(KST)
    with get_db() as conn:
        conn.execute("BEGIN")
        rows = public_document_rows(conn, now)
    return JSONResponse(event_catalog(rows, now, document_origin(str(request.base_url))), headers={"Cache-Control": "no-store"})


@app.get("/api/surveys")
def list_surveys(
    search: str = Query(default="", max_length=200),
    sort: Literal["recent", "deadline", "deadline_desc"] = Query(default="recent"),
    open: bool = Query(default=False),
    progress: Literal["open", "closed", "unknown"] | None = Query(default=None),
    requires_login: Literal["true", "false", "unknown"] | None = Query(default=None),
    scope: Literal["recommended", "soon", "all", "unfiltered"] = Query(default="unfiltered"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
):
    now = datetime.now(KST)
    keyword = search.casefold()
    with get_db() as conn:
        # Keep candidate IDs and page payloads on the same SQLite snapshot.
        conn.execute("BEGIN")
        fields = LIST_FIELDS + ("title", "description") if keyword else LIST_FIELDS
        items = public_candidates(conn, now, scope=scope, requires_login=requires_login, fields=fields)
        items = [row for row in items if qualifies(row, scope, now)
                 and (not keyword or any(keyword in (row[key] or "").casefold() for key in ("title", "description")))
                 and (not open or row["progress"] != "CLOSED")
                 and (progress is None or row["progress"] == progress.upper())
                 and (requires_login is None or row["requires_login"] == {"true": 1, "false": 0, "unknown": None}[requires_login])]
        if sort == "deadline":
            items.sort(key=lambda row: ({"OPEN": 0, "UNKNOWN": 1, "CLOSED": 2}[row["progress"]], row["deadline_at"] or "", row["id"]))
        elif sort == "deadline_desc":
            items.sort(key=lambda row: (row["deadline_at"] is not None, row["deadline_at"] or "", row["id"]), reverse=True)
        else:
            items.sort(key=lambda row: row["id"], reverse=True)
        offset = (page - 1) * limit
        result = public_page_rows(conn, items[offset:offset + limit])
    return {"items": result, "total": len(items), "page": page, "limit": limit}


@app.get("/internal/initial-list-data", include_in_schema=False)
def initial_list_data():
    # The Nginx SSI endpoint and the browser's regular default query use the same list.
    page = list_surveys(search="", sort="deadline", open=False, progress=None,
                        requires_login=None, scope="recommended", page=1, limit=12)
    # Prevent data from ending the inert script or forming an SSI/HTML directive.
    payload = json.dumps(page, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return Response(f'<script type="application/json" id="survey-initial-data">{payload}</script>' + render_initial_screen(page),
                    media_type="text/html", headers={"Cache-Control": "no-store"})


@app.get("/api/surveys/{survey_id}")
def get_survey(survey_id: int):
    with get_db() as conn:
        row = next((row for row in public_rows(conn, survey_id=survey_id) if row["id"] == survey_id), None)
    if row is None:
        raise HTTPException(404, "Survey not found")
    return row


@app.get("/api/admin/session", dependencies=[Depends(require_admin)])
def admin_session():
    return {"authenticated": True}


@app.get("/api/admin/surveys/{survey_id}", dependencies=[Depends(require_admin)])
def admin_survey(survey_id: int):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM surveys WHERE id = ?", (survey_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Survey not found")
    return survey_out(row)


@app.get("/api/admin/surveys", dependencies=[Depends(require_admin)])
def admin_surveys(search: str = Query(default="", max_length=200), page: int = Query(default=1, ge=1), limit: int = Query(default=100, ge=1, le=100)):
    with get_db() as conn:
        keyword = f"%{search}%"
        total = conn.execute("SELECT COUNT(*) FROM surveys WHERE title LIKE ? OR description LIKE ? OR source_text LIKE ?", (keyword, keyword, keyword)).fetchone()[0]
        rows = conn.execute("SELECT id, title, deadline, status, participation_status FROM surveys WHERE title LIKE ? OR description LIKE ? OR source_text LIKE ? ORDER BY id DESC LIMIT ? OFFSET ?", (keyword, keyword, keyword, limit, (page - 1) * limit)).fetchall()
    return {"items": [dict(row) for row in rows], "total": total, "page": page, "limit": limit}


@app.patch("/api/surveys/{survey_id}/status")
def closed_status(survey_id: int):
    raise HTTPException(410, "참여 기록은 현재 브라우저에만 저장합니다.")


@app.delete("/api/admin/surveys/{survey_id}", dependencies=[Depends(require_admin)])
def delete_survey(survey_id: int):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM surveys WHERE id = ?", (survey_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Survey not found")
    return {"deleted": True, "id": survey_id}


@app.post("/api/admin/surveys/{survey_id}/instruction", dependencies=[Depends(require_admin)])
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


@app.post("/api/admin/collect", dependencies=[Depends(require_admin)])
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
        rows = public_candidates(conn, fields=STATS_FIELDS)
    return {
        "total": len(rows),
        "valid_ids": sorted(row["id"] for row in rows),
        "open_count": sum(row["progress"] == "OPEN" for row in rows),
        "closed_count": sum(row["progress"] == "CLOSED" for row in rows),
        "unknown_deadline_count": sum(row["progress"] == "UNKNOWN" for row in rows),
    }
