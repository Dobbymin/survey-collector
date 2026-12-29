export class ApiError extends Error {
  readonly status?: number

  constructor(message: string, status?: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

type FetchResult = { response: Response; body?: unknown; parsed?: boolean } | { error: unknown }
type PendingRequest = {
  url: string
  controller: AbortController
  timer: number
  startedAt: number
  result: Promise<FetchResult>
  ready?: FetchResult
}

declare global {
  interface Window {
    __surveyInitialRequest?: PendingRequest
    __surveyAppStarted?: boolean
    __surveyPreviewPaint?: Promise<void>
  }
}

function startRequest(url: string): PendingRequest {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), 30_000)
  const result = fetch(url, { signal: controller.signal }).then(
    response => ({ response }),
    error => ({ error }),
  )
  return { url, controller, timer, result, startedAt: performance.now() }
}

function detailMessage(detail: unknown): string | undefined {
  if (typeof detail === 'string') return detail
  if (detail && typeof detail === 'object' && 'message' in detail) {
    const message = (detail as { message?: unknown }).message
    if (typeof message === 'string') return message
  }
  return undefined
}

export async function getJson<T>(path: string, params?: object): Promise<T> {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value !== undefined && value !== null) query.set(key, String(value))
  }
  const encoded = query.toString()
  const url = '/api' + path + (encoded ? '?' + encoded : '')
  const initial = window.__surveyInitialRequest
  const usable = initial && initial.url === url && performance.now() - initial.startedAt < 30_000
  if (initial) {
    delete window.__surveyInitialRequest
    if (!usable) {
      initial.controller.abort()
      window.clearTimeout(initial.timer)
    }
  }
  const pending = usable ? initial : startRequest(url)
  try {
    const result = await pending.result
    if ('error' in result) throw result.error
    const response = result.response
    let body: unknown = result.body
    if (result.parsed === undefined) {
      try {
        body = await response.json()
      } catch (error) {
        if (pending.controller.signal.aborted) throw error
        if (response.ok) throw new ApiError('응답 데이터를 읽지 못했어요.', response.status)
      }
    } else if (!result.parsed && response.ok) {
      throw new ApiError('응답 데이터를 읽지 못했어요.', response.status)
    }
    if (!response.ok) {
      const detail = body && typeof body === 'object' && 'detail' in body ? body.detail : undefined
      throw new ApiError(detailMessage(detail) ?? "요청에 실패했어요. (" + response.status + ")", response.status)
    }
    return body as T
  } catch (error) {
    if (error instanceof ApiError) throw error
    throw new ApiError(pending.controller.signal.aborted
      ? '요청 시간이 초과되었습니다'
      : '네트워크 요청에 실패했습니다.')
  } finally {
    window.clearTimeout(pending.timer)
  }
}

export function takeReadyInitial<T>(url: string, isValid: (body: unknown) => body is T) {
  const initial = window.__surveyInitialRequest
  const ready = initial?.ready
  if (!initial || initial.url !== url || !ready || !('response' in ready)
      || !ready.response.ok || !ready.parsed || !isValid(ready.body)
      || initial.controller.signal.aborted || performance.now() - initial.startedAt >= 30_000) return undefined
  delete window.__surveyInitialRequest
  window.clearTimeout(initial.timer)
  return { data: ready.body, updatedAt: Date.now() - (performance.now() - initial.startedAt) }
}
