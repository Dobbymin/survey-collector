import { create } from 'zustand'

const KEY = 'survey-collector.participation.v1'
type Records = Record<string, string>
function read(): { records: Records; storageError: string | null } {
  try {
    const raw = localStorage.getItem(KEY)
    if (!raw) return { records: {}, storageError: null }
    const parsed: unknown = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw Error()
    const records: Records = {}
    for (const [id, value] of Object.entries(parsed)) {
      if (/^[1-9]\d*$/.test(id) && typeof value === 'string' && Number.isFinite(Date.parse(value))) records[id] = value
    }
    return { records, storageError: null }
  } catch {
    return { records: {}, storageError: '참여 기록을 읽을 수 없어요. 브라우저 저장 설정을 확인해 주세요.' }
  }
}

interface ParticipationState {
  records: Records
  storageError: string | null
  setCompleted: (id: number, completed: boolean) => void
}

export const useParticipationStore = create<ParticipationState>((set) => ({
  ...read(),
  setCompleted(id, completed) {
    const latest = read()
    if (latest.storageError) throw Error(latest.storageError)
    const records = { ...latest.records }
    if (completed) records[id] ??= new Date().toISOString()
    else delete records[id]
    try {
      localStorage.setItem(KEY, JSON.stringify(records))
    } catch {
      const message = '참여 기록을 저장하지 못했어요. 브라우저 저장 공간 또는 설정을 확인해 주세요.'
      set({ storageError: message })
      throw Error(message)
    }
    set({ records, storageError: null })
  },
}))
window.addEventListener('storage', (event) => {
  if (event.key === KEY || event.key === null) useParticipationStore.setState(read())
})
