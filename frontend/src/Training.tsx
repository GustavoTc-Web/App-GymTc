import { useEffect, useRef, useState } from 'react'
import Workouts from './Workouts'
import SessionRunner, { sessionDate } from './SessionRunner'
import Progress from './Progress'
import CardioProgress from './CardioProgress'
import ShareCompletion from './ShareCompletion'
import { ApiError, getCurrentSession, isSessionExpired, startWorkoutSession } from './api'
import type { Workout, WorkoutSession } from './api'
import { newRequestKey } from './newRequestKey'

type Props = { accountId: number; disabled: boolean; onSessionExpired: () => void }

export default function Training({ accountId, disabled, onSessionExpired }: Props) {
  const [current, setCurrent] = useState<WorkoutSession | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [historyVersion, setHistoryVersion] = useState(0)
  const [cardioVersion, setCardioVersion] = useState(0)
  const [area, setArea] = useState<'fichas' | 'cardio' | 'progresso'>('fichas')
  const [cardioOpened, setCardioOpened] = useState(false)
  const [progressOpened, setProgressOpened] = useState(false)
  const [running, setRunning] = useState(false)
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
    const key = keys.current.get(workout.id) ?? newRequestKey()
    keys.current.set(workout.id, key)
    try {
      const session = await startWorkoutSession(workout.id, key)
      if (!mounted.current) return
      keys.current.delete(workout.id)
      if (session.status === 'in_progress') { setCurrent(session); setRunning(true); setCompletedId(null) }
      else setNotice('Este pedido de início já foi processado e o treino foi encerrado. Inicie novamente para uma nova sessão.')
    } catch (failure) {
      if (mounted.current && failure instanceof ApiError && failure.status === 409) setAttempt(value => value + 1)
      throw failure
    } finally { starting.current = false }
  }

  function resume(sessionId?: number) {
    setArea('fichas'); setRunning(true)
    if (!current || (sessionId !== undefined && current.id !== sessionId)) {
      setCurrent(null)
      setAttempt(value => value + 1)
    }
  }
  return <div className="training-space">
    <nav className="section-tabs training-tabs" aria-label="Meus treinos">
      <button type="button" className="button button--secondary" aria-pressed={area === 'fichas'} onClick={() => setArea('fichas')}>Fichas</button>
      <button type="button" className="button button--secondary" aria-pressed={area === 'cardio'} onClick={() => { setArea('cardio'); setCardioOpened(true) }}>Cardio</button>
      <button type="button" className="button button--secondary" aria-pressed={area === 'progresso'} onClick={() => { setArea('progresso'); setProgressOpened(true) }}>Progresso</button>
    </nav>
    <div hidden={area !== 'fichas'}>
      {loading && <p role="status">Verificando treino em andamento…</p>}
      {error && <div role="alert"><p className="notice notice--error">{error}</p><button className="button button--secondary" type="button" onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button></div>}
      {notice && <p className="notice notice--success" role="status">{notice}</p>}
      {completedId !== null && <ShareCompletion key={completedId} sessionId={completedId} onSessionExpired={onSessionExpired} />}
      {current && !running && <section className="current-workout" aria-label="Treino em andamento"><div><h2>Treino em andamento</h2><p>{current.workout_name} · {sessionDate(current.started_at)}</p></div><button type="button" className="button button--primary" disabled={disabled} onClick={() => resume()}>Continuar treino</button></section>}
      {current && <div hidden={!running}><SessionRunner key={current.id} accountId={accountId} session={current} disabled={disabled} onBack={() => setRunning(false)} onSessionExpired={onSessionExpired} onEnded={result => {
        setCurrent(null); setRunning(false)
        setCompletedId(result.status === 'completed' ? result.id : null)
        setNotice(result.status === 'completed' ? 'Treino concluído e salvo. Você pode consultá-lo em Progresso.' : 'Treino cancelado.')
        setHistoryVersion(value => value + 1)
      }} /></div>}
      <div hidden={current !== null && running}><Workouts disabled={disabled} onSessionExpired={onSessionExpired} onStart={start}
        startDisabled={loading || !!error || current !== null} onResume={resume} sessionVersion={`${current?.id ?? ''}:${historyVersion}`} /></div>
    </div>
    {cardioOpened && <div hidden={area !== 'cardio'}>
      <CardioProgress mode="manage" active={area === 'cardio'} version={cardioVersion} onSessionExpired={onSessionExpired}
        onChanged={() => setCardioVersion(value => value + 1)} />
    </div>}
    {progressOpened && <div hidden={area !== 'progresso'}>
      <Progress active={area === 'progresso'} version={historyVersion} cardioVersion={cardioVersion} onSessionExpired={onSessionExpired} />
    </div>}
  </div>
}
