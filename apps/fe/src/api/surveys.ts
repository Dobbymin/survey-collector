import { apiClient } from './axios'
import type {
  LoginFilter,
  Survey,
  SurveyListResponse,
  SurveySort,
} from '../types/api'

export interface SurveyListParams {
  search?: string
  scope?: 'recommended' | 'soon' | 'all' | 'unfiltered'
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
