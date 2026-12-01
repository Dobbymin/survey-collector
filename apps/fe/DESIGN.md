# Survey Collector Frontend Design System

## 1. Design References & Direction

- **Primary Style**: High-Density Operational Inbox (Linear + Vercel + Stripe)
- **Linear (고밀도 인박스)**: 여백 낭비를 줄인 콤팩트한 리스트/테이블 행으로 첫 화면(above the fold)에 10개 이상의 설문 항목을 동시에 노출한다. `1px` 헤어라인 보더로 정보 계층을 구분한다.
- **Vercel (무채색 고대비)**: `#ffffff`, `#fafafa`, `#0a0a0a`, `#171717` 및 중립 Zinc 스케일 중심의 무채색 팔레트를 사용한다. 강조 색상은 상태 구분과 핵심 액션에만 절제하여 사용하고, 각진 지오메트리(`rounded-md` / `6px`)를 유지한다.
- **Stripe (명확한 테이블·상태 배지)**: 모든 날짜·ID·카운트에 `font-variant-numeric: tabular-nums`를 적용하고, 클릭 가능한 버튼과 비대화형 상태 배지를 시각적으로 완전히 분리한다.

---

## 2. Hallmark (`Nutlope/hallmark`) 핵심 품질 기준

`Nutlope/hallmark`의 anti-AI-slop 및 구조적 품질 게이트 기준을 본 프로젝트에 적용한다.

### 2.1 Floor (타협 불가 기본 규칙)
- **Tokenized Styling**: 모든 색상, 표면 계층, 보더, Z-index 토큰을 `src/index.css`의 `:root` / Tailwind v4 `@theme`에 선언하고 컴포넌트 내 임의 매직 값 남발을 금지한다.
- **Contrast & Accessibility**: WCAG AA 이상 대비를 보장하며, 모든 대화형 요소에 명확한 `focus-visible` 링과 `@media (prefers-reduced-motion: reduce)` 대응을 포함한다.
- **Anti-Slop Bans**: 장식성 그라데이션, 카드 중첩(card-in-card), 의미 없는 상단 아이브로우 라벨, 마케팅성 문구·허구 메트릭을 금지한다.

### 2.2 Built From the Job (기능 중심 매크로구조)
- 본 앱의 핵심 작업은 **설문 수집·필터링·외부 설문 열기·URL 복사·참여 완료 처리**다.
- `/#/surveys`는 홍보용 큰 카드 그리드(`p-5` 카드)가 아니라 운영 인박스/테이블 행 구조로 설계한다.

### 2.3 Coherence & No Silent Drops
- 대시보드(`/`), 설문 목록(`/surveys`), 설문 상세(`/surveys/:id`), 수집 모달(`CollectModal`)이 단일 무채색 표면 체계를 공유한다.
- 리디자인 시 기존 기능과 라우트(`/`, `/surveys`, `/surveys/:id`), `SafeLink` (`http/https` 검증 및 `noopener noreferrer`), `SurveyFilters` (`search`, `progressFilter`, `statusFilter`, `sort`), `CollectModal`, 설문 삭제, 참여 상태 변경 뮤테이션을 절대 누락하지 않는다.

### 2.4 Multi-Viewport Verification Gates
- 정적 검증(`tsc --noEmit && vite build`)과 렌더링 검증(Desktop `1440px`, Tablet `768px`, Mobile `375px`)에서 요소 겹침 0건, 가로 오버플로우 0건, 키보드 포커스 가시성을 확인한다.

---

## 3. Layout Architecture: Strict `100dvh` App Shell

### 3.1 현재 레이아웃 결함 원인 (Read-Only 분석)
1. **문서 단위 스크롤로 인한 헤더·사이드바 비고정 (`src/components/Layout.tsx:15`)**
   - 최상위 컨테이너가 `flex min-h-screen`을 사용하고 `h-dvh overflow-hidden`이 없어, 설문 목록이 길어지면 `body` 전체가 스크롤되면서 `<aside>`와 `<header>`가 화면 위로 함께 밀려 올라간다.
2. **우측 컬럼 Flex 스크롤 체인 단절 (`src/components/Layout.tsx:42,58`)**
   - 우측 래퍼(`<div className="min-w-0 flex-1">`)에 `flex flex-col min-h-0 overflow-hidden`이 없고, `<main className="mx-auto max-w-5xl p-4">`에도 `flex-1 min-h-0 overflow-y-auto`가 없다. 이로 인해 `<main>` 내부만 독립 스크롤되는 App Shell이 형성되지 않는다.
