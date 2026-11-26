# Survey Collector

X 설문조사 게시물을 수집·분석하고, Pickle Agent용 작업 지시문을 생성하며
참여 상태를 관리하는 설문조사 관리 플랫폼.

- Frontend: React 19 + TypeScript(strict) + Vite 8 + Tailwind 4 · Zustand · Axios · TanStack Query
- Backend: FastAPI (Python 3.11, stdlib sqlite3)
- Package manager: **pnpm** (고정: `packageManager` 필드)

## 실행

```bash
# 백엔드 (FastAPI) — 가상환경 명령은 pnpm과 무관
.venv/bin/python -m pytest tests/ -q          # 백엔드 테스트 (임시 DB 사용)
.venv/bin/uvicorn main:app --port 8000        # http://localhost:8000

# 프론트엔드
cd frontend
pnpm install --frozen-lockfile   # 배포/검증용 (lockfile 그대로 설치)
pnpm dev                         # 개발 서버 (/api → localhost:8000 프록시)
pnpm build                       # tsc --noEmit(strict) + vite build → dist/
pnpm preview                     # 빌드 결과 미리보기
```

## 패키지 관리

```bash
pnpm add <package>          # 런타임 의존성 추가
pnpm add -D <package>       # 개발 의존성 추가
pnpm remove <package>       # 의존성 제거
pnpm up                     # 의존성 갱신 (lockfile 갱신됨 — 신중히)
```

- lockfile은 `pnpm-lock.yaml` 단 하나만 관리한다 (npm lockfile은 제거됨).
- `packageManager` 필드로 pnpm 버전이 고정되어 있다. 버전이 다른 pnpm으로
  실행하면 pnpm이 자체적으로 고정 버전을 내려받아 사용한다
  (`manage-package-manager-versions`, 기본값).
- `frontend/pnpm-workspace.yaml`에는 공급망 정책 예외(`minimumReleaseAgeExclude`)만
  담겨 있다. 새 의존성이 "too new"로 차단되면 이 목록에 추가한다.
- 배포 서버 설치: `npm install -g pnpm@<packageManager 버전>` (Node 버전은 유지).
  설치·빌드는 항상 `pnpm install --frozen-lockfile` → `pnpm build`.
