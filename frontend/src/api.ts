export type User = { id: number; email: string; first_name: string }
export type UserResponse = { user: User }
export type FieldErrors = Record<string, string[]>

export class ApiError extends Error {
  status: number
  code?: string
  fields: FieldErrors = {}

  constructor(status: number, data: unknown) {
    const body = typeof data === 'object' && data !== null ? data as Record<string, unknown> : {}
    super(typeof body.detail === 'string' ? body.detail : 'Confira os dados informados e tente novamente.')
    this.status = status
    this.code = typeof body.code === 'string' ? body.code : undefined
    for (const [field, value] of Object.entries(body)) {
      const messages = validationMessages(value)
      if (field !== 'detail' && field !== 'code' && messages.length) this.fields[field] = messages
    }
  }
}

function validationMessages(value: unknown): string[] {
  if (typeof value === 'string') return [value]
  if (Array.isArray(value)) return value.flatMap((item, index) => {
    const messages = validationMessages(item)
    return typeof item === 'object' && item !== null ? messages.map(message => `Item ${index + 1}: ${message}`) : messages
  })
  if (value && typeof value === 'object') return Object.values(value).flatMap(validationMessages)
  return []
}

// Somente URLs relativas da API. Cookies são gerenciados pelo navegador.
async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api/${path}`, {
      ...options,
      credentials: 'same-origin',
      mode: 'same-origin',
      cache: 'no-store',
      signal: options.signal
        ? AbortSignal.any([options.signal, AbortSignal.timeout(12000)])
        : AbortSignal.timeout(12000),
    })
  } catch {
    throw new ApiError(0, { detail: 'Não foi possível conectar. Verifique sua conexão e tente novamente.' })
  }
  const data: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    if (response.status >= 500) {
      throw new ApiError(response.status, { detail: 'O serviço está indisponível. Tente novamente em instantes.' })
    }
    throw new ApiError(response.status, data)
  }
  if (data === null) throw new ApiError(0, { detail: 'Não foi possível receber a resposta. Tente novamente.' })
  return data as T
}

export function getMe() {
  return request<UserResponse>('auth/me/')
}

async function writeAuth<T>(method: 'POST' | 'PATCH', path: string, data: Record<string, string>) {
  return write<T>(method, `auth/${path}/`, data)
}

async function write<T>(method: 'POST' | 'PUT' | 'PATCH', path: string, data: unknown) {
  // Buscar antes de cada escrita acompanha a rotação do CSRF, inclusive em outras abas.
  const { csrfToken } = await request<{ csrfToken: string }>('auth/csrf/')
  return request<T>(path, {
    method,
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
    body: JSON.stringify(data),
  })
}

export function postAuth<T>(path: 'register' | 'login' | 'logout', data: Record<string, string> = {}) {
  return writeAuth<T>('POST', path, data)
}

export function updateName(firstName: string) {
  return writeAuth<UserResponse>('PATCH', 'me', { first_name: firstName })
}

export function isSessionExpired(error: unknown) {
  return error instanceof ApiError && error.status === 403 && error.code === 'not_authenticated'
}

export type Exercise = {
  id: number
  name: string
  muscle_group: string
  muscle_group_label: string
  equipment: string
  equipment_label: string
  has_demonstration: boolean
}

export type ExerciseFilters = { search: string; muscle_group: string; equipment: string }
type Choice = { value: string; label: string }
export type ExerciseMetadata = {
  muscle_groups: Choice[]; equipment: Choice[]
  muscle_group_sections: { value: string; label: string; groups: string[] }[]
}

export function getExercises(filters: ExerciseFilters, signal: AbortSignal) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value.trim()) params.set(key, value.trim())
  }
  const query = params.toString()
  // O endpoint atual devolve uma lista JSON completa, sem paginação.
  return request<Exercise[]>(`exercises/${query ? `?${query}` : ''}`, { signal })
}

export function getExerciseMetadata(signal: AbortSignal) {
  return request<ExerciseMetadata>('exercises/metadata/', { signal })
}

export type WorkoutItem = {
  id: number
  exercise: Exercise & { is_active: boolean }
  position: number
  sets: number
  repetitions_min: number
  repetitions_max: number
}

export type Workout = {
  id: number
  name: string
  description: string
  is_active: boolean
  created_at: string
  updated_at: string
  items: WorkoutItem[]
}

export type WorkoutInput = {
  name: string
  description: string
  items: {
    id?: number
    exercise_id: number
    position: number
    sets: number
    repetitions_min: number
    repetitions_max: number
  }[]
}

export function getWorkouts(status: 'active' | 'archived', signal: AbortSignal) {
  return request<Workout[]>(`workouts/?status=${status}`, { signal })
}

export function getWorkout(id: number) {
  return request<Workout>(`workouts/${id}/`)
}

export function saveWorkout(id: number | null, data: WorkoutInput) {
  return write<Workout>(id === null ? 'POST' : 'PUT', id === null ? 'workouts/' : `workouts/${id}/`, data)
}

export function setWorkoutActive(id: number, active: boolean) {
  return write<Workout>('PATCH', `workouts/${id}/`, { is_active: active })
}

export type SessionSet = { id: number; position: number; load_kg: string | null; repetitions: number | null; completed: boolean }
export type SessionExercise = {
  source_exercise: number | null
  demonstration_exercise: DemonstrationExercise | null
  id: number; exercise_name: string; muscle_group_label: string; equipment_label: string
  position: number; planned_sets: number; repetitions_min: number; repetitions_max: number; sets: SessionSet[]
}
export type SessionSummary = {
  id: number; source_workout: number | null; workout_name: string
  status: 'in_progress' | 'completed' | 'cancelled'; started_at: string; ended_at: string | null
  duration_seconds: number | null; revision: number
}
export type WorkoutSession = SessionSummary & { exercises: SessionExercise[] }
export type SetInput = { id: number; load_kg: string | null; repetitions: string | null; completed: boolean }

export function getCurrentSession(signal?: AbortSignal) {
  return request<{ session: WorkoutSession | null }>('workouts/sessions/current/', { signal })
}
export function startWorkoutSession(workoutId: number, startKey: string) {
  return write<WorkoutSession>('POST', 'workouts/sessions/', { workout_id: workoutId, start_key: startKey })
}
export function saveSessionProgress(id: number, revision: number, sets: SetInput[]) {
  return write<WorkoutSession>('PUT', `workouts/sessions/${id}/`, { revision, sets })
}
export function endWorkoutSession(id: number, revision: number, action: 'completed' | 'cancelled') {
  return write<WorkoutSession>('POST', `workouts/sessions/${id}/`, { revision, action })
}
export function getSessionHistory(signal: AbortSignal) {
  return request<SessionSummary[]>('workouts/sessions/', { signal })
}
export function getWorkoutSession(id: number) {
  return request<WorkoutSession>(`workouts/sessions/${id}/`)
}

export type LastPerformance = {
  session_id: number
  ended_at: string
  occurrences: { position: number; sets: SessionSet[] }[]
}
export function getLastPerformances(sessionId: number, signal: AbortSignal) {
  return request<{ references: { source_exercise_id: number; last_performance: LastPerformance | null }[] }>(
    `workouts/sessions/${sessionId}/last-performance/`, { signal },
  )
}

export type DemonstrationExercise = { id: number; name: string; has_demonstration: boolean }
export type Demonstration = {
  name: string; kind: 'gif' | 'video'; url: string
  source: string; license: string; description: string
}
export function getExerciseDemonstration(id: number, signal: AbortSignal) {
  return request<Demonstration>(`exercises/${id}/demonstration/`, { signal })
}
