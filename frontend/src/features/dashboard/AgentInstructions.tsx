import { useAgentInstructions } from '../../hooks/useAgentInstructions'
import { Loading, QueryError } from '../../components/QueryState'

export function AgentInstructions() {
  const { data, isPending, isError, error, refetch } = useAgentInstructions()

  if (isPending) return <Loading message="지침을 불러오는 중..." />
  if (isError || !data)
    return (
      <QueryError
        message="AI Agent 지침을 불러오지 못했습니다."
        detail={(error as Error | undefined)?.message}
        onRetry={() => void refetch()}
      />
    )

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <h2 className="text-lg font-bold text-slate-800">AI Agent 작업 지침</h2>
      <p className="mt-1 text-sm text-slate-600">{data.summary}</p>

      <ol className="mt-4 space-y-2">
        {data.steps.map((step) => (
          <li key={step.n} className="text-sm text-slate-700">
            <span className="mr-2 inline-flex h-5 w-5 items-center justify-center rounded-full bg-orange-100 text-xs font-semibold text-orange-700">
              {step.n}
            </span>
            <span className="font-medium">{step.action}</span>
            <span className="ml-1 text-slate-500">— {step.detail}</span>
          </li>
        ))}
      </ol>

      <div className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <p className="font-medium text-green-700">해야 할 것</p>
          <ul className="mt-1 list-disc pl-5 text-slate-600">
            {data.rules.do.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
        </div>
        <div>
          <p className="font-medium text-red-700">하지 말 것</p>
          <ul className="mt-1 list-disc pl-5 text-slate-600">
            {data.rules.dont.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
        </div>
      </div>

      <details className="mt-4">
        <summary className="cursor-pointer text-sm font-medium text-orange-600 hover:underline">
          구조화된 지침 (JSON) — AI Agent용
        </summary>
        <p className="mt-2 text-xs text-slate-500">
          같은 지침이 API로도 제공됩니다:{' '}
          <a href="/api/agent-instructions" className="text-orange-600 hover:underline">
            /api/agent-instructions
          </a>
        </p>
        <pre className="mt-2 max-h-96 overflow-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100">
          {JSON.stringify(data, null, 2)}
        </pre>
      </details>
    </section>
  )
}
