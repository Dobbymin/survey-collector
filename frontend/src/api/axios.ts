import axios, { AxiosError } from 'axios'

export class ApiError extends Error {
  readonly status?: number

  constructor(message: string, status?: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export const apiClient = axios.create({
  baseURL: '/api',
  timeout: 30_000,
})

// 공통 오류 처리: FastAPI의 {detail} 응답을 ApiError로 변환한다.
// 요청 인터셉터는 인증 도입 전까지 추가할 내용이 없다.
apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ detail?: string }>) => {
    const message =
      error.response?.data?.detail ??
      (error.code === 'ECONNABORTED' ? '요청 시간이 초과되었습니다' : error.message)
    return Promise.reject(new ApiError(message, error.response?.status))
  },
)
