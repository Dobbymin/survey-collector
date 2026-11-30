export function SkeletonBlock({ className }: { className: string }) {
  return (
    <div
      aria-hidden="true"
      className={`animate-pulse rounded bg-zinc-200/70 ${className}`}
    />
  )
}

export function SurveyListSkeleton({
  rows = 8,
  message = '설문을 불러오는 중...',
}: {
  rows?: number
  message?: string
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-busy="true"
      className="overflow-hidden rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)]"
    >
      <span className="sr-only">{message}</span>
      {Array.from({ length: rows }).map((_, idx) => (
        <div
          key={idx}
          aria-hidden="true"
          className="border-b border-[var(--border-subtle)] px-4 py-3 last:border-b-0"
        >
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="min-w-0 flex-1 space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <SkeletonBlock className="h-5 w-48 max-w-full" />
                <SkeletonBlock className="h-5 w-12" />
                <SkeletonBlock className="h-5 w-14" />
                <SkeletonBlock className="h-5 w-12" />
              </div>
              <SkeletonBlock className="h-4 w-3/4 max-w-md" />
              <div className="flex flex-wrap items-center gap-4">
                <SkeletonBlock className="h-4 w-24" />
                <SkeletonBlock className="h-4 w-32" />
                <SkeletonBlock className="h-4 w-32" />
              </div>
            </div>

            <div className="flex shrink-0 flex-wrap items-center gap-2">
              <SkeletonBlock className="h-6 w-16 rounded-md" />
              <SkeletonBlock className="h-6 w-16 rounded-md" />
              <SkeletonBlock className="h-6 w-16 rounded-md" />
              <SkeletonBlock className="h-6 w-11 rounded-md" />
              <SkeletonBlock className="h-6 w-11 rounded-md" />
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}

export function StatCardsSkeleton({ message = '통계를 불러오는 중...' }: { message?: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-busy="true"
      className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5"
    >
      <span className="sr-only">{message}</span>
      {Array.from({ length: 5 }).map((_, idx) => (
        <div
          key={idx}
          aria-hidden="true"
          className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-4"
        >
          <SkeletonBlock className="h-4 w-16" />
          <SkeletonBlock className="mt-2 h-8 w-14" />
        </div>
      ))}
    </div>
  )
}

export function AgentInstructionsSkeleton({
  message = '지침을 불러오는 중...',
}: {
  message?: string
}) {
  return (
    <section
      role="status"
      aria-live="polite"
      aria-busy="true"
      className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-6"
    >
      <span className="sr-only">{message}</span>
      <div aria-hidden="true">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <SkeletonBlock className="h-6 w-44" />
          <SkeletonBlock className="h-6 w-24" />
        </div>
        <SkeletonBlock className="mt-2 h-5 w-4/5" />
        <div className="mt-4 space-y-2">
          {Array.from({ length: 4 }).map((_, idx) => (
            <SkeletonBlock key={idx} className="h-5 w-full max-w-2xl" />
          ))}
        </div>
        <div className="mt-4 grid gap-4 border-t border-[var(--border-subtle)] pt-4 sm:grid-cols-2">
          <div className="space-y-2">
            <SkeletonBlock className="h-4 w-20" />
            <SkeletonBlock className="h-4 w-5/6" />
            <SkeletonBlock className="h-4 w-4/6" />
          </div>
          <div className="space-y-2">
            <SkeletonBlock className="h-4 w-20" />
            <SkeletonBlock className="h-4 w-5/6" />
            <SkeletonBlock className="h-4 w-4/6" />
          </div>
        </div>
      </div>
    </section>
  )
}

export function SurveyDetailSkeleton({
  message = '설문을 불러오는 중...',
}: {
  message?: string
}) {
  return (
    <div role="status" aria-live="polite" aria-busy="true" className="space-y-4">
      <span className="sr-only">{message}</span>
      <div aria-hidden="true" className="space-y-4">
        <SkeletonBlock className="h-5 w-20" />

        <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-4 md:p-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <SkeletonBlock className="h-7 w-72 max-w-full" />
            <div className="flex gap-2">
              <SkeletonBlock className="h-5 w-14" />
              <SkeletonBlock className="h-5 w-16" />
            </div>
          </div>
          <SkeletonBlock className="mt-2 h-5 w-5/6" />
          <div className="mt-4 space-y-2">
            <SkeletonBlock className="h-4 w-48" />
            <SkeletonBlock className="h-4 w-48" />
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <SkeletonBlock className="h-8 w-24 rounded-md" />
            <SkeletonBlock className="h-8 w-20 rounded-md" />
            <SkeletonBlock className="ml-auto h-8 w-12 rounded-md" />
          </div>
        </div>

        <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-4 md:p-6">
          <SkeletonBlock className="h-5 w-24" />
          <SkeletonBlock className="mt-2 h-4 w-72 max-w-full" />
          <div className="mt-4 space-y-2 border-t border-[var(--border-subtle)] pt-2">
            {Array.from({ length: 6 }).map((_, idx) => (
              <div key={idx} className="flex gap-3 py-1">
                <SkeletonBlock className="h-4 w-28 shrink-0" />
                <SkeletonBlock className="h-4 w-40" />
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-4 md:p-6">
          <div className="flex items-center justify-between gap-3">
            <SkeletonBlock className="h-5 w-24" />
            <SkeletonBlock className="h-8 w-36 rounded-md" />
          </div>
        </div>
      </div>
    </div>
  )
}
