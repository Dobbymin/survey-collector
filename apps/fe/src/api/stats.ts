import { getJson } from './client'
import type { SurveyStats } from '../types/api'

export async function fetchStats(): Promise<SurveyStats> {
  return getJson<SurveyStats>('/stats')
}
