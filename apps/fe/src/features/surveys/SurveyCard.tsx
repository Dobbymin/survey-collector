import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { getLocalTodayIso, getProgressStatus, type SurveyListItem } from '../../types/api'
import { SafeLink } from '../../components/SafeLink'
import { useDeleteSurvey, useUpdateParticipation } from '../../hooks/useParticipation'
import { ProgressBadge, StatusBadge } from '../participation/StatusBadge'
import { ConditionBadges } from './ConditionBadges'

function pad2(value: number): string {
  return String(value).padStart(2, '0')
}

function formatAbsoluteDateTime(
  primary: string | null | undefined,
  fallback?: string | null,
): { display: string; dateTime?: string } {
  const candidates = [primary, fallback].filter(
    (value): value is string => typeof value === 'string' && value.trim().length > 0,
  )

  for (const raw of candidates) {
    const trimmed = raw.trim()
    const dateOnlyMatch = /^(\d{4})-(\d{2})-(\d{2})$/.exec(trimmed)
    if (dateOnlyMatch) {
      return { display: trimmed, dateTime: trimmed }
    }

    const dateTimeMatch = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/.exec(trimmed)
    if (dateTimeMatch) {
      const [, y, m, d, hh, mm] = dateTimeMatch
      // 타임존 오프셋(Z 또는 +HH:MM)이 포함된 ISO 문자열은 로컬 시각으로 변환한다.
      if (/[Zz]|[+-]\d{2}:?\d{2}$/.test(trimmed)) {
        const parsed = new Date(trimmed)
        if (!Number.isNaN(parsed.getTime())) {
          const formatted = `${parsed.getFullYear()}-${pad2(parsed.getMonth() + 1)}-${pad2(
            parsed.getDate(),
          )} ${pad2(parsed.getHours())}:${pad2(parsed.getMinutes())}`
          return { display: formatted, dateTime: parsed.toISOString() }
        }
      }
      const formatted = `${y}-${m}-${d} ${hh}:${mm}`
      return { display: formatted, dateTime: `${y}-${m}-${d}T${hh}:${mm}` }
    }
  }

  const rawFallback = fallback?.trim() || primary?.trim()
  if (rawFallback) return { display: rawFallback }
  return { display: '미정' }
}

function getDDayLabel(deadlineSort: string | null): string | null {
  if (!deadlineSort) return null
  const datePart = deadlineSort.slice(0, 10)
  if (!/^\d{4}-\d{2}-\d{2}$/.test(datePart)) return null

  const todayPart = getLocalTodayIso()
  const targetMs = Date.parse(`${datePart}T00:00:00Z`)
  const todayMs = Date.parse(`${todayPart}T00:00:00Z`)
  if (Number.isNaN(targetMs) || Number.isNaN(todayMs)) return null

  const diffDays = Math.round((targetMs - todayMs) / 86_400_000)
  if (diffDays === 0) return 'D-Day'
  if (diffDays > 0) return `D-${diffDays}`
  return `D+${Math.abs(diffDays)}`
}

function extractSourceLabel(sourceUrl: string, sourceAuthor?: string | null): string {
  const author = sourceAuthor?.trim()
  if (author) {
    return author.startsWith('@') ? author : `@${author}`
  }

  try {
    return new URL(sourceUrl).hostname.replace(/^www\./, '')
  } catch {
    return '출처 미상'
  }
}

