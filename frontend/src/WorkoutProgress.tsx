import { useEffect, useState } from 'react'
import { ApiError, getProgressWorkouts, getWorkoutProgress, isSessionExpired } from './api'
import type { ProgressWorkout, WorkoutProgress } from './api'

type Props = { active: boolean; version: number; onSessionExpired: () => void }

function shortDate(date: string) {
  const [year, month, day] = date.split('-')
  return `${day}/${month}/${year}`
}

function seriesLabel(load: string | null, repetitions: number | null, equipment: string) {
  const unit = equipment === 'dumbbell' ? 'kg por halter' : 'kg'
  const weight = load === null ? '—' : `${Number(load).toLocaleString('pt-BR', { maximumFractionDigits: 3 })} ${unit}`
  return `${weight} × ${repetitions ?? '—'}`
}

export default function WorkoutProgressView({ active, version, onSessionExpired }: Props) {
  const [workouts, setWorkouts] = useState<ProgressWorkout[] | null>(null)
  const [workoutId, setWorkoutId] = useState<number | null>(null)
  const [weeks, setWeeks] = useState<'4' | '12'>('4')
  const [result, setResult] = useState<WorkoutProgress | null>(null)
  const [optionsError, setOptionsError] = useState('')
  const [resultError, setResultError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const failure = optionsError || resultError

  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    setOptionsError('')
    void getProgressWorkouts(controller.signal).then(data => {
      if (controller.signal.aborted) return
      setWorkouts(data.workouts)
      setWorkoutId(current => data.workouts.some(workout => workout.id === current) ? current
        : data.workouts.length === 1 ? data.workouts[0].id : null)
    }).catch(error => {
      if (controller.signal.aborted) return
      if (isSessionExpired(error)) onSessionExpired()
      else setOptionsError(error instanceof ApiError ? error.message : 'Não foi possível carregar as fichas.')
    })
    return () => controller.abort()
  }, [active, version, attempt, onSessionExpired])

  useEffect(() => {
    if (!active) return
    setResult(null)
    setResultError('')
    if (workoutId === null) return
    const controller = new AbortController()
    void getWorkoutProgress(workoutId, weeks, controller.signal).then(data => {
      if (!controller.signal.aborted) setResult(data)
    }).catch(error => {
      if (controller.signal.aborted) return
      if (isSessionExpired(error)) onSessionExpired()
      else setResultError(error instanceof ApiError ? error.message : 'Não foi possível carregar as semanas.')
    })
    return () => controller.abort()
  }, [active, workoutId, weeks, version, attempt, onSessionExpired])

  return <div className="workout-progress">
    {failure && <div role="alert"><p className="notice notice--error">{failure}</p><button type="button" className="button button--secondary" onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button></div>}
    {!workouts && !optionsError && <p role="status">Carregando fichas…</p>}
    {workouts?.length === 0 && <p className="empty-state">Conclua um treino para acompanhar o progresso da ficha.</p>}
    {workouts && workouts.length > 0 && <div className="weekly-progress-filters">
      <div className="field"><label htmlFor="weekly-progress-workout">Ficha</label>
        <select id="weekly-progress-workout" value={workoutId ?? ''} onChange={event => setWorkoutId(event.target.value ? Number(event.target.value) : null)}>
          <option value="">Selecione uma ficha</option>
          {workouts.map(workout => <option key={workout.id} value={workout.id}>{workout.name}{workout.is_active ? '' : ' (arquivada)'}</option>)}
        </select>
      </div>
      <div className="field"><label htmlFor="weekly-progress-period">Intervalo de semanas</label>
        <select id="weekly-progress-period" value={weeks} onChange={event => setWeeks(event.target.value === '12' ? '12' : '4')}>
          <option value="4">Últimas 4 semanas</option><option value="12">Últimas 12 semanas</option>
        </select>
      </div>
    </div>}
    {workoutId !== null && !result && !resultError && <p role="status">Carregando semanas…</p>}
    {result && <WeeklyResults result={result} />}
  </div>
}

function WeeklyResults({ result }: { result: WorkoutProgress }) {
  const dateTime = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: result.time_zone })
  return <>
    <p className="field-hint">As semanas começam na segunda, pela data de início do treino. A referência é a primeira série feita do exercício na sessão mais recente da semana em que ele foi realizado.</p>
    <ol className="weekly-progress-list">
      {result.weeks.map(week => {
        const sessionNumbers = new Map(week.sessions.map((session, index) => [session.id, week.sessions.length - index]))
        return <li key={week.starts_on} className={`weekly-progress-week${week.sessions.length === 0 ? ' weekly-progress-week--empty' : ''}`}>
        <header className="weekly-progress-heading">
          <h3>{shortDate(week.starts_on)} a {shortDate(week.ends_on)}</h3>
          {week.is_current && <span>Semana atual</span>}
        </header>
        {week.sessions.length === 0 ? <p className="weekly-progress-empty">Sem registro</p> : <>
          <p className="secondary">{week.sessions.length === 1 ? '1 sessão concluída' : `${week.sessions.length} sessões concluídas`}</p>
          {week.references.length === 0 && <p className="secondary">Nenhuma série concluída nesta semana.</p>}
          {week.references.length > 0 && <ul className="weekly-progress-references">
            {week.references.map(reference => <li key={reference.exercise_id}>
              <div><strong>{reference.exercise_name}</strong> <span className="secondary">· {reference.equipment_label}</span></div>
              <span className="weekly-progress-value">{seriesLabel(reference.series.load_kg, reference.series.repetitions, reference.equipment)}</span>
              <span className="field-hint">Sessão {sessionNumbers.get(reference.session_id)} · {dateTime.format(new Date(reference.started_at))} · Série {reference.series.position}</span>
              {reference.improvement && reference.compared_week && <span className="weekly-progress-improvement">
                {reference.improvement === 'load' ? 'Mais carga, mesmas repetições' : 'Mais repetições, mesma carga'} · desde {shortDate(reference.compared_week)}
              </span>}
            </li>)}
          </ul>}
          <details className="weekly-progress-details">
            <summary>Ver sessões e séries</summary>
            {week.sessions.map(session => <section key={session.id} className="weekly-progress-session">
              <h4>{session.name}</h4>
              <p className="field-hint">Sessão {sessionNumbers.get(session.id)} · {dateTime.format(new Date(session.started_at))}</p>
              <ol>
                {session.exercises.map(exercise => <li key={exercise.id} value={exercise.position}>
                  <strong>{exercise.name}</strong> <span className="secondary">· {exercise.equipment_label}</span>
                  <ul>{exercise.sets.map(series => <li key={series.position}>
                    Série {series.position} · {seriesLabel(series.load_kg, series.repetitions, exercise.equipment)}
                    {!series.completed && ' · Não realizada'}
                  </li>)}</ul>
                </li>)}
              </ol>
            </section>)}
          </details>
        </>}
      </li>})}
    </ol>
  </>
}
