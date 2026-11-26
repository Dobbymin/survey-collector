import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { useSurveys } from '../hooks/useSurveys'
import { useUiStore } from '../stores/uiStore'
import { SurveyCard } from '../features/surveys/SurveyCard'
import { SurveyFilters } from '../features/surveys/SurveyFilters'
import { Empty, Loading, QueryError } from '../components/QueryState'

export function SurveyListPage() {
  const search = useUiStore((state) => state.search)
  const statusFilter = useUiStore((state) => state.statusFilter)
  const sort = useUiStore((state) => state.sort)
  const debouncedSearch = useDebouncedValue(search)

  const { data, isPending, isError, error, refetch } = useSurveys({
    search: debouncedSearch,
    status: statusFilter,
    sort,
    page: 1,
    limit: 50,
  })

  return (
    <section>
      <h1 className="mb-4 text-xl font-bold text-slate-800">설문 목록</h1>
      <div className="mb-4">
        <SurveyFilters />
      </div>

      {isPending && <Loading message="설문을 불러오는 중..." />}
      {isError && (
        <QueryError
          message="설문 정보를 불러오지 못했습니다."
          detail={(error as Error | undefined)?.message}
          onRetry={() => void refetch()}
        />
      )}

      {data && (
        <>
          <p className="mb-3 text-xs text-slate-400">총 {data.total}건</p>
          {data.items.length === 0 ? (
            <Empty message="조건에 맞는 설문이 없습니다." />
          ) : (
            <div className="grid gap-3">
              {data.items.map((survey) => (
                <SurveyCard key={survey.id} survey={survey} />
              ))}
            </div>
          )}
        </>
      )}
    </section>
  )
}
