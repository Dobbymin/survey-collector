import { useState } from 'react'
import type { Survey } from '../../types/api'
import { useGenerateInstruction } from '../../hooks/useParticipation'

export function InstructionPanel({ survey }: { survey: Survey }) {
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
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold text-slate-800">Pickle 작업 지시문</h2>
        <div className="flex gap-2">
          {instruction && (
            <button
              onClick={copy}
              className="rounded-lg bg-slate-100 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-200"
            >
              {copied ? '복사됨' : '복사'}
            </button>
          )}
          <button
            onClick={() => mutation.mutate()}
            disabled={mutation.isPending}
            className="rounded-lg bg-orange-600 px-3 py-1.5 text-sm text-white hover:bg-orange-700 disabled:opacity-50"
          >
            {mutation.isPending ? '생성 중... (최대 3분)' : instruction ? '재생성' : '지시문 생성'}
          </button>
        </div>
      </div>
      {instruction ? (
        <pre className="mt-3 whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm leading-relaxed text-slate-700">
          {instruction}
        </pre>
      ) : (
        <p className="mt-3 text-sm text-slate-500">
          아직 생성된 지시문이 없습니다. 생성하면 AI가 Pickle에 전달할 작업 지시문을 작성합니다.
        </p>
      )}
      {mutation.isError && (
        <p className="mt-2 text-sm text-red-600">{(mutation.error as Error).message}</p>
      )}
      <p className="mt-3 text-xs text-slate-400">
        지시문을 Pickle에 붙여넣어 참여를 진행하고, 실제 제출 확인 후 위에서 참여 상태를 갱신하세요.
      </p>
    </section>
  )
}
