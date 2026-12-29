import { segment } from '../../components/design'
import type { LoginFilter, ParticipationStatus, ProgressFilter, SurveySort } from '../../types/api'
import { useUiStore } from '../../stores/uiStore'

const STATUS_TABS: Array<{ value: ParticipationStatus | ''; label: string }> = [
  { value: '', label: '전체' },
  { value: 'NOT_STARTED', label: '미참여' },
  { value: 'COMPLETED', label: '참여 완료' },
]

export function SurveyFilters({ showConditions = true }: { showConditions?: boolean }) {
  const search = useUiStore((state) => state.search)
  const setSearch = useUiStore((state) => state.setSearch)
  const statusFilter = useUiStore((state) => state.statusFilter)
  const setStatusFilter = useUiStore((state) => state.setStatusFilter)
  const progressFilter = useUiStore((state) => state.progressFilter)
  const setProgressFilter = useUiStore((state) => state.setProgressFilter)
  const loginFilter = useUiStore((state) => state.loginFilter)
  const setLoginFilter = useUiStore((state) => state.setLoginFilter)
  const sort = useUiStore((state) => state.sort)
  const setSort = useUiStore((state) => state.setSort)

  return (
    <div className="space-y-3">
      <div
        role="group"
        aria-label="참여 상태 필터"
        className="survey-segment-group survey-status-segments"
      >
        {STATUS_TABS.map(({ value, label }) => {
          const selected = statusFilter === value
          return (
            <button
              key={value || 'ALL'}
              type="button"
              aria-pressed={selected}
              onClick={() => setStatusFilter(value)}
              className={segment}
            >
              {label}
            </button>
          )
        })}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <label htmlFor="survey-search" className="sr-only">설문 제목 또는 내용 검색</label>
        <input
          id="survey-search"
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="설문 제목이나 내용 검색"
          aria-label="설문 제목 또는 내용 검색"
          className="survey-input min-w-0 basis-full sm:basis-auto sm:min-w-48 flex-1"
        />
        {showConditions && <>
        <select
          value={progressFilter}
          onChange={(event) => setProgressFilter(event.target.value as ProgressFilter)}
          className="survey-input survey-filter-select"
          aria-label="진행 상태 필터"
        >
          <option value="ACTIVE">마감 제외</option>
          <option value="">전체 진행상태</option>
          <option value="OPEN">진행중</option>
          <option value="UNKNOWN">마감 미정</option>
        </select>
        <select
          value={loginFilter}
          onChange={(event) => setLoginFilter(event.target.value as LoginFilter | '')}
          className="survey-input survey-filter-select"
          aria-label="로그인 필요 여부 필터"
        >
          <option value="">로그인 전체</option>
          <option value="false">로그인 불필요</option>
          <option value="true">로그인 필요</option>
          <option value="unknown">로그인 미확인</option>
        </select>
        </>}
        <select
          value={sort}
          onChange={(event) => setSort(event.target.value as SurveySort)}
          className="survey-input survey-filter-select"
          aria-label="정렬 기준"
        >
          <option value="recent">최근 수집순</option>
          <option value="deadline">마감일순</option>
          <option value="deadline_desc">마감일 역순</option>
        </select>
      </div>
    </div>
  )
}
