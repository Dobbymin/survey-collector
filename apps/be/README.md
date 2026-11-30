# @survey-collector/be

FastAPI 백엔드 (Python 3.11, stdlib sqlite3). 의존성은 uv(`pyproject.toml` + `uv.lock`)로 관리하고,
`package.json`은 Nx 타깃 노출용 스크립트만 담는다.

## 구조

| 파일 | 역할 |
|------|------|
| `main.py` | FastAPI 앱 (API + `apps/fe/dist` 서빙) |
| `collect.py` | Hermes 기반 설문 추출·저장, Pickle 지시문 생성 |
| `collect_x.py` | X 검색 자동 수집 (systemd timer로 하루 3회) |
| `scripts/x_search.mjs` | X 검색 Node 래퍼 (`/root/xactions-tooling` 의존) |
| `init_db.py` / `migrate_db.py` | 스키마 생성 / 비파괴 마이그레이션 |
| `settings.py` | 경로 설정 (아래 환경 변수) |
| `static/index.html` | FE 빌드가 없을 때의 레거시 페이지 |

## 명령

```bash
uv sync --frozen               # .venv 생성/동기화 (운영: --no-dev)
uv run pytest -q               # 테스트 (DB는 tmp_path 임시 파일로 교체됨)
uv run uvicorn main:app --reload --port 8000
uv run python collect_x.py --dry-run
uv add <pkg> / uv add --dev <pkg>
```

루트에서 `pnpm nx run @survey-collector/be:<test|dev|start|collect:x|db:init|db:migrate>`도 가능.

## 경로 설정 (환경 변수)

| 변수 | 기본값 |
|------|--------|
| `SURVEY_DATA_DIR` | `apps/be/data` |
| `SURVEY_DB_PATH` | `$SURVEY_DATA_DIR/surveys.db` |
| `FE_DIST_DIR` | `apps/fe/dist` |

`data/`(DB, 백업, `x_cache.json`, `x_raw/`, lock)는 git에서 제외된다.
