import type { SurveyStats } from '../../types/api'

const CARDS: { label: string; key: keyof SurveyStats }[] = [
  { label: '전체 설문', key: 'total' },
  { label: '진행중', key: 'open_count' },
  { label: '마감', key: 'closed_count' },
  { label: '미참여', key: 'not_started' },
  { label: '참여 완료', key: 'completed' },
]

export function StatCards({ stats }: { stats: SurveyStats }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
      {CARDS.map(({ label, key }) => (
        <div
          key={key}
          className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-4"
        >
          <p className="text-xs font-medium text-[var(--text-secondary)]">{label}</p>
          <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums text-[var(--text-primary)]">
            {stats[key]}
          </p>
        </div>
      ))}
    </div>
  )
}
