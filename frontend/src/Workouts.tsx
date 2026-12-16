import { useConfirm } from './Confirmation'
import ActionMenu from './ActionMenu'
import Icon from './Icon'
import { useEffect, useRef, useState } from 'react'
import WeeklyRoutine from './WeeklyRoutine'
import WorkoutEditor from './WorkoutEditor'
import { ApiError, deleteWorkout, getWorkout, getWorkouts, isSessionExpired, setWorkoutActive } from './api'
import type { Workout } from './api'

type Action = 'open' | 'edit' | 'status' | 'start' | 'delete'
type Props = { disabled: boolean; onSessionExpired: () => void; onStart: (workout: Workout) => Promise<void>; startDisabled: boolean; onResume: (id?: number) => void; sessionVersion: string }

export default function Workouts({ disabled, onSessionExpired, onStart, startDisabled, onResume, sessionVersion }: Props) {
  const [status, setStatus] = useState<'active' | 'archived'>('active')
  const [workouts, setWorkouts] = useState<Workout[]>([])
  const [routineEditing, setRoutineEditing] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [editor, setEditor] = useState<Workout | 'new' | null>(null)
  const [detail, setDetail] = useState<Workout | null>(null)
  const [busyId, setBusyId] = useState<number | null>(null)
  const [deleteBlocked, setDeleteBlocked] = useState(false)
  const pending = useRef(false)
  const mounted = useRef(true)
  const lastAction = useRef<{ workout: Workout; kind: Action } | null>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const busy = busyId !== null || disabled
  const visibleWorkouts = workouts.filter(workout => workout.is_active === (status === 'active'))

  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  useEffect(() => { if (editor === null) title.current?.focus() }, [editor, detail?.id])
  useEffect(() => {
    if (editor !== null || detail !== null) return
    const controller = new AbortController()
    let active = true
    setLoading(true); setError(''); lastAction.current = null
    void getWorkouts('all', controller.signal).then(result => { if (active) setWorkouts(result) }).catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(failure instanceof ApiError ? failure.message : 'Não foi possível carregar as fichas.')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [status, attempt, editor, detail, onSessionExpired])

  const confirm = useConfirm()
  function action(workout: Workout, kind: Action) {
    if (pending.current || disabled) return
    const run = () => execute(workout, kind)
    if (kind === 'status' && workout.is_active) return confirm({
      title: 'Arquivar ficha?', cancel: 'Manter ativa', accept: 'Arquivar ficha',
      description: '“' + workout.name + '” ficará em Arquivadas. Os exercícios e o histórico serão mantidos. Reative a ficha para voltar a usá-la.', run,
    })
    if (kind === 'delete') return confirm({
      title: 'Excluir ficha?', cancel: 'Manter ficha', accept: 'Excluir ficha', destructive: true,
      description: '“' + workout.name + '” e seus itens serão excluídos em definitivo. Os dias vinculados passam a ser descanso. Sessões, progresso e compartilhamentos serão preservados.', run,
    })
    return run()
  }

  async function execute(workout: Workout, kind: Action) {
    if (pending.current || disabled) return
    pending.current = true; setBusyId(workout.id); setError(''); setSuccess(''); setDeleteBlocked(false)
    lastAction.current = { workout, kind }
    try {
      if (kind === 'start') await onStart(workout)
      else if (kind === 'open' || kind === 'edit') {
        const result = await getWorkout(workout.id)
        if (mounted.current) { if (kind === 'edit') setEditor(result); else setDetail(result) }
      } else if (kind === 'delete') {
        const result = await deleteWorkout(workout.id)
        if (mounted.current) { setDetail(null); setSuccess(result.detail); setAttempt(value => value + 1) }
      } else {
        const result = await setWorkoutActive(workout.id, !workout.is_active)
        if (mounted.current) {
          setDetail(current => current?.id === result.id ? result : current)
          setSuccess(result.is_active ? 'Ficha reativada.' : 'Ficha arquivada. Ela permanece disponível em Arquivadas.')
          setAttempt(value => value + 1)
        }
      }
      lastAction.current = null
    } catch (failure) {
      if (!mounted.current) return
      if (isSessionExpired(failure)) onSessionExpired()
      else {
        if ((kind === 'delete' || (kind === 'status' && workout.is_active)) &&
            !(failure instanceof ApiError && failure.code === 'workout_in_progress')) throw failure
        setError(failure instanceof ApiError ? failure.message : 'Não foi possível concluir. Tente novamente.')
        setDeleteBlocked(failure instanceof ApiError && failure.code === 'workout_in_progress')
      }
    } finally { pending.current = false; if (mounted.current) setBusyId(null) }
  }

  const feedback = <>
    {success && <p className="notice notice--success" role="status">{success}</p>}
    {error && <div role="alert"><p className="notice notice--error">{error}</p>
      {deleteBlocked ? <button type="button" className="button button--primary" disabled={busy} onClick={() => onResume()}>Continuar treino</button>
        : <button type="button" className="button button--secondary" disabled={busy} onClick={() => { const failed = lastAction.current; if (failed) void action(failed.workout, failed.kind); else setAttempt(value => value + 1) }}>Tentar novamente</button>}
    </div>}
  </>
  function actions(workout: Workout, expanded = false) {
    return <div className="workout-actions">
      {workout.is_active && <button type="button" className="button button--primary" disabled={busy || startDisabled || workout.items.length === 0} onClick={() => void action(workout, 'start')}>Iniciar treino<span className="sr-only"> {workout.name}</span></button>}
      <button type="button" className="button button--secondary" disabled={busy} onClick={() => void action(workout, expanded ? 'edit' : 'open')}>{expanded ? 'Editar ficha' : 'Abrir ficha'}<span className="sr-only"> {workout.name}</span></button>
      <ActionMenu label={`Mais ações de ${workout.name}`}>
        {!expanded && <button type="button" disabled={busy} onClick={() => void action(workout, 'edit')}>
          <Icon name="edit" />Editar ficha
        </button>}
        <button type="button" disabled={busy} onClick={() => void action(workout, 'status')}>
          <Icon name={workout.is_active ? 'archive' : 'restore'} />{workout.is_active ? 'Arquivar ficha' : 'Reativar ficha'}
        </button>
        {workout.is_active && <p className="secondary">Arquivar mantém a ficha para reativar depois.</p>}
        <button type="button" className="danger-action" disabled={busy} onClick={() => void action(workout, 'delete')}>
          <Icon name="delete" />Excluir ficha
        </button>
      </ActionMenu>
    </div>
  }

  if (editor !== null) return <WorkoutEditor workout={editor === 'new' ? null : editor} disabled={disabled} onSessionExpired={onSessionExpired}
    onCancel={() => setEditor(null)} onSaved={workout => { setStatus(workout.is_active ? 'active' : 'archived'); setDetail(workout); setEditor(null); setSuccess('Ficha salva com sucesso.') }} />

  if (detail !== null) return <section className="workout-detail">
    <button type="button" className="button button--secondary" disabled={busy} onClick={() => setDetail(null)}>Voltar às fichas</button>
    <h2 ref={title} className="page-title" tabIndex={-1}>{detail.name}</h2>
    <p className="secondary">{detail.is_active ? 'Ativa' : 'Arquivada'} · {detail.items.length} {detail.items.length === 1 ? 'exercício' : 'exercícios'}</p>
    {detail.description && <p className="workout-description">{detail.description}</p>}
    {feedback}
    {detail.items.length === 0 ? <p>Ficha vazia. Use Editar ficha para adicionar exercícios.</p> : <ol className="workout-summary">{detail.items.map(item => <li key={item.id}><strong>{item.exercise.name}</strong> — {item.sets} séries de {item.repetitions_min}–{item.repetitions_max} repetições<span className="secondary">{item.exercise.muscle_group_label} · {item.exercise.equipment_label}</span>{!item.exercise.is_active && <span className="unavailable">Indisponível para novas inclusões</span>}</li>)}</ol>}
    {actions(detail, true)}
  </section>

  return <>
    {feedback}
    <div className={routineEditing ? undefined : 'plans-layout'}>
      <WeeklyRoutine workouts={workouts} workoutsLoading={loading} disabled={busy}
        startDisabled={startDisabled || loading} onStart={workout => void action(workout, 'start')}
        sessionVersion={sessionVersion} onResume={onResume}
        onSessionExpired={onSessionExpired} onEditingChange={setRoutineEditing}
        onWorkoutCreated={workout => setWorkouts(current => [...current, workout].sort((a, b) => a.name.localeCompare(b.name, 'pt-BR')))} />
      <section className="workout-manager" aria-labelledby="plans-title" hidden={routineEditing}>
        <div className="plans-toolbar"><h2 id="plans-title" className="page-title" ref={title} tabIndex={-1}>Fichas</h2>
          <div className="field"><label className="sr-only" htmlFor="workout-status">Consultar fichas</label><select id="workout-status" value={status} disabled={busy} onChange={event => { setStatus(event.target.value as 'active' | 'archived'); setSuccess('') }}><option value="active">Ativas</option><option value="archived">Arquivadas</option></select></div>
          <button type="button" className="button button--primary" disabled={busy} onClick={() => { setEditor('new'); setSuccess('') }}><Icon name="add" size={18} />Criar treino</button>
        </div>
        <div aria-busy={loading}>
          {loading ? <p role="status">Carregando fichas…</p> : visibleWorkouts.length === 0 ? !error &&
            <p className="empty-state">{status === 'active' ? 'Nenhuma ficha ativa. Crie uma ou consulte Arquivadas.' : 'Nenhuma ficha arquivada.'}</p> :
            <ul className="workout-list">{visibleWorkouts.map(workout =>
              <li className="workout-card" key={workout.id}>
                <div className="workout-identity">
                  <Icon name="dumbbell" size={24} />
                  <div>
                    <h3>{workout.name}</h3>
                    <p className="secondary">{workout.is_active ? 'Ativa' : 'Arquivada'} · {workout.items.length} {workout.items.length === 1 ? 'exercício' : 'exercícios'}</p>
                  </div>
                </div>
                {actions(workout)}
              </li>
            )}</ul>}
        </div>
      </section>
    </div>
  </>
}
