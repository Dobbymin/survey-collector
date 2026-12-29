import type { SurveyStats } from '../../types/api'
import { useParticipationStore } from '../../stores/participationStore'
export function StatCards({ stats }: { stats: SurveyStats }) {
  const records = useParticipationStore(state => state.records)
  const completed = stats.valid_ids.filter(id => Boolean(records[id])).length
  const cards = [['전체 설문', stats.total], ['진행 중', stats.open_count], ['마감', stats.closed_count], ['마감 미정', stats.unknown_deadline_count], ['내 미참여', stats.total - completed], ['내 참여 완료', completed]] as const
  return <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
    {cards.map(([name,count]) => <div key={name} className="rounded-lg border border-[var(--border-subtle)] bg-white p-4"><p className="text-sm text-[var(--text-secondary)]">{name}</p><p className="mt-2 text-2xl font-semibold tabular-nums">{count}</p></div>)}
  </div>
}
