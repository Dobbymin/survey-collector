import { Link } from 'react-router-dom'
import type { SurveyListItem } from '../../types/api'
import { SafeLink } from '../../components/SafeLink'
import { StatusBadge } from '../participation/StatusBadge'

export function SurveyCard({ survey }: { survey: SurveyListItem }) {
  return (
    <article className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-start justify-between gap-3">
        <Link
          to={`/surveys/${survey.id}`}
          className="font-semibold text-slate-800 hover:underline"
        >
          {survey.title || '제목 없는 설문'}
        </Link>
        <StatusBadge status={survey.participation_status} />
      </div>
      {survey.description && (
        <p className="mt-2 text-sm leading-relaxed text-slate-600">{survey.description}</p>
      )}
      <p className="mt-3 text-xs text-slate-400">
        마감일: {survey.deadline || '미정'} · 수집일: {survey.collected_at}
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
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
    </article>
  )
}
