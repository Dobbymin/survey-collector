# Survey Collector

딸깍과 X에서 설문조사를 수집하고, Pickle Agent용 작업 지시문을 생성하며
브라우저별 참여 기록을 관리하는 공개 설문 목록입니다.

## 서비스 소개

X에 올라오는 설문 모집 글은 여러 게시물에 흩어져 있고 마감일과 참여 조건도 글마다 다르게
적혀 있다. Survey Collector는 이런 글을 모아 Hermes Agent로 분석한 뒤 한 목록에서 보여 준다.
설문 응답은 대신 작성하지 않는다. 참여는 사용자나 AI Agent가 직접 한다.

### 주요 기능

- **자동 수집**: 매일 0시, 6시, 12시, 18시에 딸깍의 공개 설문을 확인한 뒤 X에서 키워드로 검색하고, 남은 시간에 지정 계정과
  수집 계정의 팔로잉을 훑는다.
  작성한 지 14일이 넘은 게시물은 건너뛴다. 1회 실행의 시간 예산은 10분이며 시간이 부족해
  분석하지 못한 게시물은 이후 실행에서 다시 수집되면 분석한다.
- **운영자 수동 수집**: 인증 후 화면에 게시물 URL과 본문을 붙여넣으면 AI가 설문인지 판별해 저장한다.
- **중복 방지**: 설문 URL을 정규화해 비교하므로 다른 게시물이 같은 설문을 소개해도 한 번만
  저장한다.
- **참여 조건 표시**: 마감일, 참여 대상, 보상 유무와 내용, 로그인 필요 여부, 필요한
  SNS·유튜브 활동, 개인정보 요구 여부를 보여 준다. 딸깍의 공개 정보와 AI가 X 게시물에서 추출한 값을 사용하므로
  참여하기 전에 설문 원문을 확인한다.
- **참여 관리**: 진행 상태와 참여 상태로 목록을 거르고 마감일순으로 정렬한다. 제출을 마친
  설문은 현재 브라우저에 '참여 완료'로 기록한다.
- **운영자 작업 지시문**: 인증 후 설문마다 Pickle Agent에 전달할 지시문을 생성하고 복사할 수 있다.
- **AI Agent 안내**: 접속한 AI Agent가 따를 절차와 규칙을 첫 화면과
  `GET /api/agent-instructions`로 제공한다. 첫 화면의 고정 요청문은 `apps/be/agent_requests.json`을 서버와 공유하여 빌드에 포함하고 브라우저가 API를 호출하지 않는다. `/agent.md`는 현재 설문을 조회하는 동적 문서이고 `/event.json`은 같은 공개 목록을 JSON으로 제공한다. 직접 응모를 요청한 범위 내에서는 별도 제출 확인 없이 진행한다. 이미 알려준 정보는 같은 응모 세션에서 재사용하고, 부족한 정보는 모아 질문하며 답변 대기 중 다른 설문을 진행한다. 일반적인 주관식 의견은 구체적인 이유와 제안을 자연스러운 한국어로 작성하며 실제 경험이나 사실은 지어내지 않는다.

### 구성

| 구성 요소 | 역할 |
|------|------|
| 웹 화면 (`apps/fe`) | 설문 목록·상세, 운영자 수동 수집, 브라우저별 참여 기록 |
| API 서버 (`apps/be/main.py`) | 설문 조회·삭제, 수동 수집, 지시문 생성, 통계. 데이터는 SQLite에 저장 |
| 자동 수집기 (`apps/be/collect_x.py`) | 딸깍 설문 조회, X 게시물 AI 분석, 중복 확인 후 저장 |

### 운영 개요

단일 서버에서 systemd로 운영한다. API 서버는 `127.0.0.1:8000`에서 동작하고 수집기는 timer가
실행한다(최대 5분의 무작위 지연). 외부에는 nginx의 HTTPS로
공개한다. 설문 조회와 안내는 공개하고, 운영자 API에는 HTTP Basic 인증을 적용한다.

