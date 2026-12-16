export type User = { id: number; email: string; first_name: string; photo_url: string | null }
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

async function fetchFromApp<T>(url: string, options: RequestInit, consume: (response: Response) => Promise<T>): Promise<T> {
  const controller = new AbortController()
  const parent = options.signal
  const abort = () => controller.abort()
  if (parent?.aborted) abort()
  else parent?.addEventListener('abort', abort, { once: true })
  const timeout = setTimeout(abort, 12000)
  try {
    const response = await fetch(url, {
      ...options,
      credentials: 'same-origin',
      mode: 'same-origin',
      cache: 'no-store',
      signal: controller.signal,
    })
    return await consume(response)
  } finally {
    clearTimeout(timeout)
    parent?.removeEventListener('abort', abort)
  }
}

// Somente URLs relativas da API. Cookies são gerenciados pelo navegador.
async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let result: { response: Response; data: unknown }
  try {
    result = await fetchFromApp(`/api/${path}`, options, async response =>
      ({ response, data: await response.json().catch(() => null) }))
  } catch {
    throw new ApiError(0, { detail: 'Não foi possível conectar. Verifique sua conexão e tente novamente.' })
  }
  const { response, data } = result
  if (!response.ok) {
    const error = new ApiError(response.status, data)
    if (response.status >= 500 && !(response.status === 503 && error.code === 'password_reset_email_unavailable')) {
      throw new ApiError(response.status, { detail: 'O serviço está indisponível. Tente novamente em instantes.' })
    }
    throw error
  }
  if (data === null) throw new ApiError(0, { detail: 'Não foi possível receber a resposta. Tente novamente.' })
  return data as T
}

export function getMe() {
  return request<UserResponse>('auth/me/')
}

async function writeAuth<T>(method: 'POST' | 'PATCH', path: string, data: Record<string, string | boolean>) {
  return write<T>(method, `auth/${path}/`, data)
}

async function write<T>(method: 'POST' | 'PUT' | 'PATCH' | 'DELETE', path: string, data: unknown, key?: string) {
  // Buscar antes de cada escrita acompanha a rotação do CSRF, inclusive em outras abas.
  const { csrfToken } = await request<{ csrfToken: string }>('auth/csrf/')
  return request<T>(path, {
    method,
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken, ...(key ? { 'Idempotency-Key': key } : {}) },
    body: JSON.stringify(data),
  })
}

export function postAuth<T>(path: 'register' | 'login' | 'logout', data: Record<string, string | boolean> = {}) {
  return writeAuth<T>('POST', path, data)
}

export function updateName(firstName: string) {
  return writeAuth<UserResponse>('PATCH', 'me', { first_name: firstName })
}

