import { apiClient } from './axios'
import type { AgentInstructions } from '../types/api'

export async function fetchAgentInstructions(): Promise<AgentInstructions> {
  const { data } = await apiClient.get<AgentInstructions>('/agent-instructions')
  return data
}
