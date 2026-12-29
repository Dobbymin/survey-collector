interface QueryStateProps {
  message: string
  detail?: string
  onRetry?: () => void
}

export function QueryError({ message, detail, onRetry }: QueryStateProps) {
  return (
    <div
      role="alert"
      className="rounded-md border border-red-200 bg-red-50 p-6 text-center"
    >
      <p className="text-sm font-medium text-[var(--seed-color-fg-critical-contrast)]">{message}</p>
      {detail && <p className="mt-1 text-xs text-[var(--seed-color-fg-critical-contrast)]">{detail}</p>}
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 cursor-pointer rounded-md border border-red-300 bg-white px-3 py-2 text-xs font-medium text-[var(--seed-color-fg-critical-contrast)] hover:bg-red-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
        >
          다시 시도
        </button>
      )}
    </div>
  )
}

export function Loading({ message }: { message: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="survey-surface p-8 text-center text-sm text-[var(--text-secondary)]"
    >
      {message}
    </div>
  )
}

export function Empty({ message }: { message: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="survey-surface p-8 text-center text-sm text-[var(--text-secondary)]"
    >
      {message}
    </div>
  )
}
