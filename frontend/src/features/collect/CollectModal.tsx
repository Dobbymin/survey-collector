import { useState, type FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { collectSurvey } from '../../api/surveys'
import { useUiStore } from '../../stores/uiStore'

export function CollectModal() {
  const open = useUiStore((state) => state.collectModalOpen)
  const close = useUiStore((state) => state.closeCollectModal)
  const queryClient = useQueryClient()
  const [sourceUrl, setSourceUrl] = useState('')
  const [sourceText, setSourceText] = useState('')

  const mutation = useMutation({
    mutationFn: () => collectSurvey(sourceUrl.trim(), sourceText.trim()),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['surveys'] })
      void queryClient.invalidateQueries({ queryKey: ['stats'] })
    },
  })

  if (!open) return null

  const canSubmit = sourceUrl.trim().length > 0 && sourceText.trim().length > 0

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    if (canSubmit) mutation.mutate()
  }

  const closeAndReset = () => {
    mutation.reset()
    setSourceUrl('')
    setSourceText('')
    close()
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="새 설문 수집"
    >
      <div className="w-full max-w-lg rounded-xl bg-white p-6">
        <h2 className="text-lg font-semibold text-slate-800">새 설문 수집</h2>
        <p className="mt-1 text-sm text-slate-500">
          X 게시물 URL과 본문을 붙여넣으면 AI가 설문 여부를 분석해 저장합니다.
        </p>
        <form onSubmit={handleSubmit} className="mt-4 space-y-3">
          <input
            value={sourceUrl}
            onChange={(event) => setSourceUrl(event.target.value)}
            placeholder="X 게시물 URL"
            maxLength={2000}
            required
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-orange-500 focus:outline-none"
          />
          <textarea
            value={sourceText}
            onChange={(event) => setSourceText(event.target.value)}
            placeholder="게시물 본문"
            maxLength={10000}
            required
            rows={5}
            className="w-full rounded-lg border border-slate-300 p-3 text-sm focus:border-orange-500 focus:outline-none"
          />
          {mutation.isPending && (
            <p className="text-sm text-slate-500">AI 분석 중... 최대 3분 걸릴 수 있습니다.</p>
          )}
          {mutation.isError && (
            <p className="text-sm text-red-600">{(mutation.error as Error).message}</p>
          )}
          {mutation.isSuccess && (
            <p
              className={`text-sm ${mutation.data.saved ? 'text-green-600' : 'text-amber-600'}`}
            >
              {mutation.data.message}
            </p>
          )}
          <div className="flex justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={closeAndReset}
              className="rounded-lg bg-slate-100 px-4 py-2 text-sm text-slate-700 hover:bg-slate-200"
            >
              닫기
            </button>
            <button
              type="submit"
              disabled={!canSubmit || mutation.isPending}
              className="rounded-lg bg-orange-600 px-4 py-2 text-sm text-white hover:bg-orange-700 disabled:opacity-40"
            >
              수집 요청
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
