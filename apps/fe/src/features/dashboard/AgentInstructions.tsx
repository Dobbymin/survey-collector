import { useState } from 'react'
import { useAgentInstructions } from '../../hooks/useAgentInstructions'
import { QueryError } from '../../components/QueryState'

export function AgentInstructions({ soon = false }: { soon?: boolean }) {
  const { data, isPending, isError, refetch } = useAgentInstructions()
  const [copied, setCopied] = useState<'idle' | 'success' | 'error'>('idle')
  const [expanded, setExpanded] = useState(false)
  const prompt = soon ? data?.soon_request : data?.request
  async function copy() {
    if (!prompt) return
    try { await navigator.clipboard.writeText(prompt); setCopied('success') }
    catch { setCopied('error'); setExpanded(true) }
  }
  return <section className="rounded-lg border border-[var(--border-subtle)] border-l-4 border-l-[var(--action-primary-bg)] bg-white px-3 py-3 sm:px-4 space-y-2">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="font-semibold text-base">AI에게 설문 참여 맡기기</h2>
      <a className="text-sm underline" href="/agent.md" target="_blank" rel="noopener noreferrer">설문 안내 문서</a>
    </div>
    {isPending && <p role="status">요청문을 불러오는 중이에요.</p>}
    {isError && <QueryError message="요청문을 불러오지 못했어요." onRetry={() => void refetch()} />}
    {prompt && <>
      <p className={`break-words text-sm leading-relaxed text-[var(--text-secondary)] ${expanded ? '' : 'line-clamp-3'}`}>{prompt}</p>
      <div className="flex flex-wrap gap-2">
        <button type="button" onClick={() => void copy()} className="rounded-lg bg-[var(--action-primary-bg)] text-white px-4 py-2 text-sm font-medium min-h-11 hover:bg-[var(--action-primary-hover)]">요청문 복사</button>
        <button type="button" onClick={() => setExpanded(!expanded)} aria-expanded={expanded} className="rounded-lg border border-[var(--border-strong)] px-3 py-2 text-sm min-h-11 hover:bg-[var(--surface-hover)]">{expanded ? '접기' : '전문 보기'}</button>
      </div>
      {copied === 'success' && <p role="status" className="text-sm">복사했어요. 사용 중인 AI에 붙여넣으세요.</p>}
      {copied === 'error' && <p role="alert" className="text-sm text-red-700">복사하지 못했어요. 위 요청문을 직접 선택해 복사하세요.</p>}
    </>}
  </section>
}
