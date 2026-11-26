import { STATUS_LABELS, type ParticipationStatus } from '../../types/api'

const STATUS_STYLES: Record<ParticipationStatus, string> = {
  NOT_STARTED: 'bg-slate-200 text-slate-700',
  IN_PROGRESS: 'bg-blue-100 text-blue-700',
  COMPLETED: 'bg-green-100 text-green-700',
  INELIGIBLE: 'bg-orange-100 text-orange-700',
  EXPIRED: 'bg-gray-200 text-gray-500',
  FAILED: 'bg-red-100 text-red-700',
}

export function StatusBadge({ status }: { status: ParticipationStatus }) {
  return (
    <span
      className={`inline-block shrink-0 rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS_STYLES[status]}`}
    >
      {STATUS_LABELS[status]}
    </span>
  )
}
