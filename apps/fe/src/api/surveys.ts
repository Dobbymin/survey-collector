import { apiClient } from './axios'
import type {
  CollectResult,
  LoginFilter,
  ParticipationStatus,
  Survey,
  SurveyListResponse,
  SurveySort,
} from '../types/api'

export interface SurveyListParams {
  search?: string
  status?: ParticipationStatus | ''
  sort?: SurveySort
  // 생략(undefined)하면 전체. 빈 문자열은 보내지 않는다 (API가 422로 거부).
  requires_login?: LoginFilter
  // true면 마감 지난 설문 제외 (마감 미정은 포함)
  open?: boolean
  progress?: 'open' | 'closed' | 'unknown'
  page?: number
  limit?: number
}

export async function fetchSurveys(params: SurveyListParams): Promise<SurveyListResponse> {
  const { data } = await apiClient.get<SurveyListResponse>('/surveys', { params })
  return data
}

export async function fetchSurvey(id: number): Promise<Survey> {
  const { data } = await apiClient.get<Survey>(`/surveys/${id}`)
  return data
}

export interface ParticipationUpdate {
  participation_status?: ParticipationStatus
  participation_notes?: string
}

export async function updateParticipation(
  id: number,
  payload: ParticipationUpdate,
): Promise<Survey> {
  const { data } = await apiClient.patch<Survey>(`/surveys/${id}/status`, payload)
  return data
}

export async function deleteSurvey(id: number): Promise<{ deleted: boolean; id: number }> {
  const { data } = await apiClient.delete<{ deleted: boolean; id: number }>(`/surveys/${id}`)
  return data
}

// Hermes 분석은 최대 180초까지 걸릴 수 있어 개별 타임아웃을 둔다.
export async function generateInstruction(id: number): Promise<Survey> {
  const { data } = await apiClient.post<Survey>(`/surveys/${id}/instruction`, null, {
    timeout: 200_000,
  })
  return data
}

export async function collectSurvey(sourceUrl: string, sourceText: string): Promise<CollectResult> {
  const { data } = await apiClient.post<CollectResult>(
    '/collect',
    { source_url: sourceUrl, source_text: sourceText },
    { timeout: 200_000 },
  )
  return data
}
