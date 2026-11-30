import { SNS_PLATFORM_LABELS, type SnsPlatform, type SurveyListItem } from '../../types/api'

// 참여 조건 태그: 정적 배지(버튼 아님). 로그인 → 보상 → SNS → 유튜브 순서로 표시한다.
const BADGE = 'inline-block shrink-0 select-none rounded px-2 py-0.5 text-[11px] font-medium'

export function loginLabel(value: number | null): string {
  if (value === 1) return '로그인 필요'
  if (value === 0) return '로그인 불필요'
  return '로그인 미확인'
}

const LOGIN_STYLES = {
  required: 'bg-amber-50 text-amber-800',
  free: 'bg-emerald-50 text-emerald-700',
  unknown: 'bg-zinc-100 text-zinc-500',
} as const

export function platformLabels(platforms: SnsPlatform[]): string {
  return platforms.map((p) => SNS_PLATFORM_LABELS[p] ?? p).join('·')
}

type Conditions = Pick<SurveyListItem, 'requires_login' | 'has_reward' | 'sns_platforms' | 'requires_sns_post'>

export function ConditionBadges({ survey }: { survey: Conditions }) {
  const login =
    survey.requires_login === 1 ? 'required' : survey.requires_login === 0 ? 'free' : 'unknown'
  const platforms = survey.sns_platforms ?? []
  const needsYoutube = platforms.includes('youtube')
  const snsOnly = platforms.filter((p) => p !== 'youtube')
  const needsSns = snsOnly.length > 0 || (survey.requires_sns_post === 1 && platforms.length === 0)

  return (
    <div className="flex flex-wrap items-center gap-1.5" aria-label="참여 조건">
      <span className={`${BADGE} ${LOGIN_STYLES[login]}`}>{loginLabel(survey.requires_login)}</span>
      <span
        className={`${BADGE} ${survey.has_reward === 1 ? 'bg-blue-50 text-blue-700' : 'bg-zinc-100 text-zinc-500'}`}
      >
        {survey.has_reward === 1 ? '보상 있음' : '보상 없음'}
      </span>
      {needsSns && (
        <span className={`${BADGE} bg-violet-50 text-violet-700`}>
          SNS 필요{snsOnly.length > 0 ? `: ${platformLabels(snsOnly)}` : ''}
        </span>
      )}
      {needsYoutube && <span className={`${BADGE} bg-red-50 text-red-700`}>유튜브 필요</span>}
    </div>
  )
}
