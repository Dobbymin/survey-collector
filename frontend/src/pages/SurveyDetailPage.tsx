import { Link, useParams } from 'react-router-dom'
import { useSurvey } from '../hooks/useSurveys'
import { SafeLink } from '../components/SafeLink'
import { StatusBadge } from '../features/participation/StatusBadge'
import { ParticipationPanel } from '../features/participation/ParticipationPanel'
import { ParticipationConditions } from '../features/participation/ParticipationConditions'
import { InstructionPanel } from '../features/participation/InstructionPanel'
import { Loading, QueryError } from '../components/QueryState'

export function SurveyDetailPage() {
  const params = useParams()
  const surveyId = Number(params.id)
  const { data: survey, isPending, isError, error, refetch } = useSurvey(surveyId)

  if (Number.isNaN(surveyId) || surveyId <= 0) {
    return <QueryError message="잘못된 설문 주소입니다." />
  }
  if (isPending) return <Loading message="설문을 불러오는 중..." />
  if (isError || !survey)
    return (
      <QueryError
        message="설문 정보를 불러오지 못했습니다."
        detail={(error as Error | undefined)?.message}
        onRetry={() => void refetch()}
      />
    )

  return (
    <article className="space-y-4">
      <div>
        <Link to="/surveys" className="text-sm text-slate-500 hover:underline">
          ← 설문 목록
        </Link>
      </div>

      <header className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-start justify-between gap-3">
          <h1 className="text-lg font-bold text-slate-800">
            {survey.title || '제목 없는 설문'}
          </h1>
          <StatusBadge status={survey.participation_status} />
        </div>
        {survey.description && (
          <p className="mt-2 text-sm leading-relaxed text-slate-600">{survey.description}</p>
        )}
        <dl className="mt-4 space-y-1 text-xs text-slate-400">
          <div>마감일: {survey.deadline || '미정'}</div>
          <div>수집일: {survey.collected_at}</div>
          {survey.updated_at && <div>최근 수정: {survey.updated_at}</div>}
        </dl>
        <div className="mt-4 flex flex-wrap gap-2">
          <SafeLink
            url={survey.survey_url}
            className="rounded-lg bg-orange-600 px-3 py-1.5 text-sm text-white hover:bg-orange-700"
          >
            설문 참여하기
          </SafeLink>
          <SafeLink
            url={survey.source_url}
            className="rounded-lg bg-slate-100 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-200"
          >
            원본 게시물
          </SafeLink>
        </div>
      </header>

      <ParticipationConditions survey={survey} />
      <ParticipationPanel survey={survey} />
      <InstructionPanel survey={survey} />

      {survey.source_text && (
        <section className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold text-slate-800">원본 게시물</h2>
          <pre className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-slate-600">
            {survey.source_text}
          </pre>
        </section>
      )}
    </article>
  )
}
