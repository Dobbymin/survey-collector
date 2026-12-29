import { useState, type FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { collectSurvey } from '../../api/admin'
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
      void queryClient.invalidateQueries({ queryKey: ['admin-surveys'] })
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
      <div className="w-full max-w-lg rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-6">
        <h2 className="text-base font-semibold tracking-tight text-[var(--text-primary)]">
          새 설문 수집
        </h2>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          X 게시물 URL과 본문을 붙여넣으면 AI가 설문 여부를 분석해 저장합니다.
        </p>
        <form onSubmit={handleSubmit} className="mt-4 space-y-3">
          <input
            value={sourceUrl}
            onChange={(event) => setSourceUrl(event.target.value)}
            placeholder="X 게시물 URL"
            aria-label="X 게시물 URL"
            maxLength={2000}
            required
            className="w-full rounded-md border border-[var(--border-strong)] bg-white px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-zinc-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
          />
          <textarea
            value={sourceText}
            onChange={(event) => setSourceText(event.target.value)}
            placeholder="게시물 본문"
            aria-label="게시물 본문"
            maxLength={10000}
            required
            rows={5}
            className="w-full rounded-md border border-[var(--border-strong)] bg-white p-3 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-zinc-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
          />
          {mutation.isPending && (
            <p role="status" className="text-sm text-[var(--text-secondary)]">
              AI 분석 중... 최대 3분 걸릴 수 있습니다.
            </p>
          )}
          {mutation.isError && (
            <p role="alert" className="text-sm text-red-600">
              {(mutation.error as Error).message}
            </p>
          )}
          {mutation.isSuccess && (
            <p
              role="status"
              className={`text-sm ${mutation.data.saved ? 'text-emerald-700' : 'text-amber-700'}`}
            >
              {mutation.data.message}
            </p>
          )}
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={closeAndReset}
              className="cursor-pointer rounded-md border border-[var(--border-strong)] bg-white px-4 py-2 text-sm font-medium text-[var(--text-primary)] hover:bg-[var(--surface-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
            >
              닫기
            </button>
            <button
              type="submit"
              disabled={!canSubmit || mutation.isPending}
              className="cursor-pointer rounded-md bg-[var(--action-primary-bg)] px-4 py-2 text-sm font-medium text-[var(--action-primary-text)] hover:bg-[var(--action-primary-hover)] disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 focus-visible:ring-offset-2"
            >
              수집 요청
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
