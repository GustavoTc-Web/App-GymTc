import { useEffect, useRef, useState } from 'react'
import WorkoutEditor from './WorkoutEditor'
import { ApiError, getWorkout, getWorkouts, isSessionExpired, setWorkoutActive } from './api'
import type { Workout } from './api'

type Props = { disabled: boolean; onSessionExpired: () => void; onStart: (workout: Workout) => Promise<void>; startDisabled: boolean }

export default function Workouts({ disabled, onSessionExpired, onStart, startDisabled }: Props) {
  const [status, setStatus] = useState<'active' | 'archived'>('active')
  const [workouts, setWorkouts] = useState<Workout[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [editor, setEditor] = useState<Workout | 'new' | null>(null)
  const [busyId, setBusyId] = useState<number | null>(null)
  const pending = useRef(false)
  const mounted = useRef(true)
  const createButton = useRef<HTMLButtonElement>(null)
  const wasEditing = useRef(false)

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])
  useEffect(() => {
    if (wasEditing.current && editor === null) createButton.current?.focus()
    wasEditing.current = editor !== null
  }, [editor])

  useEffect(() => {
    if (editor !== null) return
    const controller = new AbortController()
    let active = true
    setLoading(true)
    setError('')
    void getWorkouts(status, controller.signal).then(result => {
      if (active) setWorkouts(result)
    }).catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(failure instanceof ApiError ? failure.message : 'Não foi possível carregar os treinos.')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [status, attempt, editor, onSessionExpired])

  async function action(workout: Workout, kind: 'edit' | 'status' | 'start') {
    if (pending.current || disabled) return
    if (kind === 'status' && workout.is_active && !window.confirm(`Arquivar “${workout.name}”? A ficha e seus exercícios serão preservados.`)) return
    pending.current = true
    setBusyId(workout.id)
    setError('')
    setSuccess('')
    try {
      if (kind === 'start') {
        await onStart(workout)
      } else if (kind === 'edit') {
        const result = await getWorkout(workout.id)
        if (mounted.current) setEditor(result)
      } else {
        await setWorkoutActive(workout.id, !workout.is_active)
        if (mounted.current) {
          setSuccess(workout.is_active ? 'Treino arquivado. Consulte-o em Arquivados.' : 'Treino reativado. Consulte-o em Ativos.')
          setAttempt(current => current + 1)
        }
      }
    } catch (failure) {
      if (!mounted.current) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(failure instanceof ApiError ? failure.message : 'Não foi possível concluir a operação. Tente novamente.')
    } finally {
      pending.current = false
      if (mounted.current) setBusyId(null)
    }
  }

  if (editor !== null) return <WorkoutEditor workout={editor === 'new' ? null : editor} disabled={disabled} onSessionExpired={onSessionExpired}
    onCancel={() => setEditor(null)} onSaved={workout => {
      setStatus(workout.is_active ? 'active' : 'archived')
      setEditor(null)
      setSuccess('Treino salvo com sucesso.')
    }} />

  const busy = busyId !== null || disabled
  return <div className="workout-manager">
    <div className="workout-toolbar">
      <button ref={createButton} type="button" className="button button--primary" disabled={busy} onClick={() => { setEditor('new'); setSuccess('') }}>Criar treino</button>
      <div className="field">
        <label htmlFor="workout-status">Consultar fichas</label>
        <select id="workout-status" value={status} disabled={busy} onChange={event => { setStatus(event.target.value as 'active' | 'archived'); setSuccess('') }}>
          <option value="active">Ativos</option><option value="archived">Arquivados</option>
        </select>
      </div>
    </div>
    {success && <p className="notice notice--success" role="status">{success}</p>}
    {error && <div role="alert" className="catalog-state">
      <p className="notice notice--error">{error}</p>
      <button type="button" className="button button--secondary" disabled={busy} onClick={() => setAttempt(current => current + 1)}>Tentar novamente</button>
    </div>}
    <div aria-busy={loading}>
      {loading ? <p role="status">Carregando treinos…</p> : workouts.length === 0 ? !error && <div className="empty-state">
        <h2>{status === 'active' ? 'Nenhum treino ativo' : 'Nenhum treino arquivado'}</h2>
        <p>{status === 'active' ? 'Crie sua primeira ficha ou consulte as fichas arquivadas.' : 'As fichas que você arquivar continuarão disponíveis aqui.'}</p>
      </div> : <ul className="workout-list">
        {workouts.map(workout => <li className="workout-card" key={workout.id}>
          <h2>{workout.name}</h2>
          <p className="secondary">{workout.is_active ? 'Ativo' : 'Arquivado'} · {workout.items.length} {workout.items.length === 1 ? 'exercício' : 'exercícios'}</p>
          {workout.description && <p className="workout-description">{workout.description}</p>}
          {workout.items.length === 0 ? <p className="secondary">Ficha vazia, pronta para montar.</p> : <ol className="workout-summary">
            {workout.items.map(item => <li key={item.id}>
              <strong>{item.exercise.name}</strong> — {item.sets} séries de {item.repetitions_min}–{item.repetitions_max} repetições
              <span className="secondary">{item.exercise.muscle_group_label} · {item.exercise.equipment_label}</span>
              {!item.exercise.is_active && <span className="unavailable">Indisponível para novas inclusões</span>}
            </li>)}
          </ol>}
          <div className="workout-actions">
            {workout.is_active && <button type="button" className="button button--primary" disabled={busy || startDisabled || workout.items.length === 0} onClick={() => void action(workout, 'start')}>Iniciar treino<span className="sr-only"> {workout.name}</span></button>}
            <button type="button" className="button button--secondary" disabled={busy} onClick={() => void action(workout, 'edit')}>Editar<span className="sr-only"> {workout.name}</span></button>
            <button type="button" className="button button--secondary" disabled={busy} onClick={() => void action(workout, 'status')}>
              {busyId === workout.id ? 'Aguarde…' : workout.is_active ? 'Arquivar' : 'Reativar'}<span className="sr-only"> {workout.name}</span>
            </button>
          </div>
        </li>)}
      </ul>}
    </div>
  </div>
}
