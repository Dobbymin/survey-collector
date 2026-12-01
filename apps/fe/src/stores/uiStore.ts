import { create } from 'zustand'
import type { LoginFilter, ParticipationStatus, ProgressFilter, SurveySort } from '../types/api'

interface UiState {
  sidebarOpen: boolean
  toggleSidebar: () => void
  closeSidebar: () => void
  collectModalOpen: boolean
  openCollectModal: () => void
  closeCollectModal: () => void
  // 목록 화면의 임시 필터 상태. 조회 결과 자체는 TanStack Query가 관리한다.
  search: string
  statusFilter: ParticipationStatus | ''
  progressFilter: ProgressFilter
  loginFilter: LoginFilter | ''
  sort: SurveySort
  setSearch: (value: string) => void
  setStatusFilter: (value: ParticipationStatus | '') => void
  setProgressFilter: (value: ProgressFilter) => void
  setLoginFilter: (value: LoginFilter | '') => void
  setSort: (value: SurveySort) => void
}

export const useUiStore = create<UiState>((set) => ({
  sidebarOpen: false,
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
  closeSidebar: () => set({ sidebarOpen: false }),
  collectModalOpen: false,
  openCollectModal: () => set({ collectModalOpen: true }),
  closeCollectModal: () => set({ collectModalOpen: false }),
  search: '',
  // 기본값: 지금 참여할 설문(미참여, 마감 제외, 마감일순)
  statusFilter: 'NOT_STARTED',
  progressFilter: 'ACTIVE',
  loginFilter: '',
  sort: 'deadline',
  setSearch: (search) => set({ search }),
  setStatusFilter: (statusFilter) => set({ statusFilter }),
  setProgressFilter: (progressFilter) => set({ progressFilter }),
  setLoginFilter: (loginFilter) => set({ loginFilter }),
  setSort: (sort) => set({ sort }),
}))
