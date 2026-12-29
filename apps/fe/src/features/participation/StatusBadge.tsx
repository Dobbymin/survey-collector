import { neutralBadge, positiveBadge, warningBadge } from '../../components/design'
import {
  PROGRESS_LABELS,
  getProgressStatus,
  type ParticipationStatus,
  type ProgressStatus,
} from '../../types/api'

const PROGRESS_STYLES = { OPEN: positiveBadge, CLOSED: neutralBadge, UNKNOWN: warningBadge } satisfies Record<ProgressStatus, typeof neutralBadge>

export function ProgressBadge({ deadlineSort }: { deadlineSort: string | null }) {
  const progress = getProgressStatus(deadlineSort)
  return (
    <span
      className={PROGRESS_STYLES[progress].root}
    >
      <span className={PROGRESS_STYLES[progress].label}>{PROGRESS_LABELS[progress]}</span>
    </span>
  )
}

export function StatusBadge({ status }: { status: ParticipationStatus }) {
  const isCompleted = status === 'COMPLETED'
  return (
    <span
      className={(isCompleted ? positiveBadge : neutralBadge).root}
    >
      <span className={(isCompleted ? positiveBadge : neutralBadge).label}>{isCompleted ? '참여 완료' : '미참여'}</span>
    </span>
  )
}
