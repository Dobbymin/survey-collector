import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { fetchSurvey, fetchSurveys, type SurveyListParams } from '../api/surveys'

export function surveysListKey(params: SurveyListParams) {
  return ['surveys', params] as const
}

export function useSurveys(params: SurveyListParams) {
  return useInfiniteQuery({
    queryKey: surveysListKey(params),
    queryFn: ({ pageParam }) => fetchSurveys({ ...params, page: pageParam }),
    initialPageParam: 1,
    getNextPageParam: (last) => (last.page * last.limit < last.total ? last.page + 1 : undefined),
  })
}

export function useSurvey(id: number) {
  return useQuery({
    queryKey: ['survey', id] as const,
    queryFn: () => fetchSurvey(id),
    enabled: Number.isInteger(id) && id > 0,
  })
}
