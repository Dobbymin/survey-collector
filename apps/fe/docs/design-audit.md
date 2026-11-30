# DESIGN.md — Survey Collector UI 디자인 규격

레퍼런스 방향: **Linear**(고밀도 인박스) + **Vercel**(무채색 고대비) + **Stripe**(명확한 테이블·상태 배지)
품질 기준 출처: [Nutlope/hallmark](https://github.com/Nutlope/hallmark) v2.0.0 (Floor — 무조건 준수층)

이 문서는 UI 수정 시의 유일한 디자인 기준이다. 여기와 충돌하는 관행 코드는 이 문서가 이긴다.

---

## 1. 현재 상태 진단 (2026-11-27, 읽기 전용 분석)

파일 근거는 `frontend/src/` 기준.

### 1.1 레이아웃 원인 — "헤더/사이드바가 고정되지 않는다"

현재 구조 (`components/Layout.tsx:15-61`):

```
<div class="flex min-h-screen">            ← 문서 흐름 그대로
  <aside class="w-56 shrink-0">            ← {sidebarOpen && ...} 조건부 렌더
  <div class="min-w-0 flex-1">
    <header class="... px-4 py-3">         ← 일반 흐름, sticky/fixed 없음
    <main class="mx-auto max-w-5xl p-4">   ← 문서 흐름에 속한 콘텐츠
```

| # | 원인 | 근거 |
|---|------|------|
| A1 | **단일 문서 스크롤** — 루트 div가 `min-h-screen`(100vh)일 뿐 viewport에 고정돼 있지 않다. 스크롤 컨테이너는 body이고, main 콘텐츠가 길어지면 헤더·사이드바까지 통째로 스크롤된다. | `Layout.tsx:15,58` |
| A2 | **헤더 non-sticky** — `<header>`에 sticky/fixed 없음. 스크롤하면 "설문 수집" 버튼과 사이드바 토글이 사라진다. | `Layout.tsx:43` |
| A3 | **독립 스크롤 컨테이너 부재** — `<main>`에 `overflow-y` 없음. flex로 독립 스크롤을 만들려면 루트 고정 높이 + `overflow-hidden` + 헤더 `shrink-0` + 본문 래퍼 `min-h-0` + main `overflow-y-auto`가 모두 필요한데 전무하다 (`min-w-0`만 존재). | `Layout.tsx:42,58` |
| A4 | **`min-h-screen` = 100vh 모바일 문제** — 동적 툴바(iOS Safari/Android Chrome)에서 100vh > 가시 영역이라 페이지 하단(마지막 카드, 모달 하단 버튼)이 브라우저 UI 뒤로 숨는다. | `Layout.tsx:15` |

### 1.2 겹침/밀림 원인 — "본문을 가린다"

| # | 원인 | 근거 |
|---|------|------|
| B1 | **사이드바 조건부 렌더 + flex 참여** — 토글 시 aside가 flex row에서 사라지며 콘텐츠 열 폭 전체가 재계산(헤더·본문 폭 점프). | `Layout.tsx:16,23` |
| B2 | **html/body overflow 규칙 부재** — `index.css`는 `@import "tailwindcss"` 한 줄뿐. `overflow-x: clip`이 없어 long token/URL 텍스트가 가로 오버플로를 만들 수 있다. | `index.css:1` |
| B3 | **flex item `min-width:auto` 기본값** — 카드 제목 `<Link>`가 `min-w-0`/`overflow-wrap` 없이 flex item이라 긴 제목이 배지 라인을 밀어낸다. | `SurveyCard.tsx:17-27` |
| B4 | **배지 2개 `shrink-0` 무조건 자리 차지** — 좁은 폭에서 제목 영역 압박. | `SurveyCard.tsx:24-27` |
| B5 | **모달 배경 스크롤 미잠금** — `fixed inset-0 z-50` 뒤에서 body 스크롤이 그대로 굴러가고, ESC/포커스 트랩 없음. 앱 내 유일한 fixed/z 요소. | `CollectModal.tsx:38-43` |

### 1.3 에이전트 친화성 현재 상태

| # | 상태 | 근거 |
|---|------|------|
| C1 | `data-survey-id` / `data-status` / `data-deadline` 속성 **전무**. | `SurveyCard.tsx` 전체 |
| C2 | 절대 날짜 미표기 — `deadline`은 수집 원문 free text("2026년 11월 30일", "11/30까지" 등). 기계 파싱 가능한 `deadline_sort`(YYYY-MM-DD)는 데이터로 존재하나 화면에 안 씀. `collected_at`은 ISO datetime raw 출력. | `SurveyCard.tsx:32-34`, `SurveyDetailPage.tsx:51-55` |
| C3 | 고유 aria-label 부족 — 사이드바 토글·필터 select에만 있고, 카드 제목 링크/참여·삭제 버튼/배지에 없음. | `SurveyCard.tsx:18-55` |
| C4 | `focus:outline-none` + border 색만으로 포커스 대체 — 버튼/링크에는 focus-visible 스타일 자체가 없음 (Hallmark Floor #6 위반). | `SurveyFilters.tsx:21`, `SurveyCard.tsx` |
| C5 | 배지-버튼 시각 동질 — 둘 다 rounded + 배경색 pill/box라 테두리만 봐선 구분 어려움. 참여 상태 6종(NOT_STARTED/IN_PROGRESS/COMPLETED/INELIGIBLE/EXPIRED/FAILED)을 2종(완료/미참여)으로 뭉개서 표시. | `StatusBadge.tsx:25-35`, `types/api.ts:34-41` |
| C6 | 중점 연결 메타("마감일: X · 수집일: Y")와 링크 텍스트에 붙은 화살표("설문 목록 보기 →") — Floor #10 위반. | `SurveyCard.tsx:33`, `DashboardPage.tsx:31` |
| C7 | 사이드바 토글이 유니코드 `☰` 글리프. | `Layout.tsx:49` |

긍정 요소(유지): 삭제 버튼이 항상 보임(호버 숨김 없음), `SafeLink`가 실제 `<a>` 시맨틱 유지, 필터 select에 aria-label 존재, `max-w-5xl mx-auto` 컨테이너 cap.

---

## 2. 레이아웃 규격 — 100dvh App Shell

### 2.1 목표 구조

```
html, body            overflow-x: clip (hidden·100vw 금지)
#root                 height: 100dvh
.app-shell            display: flex; height: 100dvh; overflow: hidden
├─ aside (사이드바)    width: 14rem (h-dvh 부모 안에서 100%); overflow-y: auto
│                      닫힘: 마운트 유지 + w-0 overflow-hidden (애니메이션 금지 — width 애니메이션은 Hallmark 금지 항목)
└─ .content            flex: 1; min-width: 0; display: flex; flex-direction: column; min-height: 0
   ├─ header           flex-shrink: 0  ← 행 1, 항상 보임
   └─ main 래퍼         flex: 1; min-height: 0; overflow-y: auto  ← 유일한 세로 스크롤 컨테이너
      └─ <main>        mx-auto max-w-5xl p-4 (컨테이너 cap 유지)
```

핵심 규칙:

1. **스크롤 주인은 `<main>` 래퍼 하나뿐**이다. body는 절대 스크롤하지 않는다(콘텐츠가 셸 높이를 넘어도).
2. 높이는 **100dvh**만 사용. `min-h-screen`(100vh), `h-screen` 신규 사용 금지.
3. 요소 겹침은 **fixed 포지셔닝으로 해결하지 않는다** — 셸 grid/flex가 배치를 전담. fixed는 모달·토스트(의도적 overlay)에만 허용.
4. 모바일(< md): 사이드바 기본 닫힘 + 열면 `fixed inset-y-0 left-0` off-canvas + 반투명 배경 (이 경우에만 overlay 겹침 허용, backdrop 클릭으로 닫힘).
5. 텍스트 컨테이너: flex/grid item에는 `min-w-0` + `overflow-wrap: break-word` (Floor #5).

### 2.2 모달 규격

- 열려 있는 동안 배경 스크롤 잠금(body/main에 `overflow: hidden` 토글 또는 `overscroll-behavior: contain`).
- ESC 닫기 + backdrop 클릭 닫기 + 열림 시 첫 입력으로 포커스 이동.
- `role="dialog" aria-modal="true"` 유지.

---

## 3. 토큰 시스템 (Tailwind 4 `@theme`)

`index.css`의 `@theme` 블록에 선언하고, 컴포넌트는 유틸리티로 토큰만 참조한다 (Floor #1 — 컴포넌트에 리터럴 색/폰트 금지).

| 토큰 그룹 | 내용 |
|---|---|
| 채도축 (Vercel) | surface/bg/border/text의 무채색 스텝 — 현재 slate 계열 유지하되 토큰화 |
| 브랜드 (primary) | 현재 orange-600 계열을 `--color-primary*`로 |
| 상태 배지 6종 | NOT_STARTED·IN_PROGRESS·COMPLETED·INELIGIBLE·EXPIRED·FAILED 각 bg/text 쌍 (Stripe 스타일: 저채도 배경 + 고채도 텍스트, 장식 점 없음) |
| 진행 배지 3종 | OPEN(진행중)·CLOSED(마감)·UNKNOWN(마감 미정) |
| 폰트 | 시스템 UI 스택 단일 선언 |

배지-버튼 시각 분리 규칙(Stripe):

- **배지**: 비인터랙티브 `<span>`, pill(rounded-full), 저채도 bg+진한 fg, 클릭 불가, hover 없음.
- **버튼**: solid primary / neutral outline 2종만, rounded-lg, 전 상태(:hover/:focus-visible/:disabled) 명시.
- 배지에 쓰는 색을 버튼에 재사용 금지(그 반대도).

---

## 4. AI 에이전트(브라우저 자동화) 친화 규칙

브라우저 에이전트가 접근성 트리/DOM만으로 이 앱을 조작할 수 있어야 한다.

1. **호버 숨김 버튼 금지** — 모든 액션은 평시 렌더. hover로만 나타나는 컨트롤 금지(현재의 항상 표시 삭제 버튼 패턴을 표준으로 채택).
2. **시맨틱 마크업** — 이동은 `<a>`(react-router Link/SafeLink), 액션은 `<button type="button|submit">`. div/span onClick 금지.
3. **data 속성 (목록 카드·상세에 필수)**
   - `data-survey-id={survey.id}`
   - `data-status={participation_status}` (영문 enum 값 그대로)
   - `data-deadline={deadline_sort ?? 'unknown'}` (YYYY-MM-DD 또는 `unknown`)
   - 부여 대상: 카드 `<article>`, 그리고 카드 내 각 액션 요소(에이전트가 스코프 없이 버튼을 찾을 수 있도록 `aria-label`에도 id 포함).
4. **고유 aria-label** — 같은 문구 반복 금지. 패턴: `aria-label="설문 {id} 참여하기"`, `"설문 {id} 삭제"`, `"설문 {id} 원본 게시물"`. 제목 링크: `aria-label="설문 {id} 상세 보기"`.
5. **절대 날짜 표기** — 화면 표시와 data 속성 모두 상대 표기("3일 남음") 금지. 표시는 `deadline_sort` 기반 `YYYY-MM-DD`(미정은 "마감 미정"), 수집/수정 시각은 `YYYY-MM-DD HH:mm`. 원문 free-text `deadline`은 표기 소스로 쓰지 않는다.
6. **명확한 시각적 분리** — 위 §3 배지/버튼 규칙. 에이전트와 인간 모두 "클릭 가능한 것(버튼)"과 "상태 표시(배지)"를 모양만 보고 구분 가능해야 한다.
7. **상태 배지 6종 구분 표시** — `STATUS_LABELS`의 '미참여' 뭉개기를 해체하고 6종 각각 라벨+색 부여. (정의만 있고 미사용이므로 `types/api.ts` 라벨 교체 영향도는 StatusBadge가 유일.)

---

## 5. Hallmark 품질 기준 (Floor 채택)

출처: Nutlope/hallmark — Floor는 예외 없는 하한, 위반 UI는 배포 불가. 앱(대시보드) 컨텍스트로 치환한 목록:

| # | 규칙 | 이 프로젝트 적용 |
|---|------|------------------|
| F1 | 색·폰트는 `:root`/`@theme` 토큰 경유 | §3. Tailwind 유틸리티도 토큰 변형만 사용 |
| F2 | `transition: all` 금지, width/height/top/left 애니메이션 금지 | 사이드바 접힘 애니메이션 없음, transform/opacity만 허용 |
| F4 | `html, body { overflow-x: clip }` — `hidden`, `100vw` 금지 | §2.1. 셸이 가로 오버플로의 근원을 차단 |
| F5 | 그리드 트랙 `minmax(0,1fr)`, 텍스트 컨테이너 `overflow-wrap: break-word; min-width: 0` | B3 해소 — 카드 제목에 적용 |
| F6 | 모든 인터랙티브 요소 `:focus-visible` 즉시 표시 | C4 해소 — 전역 focus 스타일 1종, `outline-none` 단독 사용 금지 |
| F7 | 모든 애니메이션 `prefers-reduced-motion: reduce` 폴백 | 신규 애니메이션 도입 시에만 적용 |
| F8 | 발명된 지표·추천사·로고 금지 | 통계 카드는 `/api/stats` 실측만 표시 |
| F9 | eyebrow·트래킹 대문자·small-caps 라벨 금지 | 라벨은 본문 서체보다 한 단계 작게, 문장형 |
| F10 | 중점 연결 메타("A · B"), 링크에 붙은 화살표, 장식 상태 점 금지 | C6 해소 — 메타는 dl/별도 줄, 화살표 제거 |
| F11 | 그라디언트, card-in-card, 이모지 아이콘 금지 | C7 해소 — `☰`를 실제 SVG 아이콘으로 교체 |
| F14 | 컨테이너 cap + 중앙 — 1920에서 gutter만 커진다 | `max-w-5xl mx-auto` 유지 |

마케팅 페이지 전용 항목(F3 이탤릭 단어, F12 히어로, F13 80단어, F15 CSS 스탬프, F16 sloplint)은 이 앱에는 비적용 — 데이터 밀도(Linear 스타일)가 우선한다.

---

## 6. 수정 계획 (승인 대기 — 아직 코드 미수정)

### Phase A — App Shell (최우선)

| 파일 | 작업 |
|------|------|
| `frontend/src/index.css` | `@theme` 토큰 선언, `html,body{overflow-x:clip}`, `#root{height:100dvh}`, 전역 `:focus-visible` 스타일, 스크롤바 정리 |
| `frontend/src/components/Layout.tsx` | §2.1 셸 구조로 교체: 루트 `h-dvh overflow-hidden flex`, 헤더 `shrink-0`, main 래퍼 `flex-1 min-h-0 overflow-y-auto`, 사이드바 상시 마운트 + `w-0/w-56` 토글(애니메이션 없음), 모바일 off-canvas |
| `frontend/src/features/collect/CollectModal.tsx` | 배경 스크롤 잠금, ESC 닫기, backdrop 클릭 닫기 |
| `frontend/index.html` | 변경 없음 (viewport meta 유지) |

### Phase B — 카드·배지·데이터 표시

| 파일 | 작업 |
|------|------|
| `frontend/src/features/surveys/SurveyCard.tsx` | `data-survey-id`/`data-status`/`data-deadline`, 고유 aria-label(4), 절대 날짜 표기(5), 제목 `min-w-0 break-words`, 배지-버튼 색 분리, 중점 메타 해체 |
| `frontend/src/features/participation/StatusBadge.tsx` | 배지 6종 확장(F5 참조), 비인터랙티브 span 유지, data-status 부여 |
| `frontend/src/types/api.ts` | `STATUS_LABELS` 6종 라벨 교체 (미참여 뭉개기 해체), 날짜 포맷 유틸(`collected_at`/`deadline_sort` → 절대 표기) 추가 |
| `frontend/src/pages/SurveyDetailPage.tsx` | 카드와 동일 규격 적용 (data 속성·aria·절대 날짜) |

### Phase C — 잔여 정리

| 파일 | 작업 |
|------|------|
| `frontend/src/features/surveys/SurveyFilters.tsx` | 검색 input에 label/aria, focus 스타일 전역 규격 통일 |
| `frontend/src/pages/DashboardPage.tsx` | "설문 목록 보기 →" 화살표 제거 (F10) |
| `frontend/src/features/dashboard/StatCards.tsx` | 토큰 참조로 정리 |

### 검증 (각 Phase 완료 시)

1. `cd frontend && pnpm build` — tsc strict 통과.
2. 실제 브라우저 확인: main 콘텐츠를 길게 늘려도 헤더·사이드바가 제자리인지, 세로 스크롤바가 main 래퍼에만 생기는지, 가로 스크롤이 전혀 없는지.
3. DOM 확인: 목록 카드에서 `data-survey-id`/`data-status`/`data-deadline` 존재, aria-label 유일성.
4. 키보드: Tab 이동 시 focus-visible 링이 모든 버튼/링크/입력에 보이는지.
5. 백엔드/DB 변경 없음 — 이 계획은 프론트엔드 표시 계층만 건드린다.
