import { useEffect, useRef, useState } from 'react'
import { ApiError, getExerciseProgress, getProgressOrigins, getSessionHistory, getWorkoutSession, isSessionExpired } from './api'
import type { ExerciseProgress, PageResult, ProgressOrigin, SessionSummary, WorkoutSession } from './api'
import { duration, sessionDate } from './SessionRunner'
import ShareCompletion from './ShareCompletion'
import WorkoutProgress from './WorkoutProgress'

type Props = { version: number; onSessionExpired: () => void }
function errorText(error: unknown) { return error instanceof ApiError ? error.message : 'Não foi possível carregar o progresso. Verifique a conexão e tente novamente.' }
function kg(value: string) { return Number(value).toLocaleString('pt-BR', { maximumFractionDigits: 3 }) + ' kg' }

export default function Progress({ active = true, ...props }: Props & { active?: boolean }) {
  const [view, setView] = useState<'exercise' | 'workout' | 'sessions'>('exercise')
  return <section className="progress-page" aria-labelledby="progress-title"><h2 id="progress-title">Progresso</h2>
    <nav className="section-tabs" aria-label="Consultar progresso">
      <button type="button" className="button button--secondary" aria-pressed={view === 'exercise'} onClick={() => setView('exercise')}>Por exercício</button>
      <button type="button" className="button button--secondary" aria-pressed={view === 'workout'} onClick={() => setView('workout')}>Por ficha</button>
      <button type="button" className="button button--secondary" aria-pressed={view === 'sessions'} onClick={() => setView('sessions')}>Sessões</button>
    </nav>
    <div hidden={view !== 'exercise'}><ExerciseHistory {...props} /></div>
    <div hidden={view !== 'sessions'}><SessionHistory {...props} /></div>
    {view === 'workout' && <WorkoutProgress {...props} active={active} />}
  </section>
}

function Pages({ result, page, busy, onPage }: { result: { count: number; next: string | null; previous: string | null }; page: number; busy: boolean; onPage: (page: number) => void }) {
  return <div className="progress-pages" aria-label="Paginação"><button type="button" className="button button--secondary" disabled={busy || !result.previous} onClick={() => onPage(page - 1)}>Anterior</button><span role="status">Página {page} · {result.count} registro(s)</span><button type="button" className="button button--secondary" disabled={busy || !result.next} onClick={() => onPage(page + 1)}>Próxima</button></div>
}

function ExerciseHistory({ version, onSessionExpired }: Props) {
  const [origins, setOrigins] = useState<ProgressOrigin[]>([])
  const [removed, setRemoved] = useState(false)
  const [origin, setOrigin] = useState('')
  const [result, setResult] = useState<PageResult<ExerciseProgress> | null>(null)
  const [page, setPage] = useState(1)
  const [loadingOrigins, setLoadingOrigins] = useState(true)
  const [loading, setLoading] = useState(false)
  const [originsError, setOriginsError] = useState('')
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setLoadingOrigins(true); setOriginsError('')
    void getProgressOrigins(controller.signal).then(data => {
      if (active) {
        setOrigins(data.origins); setRemoved(data.has_removed_origins)
        setOrigin(current => current === 'removed' ? data.has_removed_origins ? current : '' : data.origins.some(item => String(item.id) === current) ? current : '')
      }
    }).catch(failure => { if (active) { if (isSessionExpired(failure)) onSessionExpired(); else setOriginsError(errorText(failure)) } }).finally(() => { if (active) setLoadingOrigins(false) })
    return () => { active = false; controller.abort() }
  }, [version, attempt, onSessionExpired])
  useEffect(() => {
    if (!origin) { setResult(null); return }
    const controller = new AbortController()
    let active = true
    setLoading(true); setError(''); setResult(null)
    void getExerciseProgress(origin, page, controller.signal).then(data => { if (active) setResult(data) }).catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else if (failure instanceof ApiError && failure.status === 404 && page > 1) setPage(1)
      else setError(errorText(failure))
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [origin, page, version, attempt, onSessionExpired])
  const failure = originsError || error
  return <div className="exercise-progress">
    {loadingOrigins && <p role="status">Carregando exercícios com registros…</p>}
    {failure && <div role="alert"><p className="notice notice--error">{failure}</p><button type="button" className="button button--secondary" disabled={loading || loadingOrigins} onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button></div>}
    {!loadingOrigins && !originsError && origins.length === 0 && !removed ? <p className="empty-state">Ainda não há séries realizadas em treinos concluídos.</p> : <div className="field"><label htmlFor="progress-origin">Exercício de origem</label><select id="progress-origin" value={origin} disabled={loadingOrigins} onChange={event => { setOrigin(event.target.value); setPage(1) }}><option value="">Selecione um exercício</option>{origins.map(item => <option key={item.id} value={item.id}>{item.name} · {item.equipment_label} · ID {item.id}{item.is_active ? '' : ' (inativo)'}</option>)}{removed && <option value="removed">Sem origem — registros individuais</option>}</select></div>}
    {origin === 'removed' && <p className="notice notice--warning">A origem foi removida. Cada ocorrência é apresentada separadamente; nomes iguais não identificam o mesmo exercício.</p>}
    {loading && origin && <p role="status">Carregando séries realizadas…</p>}
    {result && (result.results.length === 0 ? <p className="empty-state">Nenhum registro concluído para esta origem.</p> : <ul className="progress-records">{result.results.map(item => <li key={item.id}><h3>{sessionDate(item.ended_at)}</h3><p className="secondary">{item.exercise_name} · Posição {item.position} na sessão</p><ul>{item.sets.map(set => <li key={set.position}>Série {set.position}: {kg(set.load_kg)} · {set.repetitions} repetições</li>)}</ul></li>)}</ul>)}
    {result && <Pages result={result} page={page} busy={loading} onPage={setPage} />}
  </div>
}

