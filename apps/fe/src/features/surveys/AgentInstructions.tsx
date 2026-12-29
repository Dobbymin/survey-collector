import { AgentInstructionsSkeleton, PendingLabel } from '../../components/Skeleton'
import { primaryAction, secondaryAction } from '../../components/design'
import { useState } from 'react'
import { useAgentInstructions } from '../../hooks/useAgentInstructions'
import { QueryError } from '../../components/QueryState'

export function AgentInstructions({ soon = false }: { soon?: boolean }) {
  const { data, isPending, isFetching, isError, refetch } = useAgentInstructions()
  const [copied, setCopied] = useState<'idle' | 'success' | 'error'>('idle')
  const [expanded, setExpanded] = useState(false)
  const [copying, setCopying] = useState(false)
  const prompt = soon ? data?.soon_request : data?.request
  async function copy() {
    if (!prompt || copying) return
    setCopying(true)
    try { await navigator.clipboard.writeText(prompt); setCopied('success') }
    catch { setCopied('error'); setExpanded(true) }
    finally { setCopying(false) }
  }
  return <section className="survey-agent-panel space-y-3" aria-busy={isFetching || copying}>
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="survey-section-title">AI에게 설문 참여 맡기기</h2>
      <a className="survey-document-link" href="/agent.md" target="_blank" rel="noopener noreferrer">설문 안내 문서</a>
    </div>
    {isPending && <AgentInstructionsSkeleton />}
    {isError && <QueryError message="요청문을 불러오지 못했어요." onRetry={() => void refetch()} />}
    {prompt && <>
      <p className={`survey-agent-preview break-words text-base text-[var(--text-secondary)] ${expanded ? '' : 'line-clamp-3'}`}>{prompt}</p>
      <div className="survey-agent-actions flex flex-wrap gap-2">
        <button type="button" onClick={() => void copy()} disabled={copying || isFetching} className={primaryAction}><PendingLabel pending={copying || isFetching} label="요청문 복사" waiting={copying ? "복사 중이에요." : "요청문을 갱신하고 있어요."} /></button>
        <button type="button" onClick={() => setExpanded(!expanded)} aria-expanded={expanded} className={secondaryAction}>{expanded ? '접기' : '전문 보기'}</button>
      </div>
      {copied === 'success' && <p role="status" className="text-sm">복사했어요. 사용 중인 AI에 붙여넣으세요.</p>}
      {copied === 'error' && <p role="alert" className="text-sm text-red-700">복사하지 못했어요. 위 요청문을 직접 선택해 복사하세요.</p>}
    </>}
  </section>
}
