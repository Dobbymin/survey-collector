import { useState } from 'react'
import { PARTICIPATION_STATUSES, STATUS_LABELS, type ParticipationStatus, type Survey } from '../../types/api'
import { useUpdateParticipation } from '../../hooks/useParticipation'

export function ParticipationPanel({ survey }: { survey: Survey }) {
  const [status, setStatus] = useState<ParticipationStatus>(survey.participation_status)
  const [notes, setNotes] = useState(survey.participation_notes ?? '')
  const mutation = useUpdateParticipation(survey.id)

  const notesDirty = notes !== (survey.participation_notes ?? '')

  const applyStatus = (next: ParticipationStatus) => {
    if (next === survey.participation_status) return
    // COMPLETED는 실제 제출을 확인한 경우에만 선택한다.
    if (
      next === 'COMPLETED' &&
      !window.confirm('실제 제출을 확인하셨나요? 확인된 경우에만 참여 완료로 표시하세요.')
    ) {
      return
    }
    setStatus(next)
    mutation.mutate({ participation_status: next })
  }

  const saveNotes = () => {
    if (!notesDirty) return
    mutation.mutate({ participation_notes: notes })
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <h2 className="font-semibold text-slate-800">참여 상태</h2>
      <dl className="mt-2 grid grid-cols-1 gap-1 text-xs text-slate-400 sm:grid-cols-2">
        <div>시작: {survey.participation_started_at ?? '-'}</div>
        <div>완료: {survey.participation_completed_at ?? '-'}</div>
      </dl>
      <select
        value={status}
        onChange={(event) => applyStatus(event.target.value as ParticipationStatus)}
        disabled={mutation.isPending}
        aria-label="참여 상태 변경"
        className="mt-3 rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:opacity-50"
      >
        {PARTICIPATION_STATUSES.map((value) => (
          <option key={value} value={value}>
            {STATUS_LABELS[value]}
          </option>
        ))}
      </select>
      <textarea
        value={notes}
        onChange={(event) => setNotes(event.target.value)}
        placeholder="작업 결과와 메모를 기록하세요."
        rows={4}
        maxLength={5000}
        className="mt-3 w-full rounded-lg border border-slate-300 p-3 text-sm focus:border-orange-500 focus:outline-none"
      />
      <div className="mt-2 flex items-center gap-3">
        <button
          onClick={saveNotes}
          disabled={mutation.isPending || !notesDirty}
          className="rounded-lg bg-slate-800 px-3 py-1.5 text-sm text-white hover:bg-slate-900 disabled:opacity-40"
        >
          메모 저장
        </button>
        {mutation.isPending && <span className="text-sm text-slate-500">저장 중...</span>}
        {mutation.isError && (
          <span className="text-sm text-red-600">{(mutation.error as Error).message}</span>
        )}
      </div>
    </section>
  )
}
