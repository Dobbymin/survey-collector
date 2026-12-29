import { PendingLabel } from '../../components/Skeleton'
import { segment } from '../../components/design'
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
    <section className="survey-surface p-4 md:p-6" aria-busy={mutation.isPending}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="survey-section-title">참여 상태</h2>
          {completedAt && (
            <p className="mt-1 text-xs tabular-nums text-[var(--text-muted)]">
              완료 시각: {completedAt}
            </p>
          )}
        </div>
        <div
          role="group"
          aria-label="참여 상태 변경"
          className="survey-segment-group survey-two-segments"
        >
          <button
            type="button"
            onClick={() => setParticipation('NOT_STARTED')}
            disabled={mutation.isPending}
            aria-pressed={!isCompleted}
            className={segment}
          >
            <PendingLabel pending={mutation.isPending} label="미참여" waiting="참여 상태 저장 중이에요." />
          </button>
          <button
            type="button"
            onClick={() => setParticipation('COMPLETED')}
            disabled={mutation.isPending}
            aria-pressed={isCompleted}
            className={segment}
          >
            <PendingLabel pending={mutation.isPending} label="참여 완료" waiting="참여 상태 저장 중이에요." />
          </button>
        </div>
      </div>
      {mutation.isError && (
        <p role="alert" className="mt-2 text-xs text-[var(--seed-color-fg-critical-contrast)]">
          {(mutation.error as Error).message}
        </p>
      )}
      <p className="mt-3 text-xs text-[var(--text-muted)]">이 브라우저에만 기록해요. 브라우저 데이터를 삭제하거나 다른 기기에서 접속하면 기록이 공유되지 않아요.</p>
    </section>
  )
}