function SessionHistory({ version, onSessionExpired }: Props) {
  const [result, setResult] = useState<PageResult<SessionSummary> | null>(null)
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [detail, setDetail] = useState<WorkoutSession | null>(null)
  const pending = useRef(false)
  const mounted = useRef(true)
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  useEffect(() => { title.current?.focus() }, [detail?.id])
  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setLoading(true); setError('')
    void getSessionHistory(controller.signal, page).then(data => { if (active) setResult(data) }).catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else if (failure instanceof ApiError && failure.status === 404 && page > 1) setPage(1)
      else setError(errorText(failure))
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [version, page, attempt, onSessionExpired])
  async function show(id: number) {
    if (pending.current) return
    pending.current = true; setBusy(true); setError('')
    try { const session = await getWorkoutSession(id); if (mounted.current) setDetail(session) }
    catch (failure) { if (mounted.current) { if (isSessionExpired(failure)) onSessionExpired(); else setError(errorText(failure)) } }
    finally { pending.current = false; if (mounted.current) setBusy(false) }
  }
  return <section aria-labelledby="session-history-title">
    <h3 ref={title} id="session-history-title" className="progress-heading" tabIndex={-1}>{detail ? 'Detalhes da sessão' : 'Sessões concluídas'}</h3>
    {error && <div role="alert"><p className="notice notice--error">{error}</p><button type="button" className="button button--secondary" disabled={busy || loading} onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button></div>}
    {detail ? <div className="session-history-detail"><button type="button" className="button button--secondary" onClick={() => setDetail(null)}>Voltar às sessões</button><h4>{detail.workout_name}</h4><p>{sessionDate(detail.ended_at || detail.started_at)} · Duração: {duration(detail.duration_seconds)}</p><ShareCompletion sessionId={detail.id} onSessionExpired={onSessionExpired} />{detail.exercises.map(exercise => <section key={exercise.id}><h4>{exercise.position}. {exercise.exercise_name}</h4><p className="secondary">{exercise.equipment_label}{exercise.source_exercise === null ? ' · Origem removida' : ''}</p><ul className="history-sets">{exercise.sets.map(set => <li key={set.id}>Série {set.position}: {set.completed ? 'Concluída' : 'Não realizada'} · {set.load_kg === null ? 'Carga não preenchida' : kg(set.load_kg)} · {set.repetitions === null ? 'Repetições não preenchidas' : set.repetitions + ' repetições'}</li>)}</ul></section>)}</div>
      : loading ? <p role="status">Carregando sessões…</p> : result && (result.results.length === 0 ? <p className="empty-state">Você ainda não concluiu nenhum treino.</p> : <ul className="progress-sessions">{result.results.map(session => <li key={session.id}><div><h4>{session.workout_name}</h4><p className="secondary">{sessionDate(session.ended_at || session.started_at)} · {duration(session.duration_seconds)}</p></div><button type="button" className="button button--secondary" disabled={busy} onClick={() => void show(session.id)}>Ver detalhes<span className="sr-only"> de {session.workout_name}</span></button></li>)}</ul>)}
    {!detail && result && <Pages result={result} page={page} busy={loading || busy} onPage={setPage} />}
  </section>
}
