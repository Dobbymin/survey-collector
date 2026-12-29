import { getJson, takeReadyInitial } from './client'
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
  return getJson<SurveyListResponse>('/surveys', params)
}

export async function fetchSurvey(id: number): Promise<Survey> {
  return getJson<Survey>(`/surveys/${id}`)
}

export const INITIAL_SURVEY_PARAMS = {
  search: '',
  scope: 'recommended',
  sort: 'deadline',
  limit: 12,
} satisfies SurveyListParams

export function takeInitialSurveyPage() {
  const url = '/api/surveys?search=&scope=recommended&sort=deadline&limit=12&page=1'
  return takeReadyInitial<SurveyListResponse>(url, (body): body is SurveyListResponse => {
    if (!body || typeof body !== 'object') return false
    const page = body as Partial<SurveyListResponse>
    return Array.isArray(page.items) && page.page === 1 && page.limit === INITIAL_SURVEY_PARAMS.limit
      && typeof page.total === 'number' && page.total >= page.items.length && page.items.length <= page.limit
  })
}
