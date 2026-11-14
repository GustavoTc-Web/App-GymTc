import { DemonstrationButton } from './Demonstrations'
import LastPerformance, { useLastPerformances } from './LastPerformance'
import { useEffect, useRef, useState } from 'react'
import { ApiError, endWorkoutSession, getWorkoutSession, isSessionExpired, saveSessionProgress } from './api'
import type { SetInput, WorkoutSession } from './api'

type Draft = { id: number; load: string; repetitions: string; completed: boolean }
type Props = { session: WorkoutSession; disabled: boolean; onSessionExpired: () => void; onEnded: (session: WorkoutSession) => void }

function draftsFrom(session: WorkoutSession): Draft[] {
  return session.exercises.flatMap(exercise => exercise.sets.map(set => ({ id: set.id, load: set.load_kg ?? '', repetitions: set.repetitions?.toString() ?? '', completed: set.completed })))
}
function payload(drafts: Draft[]): SetInput[] {
  return drafts.map(set => ({ id: set.id, load_kg: set.load.trim() === '' ? null : set.load.trim().replace(',', '.'), repetitions: set.repetitions.trim() === '' ? null : set.repetitions, completed: set.completed }))
}
export function sessionDate(value: string) {
  return new Date(value).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
}
export function duration(seconds: number | null) {
  if (seconds === null) return 'Em andamento'
  const minutes = Math.floor(seconds / 60)
  return minutes < 60 ? `${minutes} min ${seconds % 60} s` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`
}
function message(failure: unknown) {
  if (!(failure instanceof ApiError)) return 'Não foi possível salvar. Tente novamente.'
  return [failure.message, ...Object.values(failure.fields).flat()].join(' ')
}

export default function SessionRunner({ session, disabled, onSessionExpired, onEnded }: Props) {
  const { references, loading: referencesLoading, failed: referencesFailed, retry: retryReferences } = useLastPerformances(session.id, onSessionExpired)
  const [drafts, setDrafts] = useState(() => draftsFrom(session))
  const draftRef = useRef(drafts)
  const revision = useRef(session.revision)
  const [saved, setSaved] = useState(() => JSON.stringify(payload(drafts)))
  const savedRef = useRef(saved)
  const [saving, setSaving] = useState(false)
  const [ending, setEnding] = useState(false)
  const [error, setError] = useState('')
  const [failedAction, setFailedAction] = useState<'completed' | 'cancelled' | null>(null)
  const [conflict, setConflict] = useState(false)
  const pending = useRef<Promise<boolean> | null>(null)
  const endPending = useRef(false)
  const mounted = useRef(true)
  const signature = JSON.stringify(payload(drafts))
  const dirty = signature !== saved

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])
  useEffect(() => {
    if (!dirty && !saving) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty, saving])

  function change(id: number, values: Partial<Draft>) {
    const updated = draftRef.current.map(set => set.id === id ? { ...set, ...values } : set)
    draftRef.current = updated
    setDrafts(updated)
    if (!conflict) { setError(''); setFailedAction(null) }
  }

  async function save(): Promise<boolean> {
    if (pending.current) return pending.current
    if (conflict) return false
    const snapshot = payload(draftRef.current)
    const key = JSON.stringify(snapshot)
    if (key === savedRef.current) return true
    setSaving(true)
    setError('')
    setFailedAction(null)
    const operation = (async () => {
      try {
        const result = await saveSessionProgress(session.id, revision.current, snapshot)
        revision.current = result.revision
        savedRef.current = key
        if (mounted.current) setSaved(key)
        return true
      } catch (failure) {
        if (mounted.current) {
          if (isSessionExpired(failure)) onSessionExpired()
          else {
            setError(message(failure))
            if (failure instanceof ApiError && failure.status === 409) setConflict(true)
          }
        }
        return false
      } finally {
        pending.current = null
        if (mounted.current) setSaving(false)
      }
    })()
    pending.current = operation
    return operation
  }

  useEffect(() => {
    if (!dirty || saving || ending || error || disabled || conflict) return
    const timer = window.setTimeout(() => { void save() }, 800)
    return () => window.clearTimeout(timer)
  })

  async function end(action: 'completed' | 'cancelled') {
    if (endPending.current || disabled || conflict) return
    const prompt = action === 'completed'
      ? 'Finalizar este treino? Somente as séries marcadas como concluídas contarão como realizadas.'
      : 'Cancelar este treino? Ele será preservado como cancelado e não contará no histórico de concluídos. Alterações ainda não salvas serão descartadas.'
    if (!window.confirm(prompt)) return
    endPending.current = true
    setEnding(true)
    setError('')
    setFailedAction(null)
    try {
      // Aguarda inclusive uma gravação anterior; salva a edição mais recente.
      const previousSaved = pending.current ? await pending.current : true
      if (action === 'completed' && (!previousSaved || !await save())) return
      const result = await endWorkoutSession(session.id, revision.current, action)
      if (mounted.current) onEnded(result)
    } catch (failure) {
      if (mounted.current) {
        if (isSessionExpired(failure)) onSessionExpired()
        else {
          setError(message(failure))
          setFailedAction(action)
          if (failure instanceof ApiError && failure.status === 409) setConflict(true)
        }
      }
    } finally {
      endPending.current = false
      if (mounted.current) setEnding(false)
    }
  }

  async function reload() {
    if (!window.confirm('Carregar os valores do servidor? Os campos locais ainda não salvos serão substituídos.')) return
    setSaving(true)
    try {
      const result = await getWorkoutSession(session.id)
      if (!mounted.current) return
      if (result.status !== 'in_progress') { onEnded(result); return }
      const updated = draftsFrom(result)
      const key = JSON.stringify(payload(updated))
      draftRef.current = updated
      savedRef.current = key
      revision.current = result.revision
      setDrafts(updated)
      setSaved(key)
      setConflict(false)
      setError('')
      setFailedAction(null)
    } catch (failure) {
      if (mounted.current) {
        if (isSessionExpired(failure)) onSessionExpired()
        else setError(message(failure))
      }
    } finally { if (mounted.current) setSaving(false) }
  }

  const byId = new Map(drafts.map(set => [set.id, set]))
  const sourceCounts = new Map<number, number>()
  for (const exercise of session.exercises) {
    if (exercise.source_exercise !== null) sourceCounts.set(exercise.source_exercise, (sourceCounts.get(exercise.source_exercise) ?? 0) + 1)
  }
  return <section className="session-runner" aria-labelledby="current-training">
    <p className="eyebrow">TREINO EM ANDAMENTO</p>
    <h2 id="current-training">{session.workout_name}</h2>
    <p className="secondary">Início: {sessionDate(session.started_at)} · {drafts.filter(set => set.completed).length}/{drafts.length} séries marcadas</p>
    <p className="secondary">Registre a carga externa em kg; use 0 para exercícios sem carga adicional. Para halteres, informe o peso de cada halter, sem somar os dois. Marque cada série realizada.</p>
    <p role="status" aria-live="polite" className={`notice ${error ? 'notice--error' : dirty || saving ? 'notice--warning' : 'notice--success'}`}>
      {error ? (failedAction ? 'Não foi possível encerrar o treino. Seus campos foram preservados nesta página.' : 'Falha ao salvar. Seus campos foram preservados nesta página.') : saving ? 'Salvando progresso…' : dirty ? 'Alterações ainda não salvas.' : 'Progresso salvo no servidor. Você pode retomar após recarregar.'}
    </p>
    {error && <div role="alert"><p className="notice notice--error">{error}</p>
      <button type="button" className="button button--secondary" disabled={saving || ending || disabled} onClick={() => {
        if (conflict) void reload()
        else if (failedAction) void end(failedAction)
        else void save()
      }}>{conflict ? 'Carregar valores do servidor' : failedAction === 'completed' ? 'Tentar finalizar novamente' : failedAction === 'cancelled' ? 'Tentar cancelar novamente' : 'Tentar salvar novamente'}</button>
    </div>}
    {referencesFailed && <div className="reference-error" role="status">
      <p>Não foi possível carregar as referências históricas. Você pode continuar registrando suas séries.</p>
      <button type="button" className="button button--secondary" onClick={retryReferences}>Tentar carregar referências</button>
    </div>}
    <form onSubmit={event => { event.preventDefault(); void save() }}>
      <fieldset className="form-fields" disabled={disabled || ending || conflict}>
        <legend className="sr-only">Registro das séries</legend>
        <ol className="planned-items">
          {session.exercises.map(exercise => <li className="planned-item" key={exercise.id}>
            <div className="session-exercise-heading">
              <h3>{exercise.position}. {exercise.exercise_name}</h3>
              <DemonstrationButton exercise={exercise.demonstration_exercise} onSessionExpired={onSessionExpired} />
            </div>
            <p className="secondary">{exercise.equipment_label} · Previsto: {exercise.planned_sets} séries de {exercise.repetitions_min}–{exercise.repetitions_max} repetições</p>
            <LastPerformance sourceId={exercise.source_exercise} reference={exercise.source_exercise === null ? undefined : references[exercise.source_exercise]}
              loading={referencesLoading} failed={referencesFailed} repeated={(sourceCounts.get(exercise.source_exercise ?? -1) ?? 0) > 1} />
            {exercise.sets.map(set => {
              const draft = byId.get(set.id)!
              return <fieldset className={`session-set ${draft.completed ? 'session-set--completed' : ''}`} key={set.id}>
                <legend>Série {set.position}</legend>
                <div className="set-fields">
                  <div className="field"><label htmlFor={`load-${set.id}`}>Carga (kg)</label>
                    <input id={`load-${set.id}`} type="text" inputMode="decimal" value={draft.load} placeholder="Não preenchida" onChange={event => change(set.id, { load: event.target.value })} /></div>
                  <div className="field"><label htmlFor={`reps-${set.id}`}>Repetições</label>
                    <input id={`reps-${set.id}`} type="number" inputMode="numeric" min="1" max="2147483647" step="1" value={draft.repetitions} placeholder="Não preenchidas" onChange={event => change(set.id, { repetitions: event.target.value })} /></div>
                </div>
                <label className="set-completion"><input type="checkbox" checked={draft.completed} onChange={event => change(set.id, { completed: event.target.checked })} />Série concluída</label>
              </fieldset>
            })}
          </li>)}
        </ol>
        <button type="submit" className="button button--secondary" disabled={saving || !dirty}>Salvar progresso agora</button>
      </fieldset>
    </form>
    <div className="workout-actions session-end-actions">
      <button type="button" className="button button--primary" disabled={disabled || ending || conflict} onClick={() => void end('completed')}>{ending ? 'Aguarde…' : 'Finalizar treino'}</button>
      <button type="button" className="button button--secondary" disabled={disabled || ending || conflict} onClick={() => void end('cancelled')}>Cancelar treino</button>
    </div>
  </section>
}
