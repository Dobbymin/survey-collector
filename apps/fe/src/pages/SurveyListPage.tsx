import { segment, secondaryAction } from '../components/design'
import { useState } from 'react'
import { AgentInstructions } from '../features/surveys/AgentInstructions'
import { useParticipationStore } from '../stores/participationStore'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { useSurveys } from '../hooks/useSurveys'
import { INITIAL_SURVEY_PARAMS } from '../api/surveys'
import { useUiStore } from '../stores/uiStore'
import { SurveyCard } from '../features/surveys/SurveyCard'
import { SurveyFilters } from '../features/surveys/SurveyFilters'
import { Empty, QueryError } from '../components/QueryState'
import { SkeletonBlock, SkeletonStatus, SurveyListSkeleton, PendingLabel } from '../components/Skeleton'

export function SurveyListPage() {
  const [scope, setScope] = useState<'recommended' | 'soon' | 'all'>('recommended')
  const records = useParticipationStore(state => state.records)
  const search = useUiStore((state) => state.search)
  const statusFilter = useUiStore((state) => state.statusFilter)
  const progressFilter = useUiStore((state) => state.progressFilter)
  const loginFilter = useUiStore((state) => state.loginFilter)
  const sort = useUiStore((state) => state.sort)
  const debouncedSearch = useDebouncedValue(search)

  const pageSize = INITIAL_SURVEY_PARAMS.limit
  const { data, isPending, isFetching, isError, error, refetch, hasNextPage, fetchNextPage, isFetchingNextPage } = useSurveys({
    search: debouncedSearch,
    scope,
    requires_login: scope === 'all' ? loginFilter || undefined : undefined,
    sort,
    // 진행 상태는 서버에서 걸러야 페이지와 전체 건수가 맞는다.
    open: scope === 'all' && progressFilter === 'ACTIVE' || undefined,
    progress:
      scope === 'all' && progressFilter && progressFilter !== 'ACTIVE'
        ? (progressFilter.toLowerCase() as Lowercase<typeof progressFilter>)
        : undefined,
    limit: pageSize,
  })

  const items = (data?.pages.flatMap((page) => page.items) ?? []).filter(row => !statusFilter || (statusFilter === 'COMPLETED' ? Boolean(records[row.id]) : !records[row.id]))
  const total = data?.pages[data.pages.length - 1]?.total ?? 0
  const rawCount = data?.pages.reduce((count, page) => count + page.items.length, 0) ?? 0
  const remaining = Math.max(1, Math.min(pageSize, total - rawCount))

  return (
    <section className="survey-page space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="survey-page-title">
          설문 목록
        </h1>
        {isFetching || isPending ? (
          <SkeletonStatus message="설문 건수를 불러오는 중이에요." className="survey-count-slot">
            <SkeletonBlock width="112px" height="var(--seed-line-height-t3)" />
          </SkeletonStatus>
        ) : (
          data && (
            <p
              role="status"
              aria-live="polite"
              className="survey-count-slot text-xs font-medium text-[var(--text-secondary)] tabular-nums"
            >
              표시 {items.length}건 / 조회 {total}건
            </p>
          )
        )}
      </div>

      <div role="group" aria-label="빠른 필터" className="survey-segment-group survey-scope-segments">
        {([['recommended','기본 추천'],['soon','오늘 또는 내일 마감'],['all','전체 설문']] as const).map(([value,label]) => (
          <button key={value} type="button" aria-pressed={scope === value} onClick={() => setScope(value)} className={segment}>{label}</button>
        ))}
      </div>
      {scope !== 'all' && <AgentInstructions key={scope} soon={scope === 'soon'} />}
      <SurveyFilters showConditions={scope === 'all'} />

      {scope === 'all' && <p className="text-xs text-[var(--text-muted)]">조건이 표시되지 않으면 실제 설문에서 확인해 주세요.</p>}

      {isPending && <SurveyListSkeleton />}
      {isError && (
        <QueryError
          message="설문 정보를 불러오지 못했습니다."
          detail={(error as Error | undefined)?.message}
          onRetry={() => void refetch()}
        />
      )}

      {data &&
        (items.length === 0 ? (
          <Empty message={hasNextPage ? "불러온 목록에는 일치하는 설문이 없어요. 더 보기로 다음 목록을 확인하세요." : "조건에 맞는 설문이 없어요."} />
        ) : (
          <div className="survey-list">
            {items.map((survey) => (
              <SurveyCard key={survey.id} survey={survey} />
            ))}
          </div>
        ))}

      {isFetchingNextPage && !statusFilter && <SurveyListSkeleton rows={remaining} message="다음 설문을 불러오는 중이에요." />}

      {hasNextPage && (
        <button
          type="button"
          onClick={() => void fetchNextPage()}
          disabled={isFetchingNextPage}
          className={secondaryAction + ' w-full'}
        >
          <PendingLabel pending={isFetchingNextPage} label="더 보기" waiting="다음 설문을 불러오는 중이에요." />
        </button>
      )}
    </section>
  )
}