export function SurveyCard({ survey }: { survey: SurveyListItem }) {
  const deleteMutation = useDeleteSurvey()
  const updateMutation = useUpdateParticipation(survey.id)
  const [copied, setCopied] = useState(false)
  const copyTimerRef = useRef<number | null>(null)

  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current)
      }
    }
  }, [])

  const title = survey.title?.trim() || '제목 없는 설문'
  const progress = getProgressStatus(survey.deadline_sort)
  const isCompleted = survey.participation_status === 'COMPLETED'
  const sourceLabel = extractSourceLabel(survey.source_url, survey.source_author)
  const deadlineInfo = formatAbsoluteDateTime(survey.deadline_sort, survey.deadline)
  const collectedInfo = formatAbsoluteDateTime(survey.collected_at)
  const dDayLabel = getDDayLabel(survey.deadline_sort)
  const copyTargetUrl = survey.survey_url || survey.source_url

  const handleDelete = () => {
    if (!window.confirm('이 설문을 목록에서 삭제할까요?')) return
    deleteMutation.mutate(survey.id)
  }

  const handleToggleComplete = () => {
    updateMutation.mutate({
      participation_status: isCompleted ? 'NOT_STARTED' : 'COMPLETED',
    })
  }

  const handleCopyUrl = async () => {
    if (!copyTargetUrl) return
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(copyTargetUrl)
      } else {
        throw new Error('Clipboard API unavailable')
      }
      setCopied(true)
    } catch {
      // clipboard API 미지원 또는 비보안 컨텍스트(http) fallback
      try {
        const textarea = document.createElement('textarea')
        textarea.value = copyTargetUrl
        textarea.setAttribute('readonly', '')
        textarea.style.position = 'fixed'
        textarea.style.opacity = '0'
        document.body.appendChild(textarea)
        textarea.select()
        const ok = document.execCommand('copy')
        textarea.remove()
        setCopied(ok)
      } catch {
        setCopied(false)
        return
      }
    }
    if (copyTimerRef.current !== null) {
      window.clearTimeout(copyTimerRef.current)
    }
    copyTimerRef.current = window.setTimeout(() => setCopied(false), 1500)
  }

  return (
    <article
      data-survey-id={String(survey.id)}
      data-status={survey.participation_status}
      data-progress={progress}
      data-deadline={survey.deadline_sort ?? ''}
      data-source={sourceLabel}
      data-reward={survey.reward ?? ''}
      data-has-reward={String(survey.has_reward)}
      data-requires-login={survey.requires_login === null ? 'unknown' : String(survey.requires_login)}
      data-sns-platforms={(survey.sns_platforms ?? []).join(',')}
      className="border-b border-[var(--border-subtle)] bg-[var(--surface-primary)] px-4 py-3 last:border-b-0 hover:bg-[var(--surface-hover)]/60"
    >
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to={`/surveys/${survey.id}`}
              aria-label={`설문 상세 보기: ${title}`}
              className="text-sm font-semibold text-[var(--text-primary)] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
            >
              {title}
            </Link>
            <ProgressBadge deadlineSort={survey.deadline_sort} />
            <StatusBadge status={survey.participation_status} />
            {dDayLabel && (
              <span className="inline-block shrink-0 select-none rounded bg-zinc-100 px-2 py-0.5 text-[11px] font-medium tabular-nums text-[var(--text-secondary)]">
                {dDayLabel}
              </span>
            )}
            <span className="inline-block shrink-0 select-none rounded bg-zinc-100 px-2 py-0.5 text-[11px] font-medium text-[var(--text-muted)]">
              {sourceLabel}
            </span>
          </div>

          <ConditionBadges survey={survey} />

          {survey.description && (
            <p className="line-clamp-1 text-xs text-[var(--text-secondary)]">
              {survey.description}
            </p>
          )}

          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[var(--text-muted)]">
            <span>
              보상:{' '}
              <span className="font-medium text-[var(--text-primary)]">
                {survey.reward?.trim() || (survey.has_reward === 1 ? '있음 (내용 미기재)' : '없음')}
              </span>
            </span>
            <span>
              마감:{' '}
              <time
                dateTime={deadlineInfo.dateTime}
                className="tabular-nums text-[var(--text-secondary)]"
              >
                {deadlineInfo.display}
              </time>
            </span>
            <span>
              수집:{' '}
              <time dateTime={collectedInfo.dateTime} className="tabular-nums">
                {collectedInfo.display}
              </time>
            </span>
          </div>
        </div>

        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <SafeLink
            url={survey.survey_url}
            aria-label={`설문 열기: ${title}`}
            className="inline-flex cursor-pointer items-center rounded-md bg-[var(--action-primary-bg)] px-3 py-1 text-xs font-medium text-[var(--action-primary-text)] hover:bg-[var(--action-primary-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 focus-visible:ring-offset-1"
          >
            설문 열기
          </SafeLink>
          <button
            type="button"
            onClick={() => void handleCopyUrl()}
            disabled={!copyTargetUrl}
            aria-label={`설문 링크 복사: ${title}`}
            className="inline-flex cursor-pointer items-center rounded-md border border-[var(--border-strong)] bg-white px-3 py-1 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--surface-hover)] disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
          >
            {copied ? '복사됨' : '링크 복사'}
          </button>
          <button
            type="button"
            onClick={handleToggleComplete}
            disabled={updateMutation.isPending}
            aria-label={
              isCompleted ? `미참여로 변경: ${title}` : `참여 완료로 표시: ${title}`
            }
            className="inline-flex cursor-pointer items-center rounded-md border border-[var(--border-strong)] bg-white px-3 py-1 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--surface-hover)] disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
          >
            {isCompleted ? '미참여로' : '완료 처리'}
          </button>
          <SafeLink
            url={survey.source_url}
            aria-label={`원본 게시물 열기: ${title}`}
            className="inline-flex cursor-pointer items-center rounded-md border border-[var(--border-strong)] bg-white px-3 py-1 text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--surface-hover)] hover:text-[var(--text-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
          >
            원본
          </SafeLink>
          <button
            type="button"
            onClick={handleDelete}
            disabled={deleteMutation.isPending}
            aria-label={`설문 삭제: ${title}`}
            className="inline-flex cursor-pointer items-center rounded-md border border-red-200 bg-white px-3 py-1 text-xs font-medium text-red-600 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
          >
            삭제
          </button>
        </div>
      </div>
    </article>
  )
}
