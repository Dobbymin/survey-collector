import { SNS_PLATFORM_LABELS, type SnsPlatform, type SurveyListItem } from '../../types/api'

// 참여 조건 태그: 정적 배지(버튼 아님). 필요 여부가 확인된 것만 로그인 → SNS → 유튜브 순서로 표시한다.
// 미확인은 행마다 반복하지 않고 목록 상단에서 한 번 안내한다.
const BADGE = 'inline-block shrink-0 select-none rounded px-2 py-0.5 text-[11px] font-medium'
const NEUTRAL = `${BADGE} bg-zinc-100 text-[var(--text-secondary)]`

export function platformLabels(platforms: SnsPlatform[]): string {
  return platforms.map((p) => SNS_PLATFORM_LABELS[p] ?? p).join('·')
}

type Conditions = Pick<SurveyListItem, 'requires_login' | 'sns_platforms' | 'requires_sns_post'>

export function ConditionBadges({ survey }: { survey: Conditions }) {
  const platforms = survey.sns_platforms ?? []
  const needsYoutube = platforms.includes('youtube')
  const snsOnly = platforms.filter((p) => p !== 'youtube')
  const needsSns = snsOnly.length > 0 || (survey.requires_sns_post === 1 && platforms.length === 0)
  const snsFree = survey.requires_sns_post === 0 && platforms.length === 0

  return (
    <span className="flex flex-wrap items-center gap-1.5" aria-label="참여 조건">
      {survey.requires_login === 1 && <span className={NEUTRAL}>로그인 필요</span>}
      {needsSns && (
        <span className={NEUTRAL}>
          SNS 필요{snsOnly.length > 0 ? `: ${platformLabels(snsOnly)}` : ''}
        </span>
      )}
      {needsYoutube && <span className={NEUTRAL}>유튜브 필요</span>}
      {survey.requires_login === 0 && <span className={NEUTRAL}>로그인 불필요</span>}
      {snsFree && <span className={NEUTRAL}>SNS 불필요</span>}
    </span>
  )
}
