import { useEffect, useRef, useState } from 'react'
import { ApiError, getExerciseProgress, getProgressOrigins, getSessionHistory, getWorkoutSession, isSessionExpired } from './api'
import type { ExerciseProgress, PageResult, ProgressOrigin, SessionSummary, WorkoutSession } from './api'
import { duration, sessionDate } from './SessionRunner'
import ShareCompletion from './ShareCompletion'
import WorkoutProgress from './WorkoutProgress'
import CardioProgress from './CardioProgress'

type Props = { version: number; onSessionExpired: () => void }
function errorText(error: unknown) { return error instanceof ApiError ? error.message : 'Não foi possível carregar o progresso. Verifique a conexão e tente novamente.' }
function HistorySeries({ sets, equipment }: {
  sets: { position: number; load_kg: string | null; repetitions: number | null; completed?: boolean }[]
  equipment: string
}) {
  const unit = equipment === 'dumbbell' ? 'kg por halter' : 'kg'
  return <ul className="progress-series">
    {sets.map(set => <li key={set.position}>
      <span>Série {set.position}{set.completed === false && <small>Não realizada</small>}</span>
      <strong>{set.load_kg === null ? '—' : Number(set.load_kg).toLocaleString('pt-BR', { maximumFractionDigits: 3 })}
        {set.load_kg !== null && <small>{unit}</small>}
      </strong>
      <strong>{set.repetitions ?? '—'}{set.repetitions !== null && <small>repetições</small>}</strong>
    </li>)}
  </ul>
}

function ExerciseSessionCards({ records }: { records: ExerciseProgress[] }) {
  const sessions = new Map<number, ExerciseProgress[]>()
  for (const record of records) {
    const existing = sessions.get(record.session_id)
    if (existing) existing.push(record)
    else sessions.set(record.session_id, [record])
  }
  return <ul className="progress-records">
    {Array.from(sessions, ([id, items]) => <li key={id} className="progress-card">
      <header className="progress-card-heading">
        <h3>{items[0].workout_name}</h3>
        <time dateTime={items[0].ended_at}>{sessionDate(items[0].ended_at)}</time>
      </header>
      {items.map(item => <section className="progress-card-exercise" key={item.id}>
        <h4>{item.exercise_name}</h4>
        <p>{item.equipment_label}{items.length > 1 && ` · Posição ${item.position} na sessão`}</p>
        <HistorySeries sets={item.sets} equipment={item.equipment} />
      </section>)}
    </li>)}
  </ul>
}

export default function Progress({ active = true, ...props }: Props & { active?: boolean }) {
  const [view, setView] = useState<'exercise' | 'workout' | 'sessions'>('exercise')
  const [area, setArea] = useState<'strength' | 'cardio'>('strength')
  const [cardioOpened, setCardioOpened] = useState(false)
  return <section className="progress-page" aria-labelledby="progress-title">
    <header className="progress-page-heading">
      <h2 id="progress-title">Progresso</h2>
      <p>Histórico e evolução dos seus treinos</p>
    </header>
    <nav className="section-tabs progress-areas" aria-label="Tipo de progresso">
      <button type="button" className="button button--secondary" aria-pressed={area === 'strength'} onClick={() => setArea('strength')}>Musculação</button>
      <button type="button" className="button button--secondary" aria-pressed={area === 'cardio'} onClick={() => { setArea('cardio'); setCardioOpened(true) }}>Cardio</button>
    </nav>
    <div hidden={area !== 'strength'}>
      <nav className="section-tabs progress-filters" aria-label="Consultar progresso de musculação">
        <button type="button" className="button button--secondary" aria-pressed={view === 'exercise'} onClick={() => setView('exercise')}>Por exercício</button>
        <button type="button" className="button button--secondary" aria-pressed={view === 'workout'} onClick={() => setView('workout')}>Por ficha</button>
        <button type="button" className="button button--secondary" aria-pressed={view === 'sessions'} onClick={() => setView('sessions')}>Sessões</button>
      </nav>
      <div hidden={view !== 'exercise'}><ExerciseHistory {...props} /></div>
      <div hidden={view !== 'sessions'}><SessionHistory {...props} /></div>
      {view === 'workout' && <WorkoutProgress {...props} active={active && area === 'strength'} />}
    </div>
    {cardioOpened && <div hidden={area !== 'cardio'}>
      <CardioProgress active={active && area === 'cardio'} onSessionExpired={props.onSessionExpired} />
    </div>}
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
    {!loadingOrigins && !originsError && origins.length === 0 && !removed ? <p className="empty-state">Ainda não há séries realizadas em treinos concluídos.</p> : <div className="field progress-selector">
      <label htmlFor="progress-origin">Exercício</label>
      <select id="progress-origin" value={origin} disabled={loadingOrigins} onChange={event => { setOrigin(event.target.value); setPage(1) }}>
        <option value="">Selecione um exercício</option>
        {origins.map(item => <option key={item.id} value={item.id}>{item.name} · {item.equipment_label}{item.is_active ? '' : ' (inativo)'}</option>)}
        {removed && <option value="removed">Exercícios sem vínculo</option>}
      </select>
    </div>}
    {origin === 'removed' && <p className="notice notice--warning">A origem foi removida. Cada ocorrência é apresentada separadamente; nomes iguais não identificam o mesmo exercício.</p>}
    {loading && origin && <p role="status">Carregando séries realizadas…</p>}
    {result && (result.results.length === 0 ? <p className="empty-state">Nenhum registro concluído para este exercício.</p> : <ExerciseSessionCards records={result.results} />)}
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
    {detail ? <div className="session-history-detail">
      <button type="button" className="button button--secondary" onClick={() => setDetail(null)}>Voltar às sessões</button>
      <article className="progress-card">
        <header className="progress-card-heading">
          <h4>{detail.workout_name}</h4>
          <time dateTime={detail.ended_at || detail.started_at}>{sessionDate(detail.ended_at || detail.started_at)}</time>
        </header>
        <p className="secondary">{duration(detail.duration_seconds)}</p>
        {detail.exercises.map(exercise => <section className="progress-card-exercise" key={exercise.id}>
          <h4>{exercise.position}. {exercise.exercise_name}</h4>
          <p>{exercise.equipment_label}{exercise.source_exercise === null ? ' · Origem removida' : ''}</p>
          <HistorySeries sets={exercise.sets} equipment={exercise.equipment} />
        </section>)}
      </article>
      <ShareCompletion sessionId={detail.id} onSessionExpired={onSessionExpired} />
    </div> : loading ? <p role="status">Carregando sessões…</p> : result && (
      result.results.length === 0 ? <p className="empty-state">Você ainda não concluiu nenhum treino.</p>
        : <ul className="progress-sessions">{result.results.map(session => <li key={session.id} className="progress-card">
          <div><h4>{session.workout_name}</h4>
            <time dateTime={session.ended_at || session.started_at}>{sessionDate(session.ended_at || session.started_at)}</time>
            <span className="secondary"> · {duration(session.duration_seconds)}</span>
          </div>
          <button type="button" className="button button--secondary" disabled={busy} onClick={() => void show(session.id)}>Ver detalhes<span className="sr-only"> de {session.workout_name}</span></button>
        </li>)}</ul>
    )}
    {!detail && result && <Pages result={result} page={page} busy={loading || busy} onPage={setPage} />}
  </section>
}
