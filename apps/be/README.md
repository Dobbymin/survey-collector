# @survey-collector/be

FastAPI 백엔드 (Python 3.11, stdlib sqlite3). 의존성은 uv(`pyproject.toml` + `uv.lock`)로 관리하고,
`package.json`은 Nx 타깃 노출용 스크립트만 담는다.

## 구조

| 파일 | 역할 |
|------|------|
| `main.py` | FastAPI 앱 (API + `apps/fe/dist` 서빙) |
| `collect.py` | Hermes 기반 설문 추출·저장, Pickle 지시문 생성 |
| `llm_bridge.py` | 도구 없는 단일 LLM 요청 (Hermes 런타임 Python으로 실행) |
| `collect_x.py` | 딸깍과 X 자동 수집 (매일 0시, 6시, 12시, 18시, 1회 최대 10분) |
| `collect_ddalkak.py` | 딸깍의 공개 목록과 상세 페이지에서 설문 정보와 참여 URL 추출 |
| `scripts/x_search.mjs` | X 검색 Node 래퍼 (`/root/xactions-tooling` 의존) |
| `init_db.py` / `migrate_db.py` | 스키마 생성 / 비파괴 마이그레이션 |
| `settings.py` | 경로 설정 (아래 환경 변수) |
| `survey_meta.py` | 중복 판별 키(`survey_url_key`), 보상 여부(`has_reward`), SNS/유튜브 플랫폼 정규화 |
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

## 수집 순서와 성과 지표

실행마다 딸깍의 `events.json`에서 `entryType=survey`인 항목을 골라 상세 페이지에서 참여 링크를 읽는다.
이미 저장한 딸깍 상세 주소는 건너뛴다. 결과는 로그의 `ddalkak`에 기록한다. 오류가 나도 X 수집을 이어간다.
같은 설문이 X에 있으면 마감 미정일 때 날짜를 채우고, 날짜가 같으면 누락된 시각을 채운다.
`deadline_updates`는 보완 건수다. `--dry-run`에서는 보완 예정 건수를 표시한다.
일반 실행은 마감일이 미정인 기존 설문도 게시일 기준으로 다시 계산한다. `--dry-run`은 DB를 수정하지 않는다.

X에서는 키워드 검색(`collect_x.KEYWORDS`, 키워드당 `SEARCH_LIMIT`개)을 먼저 하고, 남은 시간에
계정을 조회한다. 끝내지 못한 계정은 `data/x_state.json`에 기록해 다음 실행에서 그 계정부터 시작한다.

성과는 **하루 신규 저장 설문 수**(수집 시점에 마감 전, 마감 미정 포함, 중복 제외)로 본다.
수동 수집분도 포함된다. 삭제한 설문은 집계에서 빠진다.

```bash
sqlite3 data/surveys.db "SELECT date(collected_at) AS day, COUNT(*) FROM surveys
  WHERE status != 'duplicate' AND (deadline_sort IS NULL OR deadline_sort >= date(collected_at))
  GROUP BY day ORDER BY day DESC LIMIT 14;"
```

## LLM 호출과 프롬프트 인젝션

프롬프트에는 신뢰할 수 없는 X 게시물 본문이 들어가고 서비스는 root로 실행된다. 그래서 도구와
메모리를 불러오고 승인을 자동 통과시키는 `hermes -z`는 쓰지 않는다. `llm_bridge.py`가 Hermes의
`call_llm`을 도구 정의 없이 호출하므로 모델 응답으로 명령이 실행되지 않는다. 모델과 인증 정보는
Hermes 설정을 그대로 쓴다. `call_llm`은 Hermes 내부 API이므로 `hermes update` 뒤에는 다음 수집
결과의 `failed`를 확인한다.

도구가 없으므로 모델은 게시물의 링크를 열지 않는다. 본문이 링크뿐인 게시물은 설문으로 판별하지
못할 수 있고, 비설문으로 판별된 게시물은 다시 분석하지 않는다.

이 방식이 막지 못하는 것: 게시물의 지시가 추출 결과(제목·설명·설문 URL 등)나 작업 지시문의
내용을 바꿀 수 있다. 프롬프트에 본문의 지시를 따르지 말라고 적었지만 보장은 아니다. 지시문은
에이전트에 전달하기 전에 읽어 본다.

## 운영 트러블슈팅

수집 결과는 `journalctl -u survey-collector-x.service`의 마지막 JSON 한 줄(summary)로 확인한다.

| 증상 (summary) | 원인 | 조치 |
|------|------|------|
| `rate_limited: true`, `deferred > 0` | Hermes의 LLM 공급자가 HTTP 429 반환 | 조치 불필요. 30s/90s 백오프 후에도 막히면 남은 게시물은 캐시에 기록하지 않고 다음 실행에서 재분석한다. 분석이 0건이면 exit 1. 자주 반복되면 `hermes fallback add`로 백업 공급자 추가 |
| `keyword_errors`에 `HTTP 403 ... UserByRestId` | X 세션 쿠키 만료 (`following` 소스만 실패, 키워드·계정 검색은 계속 동작) | 브라우저에서 x.com 쿠키(`auth_token`, `ct0`)를 내보낸 뒤 `xactions login --cookies-file <파일>` → `xactions doctor`로 "Session valid" 확인 후 파일 삭제 |
| `auth_error: true` | 세션이 완전히 무효 | 위와 동일 |
| `timed_out: true`, `skipped_sources_by_time > 0` | 실행 시간 예산(10분, `RUN_TIME_BUDGET_SEC`) 소진 | 조치 불필요. 남은 소스·게시물은 다음 실행에서 처리. 수동 실행 시 `--time-budget <초>`(0=무제한) |
| `failed > 0`, `JSONDecodeError` | Hermes가 두 번 연속 JSON이 아닌 답을 반환 | 게시물별 최대 3회(`MAX_FAILED_ATTEMPTS`)까지 다음 실행에서 자동 재시도 |

## 수집 규칙 (설문 조건)

- **중복 수집 금지**: 설문 URL을 정규화한 `survey_url_key`(Google Forms/Naver Form은 폼 ID, 추적 파라미터·스킴·`www` 무시, 단축 URL은 해제)가 같으면 저장하지 않는다. UNIQUE 인덱스로 이중 보장하며, 수동 수집(`/api/collect`)은 409를 반환한다. 기존 중복은 삭제하지 않고 `status='duplicate'`로 표시해 목록·통계에서 뺀다.
- **보상**: `has_reward`는 항상 1(있음) 또는 0(없음). 상세 내용은 `reward`.
- **로그인**: `requires_login` 1/0/NULL(미확인). 목록 API `?requires_login=true|false|unknown`.
- **SNS/유튜브**: `sns_platforms` 배열(`x`, `instagram`, `youtube`, `facebook`, `tiktok`, `threads`, `naver_blog`, `kakao`, `other`).

스키마 변경 후에는 `uv run python migrate_db.py --resolve-short-urls`를 실행한다 (비파괴·멱등, 단축 URL 해제는 네트워크 사용).

## Raspberry Pi 배포

`docker-compose.rpi.yml` 상단 주석을 따른다. 수집은 systemd timer 대신 사용자 crontab이 `docker compose run --rm -T collector`를 00·06·12·18시에 실행한다.
