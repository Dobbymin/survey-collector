import { useState } from 'react'
import type { AdminSurvey } from '../../types/api'
import { useGenerateInstruction } from '../../hooks/useParticipation'

export function InstructionPanel({ survey }: { survey: AdminSurvey }) {
  const [copied, setCopied] = useState(false)
  const mutation = useGenerateInstruction(survey.id)
  const instruction = survey.pickle_instruction

  const copy = async () => {
    if (!instruction) return
    try {
      await navigator.clipboard.writeText(instruction)
    } catch {
      // clipboard API 미지원 환경(http) fallback
      const textarea = document.createElement('textarea')
      textarea.value = instruction
      document.body.appendChild(textarea)
      textarea.select()
      document.execCommand('copy')
      textarea.remove()
    }
    setCopied(true)
    window.setTimeout(() => setCopied(false), 2000)
  }

  return (
    <section className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-4 md:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-[var(--text-primary)]">Pickle 작업 지시문</h2>
        <div className="flex gap-2">
          {instruction && (
            <button
              type="button"
              onClick={copy}
              className="cursor-pointer rounded-md border border-[var(--border-strong)] bg-white px-3 py-2 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--surface-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
            >
              {copied ? '복사됨' : '복사'}
            </button>
          )}
          <button
            type="button"
            onClick={() => mutation.mutate()}
            disabled={mutation.isPending}
            className="cursor-pointer rounded-md bg-[var(--action-primary-bg)] px-3 py-2 text-xs font-medium text-[var(--action-primary-text)] hover:bg-[var(--action-primary-hover)] disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 focus-visible:ring-offset-1"
          >
            {mutation.isPending ? '생성 중... (최대 3분)' : instruction ? '재생성' : '지시문 생성'}
          </button>
        </div>
      </div>
      {instruction ? (
        <pre className="mt-3 whitespace-pre-wrap rounded-md border border-[var(--border-subtle)] bg-[var(--surface-canvas)] p-4 text-sm leading-relaxed text-[var(--text-secondary)]">
          {instruction}
        </pre>
      ) : (
        <p className="mt-3 text-sm text-[var(--text-secondary)]">
          아직 생성된 지시문이 없습니다. 생성하면 AI가 Pickle에 전달할 작업 지시문을 작성합니다.
        </p>
      )}
      {mutation.isError && (
        <p role="alert" className="mt-2 text-sm text-red-600">
          {(mutation.error as Error).message}
        </p>
      )}
      <p className="mt-3 text-xs text-[var(--text-muted)]">
        지시문을 Pickle에 붙여넣어 참여를 진행하고, 실제 제출 확인 후 위에서 참여 상태를 갱신하세요.
      </p>
    </section>
  )
}
