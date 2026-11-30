import { useMutation, useQueryClient } from '@tanstack/react-query'
import {
  deleteSurvey,
  generateInstruction,
  updateParticipation,
  type ParticipationUpdate,
} from '../api/surveys'

// 참여 상태 변경 후 상세 캐시를 갱신하고 목록/통계 캐시를 무효화한다.
export function useUpdateParticipation(id: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: ParticipationUpdate) => updateParticipation(id, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(['survey', id], updated)
      void queryClient.invalidateQueries({ queryKey: ['surveys'] })
      void queryClient.invalidateQueries({ queryKey: ['stats'] })
    },
  })
}

export function useDeleteSurvey() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => deleteSurvey(id),
    onSuccess: (_res, id) => {
      queryClient.removeQueries({ queryKey: ['survey', id] })
      void queryClient.invalidateQueries({ queryKey: ['surveys'] })
      void queryClient.invalidateQueries({ queryKey: ['stats'] })
    },
  })
}

export function useGenerateInstruction(id: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => generateInstruction(id),
    onSuccess: (updated) => {
      queryClient.setQueryData(['survey', id], updated)
    },
  })
}
