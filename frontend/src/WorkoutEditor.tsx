import { useConfirm } from './Confirmation'
import Icon from './Icon'
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import WorkoutExercisePicker from './WorkoutExercisePicker'
import { ApiError, isSessionExpired, saveWorkout } from './api'
import type { Exercise, Workout } from './api'
import { newRequestKey } from './newRequestKey'
import './workout-editor.css'

type DraftItem = {
  key: string
  id?: number
  exercise: Exercise & { is_active: boolean }
  sets: string
  repetitions_min: string
  repetitions_max: string
}

type Props = {
  workout: Workout | null
  disabled: boolean
  onSaved: (workout: Workout) => void
  onCancel: () => void
  onSessionExpired: () => void
}

export default function WorkoutEditor({ workout, disabled, onSaved, onCancel, onSessionExpired }: Props) {
  const [creationKey] = useState(newRequestKey)
  const [name, setName] = useState(workout?.name ?? '')
  const [description, setDescription] = useState(workout?.description ?? '')
  const [items, setItems] = useState<DraftItem[]>(() => (workout?.items ?? []).map(item => ({
    key: newRequestKey(), id: item.id, exercise: item.exercise,
    sets: String(item.sets), repetitions_min: String(item.repetitions_min), repetitions_max: String(item.repetitions_max),
  })))
  const [saving, setSaving] = useState(false)
  const [openGoal, setOpenGoal] = useState<string | null>(null)
  const [pickerOpen, setPickerOpen] = useState(false)
  const [error, setError] = useState('')
  const [added, setAdded] = useState('')
  const [dirty, setDirty] = useState(false)
  const pending = useRef(false)
  const mounted = useRef(true)
  const title = useRef<HTMLHeadingElement>(null)
  const alert = useRef<HTMLDivElement>(null)
  const busy = saving || disabled

  useEffect(() => {
    mounted.current = true
    title.current?.focus()
    return () => { mounted.current = false }
  }, [])
  useEffect(() => { if (error && !saving) alert.current?.focus() }, [error, saving])
  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  function add(exercises: Exercise[]) {
    if (busy || !exercises.length) return
    setDirty(true)
    const additions = exercises.map(exercise => ({
      key: newRequestKey(), exercise: { ...exercise, is_active: true },
      sets: '3', repetitions_min: '8', repetitions_max: '12',
    }))
    setItems(current => [...current, ...additions])
    setAdded(exercises.length === 1 ? '1 exercício adicionado à ficha.' : `${exercises.length} exercícios adicionados à ficha.`)
    setPickerOpen(false)
  }

  function move(index: number, direction: number) {
    setDirty(true)
    setItems(current => {
      const next = [...current]
      const destination = index + direction
      if (destination < 0 || destination >= next.length) return current
      ;[next[index], next[destination]] = [next[destination], next[index]]
      return next
    })
  }

  function change(key: string, field: 'sets' | 'repetitions_min' | 'repetitions_max', value: string) {
    setDirty(true)
    setItems(current => current.map(item => item.key === key ? { ...item, [field]: value } : item))
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current || disabled) return
    setError('')
    if (!name.trim()) { setError('Informe o nome do treino.'); return }
    for (const [index, item] of items.entries()) {
      const values = [item.sets, item.repetitions_min, item.repetitions_max].map(Number)
      if (values.some(value => !Number.isInteger(value) || value < 1 || value > 2147483647)) {
        setOpenGoal(item.key)
        setError(`Item ${index + 1}: informe números inteiros positivos dentro dos limites dos campos.`)
        return
      }
      if (Number(item.repetitions_max) < Number(item.repetitions_min)) {
        setOpenGoal(item.key)
        setError(`Item ${index + 1}: as repetições máximas devem ser maiores ou iguais às mínimas.`)
        return
      }
    }
    pending.current = true
    setSaving(true)
    try {
      const result = await saveWorkout(workout?.id ?? null, {
        name: name.trim(), description,
        items: items.map((item, index) => ({
          ...(item.id === undefined ? {} : { id: item.id }), exercise_id: item.exercise.id, position: index + 1,
          sets: Number(item.sets), repetitions_min: Number(item.repetitions_min), repetitions_max: Number(item.repetitions_max),
        })),
      }, creationKey)
      if (mounted.current) onSaved(result)
    } catch (failure) {
      if (!mounted.current) return
      if (isSessionExpired(failure)) onSessionExpired()
      else if (failure instanceof ApiError) {
        setError([failure.message, ...Object.values(failure.fields).flat()].join(' '))
      } else setError('Não foi possível salvar a ficha. Seus dados continuam no formulário. Tente novamente.')
    } finally {
      pending.current = false
      if (mounted.current) setSaving(false)
    }
  }

  const confirm = useConfirm()
  function cancel() {
    if (!dirty) return onCancel()
    confirm({
      title: 'Descartar as alterações?', cancel: 'Continuar editando', accept: 'Descartar alterações', destructive: true,
      description: 'As mudanças desta ficha que ainda não foram salvas serão perdidas.', run: onCancel,
    })
  }

  return <section aria-labelledby="workout-editor-title" className="workout-editor">
    <form onSubmit={save} aria-busy={saving}>
      <fieldset className="form-fields" disabled={busy}>
        <legend className="sr-only">Dados e exercícios da ficha</legend>
        <div className="workout-editor-intro">
          <h2 id="workout-editor-title" className="page-title" ref={title} tabIndex={-1}>{workout ? 'Editar treino' : 'Criar treino'}</h2>
          {workout && !workout.is_active && <p className="notice notice--warning">Esta ficha está arquivada. Editar não a reativa.</p>}
          <div className="field">
            <label htmlFor="workout-name">Nome do treino</label>
            <input id="workout-name" name="name" required maxLength={100} placeholder="Ex.: Push A" value={name} onChange={event => { setName(event.target.value); setDirty(true) }} autoComplete="off" />
          </div>
          <details className="workout-editor-description" open={Boolean(workout?.description)}>
            <summary>{description ? 'Descrição' : 'Adicionar descrição'}</summary>
            <div className="field">
              <label className="sr-only" htmlFor="workout-description">Descrição (opcional)</label>
              <textarea id="workout-description" name="description" rows={3} maxLength={5000} value={description}
                placeholder="Descrição (opcional)" onChange={event => { setDescription(event.target.value); setDirty(true) }} />
            </div>
          </details>
          <button type="button" className="button button--primary workout-picker-trigger" aria-haspopup="dialog" onClick={() => {
            setAdded(''); setPickerOpen(true)
          }}><Icon name="add" /> Adicionar exercícios</button>
        </div>
        <div className="workout-editor-exercises">
          <h3>Exercícios da ficha</h3>
          {items.length > 0 && <span className="secondary">{items.length} {items.length === 1 ? 'exercício' : 'exercícios'}</span>}
        </div>
        {items.length === 0 && <p className="workout-editor-empty secondary">A ficha está vazia. Você pode salvá-la e adicionar exercícios depois.</p>}
        <span className="sr-only" role="status">{added}</span>
        {items.length > 0 &&
        <ol className="planned-items">
          {items.map((item, index) => <li key={item.key} className="planned-item workout-plan-item">
            <p className="workout-plan-summary"><span className="workout-plan-number" aria-hidden="true">{index + 1}.</span>
              <span><strong>{item.exercise.name}</strong><span className="workout-plan-target"> · {item.sets || '—'} × {item.repetitions_min || '—'}–{item.repetitions_max || '—'}</span></span>
            </p>
            {!item.exercise.is_active && <p className="workout-plan-unavailable unavailable">Indisponível para novas inclusões.</p>}
            <div className="workout-plan-actions">
              <button type="button" className="button button--secondary" aria-expanded={openGoal === item.key} aria-controls={`goal-${item.key}`} onClick={() => setOpenGoal(current => current === item.key ? null : item.key)}>Ajustar meta<span className="sr-only"> de {item.exercise.name}, item {index + 1}</span></button>
              <button type="button" className="button button--secondary" disabled={index === 0} aria-label={`Mover ${item.exercise.name}, item ${index + 1}, para cima`} onClick={() => move(index, -1)}><Icon name="up" /></button>
              <button type="button" className="button button--secondary" disabled={index === items.length - 1} aria-label={`Mover ${item.exercise.name}, item ${index + 1}, para baixo`} onClick={() => move(index, 1)}><Icon name="lower" /></button>
              <button type="button" className="button button--secondary" aria-label={`Remover ${item.exercise.name}, item ${index + 1}, da ficha`} onClick={() => { setDirty(true); setItems(current => current.filter(entry => entry.key !== item.key)) }}>Remover</button>
            </div>
            <div id={`goal-${item.key}`} hidden={openGoal !== item.key} className="prescription-fields">
              {openGoal === item.key && ([['sets', 'Séries'], ['repetitions_min', 'Repetições mínimas'], ['repetitions_max', 'Repetições máximas']] as const).map(([field, label]) => <div className="field" key={field}>
                <label htmlFor={`${item.key}-${field}`}>{label}<span className="sr-only"> de {item.exercise.name}, item {index + 1}</span></label>
                <input id={`${item.key}-${field}`} type="number" inputMode="numeric" min={1} max={2147483647} step={1} required
                  value={item[field]} onChange={event => change(item.key, field, event.target.value)} />
              </div>)}
            </div>
          </li>)}
        </ol>}
      </fieldset>
      {error && <div ref={alert} className="notice notice--error workout-editor-error" role="alert" tabIndex={-1}>{error}</div>}
      <div className="workout-editor-footer">
        <button type="button" className="button button--secondary" disabled={busy} onClick={cancel}>Cancelar</button>
        <button type="submit" className="button button--primary" disabled={busy}>{saving ? 'Salvando…' : 'Salvar treino'}</button>
      </div>
    </form>
    {pickerOpen && <WorkoutExercisePicker disabled={busy} onSessionExpired={onSessionExpired}
      onAdd={add} onClose={() => setPickerOpen(false)} />}
  </section>
}