3. **모바일 반응형 드로어 부재로 인한 본문 압박/클리핑 (`src/components/Layout.tsx:16-41`, `src/stores/uiStore.ts:22`)**
   - `sidebarOpen` 초기값이 모든 뷰포트에서 `true`이며 `<aside>`가 항상 인라인 `w-56 shrink-0`(`224px`)로 렌더링된다.
   - 좁은 화면(예: `375px` 모바일)에서 사이드바가 `224px`를 점유하면 우측 `<main>` 가용 폭이 `151px` 이하로 줄어 `SurveyFilters`의 `min-w-56`(`224px`) 검색창 등이 가로로 넘치거나 잘린다.
4. **헤더 높이·수축 방지·Z-Index 계층 누락 (`src/components/Layout.tsx:43`)**
   - `<header>`가 고정 높이(`h-14` / `56px`), `shrink-0`, `z-index` 없이 `py-3` 패딩에만 의존한다.
5. **뷰포트 잠금 규칙 부재 (`src/index.css:1`)**
   - `@import "tailwindcss";`만 존재하며 `html, body, #root`의 `height: 100%; overflow: hidden;` 잠금과 스크롤 격리 기반이 없다.

### 3.2 목표 App Shell 구조 계약
- **Root Document (`src/index.css`)**:
  - `html, body, #root { height: 100%; overflow: hidden; }`
- **Shell Container**:
  - `flex h-dvh w-full overflow-hidden bg-[var(--surface-canvas)] text-[var(--text-primary)]`
- **Fixed Left Sidebar (`<aside>`)**:
  - Desktop (`>= 768px`, `md:`): `w-60 shrink-0` (`240px`), `h-full flex flex-col overflow-y-auto border-r border-[var(--border-subtle)] bg-[var(--surface-sidebar)]`.
  - Mobile (`< 768px`): 인라인 배치 금지. 오버레이 드로어(`fixed inset-y-0 left-0 z-40 w-60`) + 백드롭(`fixed inset-0 z-30 bg-black/40`)으로 렌더링하여 `<main>` 폭을 절대 침범하지 않는다.
- **Right Column**:
  - `flex min-w-0 flex-1 flex-col min-h-0 overflow-hidden`
- **Fixed Top Header (`<header>`)**:
  - `h-14 shrink-0 z-20 flex items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--surface-primary)] px-4` (`56px` 고정).
- **Independent Main Scroll Container (`<main>`)**:
  - `flex-1 min-h-0 overflow-y-auto` — 페이지 콘텐츠의 **유일한** 세로 스크롤 컨테이너. 내부 컨테이너는 `mx-auto w-full max-w-6xl px-4 py-4 md:px-6`.
- **Z-Index Scale**:
  - Header: `z-20`
  - Mobile Sidebar Backdrop: `z-30`
  - Mobile Sidebar Drawer: `z-40`
  - Modal (`CollectModal`): `z-50`

---

## 4. Design Tokens & Visual Separation Rules

### 4.1 CSS Custom Properties (`src/index.css`)
```css
:root {
  --surface-canvas: #fafafa;
  --surface-primary: #ffffff;
  --surface-sidebar: #f4f4f5;
  --surface-hover: #f4f4f5;

  --text-primary: #0a0a0a;
  --text-secondary: #52525b;
  --text-muted: #71717a;

  --border-subtle: #e4e4e7;
  --border-strong: #d4d4d8;

  --action-primary-bg: #111111;
  --action-primary-hover: #27272a;
  --action-primary-text: #ffffff;
}
```

### 4.2 버튼(Interactive Controls) vs. 배지(Static Badges) 시각적 분리
- **클릭 가능한 버튼 / 액션 링크 (`<button>`, `<a>`)**:
  - 명확한 경계선(`border border-[var(--border-strong)]`), 배경 대비(`bg-white` 또는 `bg-[var(--action-primary-bg)] text-white`), `rounded-md`, 미세 그림자(`shadow-xs`), `cursor-pointer`, 명확한 `:hover` 및 `focus-visible:ring-2 focus-visible:ring-zinc-900`을 가진다.
- **비대화형 상태 배지 (`ProgressBadge`, `StatusBadge`)**:
  - 그림자 없음, 버튼형 두꺼운 테두리 없음, 옅은 틴트 배경 + 고대비 텍스트만 사용하는 컴팩트 필/태그(`rounded px-2 py-0.5 text-[11px] font-medium select-none`).
  - `OPEN`(진행중): `bg-blue-50 text-blue-700`
  - `CLOSED`(마감): `bg-zinc-100 text-zinc-500`
  - `UNKNOWN`(마감 미정): `bg-amber-50 text-amber-700`
  - `COMPLETED`(참여 완료): `bg-emerald-50 text-emerald-700`
  - `NOT_STARTED` 등 미참여 계열: `bg-zinc-100 text-zinc-600`

