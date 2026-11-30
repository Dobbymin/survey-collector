"""Filesystem locations for the backend. Each can be overridden by env var.

Defaults keep everything relative to this app directory (apps/be) so the
service works from any checkout location:

- SURVEY_DATA_DIR : runtime data (DB, X cache/raw, lock)  default apps/be/data
- SURVEY_DB_PATH  : SQLite DB file                        default $SURVEY_DATA_DIR/surveys.db
- FE_DIST_DIR     : built frontend (vite build output)    default apps/fe/dist
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = Path(os.environ.get("SURVEY_DATA_DIR") or BASE_DIR / "data")
DB_PATH = Path(os.environ.get("SURVEY_DB_PATH") or DATA_DIR / "surveys.db")
STATIC_DIR = BASE_DIR / "static"
FE_DIST_DIR = Path(os.environ.get("FE_DIST_DIR") or BASE_DIR.parent / "fe" / "dist")
