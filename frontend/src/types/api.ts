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

export const STATUS_LABELS: Record<ParticipationStatus, string> = {
  NOT_STARTED: '미참여',
  IN_PROGRESS: '진행 중',
  COMPLETED: '참여 완료',
  INELIGIBLE: '참여 불가',
  EXPIRED: '마감',
  FAILED: '실패',
}

export type SurveySort = 'recent' | 'deadline' | 'deadline_desc'

export interface SurveyListItem {
  id: number
  source_url: string
  title: string | null
  description: string | null
  survey_url: string | null
  deadline: string | null
  deadline_sort: string | null
  collected_at: string
  status: string
  participation_status: ParticipationStatus
}

export interface Survey extends SurveyListItem {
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
  active: number
  not_started: number
  in_progress: number
  completed: number
  ineligible: number
  expired: number
  failed: number
}

export interface CollectResult {
  saved: boolean
  message: string
  data: Record<string, unknown> | null
}
