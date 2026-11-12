import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, getExerciseMetadata, getExercises, isSessionExpired } from './api'
import type { Exercise, ExerciseFilters, ExerciseMetadata } from './api'

const emptyFilters: ExerciseFilters = { search: '', muscle_group: '', equipment: '' }

type Props = {
  onSessionExpired: () => void
  onSelect?: (exercise: Exercise) => void
  selectionDisabled?: boolean
}

export default function ExerciseCatalog({ onSessionExpired, onSelect, selectionDisabled = false }: Props) {
  const [draft, setDraft] = useState<ExerciseFilters>(emptyFilters)
  const [filters, setFilters] = useState<ExerciseFilters>(emptyFilters)
  const [metadata, setMetadata] = useState<ExerciseMetadata | null>(null)
  const [exercises, setExercises] = useState<Exercise[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const title = useRef<HTMLHeadingElement>(null)

  useEffect(() => { if (!onSelect) title.current?.focus() }, [onSelect])

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setLoading(true)
    setError('')

    async function load() {
      try {
        const [choices, items] = await Promise.all([
          getExerciseMetadata(controller.signal),
          getExercises(filters, controller.signal),
        ])
        if (!active) return
        setMetadata(choices)
        setExercises(items)
      } catch (failure) {
        if (!active) return
        if (isSessionExpired(failure)) onSessionExpired()
        else setError(failure instanceof ApiError ? failure.message : 'Não foi possível carregar os exercícios. Tente novamente.')
      } finally {
        if (active) setLoading(false)
      }
    }

    void load()
    return () => { active = false; controller.abort() }
  }, [filters, attempt, onSessionExpired])

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (loading) return
    setFilters({ ...draft, search: draft.search.trim() })
  }

  function clear() {
    setDraft(emptyFilters)
    setFilters(emptyFilters)
    setAttempt(value => value + 1)
  }

  const hasFilters = Boolean(filters.search || filters.muscle_group || filters.equipment)
  const hasDraft = Boolean(draft.search || draft.muscle_group || draft.equipment)

  return (
    <section className="exercise-catalog" aria-labelledby="exercises-title">
      <p className="eyebrow">CATÁLOGO</p>
      {onSelect ? <h2 id="exercises-title">Adicionar exercícios</h2> : <h1 id="exercises-title" ref={title} tabIndex={-1}>Exercícios</h1>}
      <p className="intro">Consulte os exercícios disponíveis. Escolha os critérios e toque em Buscar para aplicar.</p>

      <form className="exercise-filters" onSubmit={search} aria-label="Busca e filtros de exercícios">
        <div className="field exercise-search">
          <label htmlFor="exercise-search">Buscar por nome</label>
          <input id="exercise-search" name="search" type="search" autoComplete="off" maxLength={150}
            value={draft.search} onChange={event => setDraft({ ...draft, search: event.target.value })} />
        </div>
        <div className="field">
          <label htmlFor="exercise-muscle-group">Grupo muscular principal</label>
          <select id="exercise-muscle-group" name="muscle_group" value={draft.muscle_group} disabled={!metadata}
            onChange={event => setDraft({ ...draft, muscle_group: event.target.value })}>
            <option value="">Todos os grupos</option>
            {metadata?.muscle_groups.map(choice => <option key={choice.value} value={choice.value}>{choice.label}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="exercise-equipment">Equipamento</label>
          <select id="exercise-equipment" name="equipment" value={draft.equipment} disabled={!metadata}
            onChange={event => setDraft({ ...draft, equipment: event.target.value })}>
            <option value="">Todos os equipamentos</option>
            {metadata?.equipment.map(choice => <option key={choice.value} value={choice.value}>{choice.label}</option>)}
          </select>
        </div>
        <div className="exercise-filter-actions">
          <button type="submit" className="button button--primary" disabled={loading}>{loading ? 'Carregando…' : 'Buscar'}</button>
          <button type="button" className="button button--secondary" disabled={!hasFilters && !hasDraft} onClick={clear}>Limpar busca e filtros</button>
        </div>
      </form>

      <div className="exercise-results" aria-busy={loading}>
        {loading ? <p className="catalog-state" role="status">Carregando exercícios…</p>
          : error ? <div className="catalog-state">
            <p className="notice notice--error" role="alert">{error}</p>
            <button className="button button--primary" type="button" onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button>
          </div>
          : exercises.length === 0 ? <div className="empty-state" role="status">
            <h2>{hasFilters ? 'Nenhum resultado' : 'Catálogo vazio'}</h2>
            <p>{hasFilters ? 'Nenhum exercício corresponde à busca e aos filtros. Tente outros critérios ou limpe os filtros.' : 'Ainda não há exercícios ativos disponíveis.'}</p>
          </div>
          : <>
            <p className="secondary" role="status">{exercises.length} {exercises.length === 1 ? 'exercício encontrado' : 'exercícios encontrados'}</p>
            <ul className="exercise-list">
              {exercises.map(exercise => <li key={exercise.id} className="exercise-card">
                <h2>{exercise.name}</h2>
                <dl>
                  <div><dt>Grupo muscular principal</dt><dd>{exercise.muscle_group_label}</dd></div>
                  <div><dt>Equipamento</dt><dd>{exercise.equipment_label}</dd></div>
                </dl>
                {onSelect && <button type="button" className="button button--secondary catalog-add" disabled={selectionDisabled}
                  onClick={() => onSelect(exercise)} aria-label={`Adicionar ${exercise.name} à ficha`}>Adicionar à ficha</button>}
              </li>)}
            </ul>
          </>}
      </div>
    </section>
  )
}
