import { Link } from 'react-router-dom'
import { useStats } from '../hooks/useStats'
import { StatCards } from '../features/dashboard/StatCards'
import { AgentInstructions } from '../features/dashboard/AgentInstructions'
import { Empty, Loading, QueryError } from '../components/QueryState'

export function DashboardPage() {
  const { data, isPending, isError, error, refetch } = useStats()

  if (isPending) return <Loading message="통계를 불러오는 중..." />
  if (isError || !data)
    return (
      <QueryError
        message="통계를 불러오지 못했습니다."
        detail={(error as Error | undefined)?.message}
        onRetry={() => void refetch()}
      />
    )

  return (
    <section>
      <div className="mb-4 flex items-center justify-between">
        <h1 className="text-xl font-bold text-slate-800">대시보드</h1>
        <Link to="/surveys" className="text-sm text-orange-600 hover:underline">
          설문 목록 →
        </Link>
      </div>
      <StatCards stats={data} />
      {(data.expired > 0 || data.failed > 0) && (
        <p className="mt-3 text-sm text-slate-500">
          마감 {data.expired}건 · 실패 {data.failed}건
        </p>
      )}
      {data.total === 0 && <Empty message="아직 수집된 설문이 없습니다. 상단의 설문 수집 버튼으로 시작하세요." />}
      <div className="mt-6">
        <AgentInstructions />
      </div>
    </section>
  )
}
