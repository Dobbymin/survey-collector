import { PendingLabel, SkeletonStatus, SkeletonLines } from '../../components/Skeleton'
import { compactAction, primaryAction } from '../../components/design'
import { useState } from 'react'
import type { AdminSurvey } from '../../types/api'
import { useGenerateInstruction } from '../../hooks/useParticipation'

export function InstructionPanel({ survey }: { survey: AdminSurvey }) {
  const [copied, setCopied] = useState<'idle' | 'success' | 'error'>('idle')
  const mutation = useGenerateInstruction(survey.id)
  const instruction = survey.pickle_instruction

  const copy = async () => {
    if (!instruction) return
    try {
      await navigator.clipboard.writeText(instruction)
    } catch {
      setCopied('error')
      return
    }
    setCopied('success')
  }

  return (
    <section className="survey-surface p-4 md:p-6" aria-busy={mutation.isPending}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="survey-section-title">Hermes 작업 지시문</h2>
        <div className="flex gap-2">
          {instruction && (
            <button
              type="button"
              onClick={copy}
              className={compactAction}
            >
              {copied === 'success' ? '복사됨' : '복사'}
            </button>
          )}
          <button
            type="button"
            onClick={() => mutation.mutate()}
            disabled={mutation.isPending}
            className={primaryAction}
          >
            <PendingLabel pending={mutation.isPending} label={instruction ? '재생성' : '지시문 생성'} waiting="AI가 지시문을 생성하고 있어요. 최대 3분 걸릴 수 있어요." />
          </button>
        </div>
      </div>
      {instruction ? (
        <pre className="mt-3 whitespace-pre-wrap break-words rounded-md border border-[var(--border-subtle)] bg-[var(--surface-canvas)] p-4 text-sm leading-relaxed text-[var(--text-secondary)]">
          {instruction}
        </pre>
      ) : mutation.isPending ? (
        <SkeletonStatus message="AI 작업 지시문을 생성하고 있어요. 최대 3분 걸릴 수 있어요." className="mt-3 survey-instruction-preview"><p className="text-sm text-[var(--text-secondary)]">AI가 지시문을 생성하고 있어요. 최대 3분 걸릴 수 있어요.</p><SkeletonLines rows={2} /></SkeletonStatus>
      ) : (
        <p className="mt-3 survey-instruction-preview text-sm text-[var(--text-secondary)]">
          아직 생성된 지시문이 없습니다. 생성하면 AI가 Pickle에 전달할 작업 지시문을 작성합니다.
        </p>
      )}
      {copied === 'error' && <p role="alert" className="text-sm text-[var(--seed-color-fg-critical-contrast)]">복사하지 못했어요. 지시문을 직접 선택해 복사하세요.</p>}
      {copied === 'success' && <p role="status" className="text-xs">지시문을 복사했어요.</p>}
      {mutation.isError && (
        <p role="alert" className="mt-2 text-sm text-[var(--seed-color-fg-critical-contrast)]">
          {(mutation.error as Error).message}
        </p>
      )}
      <p className="mt-3 text-xs text-[var(--text-muted)]">
        지시문을 Pickle에 붙여넣어 참여를 진행하고, 실제 제출 확인 후 위에서 참여 상태를 갱신하세요.
      </p>
    </section>
  )
}
