import type { AdminSurvey, CollectResult } from '../types/api'

let authorization: string | null = null
export function clearAdminAuthorization() { authorization = null }

async function request<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const headers: Record<string, string> = {}
  if (authorization) headers.Authorization = authorization
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const response = await fetch('/api/admin' + path, {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body), cache: 'no-store',
  })
  if (response.status === 401) clearAdminAuthorization()
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    const detail = data?.detail
    throw Error(typeof detail === 'string' ? detail : detail?.message || `운영자 요청 실패 (${response.status})`)
  }
  return response.json() as Promise<T>
}
export async function authenticateAdmin(username: string, password: string) {
  if (location.protocol !== 'https:' && !['localhost', '127.0.0.1', '[::1]'].includes(location.hostname)) throw Error('HTTPS 연결에서만 운영자 인증을 사용할 수 있어요.')
  authorization = 'Basic ' + btoa(username + ':' + password)
  try { await request('/session') } catch (error) { clearAdminAuthorization(); throw error }
}
export function fetchAdminSurveys(search: string, page = 1) {
  const params = new URLSearchParams({search, page: String(page)})
  return request<{items: Pick<AdminSurvey, 'id' | 'title' | 'deadline' | 'status' | 'participation_status'>[];total:number;page:number;limit:number}>('/surveys?' + params)
}
export const fetchAdminSurvey = (id: number) => request<AdminSurvey>(`/surveys/${id}`)
export const deleteSurvey = (id: number) => request<{deleted: boolean; id: number}>(`/surveys/${id}`, 'DELETE')
export const generateInstruction = (id: number) => request<AdminSurvey>(`/surveys/${id}/instruction`, 'POST')
export const collectSurvey = (sourceUrl: string, sourceText: string) => request<CollectResult>('/collect', 'POST', {source_url: sourceUrl, source_text: sourceText})
