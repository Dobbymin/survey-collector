import {
  PROGRESS_LABELS,
  getProgressStatus,
  type ParticipationStatus,
  type ProgressStatus,
} from '../../types/api'

const PROGRESS_STYLES: Record<ProgressStatus, string> = {
  OPEN: 'bg-blue-50 text-blue-700',
  CLOSED: 'bg-zinc-100 text-zinc-500',
  UNKNOWN: 'bg-amber-50 text-amber-700',
}

export function ProgressBadge({ deadlineSort }: { deadlineSort: string | null }) {
  const progress = getProgressStatus(deadlineSort)
  return (
    <span
      className={`inline-block shrink-0 select-none rounded px-2 py-0.5 text-[11px] font-medium ${PROGRESS_STYLES[progress]}`}
    >
      {PROGRESS_LABELS[progress]}
    </span>
  )
}

export function StatusBadge({ status }: { status: ParticipationStatus }) {
  const isCompleted = status === 'COMPLETED'
  return (
    <span
      className={`inline-block shrink-0 select-none rounded px-2 py-0.5 text-[11px] font-medium ${
        isCompleted ? 'bg-emerald-50 text-emerald-700' : 'bg-zinc-100 text-zinc-600'
      }`}
    >
      {isCompleted ? '참여 완료' : '미참여'}
    </span>
  )
}