export async function uploadPhoto(photo: File, crop?: { x: number; y: number; size: number }) {
  const { csrfToken } = await request<{ csrfToken: string }>('auth/csrf/')
  const body = new FormData()
  body.set('photo', photo)
  if (crop) {
    body.set('crop_x', String(crop.x)); body.set('crop_y', String(crop.y)); body.set('crop_size', String(crop.size))
  }
  return request<UserResponse>('auth/photo/', { method: 'POST', headers: { 'X-CSRFToken': csrfToken }, body })
}
export async function getPhotoForEditing(url: string, signal: AbortSignal): Promise<File> {
  if (!/^\/api\/auth\/photo\/[^/]+\/$/.test(url)) throw new ApiError(0, { detail: 'Foto indisponível. Selecione o arquivo original novamente.' })
  try {
    return await fetchFromApp(url, { signal }, async response => {
      if (!response.ok) throw new ApiError(response.status, await response.json().catch(() => ({ detail: 'Foto indisponível. Selecione o arquivo original novamente.' })))
      return new File([await response.blob()], 'foto-salva.jpg', { type: 'image/jpeg' })
    })
  } catch (failure) {
    if (failure instanceof ApiError) throw failure
    throw new ApiError(0, { detail: 'Não foi possível carregar a foto salva. Tente novamente ou selecione o arquivo original.' })
  }
}
export function removePhoto() { return write<UserResponse>('DELETE', 'auth/photo/', {}) }
export function changePassword(current: string, password: string, confirmation: string) {
  return write<{ detail: string }>('POST', 'auth/password/change/', { current_password: current, new_password: password, new_password_confirmation: confirmation })
}
export function requestPasswordReset(email: string) { return write<{ detail: string }>('POST', 'auth/password/reset/', { email }) }
export function getPasswordResetAvailability(signal: AbortSignal) {
  return request<{ available: true } | { available: false; detail: string }>('auth/password/reset/', { signal })
}
export function confirmPasswordReset(uid: string, token: string, password: string, confirmation: string) {
  return write<{ detail: string }>('POST', 'auth/password/reset/confirm/', { uid, token, new_password: password, new_password_confirmation: confirmation })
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

export function getWorkouts(status: 'active' | 'archived' | 'all', signal: AbortSignal) {
  return request<Workout[]>(`workouts/?status=${status}`, { signal })
}

export type WeeklyRoutine = { name: string; days: (number | null)[] }
export type StoredRoutine = WeeklyRoutine & { id: number; is_active: boolean }
type RoutineSession = { id: number; status: 'in_progress' | 'completed' }
export type WeeklyRoutineResponse = {
  routine: WeeklyRoutine | null
  today: number
  dates: string[]
  sessions: (RoutineSession | null)[]
}

export function getWeeklyRoutine(signal: AbortSignal) {
  return request<WeeklyRoutineResponse>('workouts/routine/', { signal })
}

export type RoutineManagement = Omit<WeeklyRoutineResponse, 'routine'> & {
  routine: StoredRoutine | null
  archived: StoredRoutine[]
}

export function getRoutineManagement(signal: AbortSignal) {
  return request<RoutineManagement>('workouts/routines/', { signal })
}

export function saveRoutinePlan(id: number | null, plan: WeeklyRoutine) {
  return id === null
    ? write<RoutineManagement>('POST', 'workouts/routines/', plan)
    : write<RoutineManagement>('PUT', `workouts/routines/${id}/`, plan)
}

export function changeRoutineStatus(id: number, active: boolean) {
  return write<RoutineManagement>('PATCH', `workouts/routines/${id}/`, { is_active: active })
}

export function deleteRoutinePlan(id: number) {
  return write<RoutineManagement>('DELETE', `workouts/routines/${id}/`, {})
}

export type CardioInput = { modality: string; performed_on: string; duration_minutes: number; distance_km: string | null }
export type CardioSession = CardioInput & { id: number; modality_label: string; pace_seconds_per_km: number | null }
export type CardioWeek = { starts_on: string; minutes: number; sessions: number }
export type CardioPage = PageResult<CardioSession> & {
  today: string
  weeks: CardioWeek[]
  modalities: { value: string; label: string }[]
}

export function getCardio(modality: string, page: number, signal: AbortSignal) {
  const query = new URLSearchParams({ page: String(page) })
  if (modality) query.set('modality', modality)
  return request<CardioPage>(`workouts/cardio/?${query}`, { signal })
}

export function saveCardio(id: number | null, data: CardioInput, key?: string) {
  return write<CardioSession>(id === null ? 'POST' : 'PUT', id === null ? 'workouts/cardio/' : `workouts/cardio/${id}/`, data, id === null ? key : undefined)
}

export function deleteCardio(id: number) {
  return write<{ detail: string }>('DELETE', `workouts/cardio/${id}/`, {})
}

export function saveWeeklyRoutine(data: WeeklyRoutine) {
  return write<WeeklyRoutineResponse>('PUT', 'workouts/routine/', data)
}

export function getWorkout(id: number) {
  return request<Workout>(`workouts/${id}/`)
}

export function saveWorkout(id: number | null, data: WorkoutInput, key?: string) {
  return write<Workout>(id === null ? 'POST' : 'PUT', id === null ? 'workouts/' : `workouts/${id}/`, data, id === null ? key : undefined)
}

export function setWorkoutActive(id: number, active: boolean) {
  return write<Workout>('PATCH', `workouts/${id}/`, { is_active: active })
}

export type SessionSet = { id: number; position: number; load_kg: string | null; repetitions: number | null; completed: boolean }
export type SessionExercise = {
  source_exercise: number | null
  demonstration_exercise: DemonstrationExercise | null
  id: number; exercise_name: string; muscle_group_label: string; equipment: string; equipment_label: string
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
export type PageResult<T> = { count: number; next: string | null; previous: string | null; results: T[] }
export function getSessionHistory(signal: AbortSignal, page = 1) {
  return request<PageResult<SessionSummary>>(`workouts/sessions/?page=${page}`, { signal })
}
export function deleteWorkout(id: number) { return write<{ detail: string }>('DELETE', `workouts/${id}/`, {}) }
export type ProgressOrigin = { id: number; name: string; equipment_label: string; is_active: boolean }
export type ExerciseProgress = {
  id: number; source_exercise_id: number | null; exercise_name: string; ended_at: string; position: number
  session_id: number; workout_name: string; equipment: string; equipment_label: string
  sets: { position: number; load_kg: string; repetitions: number }[]
}
export function getProgressOrigins(signal: AbortSignal) { return request<{ origins: ProgressOrigin[]; has_removed_origins: boolean }>('workouts/progress/origins/', { signal }) }
export function getExerciseProgress(origin: string, page: number, signal: AbortSignal) { return request<PageResult<ExerciseProgress>>(`workouts/progress/exercises/?origin=${encodeURIComponent(origin)}&page=${page}`, { signal }) }

export type ProgressWorkout = { id: number; name: string; is_active: boolean }
type ProgressSeries = Omit<SessionSet, 'id'>
type WorkoutWeekReference = {
  exercise_id: number; exercise_name: string; equipment: string; equipment_label: string; session_id: number
  started_at: string; series: ProgressSeries
  improvement: 'load' | 'repetitions' | null; compared_week: string | null
}
export type WorkoutProgress = {
  time_zone: string
  weeks: {
    starts_on: string; ends_on: string; is_current: boolean; references: WorkoutWeekReference[]
    sessions: {
      id: number; name: string; started_at: string
      exercises: { id: number; name: string; position: number; equipment: string; equipment_label: string; sets: ProgressSeries[] }[]
    }[]
  }[]
}
export function getProgressWorkouts(signal: AbortSignal) {
  return request<{ workouts: ProgressWorkout[] }>('workouts/progress/workouts/', { signal })
}
export function getWorkoutProgress(id: number, weeks: '4' | '12', signal: AbortSignal) {
  return request<WorkoutProgress>(`workouts/progress/workouts/${id}/?weeks=${weeks}`, { signal })
}
export function getWorkoutSession(id: number, signal?: AbortSignal) {
  return request<WorkoutSession>(`workouts/sessions/${id}/`, { signal })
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

export type FriendGroup = { id: number; name: string; description: string; is_responsible: boolean; photo_url?: string | null }
export type GroupMember = { id: number; display_name: string; is_responsible: boolean; photo_url?: string | null }
export type GroupDetail = FriendGroup & { members: GroupMember[] }
export type GroupInvite = { id: number; created_at: string; expires_at: string; status: 'active' | 'expired' | 'revoked' }
export type GroupActivity = {
  id: number; display_name: string; completed_at: string | null; is_own: boolean
  author_photo_url?: string | null; published_at?: string; photo_url?: string | null
  caption?: string; workout_linked?: boolean
}
export type ActivityPage = { count: number; next: string | null; previous: string | null; results: GroupActivity[] }
export type InvitationPreview = { name: string; expires_at: string; is_member: boolean }
export function getGroups(signal?: AbortSignal) { return request<FriendGroup[]>('groups/', { signal }) }
export function createGroup(name: string, description: string) { return write<FriendGroup>('POST', 'groups/', { name, description }) }
export function getGroup(id: number, signal?: AbortSignal) { return request<GroupDetail>(`groups/${id}/`, { signal }) }
export function editGroup(id: number, name: string, description: string) { return write<FriendGroup>('PATCH', `groups/${id}/`, { name, description }) }
export function leaveGroup(id: number) { return write<{ detail: string }>('POST', `groups/${id}/leave/`, {}) }
export function closeGroup(id: number) { return write<{ detail: string }>('POST', `groups/${id}/close/`, {}) }
export function removeGroupMember(id: number, userId: number) { return write<{ detail: string }>('POST', `groups/${id}/members/${userId}/remove/`, {}) }
export function getGroupInvites(id: number, signal?: AbortSignal) { return request<GroupInvite[]>(`groups/${id}/invites/`, { signal }) }
export function createGroupInvite(id: number) { return write<GroupInvite & { url: string }>('POST', `groups/${id}/invites/`, {}) }
export function revokeGroupInvite(id: number, inviteId: number) { return write<GroupInvite>('POST', `groups/${id}/invites/${inviteId}/revoke/`, {}) }
// Token no corpo, nunca na URL da API ou no armazenamento do navegador.
export function previewInvitation(token: string) { return write<InvitationPreview>('POST', 'groups/invitation/preview/', { token }) }
export function acceptInvitation(token: string) { return write<FriendGroup>('POST', 'groups/invitation/accept/', { token }) }
export function getGroupActivity(id: number, page = 1, signal?: AbortSignal) { return request<ActivityPage>(`groups/${id}/activity/?page=${page}`, { signal }) }
export function shareCompletion(id: number, sessionId: number) { return write<GroupActivity>('POST', `groups/${id}/activity/`, { session_id: sessionId }) }
export function removeGroupShare(id: number, activityId: number) { return write<{ detail: string }>('POST', `groups/${id}/activity/${activityId}/remove/`, {}) }

async function uploadGroupForm<T>(path: string, body: FormData) {
  const { csrfToken } = await request<{ csrfToken: string }>('auth/csrf/')
  return request<T>(path, { method: 'POST', body, headers: { 'X-CSRFToken': csrfToken } })
}

export function publishGroupCheckIn(id: number, draft: import('./groupTypes').CheckInDraft) {
  const body = new FormData()
  body.set('photo', draft.photo)
  body.set('caption', draft.caption)
  return uploadGroupForm<GroupActivity>(`groups/${id}/activity/`, body)
}

export async function getGroupRanking(id: number, month: string) {
  const data = await request<{ month: string; results: import('./groupTypes').RankingRow[] }>(
    `groups/${id}/ranking/?month=${encodeURIComponent(month)}`,
  )
  return data.results
}

export function updateGroupPhoto(id: number, photo: File) {
  const body = new FormData()
  body.set('photo', photo)
  return uploadGroupForm<FriendGroup>(`groups/${id}/photo/`, body)
}

export function removeGroupPhoto(id: number) { return write<FriendGroup>('DELETE', `groups/${id}/photo/`, {}) }
