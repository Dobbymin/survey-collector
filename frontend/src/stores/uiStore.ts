import { create } from 'zustand'
import type { ParticipationStatus, SurveySort } from '../types/api'

interface UiState {
  sidebarOpen: boolean
  toggleSidebar: () => void
  collectModalOpen: boolean
  openCollectModal: () => void
  closeCollectModal: () => void
  // 목록 화면의 임시 필터 상태. 조회 결과 자체는 TanStack Query가 관리한다.
  search: string
  statusFilter: ParticipationStatus | ''
  sort: SurveySort
  setSearch: (value: string) => void
  setStatusFilter: (value: ParticipationStatus | '') => void
  setSort: (value: SurveySort) => void
}

export const useUiStore = create<UiState>((set) => ({
  sidebarOpen: true,
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
  collectModalOpen: false,
  openCollectModal: () => set({ collectModalOpen: true }),
  closeCollectModal: () => set({ collectModalOpen: false }),
  search: '',
  statusFilter: '',
  sort: 'recent',
  setSearch: (search) => set({ search }),
  setStatusFilter: (statusFilter) => set({ statusFilter }),
  setSort: (sort) => set({ sort }),
}))
