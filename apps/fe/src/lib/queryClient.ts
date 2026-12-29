import { QueryClient } from '@tanstack/react-query'
import { ApiError } from '../api/client'

function shouldRetry(failureCount: number, error: unknown): boolean {
  // 4xx(404 등)는 재시도해도 결과가 같다. 숨은 탭에서 재시도 대기(paused)에
  // 빠져 영구 로딩이 되지 않도록 즉시 실패 처리한다. 5xx/네트워크 오류는 1회 재시도.
  if (error instanceof ApiError && error.status !== undefined && error.status < 500) {
    return false
  }
  return failureCount < 1
}

// 서버 상태는 이 QueryClient로만 관리한다. Zustand에는 클라이언트 상태만 둔다.
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: shouldRetry,
      refetchOnWindowFocus: false,
    },
  },
})
