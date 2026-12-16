import { useConfirm } from './Confirmation'
import ActionMenu from './ActionMenu'
import Icon from './Icon'
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import WorkoutEditor from './WorkoutEditor'
import WorkoutSessionSummary from './WorkoutSessionSummary'
import { ApiError, changeRoutineStatus, deleteRoutinePlan, getRoutineManagement, getWorkoutSession, isSessionExpired, saveRoutinePlan } from './api'
import type { WeeklyRoutine as Routine, RoutineManagement, StoredRoutine, Workout, WorkoutSession } from './api'
import './weekly-routine.css'

const weekdays = ['Segunda-feira', 'Terça-feira', 'Quarta-feira', 'Quinta-feira', 'Sexta-feira', 'Sábado', 'Domingo']
const shortDays = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom']

type Props = {
  workouts: Workout[]
  workoutsLoading: boolean
  disabled: boolean
  startDisabled: boolean
  onStart: (workout: Workout) => void
  onResume: (sessionId: number) => void
  sessionVersion: string
  onSessionExpired: () => void
  onWorkoutCreated: (workout: Workout) => void
  onEditingChange: (editing: boolean) => void
}

export default function WeeklyRoutine({
  workouts, workoutsLoading, disabled, startDisabled, onStart, onResume, sessionVersion, onSessionExpired, onWorkoutCreated, onEditingChange,
}: Props) {
  const [week, setWeek] = useState<RoutineManagement | null>(null)
  const [selectedDay, setSelectedDay] = useState<number | null>(null)
  const [summary, setSummary] = useState<number | null>(null)
  const [draft, setDraft] = useState<Routine | null>(null)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [showArchived, setShowArchived] = useState(false)
  const [createFor, setCreateFor] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const pending = useRef(false)
  const mounted = useRef(true)
  const heading = useRef<HTMLHeadingElement>(null)
  const name = useRef<HTMLInputElement>(null)
  const focusDay = useRef<number | null>(null)
  const dayInputs = useRef<(HTMLSelectElement | null)[]>([])
  const byId = new Map(workouts.map(workout => [workout.id, workout]))
  const routine = week?.routine ?? null
  const today = (week?.today ?? 1) - 1
  const selected = selectedDay ?? today

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError('')
    void getRoutineManagement(controller.signal).then(result => {
      if (controller.signal.aborted) return
      setWeek(result)
    }).catch(failure => {
      if (controller.signal.aborted) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(failure instanceof ApiError ? failure.message : 'Não foi possível carregar a rotina.')
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [attempt, onSessionExpired, sessionVersion])

  useEffect(() => {
    if (createFor !== null || draft === null || focusDay.current === null) return
    dayInputs.current[focusDay.current]?.focus()
    focusDay.current = null
  }, [createFor, draft])

  function edit(plan?: StoredRoutine) {
    setEditingId(plan?.id ?? null)
    setDraft(plan ? { name: plan.name, days: [...plan.days] } : { name: '', days: Array(7).fill(null) })
    setNotice('')
    setError('')
    onEditingChange(true)
    // O campo é montado pela próxima renderização.
    requestAnimationFrame(() => name.current?.focus())
  }

  function closeEditor() {
    setDraft(null)
    setError('')
    onEditingChange(false)
    requestAnimationFrame(() => heading.current?.focus())
  }

  function choose(day: number, workoutId: number | null) {
    setDraft(current => current && { ...current, days: current.days.map((id, index) => index === day ? workoutId : id) })
  }

  const confirm = useConfirm()
  function manage(plan: StoredRoutine, action: 'archive' | 'activate' | 'delete') {
    if (disabled || pending.current) return
    const run = () => updatePlan(plan, action)
    if (action === 'delete') return confirm({
      title: 'Excluir rotina?', cancel: 'Manter rotina', accept: 'Excluir rotina', destructive: true,
      description: 'A programação de “' + plan.name + '” será excluída em definitivo. Suas fichas, sessões e progresso serão preservados.', run,
    })
    if (action === 'activate' && routine) return confirm({
      title: 'Reativar rotina?', cancel: 'Manter atual', accept: 'Reativar rotina',
      description: '“' + plan.name + '” passará a ser a rotina ativa. “' + routine.name + '” será arquivada e poderá ser reativada.', run,
    })
    return run()
  }

  async function updatePlan(plan: StoredRoutine, action: 'archive' | 'activate' | 'delete') {
    if (disabled || pending.current) return
    pending.current = true
    setSaving(true)
    setError('')
    setNotice('')
    try {
      const result = action === 'delete' ? await deleteRoutinePlan(plan.id) : await changeRoutineStatus(plan.id, action === 'activate')
      if (!mounted.current) return
      setWeek(result)
      setSummary(null)
      setSelectedDay(null)
      setNotice(action === 'delete' ? 'Rotina excluída.' : action === 'archive' ? 'Rotina arquivada.' : 'Rotina reativada.')
      requestAnimationFrame(() => heading.current?.focus())
    } catch (failure) {
      if (!mounted.current) return
      if (isSessionExpired(failure)) onSessionExpired()
      else if (action === 'delete' || (action === 'activate' && routine)) throw failure
      else setError(failure instanceof ApiError ? failure.message : 'Não foi possível atualizar a rotina. Tente novamente.')
    } finally {
      pending.current = false
      if (mounted.current) setSaving(false)
    }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!draft || pending.current || disabled) return
    setError('')
    setNotice('')
    if (!draft.name.trim()) { setError('Informe o nome da rotina.'); name.current?.focus(); return }
    pending.current = true
    setSaving(true)
    try {
      const result = await saveRoutinePlan(editingId, { ...draft, name: draft.name.trim() })
      if (!mounted.current) return
      setWeek(result)
      setSelectedDay(null)
      setSummary(null)
      setNotice('Rotina salva.')
      closeEditor()
    } catch (failure) {
      if (!mounted.current) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(failure instanceof ApiError
        ? [failure.message, ...Object.values(failure.fields).flat()].join(' ')
        : 'Não foi possível salvar. Suas escolhas continuam no formulário.')
    } finally {
      pending.current = false
      if (mounted.current) setSaving(false)
    }
  }

  if (createFor !== null) {
    function returnToDay() {
      focusDay.current = createFor
      setCreateFor(null)
    }
    return <>
      <p className="secondary">Nova ficha para {weekdays[createFor]}</p>
      <WorkoutEditor workout={null} disabled={disabled} onSessionExpired={onSessionExpired}
        onCancel={returnToDay} onSaved={workout => {
          onWorkoutCreated(workout)
          choose(createFor, workout.id)
          setNotice(`Ficha “${workout.name}” adicionada a ${weekdays[createFor]}. Salve a rotina para confirmar.`)
          returnToDay()
        }} />
    </>
  }

  if (draft) return <section className="weekly-routine" aria-labelledby="routine-editor-title">
    <form onSubmit={save} aria-busy={saving}>
      <fieldset className="form-fields" disabled={disabled || saving}>
        <legend className="sr-only">Programação da semana</legend>
        <h2 id="routine-editor-title" className="page-title">{editingId !== null ? 'Editar rotina semanal' : 'Criar rotina semanal'}</h2>
        <div className="field">
          <label htmlFor="routine-name">Nome da rotina</label>
          <input id="routine-name" ref={name} required maxLength={100} value={draft.name}
            onChange={event => setDraft({ ...draft, name: event.target.value })} />
        </div>
        <p className="secondary">Escolha uma ficha ou marque Descanso em cada dia. A programação se repete toda semana.</p>
        {editingId === null && routine && <p className="notice notice--warning">Ao salvar, esta rotina ficará ativa e “{routine.name}” será arquivada.</p>}
        <p className="secondary">Fichas arquivadas ficam vinculadas, mas só podem ser iniciadas após reativação. Excluir uma ficha deixa seus dias como Descanso.</p>
        {notice && <p role="status" className="notice notice--success">{notice}</p>}
        <div className="routine-edit-days">
          {weekdays.map((day, index) => <div className="routine-edit-day" key={day}>
            <div className="field">
              <label htmlFor={`routine-${index}`}>{day}</label>
              <select id={`routine-${index}`} ref={element => { dayInputs.current[index] = element }}
                value={draft.days[index] ?? ''} onChange={event => choose(index, event.target.value ? Number(event.target.value) : null)}>
                <option value="">Descanso</option>
                {draft.days[index] !== null && !byId.has(draft.days[index]) &&
                  <option value={draft.days[index]}>Ficha indisponível</option>}
                {workouts.map(workout => <option key={workout.id} value={workout.id}>{workout.name}{workout.is_active ? '' : ' (arquivada)'}</option>)}
              </select>
            </div>
            <button type="button" className="button button--secondary" onClick={() => { setNotice(''); setCreateFor(index) }}>
              Criar ficha<span className="sr-only"> para {day}</span>
            </button>
          </div>)}
        </div>
      </fieldset>
      {error && <p role="alert" className="notice notice--error">{error}</p>}
      <div className="routine-actions">
        <button type="button" className="button button--secondary" disabled={saving} onClick={() => { setNotice(''); closeEditor() }}>Cancelar</button>
        <button type="submit" className="button button--primary" disabled={disabled || saving}>{saving ? 'Salvando…' : 'Salvar rotina'}</button>
      </div>
    </form>
  </section>

  const selectedId = routine?.days[selected] ?? null
  const workout = selectedId === null ? null : byId.get(selectedId)
  const date = week?.dates[selected]
  const session = week?.sessions[selected]
  const showSummary = session?.status === 'completed' && summary === session.id
  return <section className="weekly-routine" aria-labelledby="weekly-routine-title">
    <div className="routine-heading">
      <div>
        {routine && <p className="eyebrow"><Icon name="calendar" size={16} /> Rotina semanal</p>}
        <h2 id="weekly-routine-title" className="page-title" ref={heading} tabIndex={-1}>{routine?.name ?? 'Rotina semanal'}</h2>
      </div>
      {week && <ActionMenu label="Gerenciar rotinas">
        {routine && <>
          <button type="button" disabled={disabled || saving || workoutsLoading} onClick={() => edit(routine)}>
            <Icon name="edit" />Editar rotina
          </button>
          <button type="button" disabled={disabled || loading || saving || workoutsLoading} onClick={() => edit()}>
            <Icon name="add" />Criar rotina
          </button>
          <button type="button" disabled={disabled || saving} onClick={() => void manage(routine, 'archive')}>
            <Icon name="archive" />Arquivar rotina
          </button>
        </>}
        <button type="button" aria-expanded={showArchived} aria-controls="archived-routines"
          onClick={() => setShowArchived(value => !value)}>
          <Icon name="folder" />{showArchived ? 'Ocultar arquivadas' : 'Consultar arquivadas'}
        </button>
        {routine && <button type="button" className="danger-action" disabled={disabled || saving} onClick={() => void manage(routine, 'delete')}>
          <Icon name="delete" />Excluir rotina
        </button>}
      </ActionMenu>}
    </div>
    {week && !routine && <div className="empty-state">
      <p>Organize suas fichas e dias de descanso na semana.</p>
      <button type="button" className="button button--primary" disabled={disabled || loading || saving || workoutsLoading} onClick={() => edit()}>
        <Icon name="add" />Criar rotina
      </button>
    </div>}
    {loading && <p role="status">Carregando rotina…</p>}
    {error && <div role="alert"><p className="notice notice--error">{error}</p>
      <button type="button" className="button button--secondary" onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button>
    </div>}
    {notice && <p role="status" className="notice notice--success">{notice}</p>}
    {week && showArchived && <div id="archived-routines" className="archived-routines">
      <h3>Rotinas arquivadas</h3>
      {week.archived.length === 0 && <p className="secondary">Nenhuma rotina arquivada.</p>}
      {week.archived.map(plan => <details key={plan.id} className="routine-workout">
        <summary>{plan.name}</summary>
        <dl className="archived-routine-days">
          {plan.days.map((id, index) => {
            const planned = id === null ? null : byId.get(id)
            return <div key={weekdays[index]}><dt>{weekdays[index]}</dt>
              <dd>{planned ? planned.name + (planned.is_active ? '' : ' (ficha arquivada)') : id === null ? 'Descanso' : 'Ficha indisponível'}</dd></div>
          })}
        </dl>
        <div className="routine-actions">
          <button type="button" className="button button--secondary" disabled={disabled || saving} onClick={() => void manage(plan, 'activate')}>
            <Icon name="restore" />Reativar
          </button>
          <button type="button" className="button button--secondary danger-action" disabled={disabled || saving} onClick={() => void manage(plan, 'delete')}>
            <Icon name="delete" />Excluir
          </button>
        </div>
      </details>)}
    </div>}
    {routine && <>
      <div className="routine-week" role="group" aria-label="Dias da semana">
        {weekdays.map((day, index) => {
          const id = routine.days[index]
          const label = id === null ? 'Descanso' : byId.get(id)?.name ?? 'Ficha'
          return <button key={day} type="button" className="routine-day" aria-pressed={index === selected}
            aria-current={index === today ? 'date' : undefined} aria-controls="routine-day-training"
            title={label} onClick={() => { setSelectedDay(index); setSummary(null) }}>
            <strong>{shortDays[index]}</strong>{' '}
            {week?.dates[index] && <span>{week.dates[index].slice(-2)}</span>}
            <span className="sr-only">{day}, {label}</span>
            <span className="day-dot" data-planned={id !== null} aria-hidden="true" />
          </button>
        })}
      </div>
      <div className="routine-workout" id="routine-day-training" aria-labelledby="routine-day-title">
        <div className="routine-workout-heading">
          <div>
            <p className="routine-date">
              {selected === today && <strong>Hoje</strong>}
              {weekdays[selected]}{date && <> · <time dateTime={date}>{date.slice(5).split('-').reverse().join('/')}</time></>}
            </p>
            <h3 id="routine-day-title">{workout?.name ?? (selectedId === null ? 'Descanso' : 'Ficha indisponível')}</h3>
            {workout && !session && <p className="secondary">{workout.items.length} {workout.items.length === 1 ? 'exercício' : 'exercícios'}</p>}
          </div>
          {selectedId !== null && (loading ? <p role="status">Verificando sessão…</p> : !error && (
            session?.status === 'in_progress' ? <button type="button" className="button button--primary"
              disabled={disabled} onClick={() => onResume(session.id)}>Continuar treino</button>
            : session?.status === 'completed' ? <div className="routine-completed">
              <span role="status"><Icon name="check" size={18} />Treino finalizado</span>
              <button type="button" className="button button--primary" aria-expanded={showSummary}
                aria-controls="routine-session-summary" onClick={() => setSummary(showSummary ? null : session.id)}>
                {showSummary ? 'Fechar resumo' : 'Ver resumo'}
              </button>
            </div>
            : workout?.is_active && <button type="button" className="button button--primary"
            disabled={disabled || startDisabled || !workout.items.length} onClick={() => onStart(workout)}>
            <Icon name="play" size={17} />Iniciar treino<span className="sr-only"> de {weekdays[selected]}</span>
          </button>))}
        </div>
        <div id="routine-session-summary" hidden={!showSummary}>
          {showSummary && <RoutineSessionSummary key={session.id} sessionId={session.id} onSessionExpired={onSessionExpired} />}
        </div>
        {!session && workout && <>
          {!workout.is_active && <p className="secondary">Ficha arquivada. Reative em Fichas para iniciar.</p>}
          {!workout.items.length && <p className="secondary">Ficha vazia. Adicione exercícios em Fichas para iniciar.</p>}
          {workout.is_active && workout.items.length > 0 && selected !== today &&
            <p className="secondary">Ao iniciar agora, a sessão será registrada na data real do treino.</p>}
          {workout.items.length > 0 && <ol className="routine-exercises">{workout.items.map(item =>
            <li key={item.id}><strong>{item.exercise.name}</strong><span className="secondary">{item.sets} × {item.repetitions_min}–{item.repetitions_max}</span></li>,
          )}</ol>}
        </>}
      </div>
    </>}
  </section>
}

function RoutineSessionSummary({ sessionId, onSessionExpired }: { sessionId: number; onSessionExpired: () => void }) {
  const [session, setSession] = useState<WorkoutSession | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setError('')
    void getWorkoutSession(sessionId, controller.signal).then(result => {
      if (!controller.signal.aborted) setSession(result)
    }).catch(failure => {
      if (controller.signal.aborted) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(failure instanceof ApiError ? failure.message : 'Não foi possível carregar o resumo.')
    })
    return () => controller.abort()
  }, [sessionId, attempt, onSessionExpired])

  return <div className="routine-session-summary">
    {session ? <WorkoutSessionSummary session={session} />
      : error ? <div role="alert"><p className="notice notice--error">{error}</p>
        <button type="button" className="button button--secondary" onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button>
      </div>
      : <p role="status">Carregando resumo…</p>}
  </div>
}
