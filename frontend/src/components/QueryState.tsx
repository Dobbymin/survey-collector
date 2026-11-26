interface QueryStateProps {
  message: string
  detail?: string
  onRetry?: () => void
}

export function QueryError({ message, detail, onRetry }: QueryStateProps) {
  return (
    <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-center">
      <p className="font-medium text-red-700">{message}</p>
      {detail && <p className="mt-1 text-sm text-red-500">{detail}</p>}
      {onRetry && (
        <button
          onClick={onRetry}
          className="mt-3 rounded-lg bg-red-600 px-3 py-1.5 text-sm text-white hover:bg-red-700"
        >
          다시 시도
        </button>
      )}
    </div>
  )
}

export function Loading({ message }: { message: string }) {
  return <p className="p-8 text-center text-slate-500">{message}</p>
}

export function Empty({ message }: { message: string }) {
  return <p className="p-8 text-center text-slate-500">{message}</p>
}
