import { useAgentInstructions } from '../../hooks/useAgentInstructions'
import { QueryError } from '../../components/QueryState'
import { AgentInstructionsSkeleton } from '../../components/Skeleton'

export function AgentInstructions() {
  const { data, isPending, isError, error, refetch } = useAgentInstructions()

  if (isPending) return <AgentInstructionsSkeleton />
  if (isError || !data)
    return (
      <QueryError
        message="AI Agent 지침을 불러오지 못했습니다."
        detail={(error as Error | undefined)?.message}
        onRetry={() => void refetch()}
      />
    )

  return (
    <section className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold tracking-tight text-[var(--text-primary)]">
          AI Agent 작업 프롬프트
        </h2>
        <span className="inline-block shrink-0 select-none rounded bg-zinc-100 px-2 py-1 text-xs font-medium text-[var(--text-secondary)]">
          {data.audience}
        </span>
      </div>
      <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">{data.summary}</p>

      <ol className="mt-4 space-y-2">
        {data.steps.map((step) => (
          <li key={step.n} className="text-sm text-[var(--text-primary)]">
            <span className="mr-2 inline-flex h-5 w-5 items-center justify-center rounded bg-zinc-100 text-xs font-semibold tabular-nums text-[var(--text-primary)]">
              {step.n}
            </span>
            <span className="font-medium">{step.action}</span>
            <span className="ml-1 text-[var(--text-secondary)]">— {step.detail}</span>
          </li>
        ))}
      </ol>

      <div className="mt-4 grid gap-4 border-t border-[var(--border-subtle)] pt-4 text-sm sm:grid-cols-2">
        <div>
          <p className="text-xs font-semibold text-emerald-700">해야 할 것</p>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-[var(--text-secondary)]">
            {data.rules.do.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
        </div>
        <div>
          <p className="text-xs font-semibold text-red-700">하지 말 것</p>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-[var(--text-secondary)]">
            {data.rules.dont.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  )
}
