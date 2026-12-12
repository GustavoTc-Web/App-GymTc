export type Draft = { id: number; load: string; repetitions: string; completed: boolean }

type LocalDraft = { sessionId: number; revision: number; sets: Draft[] }

export function readSessionDraft(key: string, sessionId: number, server: Draft[]): LocalDraft | null {
  try {
    const raw = localStorage.getItem(key)
    if (!raw) return null
    const candidate = JSON.parse(raw) as LocalDraft | null
    if (candidate?.sessionId !== sessionId || !Number.isInteger(candidate.revision) ||
        !Array.isArray(candidate.sets) || candidate.sets.length !== server.length) return null
    if (candidate.sets.some((set, index) => !set || set.id !== server[index].id ||
        typeof set.load !== 'string' || typeof set.repetitions !== 'string' || typeof set.completed !== 'boolean')) return null
    return candidate
  } catch {
    return null
  }
}

export function writeSessionDraft(key: string, draft: LocalDraft | null) {
  try {
    if (draft) localStorage.setItem(key, JSON.stringify(draft))
    else localStorage.removeItem(key)
  } catch {
    // O registro continua funcionando em navegadores com armazenamento bloqueado.
  }
}
