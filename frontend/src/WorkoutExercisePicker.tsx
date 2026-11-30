import { useEffect, useRef, useState } from 'react'
import ExerciseCatalog from './ExerciseCatalog'
import type { Exercise } from './api'

type Props = {
  disabled: boolean
  onAdd: (exercises: Exercise[]) => void
  onClose: () => void
  onSessionExpired: () => void
}

export default function WorkoutExercisePicker({ disabled, onAdd, onClose, onSessionExpired }: Props) {
  const [selected, setSelected] = useState<Exercise[]>([])
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  // O dialog aberto pelo navegador mantém o foco no seletor e permite abrir a demonstração sobre ele.
  useEffect(() => {
    const element = dialog.current!
    const trigger = document.activeElement
    const previousOverflow = document.body.style.overflow
    element.showModal()
    document.body.style.overflow = 'hidden'
    title.current?.focus()
    return () => {
      element.close()
      document.body.style.overflow = previousOverflow
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus()
    }
  }, [])

  function toggle(exercise: Exercise) {
    setSelected(current => current.some(item => item.id === exercise.id)
      ? current.filter(item => item.id !== exercise.id)
      : [...current, exercise])
  }

  const count = selected.length
  const countLabel = count === 1 ? '1 exercício' : `${count} exercícios`
  return <dialog ref={dialog} className="workout-picker" aria-labelledby="workout-picker-title"
    onCancel={event => { event.preventDefault(); onClose() }}>
    <div className="workout-picker-panel">
      <header className="workout-picker-header">
        <div>
          <h2 id="workout-picker-title" className="page-title" ref={title} tabIndex={-1}>Adicionar exercícios</h2>
          <p className="secondary">Selecione na ordem da ficha.</p>
        </div>
        <button type="button" className="button button--secondary" onClick={onClose}>Fechar</button>
      </header>
      <div className="workout-picker-scroll">
        <ExerciseCatalog onSessionExpired={onSessionExpired} onSelect={toggle} selectedIds={selected.map(item => item.id)} selectionDisabled={disabled} />
      </div>
      <div className="workout-picker-actions">
        <span className="sr-only" role="status">{countLabel} {count === 1 ? 'selecionado' : 'selecionados'}</span>
        <button type="button" className="button button--primary" disabled={disabled || !count} onClick={() => onAdd(selected)}>
          {count ? `Adicionar ${countLabel}` : 'Adicionar exercícios'}
        </button>
      </div>
    </div>
  </dialog>
}
