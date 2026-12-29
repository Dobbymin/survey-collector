import { useMutation, useQueryClient } from '@tanstack/react-query'
import { deleteSurvey, generateInstruction } from '../api/admin'
import { useParticipationStore } from '../stores/participationStore'
import type { ParticipationStatus } from '../types/api'

export function useUpdateParticipation(id: number) {
  return useMutation({
    mutationFn: async (payload: { participation_status: ParticipationStatus }) =>
      useParticipationStore.getState().setCompleted(id, payload.participation_status === 'COMPLETED'),
  })
}

export function useDeleteSurvey() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteSurvey,
    onSuccess: (_res, id) => {
      queryClient.removeQueries({ queryKey: ['admin-survey', id] })
      void queryClient.invalidateQueries({ queryKey: ['admin-surveys'] })
      void queryClient.invalidateQueries({ queryKey: ['surveys'] })
      void queryClient.invalidateQueries({ queryKey: ['stats'] })
    },
  })
}
export function useGenerateInstruction(id: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => generateInstruction(id),
    onSuccess: updated => queryClient.setQueryData(['admin-survey', id], updated),
  })
}
