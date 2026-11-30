import { Link } from 'react-router-dom'
import { useStats } from '../hooks/useStats'
import { StatCards } from '../features/dashboard/StatCards'
import { AgentInstructions } from '../features/dashboard/AgentInstructions'
import { Empty, QueryError } from '../components/QueryState'
import { StatCardsSkeleton } from '../components/Skeleton'

export function DashboardPage() {
  const { data, isPending, isError, error, refetch } = useStats()

  return (
    <section className="space-y-6">
      <AgentInstructions />

      <div className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-base font-semibold tracking-tight text-[var(--text-primary)]">
            설문 현황
          </h1>
          <Link
            to="/surveys"
            className="inline-flex cursor-pointer items-center rounded-md bg-[var(--action-primary-bg)] px-3 py-2 text-xs font-medium text-[var(--action-primary-text)] hover:bg-[var(--action-primary-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 focus-visible:ring-offset-2"
          >
            설문 목록 보기 →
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
              <Empty message="아직 수집된 설문이 없습니다. 상단의 설문 수집 버튼으로 시작하세요." />
            )}
          </>
        )}
      </div>
    </section>
  )
}
