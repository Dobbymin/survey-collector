import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { collectSurvey } from '../../api/admin'
import { useUiStore } from '../../stores/uiStore'

export function CollectModal() {
  const open = useUiStore((state) => state.collectModalOpen)
  const close = useUiStore((state) => state.closeCollectModal)
  const queryClient = useQueryClient()
  const dialogRef = useRef<HTMLDialogElement>(null)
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

  useEffect(() => {
    if (!open) return
    const dialog = dialogRef.current
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
    if (!dialog) return
    dialog.showModal()
    return () => { dialog.close(); opener?.focus() }
  }, [open])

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
    <dialog ref={dialogRef} onCancel={event => { event.preventDefault(); if (!mutation.isPending) closeAndReset() }}
      onKeyDown={event => {
        if (event.key !== 'Tab') return
        const controls = [...event.currentTarget.querySelectorAll<HTMLElement>('input:not([disabled]), textarea:not([disabled]), button:not([disabled])')]
        const first = controls[0], last = controls[controls.length - 1]
        if (!first || !last) return
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus() }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus() }
      }}
      aria-labelledby="collect-title" className="m-auto w-[calc(100%-2rem)] max-w-lg max-h-[calc(100dvh-2rem)] overflow-y-auto rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-4 sm:p-6 backdrop:bg-black/50">
      <div>

        <h2 id="collect-title" className="text-base font-semibold tracking-tight text-[var(--text-primary)]">
          새 설문 수집
        </h2>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          X 게시물 URL과 본문을 붙여넣으면 AI가 설문 여부를 분석해 저장합니다.
        </p>
        <form onSubmit={handleSubmit} className="mt-4 space-y-3">
          <label htmlFor="collect-source-url" className="block text-sm font-medium">X 게시물 URL</label>
          <input id="collect-source-url"
            value={sourceUrl}
            onChange={(event) => setSourceUrl(event.target.value)}
            placeholder="X 게시물 URL"
            aria-label="X 게시물 URL"
            maxLength={2000}
            required
            className="w-full rounded-md border border-[var(--border-strong)] bg-white px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-zinc-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
          />
          <label htmlFor="collect-source-text" className="block text-sm font-medium">게시물 본문</label>
          <textarea id="collect-source-text"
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
              AI가 분석하고 있어요. 최대 3분 걸릴 수 있어요.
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
              disabled={mutation.isPending}
              className="cursor-pointer rounded-md border border-[var(--border-strong)] bg-white px-4 py-2 text-sm font-medium text-[var(--text-primary)] hover:bg-[var(--surface-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
            >
              닫기
            </button>
            <button
              type="submit"
              disabled={!canSubmit || mutation.isPending || Boolean(mutation.data?.saved)}
              className="cursor-pointer rounded-md bg-[var(--action-primary-bg)] px-4 py-2 text-sm font-medium text-[var(--action-primary-text)] hover:bg-[var(--action-primary-hover)] disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 focus-visible:ring-offset-2"
            >
              {mutation.isPending ? '수집 중' : mutation.isSuccess && mutation.data.saved ? '저장 완료' : '수집 요청'}
            </button>
          </div>
        </form>
      </div>
    </dialog>
  )
}
