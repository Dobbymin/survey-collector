import sqlite3
import subprocess

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from collect import extract_survey, save_survey

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "surveys.db"
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="Survey Collector API",
    description="Hermes Agent 기반 설문조사 수집 서비스",
    version="0.1.0",
)

STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


class CollectRequest(BaseModel):
    source_url: str = Field(min_length=1, max_length=2000)
    source_text: str = Field(min_length=1, max_length=10000)


@app.get("/")
def homepage():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/surveys")
def list_surveys(
    search: str = Query(default="", max_length=200),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
):
    offset = (page - 1) * limit

    with get_db() as conn:
        where = ""
        params = []

        if search:
            where = """
                WHERE title LIKE ?
                   OR description LIKE ?
                   OR source_text LIKE ?
            """
            keyword = f"%{search}%"
            params.extend([keyword, keyword, keyword])

        total = conn.execute(
            f"SELECT COUNT(*) FROM surveys {where}",
            params,
        ).fetchone()[0]

        rows = conn.execute(
            f"""
            SELECT id, source_url, title, description, survey_url,
                   deadline, collected_at, status
            FROM surveys
            {where}
            ORDER BY id DESC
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

        active = conn.execute(
            "SELECT COUNT(*) FROM surveys WHERE status = 'active'"
        ).fetchone()[0]

    return {"total": total, "active": active}
