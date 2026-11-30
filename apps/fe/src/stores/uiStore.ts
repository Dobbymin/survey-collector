import { create } from 'zustand'
import type { LoginFilter, ParticipationStatus, ProgressStatus, SurveySort } from '../types/api'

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
  progressFilter: ProgressStatus | ''
  loginFilter: LoginFilter | ''
  sort: SurveySort
  setSearch: (value: string) => void
  setStatusFilter: (value: ParticipationStatus | '') => void
  setProgressFilter: (value: ProgressStatus | '') => void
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
  statusFilter: '',
  progressFilter: '',
  loginFilter: '',
  sort: 'recent',
  setSearch: (search) => set({ search }),
  setStatusFilter: (statusFilter) => set({ statusFilter }),
  setProgressFilter: (progressFilter) => set({ progressFilter }),
  setLoginFilter: (loginFilter) => set({ loginFilter }),
  setSort: (sort) => set({ sort }),
}))
