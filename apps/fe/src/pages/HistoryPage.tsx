import { SkeletonStatus, SurveyRowSkeleton, RefreshSkeleton } from '../components/Skeleton'
import { useQueries } from '@tanstack/react-query'
import { useStats } from '../hooks/useStats'
import { fetchSurvey } from '../api/surveys'
import { useParticipationStore } from '../stores/participationStore'
import { SurveyCard } from '../features/surveys/SurveyCard'
import { QueryError } from '../components/QueryState'

export function HistoryPage() {
  const records = useParticipationStore(state => state.records)
  const stats = useStats()
  const ids = (stats.data?.valid_ids ?? []).filter(id => Boolean(records[id])).sort((a,b) => Date.parse(records[b]) - Date.parse(records[a]))
  const queries = useQueries({queries: ids.map(id => ({queryKey: ['survey', id], queryFn: () => fetchSurvey(id)}))})
  return <section className="relative space-y-4" aria-busy={stats.isFetching || queries.some(q => q.isFetching)}>
    <h1 className="survey-page-title">내 참여 기록</h1>
    {((stats.isFetching && stats.data) || queries.some(q => q.isFetching && q.data)) && <RefreshSkeleton message="참여 기록을 갱신하고 있어요." />}
    <p className="text-sm text-[var(--text-secondary)]">이 브라우저에 저장한 기록이에요. 다른 기기와 공유되지 않고 브라우저 데이터를 지우면 사라져요.</p>
    {stats.isError && <QueryError message="설문 정보를 불러오지 못했어요." onRetry={() => void stats.refetch()} />}
    {stats.isPending && <SkeletonStatus message="참여 기록을 불러오는 중이에요." className="survey-history-list">
      {Array.from({length:Math.max(1,Math.min(8,Object.keys(records).length))},(_,i)=><SurveyRowSkeleton key={i} />)}
    </SkeletonStatus>}
    {stats.data && !ids.length && <p>아직 참여 완료한 설문이 없어요.</p>}
    {ids.length > 0 && <div className="survey-history-list">
      {queries.map((q,i)=><div key={ids[i]} className="survey-history-slot">
        {q.data ? <SurveyCard survey={q.data} /> : q.isError ?
          <QueryError message="상세 정보를 불러오지 못했어요." onRetry={() => void q.refetch()} /> :
          <SkeletonStatus message="설문 기록을 불러오는 중이에요."><SurveyRowSkeleton /></SkeletonStatus>}
      </div>)}
    </div>}
  </section>
}
