import { primaryAction } from '../components/design'
import { Link } from 'react-router-dom'
import { useStats } from '../hooks/useStats'
import { StatCards } from '../features/dashboard/StatCards'
import { Empty, QueryError } from '../components/QueryState'
import { StatCardsSkeleton } from '../components/Skeleton'

export function DashboardPage() {
  const { data, isPending, isError, error, refetch } = useStats()

  return (
    <section className="space-y-6">

      <div className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h1 className="survey-page-title">
            설문 현황
          </h1>
          <Link
            to="/surveys"
            className={primaryAction}
          >
            설문 목록 보기
          </Link>
        </div>
        {isPending && <StatCardsSkeleton />}
        {isError && (
          <QueryError
            message="통계를 불러오지 못했습니다."
            detail={(error as Error | undefined)?.message}
            onRetry={() => void refetch()}
          />
        )}
        {data && (
          <>
            <StatCards stats={data} />
            {data.total === 0 && (
              <Empty message="아직 등록된 설문이 없어요." />
            )}
          </>
        )}
      </div>
    </section>
  )
}
