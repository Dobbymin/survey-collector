import { Link, useNavigate, useParams } from 'react-router-dom'
import { useSurvey } from '../hooks/useSurveys'
import { useDeleteSurvey } from '../hooks/useParticipation'
import { SafeLink } from '../components/SafeLink'
import { CopyLinkButton } from '../features/surveys/CopyLinkButton'
import { ProgressBadge, StatusBadge } from '../features/participation/StatusBadge'
import { ParticipationPanel } from '../features/participation/ParticipationPanel'
import { ParticipationConditions } from '../features/participation/ParticipationConditions'
import { QueryError } from '../components/QueryState'
import { SurveyDetailSkeleton } from '../components/Skeleton'

export function SurveyDetailPage() {
  const params = useParams()
  const navigate = useNavigate()
  const surveyId = Number(params.id)
  const { data: survey, isPending, isError, error, refetch } = useSurvey(surveyId)
  const deleteMutation = useDeleteSurvey()

  if (Number.isNaN(surveyId) || surveyId <= 0) {
    return <QueryError message="잘못된 설문 주소입니다." />
  }
  if (isPending) return <SurveyDetailSkeleton />
  if (isError || !survey)
    return (
      <QueryError
        message="설문 정보를 불러오지 못했습니다."
        detail={(error as Error | undefined)?.message}
        onRetry={() => void refetch()}
      />
    )

  const title = survey.title?.trim() || '제목 없는 설문'

  return (
    <article
      data-survey-id={String(survey.id)}
      data-status={survey.participation_status}
      data-deadline={survey.deadline_sort ?? ''}
      className="space-y-4"
    >
      <div>
        <Link
          to="/surveys"
          className="inline-flex items-center text-sm font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
        >
          ← 설문 목록
        </Link>
      </div>

      <header className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-4 md:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <h1 className="text-lg font-semibold tracking-tight text-[var(--text-primary)]">
            {title}
          </h1>
          <div className="flex shrink-0 items-center gap-2">
            <ProgressBadge deadlineSort={survey.deadline_sort} />
            <StatusBadge status={survey.participation_status} />
          </div>
        </div>
        {survey.description && (
          <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
            {survey.description}
          </p>
        )}
        <dl className="mt-4 space-y-1 text-xs text-[var(--text-muted)]">
          <div className="flex gap-2">
            <dt className="w-16 shrink-0">마감일</dt>
            <dd className="tabular-nums text-[var(--text-secondary)]">
              {survey.deadline || survey.deadline_sort || '미정'}
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="w-16 shrink-0">수집일</dt>
            <dd className="tabular-nums text-[var(--text-secondary)]">{survey.collected_at}</dd>
          </div>
          {survey.updated_at && (
            <div className="flex gap-2">
              <dt className="w-16 shrink-0">최근 수정</dt>
              <dd className="tabular-nums text-[var(--text-secondary)]">{survey.updated_at}</dd>
            </div>
          )}
        </dl>
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <SafeLink
            url={survey.survey_url}
            aria-label={`설문 참여하기: ${title}`}
            className="inline-flex cursor-pointer items-center rounded-md bg-[var(--action-primary-bg)] px-3 py-2 text-xs font-medium text-[var(--action-primary-text)] hover:bg-[var(--action-primary-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 focus-visible:ring-offset-1"
          >
            설문 참여하기
          </SafeLink>
          <SafeLink
            url={survey.source_url}
            aria-label={`원본 게시물 열기: ${title}`}
            className="inline-flex cursor-pointer items-center rounded-md border border-[var(--border-strong)] bg-white px-3 py-2 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--surface-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
          >
            원본 게시물
          </SafeLink>
          <CopyLinkButton
            key={survey.id}
            url={survey.survey_url || survey.source_url}
            label={`설문 링크 복사: ${title}`}
            className="inline-flex cursor-pointer items-center rounded-md border border-[var(--border-strong)] bg-white px-3 py-2 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--surface-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900"
          />
          <button
            type="button"
            onClick={() => {
              if (!window.confirm('이 설문을 목록에서 삭제할까요?')) return
              deleteMutation.mutate(survey.id, { onSuccess: () => navigate('/surveys') })
            }}
            disabled={deleteMutation.isPending}
            aria-label={`설문 삭제: ${title}`}
            className="ml-auto inline-flex cursor-pointer items-center rounded-md border border-red-200 bg-white px-3 py-2 text-xs font-medium text-red-600 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
          >
            삭제
          </button>
        </div>
      </header>

      <ParticipationConditions survey={survey} />
      <ParticipationPanel survey={survey} />

      {survey.source_text && (
        <section className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-4 md:p-6">
          <h2 className="text-sm font-semibold text-[var(--text-primary)]">원본 게시물</h2>
          <pre className="mt-3 whitespace-pre-wrap rounded-md border border-[var(--border-subtle)] bg-[var(--surface-canvas)] p-4 text-sm leading-relaxed text-[var(--text-secondary)]">
            {survey.source_text}
          </pre>
        </section>
      )}
    </article>
  )
}
