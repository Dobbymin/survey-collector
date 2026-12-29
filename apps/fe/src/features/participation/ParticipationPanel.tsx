import type { ParticipationStatus, Survey } from '../../types/api'
import { useParticipationStore } from '../../stores/participationStore'
import { useUpdateParticipation } from '../../hooks/useParticipation'

export function ParticipationPanel({ survey }: { survey: Survey }) {
  const mutation = useUpdateParticipation(survey.id)
  const completedAt = useParticipationStore(state => state.records[survey.id])
  const isCompleted = Boolean(completedAt)
  const status = isCompleted ? 'COMPLETED' : 'NOT_STARTED'

  const setParticipation = (next: ParticipationStatus) => {
    if (next === status) return
    mutation.mutate({ participation_status: next })
  }

  return (
    <section className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-4 md:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-[var(--text-primary)]">참여 상태</h2>
          {completedAt && (
            <p className="mt-1 text-xs tabular-nums text-[var(--text-muted)]">
              완료 시각: {completedAt}
            </p>
          )}
        </div>
        <div
          role="group"
          aria-label="참여 상태 변경"
          className="inline-flex rounded-md border border-[var(--border-subtle)] bg-[var(--surface-canvas)] p-1"
        >
          <button
            type="button"
            onClick={() => setParticipation('NOT_STARTED')}
            disabled={mutation.isPending}
            aria-pressed={!isCompleted}
            className={`cursor-pointer rounded px-3 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 disabled:cursor-not-allowed disabled:opacity-50 ${
              !isCompleted
                ? 'bg-zinc-900 text-white'
                : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
            }`}
          >
            미참여
          </button>
          <button
            type="button"
            onClick={() => setParticipation('COMPLETED')}
            disabled={mutation.isPending}
            aria-pressed={isCompleted}
            className={`cursor-pointer rounded px-3 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 disabled:cursor-not-allowed disabled:opacity-50 ${
              isCompleted
                ? 'bg-emerald-700 text-white'
                : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
            }`}
          >
            참여 완료
          </button>
        </div>
      </div>
      {mutation.isPending && (
        <p role="status" className="mt-2 text-xs text-[var(--text-secondary)]">
          저장 중...
        </p>
      )}
      {mutation.isError && (
        <p role="alert" className="mt-2 text-xs text-red-600">
          {(mutation.error as Error).message}
        </p>
      )}
      <p className="mt-3 text-xs text-[var(--text-muted)]">이 브라우저에만 기록해요. 브라우저 데이터를 삭제하거나 다른 기기에서 접속하면 기록이 공유되지 않아요.</p>
    </section>
  )
}
