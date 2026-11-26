import type { SurveyStats } from '../../types/api'

const CARDS: { label: string; key: keyof SurveyStats }[] = [
  { label: '전체 설문', key: 'total' },
  { label: '미참여', key: 'not_started' },
  { label: '진행 중', key: 'in_progress' },
  { label: '참여 완료', key: 'completed' },
  { label: '참여 불가', key: 'ineligible' },
]

export function StatCards({ stats }: { stats: SurveyStats }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
      {CARDS.map(({ label, key }) => (
        <div key={key} className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-sm text-slate-500">{label}</p>
          <p className="mt-1 text-2xl font-bold text-slate-800">{stats[key]}</p>
        </div>
      ))}
    </div>
  )
}