---

## 5. AI-Agent-Friendly UI Contract (브라우저 자동화 에이전트 규칙)

1. **No Hover-Only Controls (호버 숨김 버튼 금지)**
   - 목록 행의 액션(`설문 열기`, `완료 처리`)과 상세 화면의 액션(`설문 참여하기`, `원본 게시물`, `링크 복사`, `삭제`)은 DOM과 화면에 **항상** 렌더링·노출되어야 한다. `opacity-0 group-hover:opacity-100`, `hidden group-hover:flex` 사용을 금지한다.
2. **Semantic & Machine-Readable Markup**
   - 페이지 이동 및 외부 URL은 실제 `href`가 포함된 네이티브 `<a href="...">` (`Link`, `SafeLink`)를 사용한다. `SafeLink`는 `aria-label` 및 표준 anchor 속성을 전달할 수 있어야 한다.
   - 모든 상태 변경·복사·삭제 액션은 네이티브 `<button type="button">`을 사용한다 (`<div onClick>` 금지).
3. **Mandatory `data-*` Attributes on Every Survey Item Container**
   - `/#/surveys`의 각 설문 행 컨테이너는 다음 속성을 반드시 포함한다:
     - `data-survey-id={String(survey.id)}`
     - `data-status={survey.participation_status}`
     - `data-progress={getProgressStatus(survey.deadline_sort)}`
     - `data-deadline={survey.deadline_sort ?? ''}`
     - `data-reward={survey.reward ?? ''}`
4. **Unique & Descriptive `aria-label` on Repeated Row Controls**
   - 반복 렌더링되는 행 내 모든 버튼/링크는 설문 제목을 포함한 `aria-label`을 가진다:
     - `aria-label="설문 상세 보기: {title}"`
     - `aria-label="설문 열기: {title}"`
     - `aria-label="참여 완료로 표시: {title}"` / `aria-label="미참여로 변경: {title}"`
5. **Explicit Absolute Dates & `tabular-nums`**
   - 상대 시간(`D-1`, `D-Day`) 단독 표기를 금지한다. 마감은 `<time dateTime="YYYY-MM-DD">`의 절대 날짜를 함께 표기하고 `tabular-nums`를 적용한다. 날짜를 알 수 없으면 `마감 미정`(원문 표기가 있으면 함께)으로 표시한다.
6. **Reward-First Row Anatomy (`/#/surveys`)**
   - `1px` 보더로 구분한 고밀도 행. 큰 카드 그리드를 쓰지 않는다.
   - 가장 크게: 보상 내용 (`보상 없음` / `보상 있음 (내용 미기재)`). 보조 줄: 제목(`Link`) · 출처 · 조건.
   - 오른쪽: 마감(남은 일수 + 날짜). 오늘·내일 마감만 빨간색.
   - 조건은 필요 여부가 확인된 것(필요·불필요)만 중립 배지로 표시한다. 미확인 안내는 행마다 반복하지 않고 목록 상단에 1회 둔다. 참여 완료 행에만 상태 배지를 둔다.
   - 진행 상태 필터는 서버에서 적용하고, 100건이 넘으면 `더 보기`로 이어서 불러온다. 마감일순은 마감 전 → 마감 미정 → 마감 순이다.
   - 설명·수집일·링크 복사·원본·삭제는 상세 화면에 둔다.
   - `lg` 미만에서는 액션을 아랫줄로 내리고 보상을 두 줄까지 보여 준다.
   - 목록 기본값: 참여 상태 `미참여`, 진행 상태 `마감 제외`(마감 미정 포함), 정렬 `마감일순`.

---

## 6. Verification Checklist

1. **정적 타입 및 번들 검증**: `pnpm build` (`tsc --noEmit && vite build`) 에러 0건.
2. **App Shell 스크롤 격리 검증**: 설문 항목 다수 렌더링 시 `<header>`(`56px`)와 `<aside>`(`240px` 데스크톱)가 뷰포트에 고정되고 `<main>` 내부만 세로 스크롤되며, 모바일(`375px`)에서 사이드바가 본문을 가리지 않는지 확인.
3. **AI 에이전트 DOM 계약 검증**: 모든 설문 행에 `data-survey-id`, `data-status`, `data-deadline`, `data-reward`, 실제 `<a>`/`<button>`, 제목을 포함한 `aria-label`, 마감일 `<time>`, 상시 노출 액션 버튼이 존재하는지 확인.
