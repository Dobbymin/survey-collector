// 백엔드 FastAPI 응답과 일관성을 유지하는 프론트엔드 타입 정의.
export const PARTICIPATION_STATUSES = [
  'NOT_STARTED',
  'IN_PROGRESS',
  'COMPLETED',
  'INELIGIBLE',
  'EXPIRED',
  'FAILED',
] as const

export type ParticipationStatus = (typeof PARTICIPATION_STATUSES)[number]

export type ProgressStatus = 'OPEN' | 'CLOSED' | 'UNKNOWN'
// 목록 필터 값. ACTIVE = 마감 제외(진행중 + 마감 미정), '' = 전체
export type ProgressFilter = ProgressStatus | 'ACTIVE' | ''

const kstDateFormatter = new Intl.DateTimeFormat('en-US', { timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit' })

export function getLocalTodayIso(): string {
  const parts = kstDateFormatter.formatToParts(new Date())
  const part = (name: string) => parts.find(p => p.type === name)?.value ?? ''
  return `${part('year')}-${part('month')}-${part('day')}`
}

export function getProgressStatus(deadlineSort: string | null): ProgressStatus {
  if (!deadlineSort) return 'UNKNOWN'
  return deadlineSort < getLocalTodayIso() ? 'CLOSED' : 'OPEN'
}

export const PROGRESS_LABELS: Record<ProgressStatus, string> = {
  OPEN: '진행중',
  CLOSED: '마감',
  UNKNOWN: '마감 미정',
}

export const STATUS_LABELS: Record<ParticipationStatus, string> = {
  NOT_STARTED: '미참여',
  IN_PROGRESS: '미참여',
  COMPLETED: '참여 완료',
  INELIGIBLE: '미참여',
  EXPIRED: '미참여',
  FAILED: '미참여',
}

export type SurveySort = 'recent' | 'deadline' | 'deadline_desc'

// 로그인 필요 여부 필터 (API requires_login 쿼리). '' = 전체
export type LoginFilter = 'true' | 'false' | 'unknown'

// 백엔드 survey_meta.SNS_PLATFORMS와 같은 순서·값
export const SNS_PLATFORM_LABELS = {
  x: 'X',
  instagram: '인스타그램',
  youtube: '유튜브',
  facebook: '페이스북',
  tiktok: '틱톡',
  threads: '스레드',
  naver_blog: '네이버 블로그',
  kakao: '카카오',
  other: '기타 SNS',
} as const

export type SnsPlatform = keyof typeof SNS_PLATFORM_LABELS

export interface SurveyListItem {
  id: number
  source_url: string | null
  source_author?: string | null
  source_posted_at?: string | null
  title: string | null
  description: string | null
  survey_url: string | null
  deadline: string | null
  deadline_sort: string | null
  collected_at: string
  progress: ProgressStatus
  deadline_at: string | null
  // 참여 조건 메타데이터 — 1=필요, 0=불필요, null=미확인
  requires_login: number | null
  requires_sns_post: number | null
  sns_post_details: string | null
  // 필요한 SNS/유튜브 플랫폼 (없으면 빈 배열)
  sns_platforms: SnsPlatform[]
  eligibility: string | null
  personal_data_required: number | null
  // 보상 여부: 항상 1(있음) 또는 0(없음)
  has_reward: number
  reward: string | null
}

export type Survey = SurveyListItem

export interface AdminSurvey extends Omit<SurveyListItem, 'progress' | 'deadline_at'> {
  status: string
  participation_status: ParticipationStatus
  source_text: string
  source_author: string | null
  source_posted_at: string | null
  confidence: number | null
  participation_notes: string | null
  pickle_instruction: string | null
  participation_started_at: string | null
  participation_completed_at: string | null
  updated_at: string | null
}

export interface SurveyListResponse {
  items: SurveyListItem[]
  total: number
  page: number
  limit: number
}

export interface SurveyStats {
  total: number
  valid_ids: number[]
  open_count: number
  closed_count: number
  unknown_deadline_count: number
}

export interface CollectResult {
  saved: boolean
  message: string
  data: Record<string, unknown> | null
}

// GET /api/agent-instructions 응답 — 백엔드 main.AGENT_INSTRUCTIONS가 단일 출처
export interface AgentStep {
  n: number
  action: string
  detail: string
}

export interface AgentInstructions {
  version: number
  audience: string
  request: string
  soon_request: string
  document_url: string
  summary: string
  eligible_statuses: ParticipationStatus[]
  skip_statuses: Partial<Record<ParticipationStatus, string>>
  steps: AgentStep[]
  rules: { do: string[]; dont: string[] }
  api: {
    instructions: string
    list_surveys: string
    survey_detail: string
    participation_statuses: ParticipationStatus[]
  }
}
