import { PARTICIPATION_STATUSES, STATUS_LABELS, type ParticipationStatus, type SurveySort } from '../../types/api'
import { useUiStore } from '../../stores/uiStore'

export function SurveyFilters() {
  const search = useUiStore((state) => state.search)
  const setSearch = useUiStore((state) => state.setSearch)
  const statusFilter = useUiStore((state) => state.statusFilter)
  const setStatusFilter = useUiStore((state) => state.setStatusFilter)
  const sort = useUiStore((state) => state.sort)
  const setSort = useUiStore((state) => state.setSort)

  return (
    <div className="flex flex-wrap items-center gap-2">
      <input
        type="search"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
        placeholder="설문 제목이나 내용 검색"
        className="min-w-56 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-orange-500 focus:outline-none"
      />
      <select
        value={statusFilter}
        onChange={(event) => setStatusFilter(event.target.value as ParticipationStatus | '')}
        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        aria-label="참여 상태 필터"
      >
        <option value="">전체 상태</option>
        {PARTICIPATION_STATUSES.map((status) => (
          <option key={status} value={status}>
            {STATUS_LABELS[status]}
          </option>
        ))}
      </select>
      <select
        value={sort}
        onChange={(event) => setSort(event.target.value as SurveySort)}
        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        aria-label="정렬 기준"
      >
        <option value="recent">최근 수집순</option>
        <option value="deadline">마감일순</option>
        <option value="deadline_desc">마감일 역순</option>
      </select>
    </div>
  )
}
