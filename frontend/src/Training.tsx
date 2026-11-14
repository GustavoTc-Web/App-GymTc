import { useEffect, useRef, useState } from 'react'
import Workouts from './Workouts'
import SessionRunner, { duration, sessionDate } from './SessionRunner'
import ShareCompletion from './ShareCompletion'
import { ApiError, getCurrentSession, getSessionHistory, getWorkoutSession, isSessionExpired, startWorkoutSession } from './api'
import type { SessionSummary, Workout, WorkoutSession } from './api'

type Props = { disabled: boolean; onSessionExpired: () => void }

export default function Training({ disabled, onSessionExpired }: Props) {
  const [current, setCurrent] = useState<WorkoutSession | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [historyVersion, setHistoryVersion] = useState(0)
  const [completedId, setCompletedId] = useState<number | null>(null)
  const keys = useRef(new Map<number, string>())
  const starting = useRef(false)
  const mounted = useRef(true)

  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setLoading(true)
    setError('')
    void getCurrentSession(controller.signal).then(result => {
      if (active) setCurrent(result.session)
    }).catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(failure instanceof ApiError ? failure.message : 'Não foi possível verificar o treino em andamento.')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [attempt, onSessionExpired])

  async function start(workout: Workout) {
    if (starting.current || disabled || current || loading || error) return
    starting.current = true
    const key = keys.current.get(workout.id) ?? crypto.randomUUID()
    keys.current.set(workout.id, key)
    try {
      const session = await startWorkoutSession(workout.id, key)
      if (!mounted.current) return
      keys.current.delete(workout.id)
      if (session.status === 'in_progress') setCurrent(session)
      else setNotice('Este pedido de início já foi processado e o treino foi encerrado. Inicie novamente para uma nova sessão.')
    } catch (failure) {
      if (mounted.current && failure instanceof ApiError && failure.status === 409) setAttempt(value => value + 1)
      throw failure
    } finally { starting.current = false }
  }

  return <div>
    {loading && <p role="status">Verificando treino em andamento…</p>}
    {error && <div role="alert"><p className="notice notice--error">{error}</p><button className="button button--secondary" type="button" onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button></div>}
    {notice && <p className="notice notice--success" role="status">{notice}</p>}
    {completedId !== null && <ShareCompletion key={completedId} sessionId={completedId} onSessionExpired={onSessionExpired} />}
    {current && <SessionRunner key={current.id} session={current} disabled={disabled} onSessionExpired={onSessionExpired} onEnded={result => {
      setCurrent(null)
      setCompletedId(result.status === 'completed' ? result.id : null)
      setNotice(result.status === 'completed' ? 'Treino concluído e salvo no histórico.' : 'Treino cancelado. Ele não conta como concluído.')
      setHistoryVersion(value => value + 1)
    }} />}
    <h2>Suas fichas</h2>
    {current && <p className="secondary">Finalize ou cancele o treino em andamento antes de iniciar outro.</p>}
    <Workouts disabled={disabled} onSessionExpired={onSessionExpired} onStart={start} startDisabled={loading || !!error || current !== null} />
    <SessionHistory version={historyVersion} onSessionExpired={onSessionExpired} />
  </div>
}

function SessionHistory({ version, onSessionExpired }: { version: number; onSessionExpired: () => void }) {
  const [history, setHistory] = useState<SessionSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [details, setDetails] = useState<Record<number, WorkoutSession>>({})
  const [open, setOpen] = useState<number | null>(null)
  const [busy, setBusy] = useState(false)
  const pending = useRef(false)
  const mounted = useRef(true)
  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setLoading(true)
    setError('')
    void getSessionHistory(controller.signal).then(result => { if (active) setHistory(result) }).catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(failure instanceof ApiError ? failure.message : 'Não foi possível carregar o histórico.')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [version, attempt, onSessionExpired])

  async function show(id: number) {
    if (pending.current) return
    if (open === id) { setOpen(null); return }
    if (details[id]) { setOpen(id); return }
    pending.current = true
    setBusy(true)
    setError('')
    try {
      const result = await getWorkoutSession(id)
      if (mounted.current) { setDetails(value => ({ ...value, [id]: result })); setOpen(id) }
    } catch (failure) {
      if (!mounted.current) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(failure instanceof ApiError ? failure.message : 'Não foi possível carregar os detalhes. Tente abrir novamente.')
    } finally { pending.current = false; if (mounted.current) setBusy(false) }
  }

  return <section className="session-history" aria-labelledby="history-title">
    <h2 id="history-title">Histórico de treinos concluídos</h2>
    {error && <div role="alert"><p className="notice notice--error">{error}</p><button type="button" className="button button--secondary" onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button></div>}
    {loading ? <p role="status">Carregando histórico…</p> : history.length === 0 ? !error && <div className="empty-state"><p>Você ainda não concluiu nenhum treino. Suas sessões concluídas aparecerão aqui.</p></div> : <ul className="workout-list">
      {history.map(session => <li className="workout-card" key={session.id}>
        <h3>{session.workout_name}</h3>
        <p>{sessionDate(session.started_at)} · Duração: {duration(session.duration_seconds)}</p>
        <button type="button" className="button button--secondary" disabled={busy} aria-expanded={open === session.id} aria-controls={`session-detail-${session.id}`} onClick={() => void show(session.id)}>{busy ? 'Carregando…' : open === session.id ? 'Fechar detalhes' : 'Ver detalhes'}<span className="sr-only"> {session.workout_name}</span></button>
        {open === session.id && details[session.id] && <div id={`session-detail-${session.id}`}>
          <ShareCompletion sessionId={session.id} onSessionExpired={onSessionExpired} />
          {details[session.id].exercises.map(exercise => <div key={exercise.id}>
            <h4>{exercise.position}. {exercise.exercise_name}</h4>
            <p className="secondary">{exercise.equipment_label} · Previsto: {exercise.planned_sets} × {exercise.repetitions_min}–{exercise.repetitions_max} repetições</p>
            <ul className="history-sets">{exercise.sets.map(set => <li key={set.id}>
              Série {set.position}: {set.completed ? 'Concluída' : 'Não realizada'} · {set.load_kg === null ? 'Carga não preenchida' : `${Number(set.load_kg).toLocaleString('pt-BR')} kg`} · {set.repetitions === null ? 'Repetições não preenchidas' : `${set.repetitions} repetições`}
            </li>)}</ul>
          </div>)}
        </div>}
      </li>)}
    </ul>}
  </section>
}
