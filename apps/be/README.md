# @survey-collector/be

FastAPI 백엔드 (Python 3.11, stdlib sqlite3). 의존성은 uv(`pyproject.toml` + `uv.lock`)로 관리하고,
`package.json`은 Nx 타깃 노출용 스크립트만 담는다.

## 구조

| 파일 | 역할 |
|------|------|
| `main.py` | FastAPI 앱 (API + `apps/fe/dist` 서빙) |
| `collect.py` | Hermes 기반 설문 추출·저장, Pickle 지시문 생성 |
| `collect_x.py` | X 검색 자동 수집 (systemd timer, 매일 00·06·12·18시, 1회 최대 10분) |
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

## 운영 트러블슈팅

수집 결과는 `journalctl -u survey-collector-x.service`의 마지막 JSON 한 줄(summary)로 확인한다.

| 증상 (summary) | 원인 | 조치 |
|------|------|------|
| `rate_limited: true`, `deferred > 0` | Hermes의 LLM 공급자가 HTTP 429 반환 | 조치 불필요. 30s/90s 백오프 후에도 막히면 남은 게시물은 캐시에 기록하지 않고 다음 실행에서 재분석한다. 분석이 0건이면 exit 1. 자주 반복되면 `hermes fallback add`로 백업 공급자 추가 |
| `keyword_errors`에 `HTTP 403 ... UserByRestId` | X 세션 쿠키 만료 (`following` 소스만 실패, 키워드·계정 검색은 계속 동작) | 브라우저에서 x.com 쿠키(`auth_token`, `ct0`)를 내보낸 뒤 `xactions login --cookies-file <파일>` → `xactions doctor`로 "Session valid" 확인 후 파일 삭제 |
| `auth_error: true` | 세션이 완전히 무효 | 위와 동일 |
| `timed_out: true`, `skipped_sources_by_time > 0` | 실행 시간 예산(10분, `RUN_TIME_BUDGET_SEC`) 소진 | 조치 불필요. 남은 소스·게시물은 다음 실행에서 처리. 수동 실행 시 `--time-budget <초>`(0=무제한) |
| `failed > 0`, `JSONDecodeError` | Hermes가 두 번 연속 JSON이 아닌 답을 반환 | 게시물별 최대 3회(`MAX_FAILED_ATTEMPTS`)까지 다음 실행에서 자동 재시도 |
