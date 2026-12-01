import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { useSurveys } from '../hooks/useSurveys'
import { useUiStore } from '../stores/uiStore'
import { getProgressStatus } from '../types/api'
import { SurveyCard } from '../features/surveys/SurveyCard'
import { SurveyFilters } from '../features/surveys/SurveyFilters'
import { Empty, QueryError } from '../components/QueryState'
import { SkeletonBlock, SurveyListSkeleton } from '../components/Skeleton'

export function SurveyListPage() {
  const search = useUiStore((state) => state.search)
  const statusFilter = useUiStore((state) => state.statusFilter)
  const progressFilter = useUiStore((state) => state.progressFilter)
  const loginFilter = useUiStore((state) => state.loginFilter)
  const sort = useUiStore((state) => state.sort)
  const debouncedSearch = useDebouncedValue(search)

  const { data, isPending, isError, error, refetch } = useSurveys({
    search: debouncedSearch,
    status: statusFilter,
    requires_login: loginFilter || undefined,
    sort,
    // 서버에서 걸러야 limit 100 안에 마감 지난 설문이 섞이지 않는다.
    open: progressFilter === 'ACTIVE' || undefined,
    page: 1,
    limit: 100,
  })

  const filteredItems = data
    ? progressFilter && progressFilter !== 'ACTIVE'
      ? data.items.filter((item) => getProgressStatus(item.deadline_sort) === progressFilter)
      : data.items
    : []

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="text-lg font-semibold tracking-tight text-[var(--text-primary)]">
          설문 목록
        </h1>
        {isPending ? (
          <SkeletonBlock className="h-4 w-28" />
        ) : (
          data && (
            <p
              role="status"
              aria-live="polite"
              className="text-xs font-medium text-[var(--text-secondary)] tabular-nums"
            >
              표시 중 {filteredItems.length} / 전체 {data.total}
            </p>
          )
        )}
      </div>

      <SurveyFilters />

      {isPending && <SurveyListSkeleton />}
      {isError && (
        <QueryError
          message="설문 정보를 불러오지 못했습니다."
          detail={(error as Error | undefined)?.message}
          onRetry={() => void refetch()}
        />
      )}

      {data &&
        (filteredItems.length === 0 ? (
          <Empty message="조건에 맞는 설문이 없습니다." />
        ) : (
          <div className="overflow-hidden rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)]">
            {filteredItems.map((survey) => (
              <SurveyCard key={survey.id} survey={survey} />
            ))}
          </div>
        ))}
    </section>
  )
}
