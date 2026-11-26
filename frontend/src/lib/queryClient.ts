import { QueryClient } from '@tanstack/react-query'

// 서버 상태는 이 QueryClient로만 관리한다. Zustand에는 클라이언트 상태만 둔다.
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})
