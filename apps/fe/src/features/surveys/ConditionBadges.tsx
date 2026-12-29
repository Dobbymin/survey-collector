import { SNS_PLATFORM_LABELS, type SnsPlatform, type SurveyListItem } from '../../types/api'

export function platformLabels(platforms: SnsPlatform[]): string {
  return platforms.map((p) => SNS_PLATFORM_LABELS[p] ?? p).join(', ')
}

type Conditions = Pick<SurveyListItem, 'requires_login' | 'sns_platforms' | 'requires_sns_post'>

export function ConditionSummary({ survey }: { survey: Conditions }) {
  const platforms = survey.sns_platforms ?? []
  const needsYoutube = platforms.includes('youtube')
  const snsOnly = platforms.filter(p => p !== 'youtube')
  const login = survey.requires_login === 1 ? '로그인 필요' : survey.requires_login === 0 ? '로그인 불필요' : '로그인 미확인'
  let sns = ''
  if (snsOnly.length) sns = 'SNS 필요 (' + platformLabels(snsOnly) + ')'
  else if (survey.requires_sns_post === 1 && !needsYoutube) sns = 'SNS 필요'
  else if (survey.requires_sns_post === 0 && !platforms.length) sns = 'SNS 불필요'
  else if (!needsYoutube) sns = 'SNS 미확인'
  const labels = survey.requires_login === 0 && survey.requires_sns_post === 0 && !platforms.length
    ? ['로그인, SNS 불필요']
    : [login, sns, needsYoutube ? '유튜브 필요' : ''].filter(Boolean)
  return <div className="survey-condition" aria-label="참여 조건">
    <span className="survey-condition-label">조건</span>
    <span className={survey.requires_login === 1 || platforms.length > 0 || survey.requires_sns_post === 1 ? 'survey-condition-required' : ''}>{labels.join(' / ')}</span>
  </div>
}
