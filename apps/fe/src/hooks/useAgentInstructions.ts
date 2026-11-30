import { useQuery } from '@tanstack/react-query'
import { fetchAgentInstructions } from '../api/instructions'

export function useAgentInstructions() {
  return useQuery({ queryKey: ['agentInstructions'] as const, queryFn: fetchAgentInstructions })
}
