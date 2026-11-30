import { useQuery } from '@tanstack/react-query'
import { fetchSurvey, fetchSurveys, type SurveyListParams } from '../api/surveys'

export function surveysListKey(params: SurveyListParams) {
  return ['surveys', params] as const
}

export function useSurveys(params: SurveyListParams) {
  return useQuery({
    queryKey: surveysListKey(params),
    queryFn: () => fetchSurveys(params),
  })
}

export function useSurvey(id: number) {
  return useQuery({
    queryKey: ['survey', id] as const,
    queryFn: () => fetchSurvey(id),
    enabled: Number.isInteger(id) && id > 0,
  })
}
