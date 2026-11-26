import { apiClient } from './axios'
import type { SurveyStats } from '../types/api'

export async function fetchStats(): Promise<SurveyStats> {
  const { data } = await apiClient.get<SurveyStats>('/stats')
  return data
}
