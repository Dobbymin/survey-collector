import { PendingLabel } from '../../components/Skeleton'
import { rowSlots, compactAction, compactOutlineAction } from '../../components/design'
import { Link } from 'react-router-dom'
import { getLocalTodayIso, type SurveyListItem } from '../../types/api'
import { SafeLink } from '../../components/SafeLink'
import { useParticipationStore } from '../../stores/participationStore'
import { useUpdateParticipation } from '../../hooks/useParticipation'
import { StatusBadge } from '../participation/StatusBadge'
import { ConditionBadges } from './ConditionBadges'

// 마감 표시: 위 줄은 남은 일수, 아래 줄은 날짜. 오늘·내일 마감만 urgent.
function deadlineSummary(deadlineSort: string | null, raw: string | null) {
  if (!deadlineSort) return { label: '마감 미정', detail: raw?.trim() || null, urgent: false }
  const date = deadlineSort.slice(0, 10)
  const days = Math.round((Date.parse(date) - Date.parse(getLocalTodayIso())) / 86_400_000)
  if (days < 0) return { label: '마감', detail: date, urgent: false }
  return { label: days === 0 ? 'D-Day' : `D-${days}`, detail: date, urgent: days <= 1 }
}

function extractSourceLabel(sourceUrl: string | null, sourceAuthor?: string | null): string {
  const author = sourceAuthor?.trim()
  if (author) {
    return author.startsWith('@') ? author : `@${author}`
  }

  try {
    return new URL(sourceUrl ?? '').hostname.replace(/^www\./, '')
  } catch {
    return '출처 미상'
  }
}

function rewardLabel(survey: SurveyListItem): string {
  if (survey.has_reward !== 1) return '보상 없음'
  return survey.reward?.trim() || '보상 있음 (내용 미기재)'
}

export function SurveyCard({ survey }: { survey: SurveyListItem }) {
  const updateMutation = useUpdateParticipation(survey.id)

  const title = survey.title?.trim() || '제목 없는 설문'
  const progress = survey.progress
  const isCompleted = useParticipationStore(state => Boolean(state.records[survey.id]))
  const status = isCompleted ? 'COMPLETED' : 'NOT_STARTED'
  const sourceLabel = extractSourceLabel(survey.source_url, survey.source_author)
  const deadline = progress === 'CLOSED' ? {label: '마감', detail: survey.deadline, urgent: false} : deadlineSummary(progress === 'UNKNOWN' ? null : survey.deadline_sort, survey.deadline)
  const reward = rewardLabel(survey)

  return (
    <article
      data-survey-id={String(survey.id)}
      data-status={status}
      data-progress={progress}
      data-deadline={survey.deadline_sort ?? ''}
      data-source={sourceLabel}
      data-reward={survey.reward ?? ''}
      data-has-reward={String(survey.has_reward)}
      data-requires-login={survey.requires_login === null ? 'unknown' : String(survey.requires_login)}
      data-sns-platforms={(survey.sns_platforms ?? []).join(',')}
      className={rowSlots.root + " survey-row"}
    >
      <div className={rowSlots.content + " min-w-0"}>
        <p
          title={reward}
          className={`survey-reward line-clamp-2 break-words sm:line-clamp-1 ${
            survey.has_reward === 1 ? 'text-[var(--text-primary)]' : 'text-[var(--text-muted)]'
          }`}
        >
          {reward}
        </p>
        <div className="survey-meta flex min-w-0 flex-wrap items-center">
          <Link
            to={`/surveys/${survey.id}`}
            aria-label={`설문 상세 보기: ${title}`}
            title={title}
            className={rowSlots.title + " survey-row-title"}
          >
            {title}
          </Link>
          <span className="max-w-full truncate">{sourceLabel}</span>
          {isCompleted && <StatusBadge status={status} />}
          <ConditionBadges survey={survey} />
        </div>
      </div>

      <p className="text-right tabular-nums">
        <span
          className={`block text-base font-bold ${deadline.urgent ? 'text-red-600' : 'text-[var(--text-primary)]'}`}
        >
          {deadline.label}
        </span>
        {deadline.detail && (
          <time
            dateTime={survey.deadline_sort?.slice(0, 10)}
            title={deadline.detail}
            className="block max-w-28 truncate text-xs text-[var(--text-muted)]"
          >
            {deadline.detail}
          </time>
        )}
      </p>

      <div className="survey-row-actions flex flex-wrap items-center justify-end gap-2">
        <SafeLink
          url={survey.survey_url}
          aria-label={`설문 열기: ${title}`}
          className={compactAction}
        >
          설문 열기
        </SafeLink>
        <button
          type="button"
          onClick={() =>
            updateMutation.mutate({
              participation_status: isCompleted ? 'NOT_STARTED' : 'COMPLETED',
            })
          }
          disabled={updateMutation.isPending}
          aria-label={isCompleted ? `미참여로 변경: ${title}` : `참여 완료로 표시: ${title}`}
          className={compactOutlineAction}
        >
          <PendingLabel pending={updateMutation.isPending} label={isCompleted ? '미참여로' : '완료 처리'} waiting="참여 상태 저장 중이에요." />
        </button>
        {updateMutation.isError && <p role="alert" className="basis-full text-xs text-red-600">{updateMutation.error.message}</p>}
      </div>
    </article>
  )
}