수집기를 실행하려면 Hermes CLI, X 로그인 세션, 서버의 `/root/xactions-tooling`이 필요하다.
`collect_x.py`와 `x_search.mjs`에는 서버 절대 경로가 지정되어 있어 다른 환경에서는 수정해야 한다.
장애 대응은 [`apps/be/README.md`](./apps/be/README.md#운영-트러블슈팅)를 참고한다.

## 개발

Nx + pnpm workspace 모노레포.

```
apps/
├── fe/   React 19 + TypeScript(strict) + Vite 8 + Tailwind 4   → apps/fe/README.md
└── be/   FastAPI (Python 3.11, uv, stdlib sqlite3)               → apps/be/README.md
deploy/systemd/   운영 서버 systemd unit (API 서버, X 수집 timer)
```

## 사전 준비

- Node 26 + pnpm (버전은 루트 `package.json`의 `packageManager`로 고정)
- [uv](https://docs.astral.sh/uv/) (Python 3.11)

```bash
pnpm install --frozen-lockfile        # JS 의존성 + Nx
(cd apps/be && uv sync --frozen)      # Python 의존성 → apps/be/.venv
```

## 명령 (루트에서)

```bash
pnpm dev            # fe(vite) + be(uvicorn --reload) 동시 실행
pnpm dev:fe         # http://localhost:5173 (/api → localhost:8000 프록시)
pnpm dev:be         # http://localhost:8000
pnpm test           # 모든 프로젝트 test (be: pytest, 임시 DB 사용)
pnpm build          # 모든 프로젝트 build (fe: tsc --noEmit + vite build)
pnpm affected       # 변경된 프로젝트만 test + build (CI와 동일)

pnpm nx run @survey-collector/be:collect:x   # X 수집 1회 실행
pnpm nx show projects                        # 프로젝트 목록
```

## 운영 배포

FastAPI가 API와 함께 `apps/fe/dist`(빌드 결과)를 서빙한다.

```bash
git pull
pnpm install --frozen-lockfile && pnpm nx run @survey-collector/fe:build
(cd apps/be && uv sync --frozen --no-dev)
sudo systemctl restart survey-collector
```

systemd unit 원본은 `deploy/systemd/`에 있다. 변경 시 `/etc/systemd/system/`에 복사 후
`systemctl daemon-reload`.

런타임 데이터(SQLite DB, 백업, X 캐시/원본)는 `apps/be/data/`에 있으며 git에서 제외된다.

### nginx 설정

설정 예시는 `deploy/nginx/survey-collector.conf.example`에 있다. 공개 목록, 상세, 통계, `/agent.md`는 인증 없이 읽을 수 있다.
기존 참여 상태 변경 API는 종료했으며 기록은 현재 브라우저의 localStorage에만 보관된다.
브라우저 데이터를 삭제하거나 다른 기기·Agent 프로필을 쓰면 공유되지 않는다. 기존 DB의 개인 기록은 운영자에게만 보인다.

운영자 화면은 `/admin`, 기존 해시 주소도 새 경로로 이동한다. 실제 인증·수집·삭제·지시문 경로는 `/api/admin/*`다. 서버의 환경에 ASCII 아이디와 충분히 긴 비밀번호를 `SURVEY_ADMIN_USERNAME`, `SURVEY_ADMIN_PASSWORD` 이름으로 주입한다. 값이 없으면 관리자 요청은 잠긴다. 운영자 인증은 HTTPS에서만 사용한다. nginx는 Authorization을 그대로 전달하며, 교차 출처 쓰기 요청을 차단한다. Docker 백엔드 포트는 호스트에 공개하지 않고 프런트 nginx를 통해 접근한다. systemd 백엔드는 loopback으로 바인딩한다.

배포 전에 기존 SQLite 온라인 백업을 만들고 별도 파일에 복원하여 integrity_check 및 주요 건수·기록을 확인한다. 이미지와 백업을 보관하며, 이전 공개 쓰기 API를 노출하는 버전으로 복구할 경우 외부 접근을 먼저 닫는다. 기존 cron/timer와 수집 마운트는 유지한다. 배포 후 비인증 조회, 운영자 인증 실패/성공, 다음 수집 결과의 목록·문서 반영을 확인한다. 실제 운영 인증값은 커밋하지 않는다.

```bash
nginx -t && systemctl reload nginx
```
