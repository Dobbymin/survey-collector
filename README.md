# Survey Collector

X 설문조사 게시물을 수집·분석하고, Pickle Agent용 작업 지시문을 생성하며
참여 상태를 관리하는 설문조사 관리 플랫폼.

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
