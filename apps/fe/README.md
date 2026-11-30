# @survey-collector/fe

React 19 + TypeScript(strict) + Vite 8 + Tailwind 4 · Zustand · Axios · TanStack Query

디자인 기준: [`DESIGN.md`](./DESIGN.md) · 진단/수정 계획: [`docs/design-audit.md`](./docs/design-audit.md)

## 명령

```bash
pnpm dev        # 개발 서버 (/api, /static → localhost:8000 프록시)
pnpm build      # tsc --noEmit(strict) + vite build → dist/
pnpm preview    # 빌드 결과 미리보기
```

루트에서 `pnpm dev:fe` / `pnpm nx run @survey-collector/fe:build`도 가능.

## 패키지 관리

```bash
pnpm add <package>          # 런타임 의존성 추가 (apps/fe에서 실행)
pnpm add -D <package>       # 개발 의존성 추가
pnpm remove <package>
```

- lockfile은 루트 `pnpm-lock.yaml` 하나뿐이다 (workspace 공용).
- pnpm 버전은 루트 `package.json`의 `packageManager`로 고정된다.
- 새 의존성이 "too new"로 차단되면 루트 `pnpm-workspace.yaml`의
  `minimumReleaseAgeExclude`에 추가한다.
