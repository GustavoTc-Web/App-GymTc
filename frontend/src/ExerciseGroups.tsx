import { DemonstrationButton } from './Demonstrations'
import type { Exercise, ExerciseMetadata } from './api'

type Group = { value: string; label: string; exercises: Exercise[] }
type Section = { value: string; label: string; groups: Group[] }

type Props = {
  exercises: Exercise[]; metadata: ExerciseMetadata; filtered: boolean
  onSelect?: (exercise: Exercise) => void; selectionDisabled: boolean; onSessionExpired: () => void
}

export default function ExerciseGroups({ exercises, metadata, filtered, onSelect, selectionDisabled, onSessionExpired }: Props) {
  const groups = new Map<string, Group>(metadata.muscle_groups.map(choice => [choice.value, { ...choice, exercises: [] }]))
  for (const exercise of exercises) {
    // Keep legacy/unknown classifications visible too; never drop a catalog row.
    if (!groups.has(exercise.muscle_group)) groups.set(exercise.muscle_group, {
      value: exercise.muscle_group, label: exercise.muscle_group_label || 'Sem classificação', exercises: [],
    })
    groups.get(exercise.muscle_group)!.exercises.push(exercise)
  }
  const sections: Section[] = []
  const emitted = new Set<string>()
  for (const group of groups.values()) {
    const parent = metadata.muscle_group_sections.find(section => section.groups.includes(group.value))
    if (parent) {
      if (emitted.has(parent.value)) continue
      emitted.add(parent.value)
      sections.push({ ...parent, groups: parent.groups.flatMap(value => groups.has(value) ? [groups.get(value)!] : []) })
    } else sections.push({ value: `group-${group.value}`, label: group.label, groups: [group] })
  }

  const countLabel = (count: number) => `${count} ${count === 1 ? 'exercício' : 'exercícios'}`
  function rows(group: Group) {
    return group.exercises.length === 0 ? <p className="secondary group-empty">Nenhum exercício ativo neste grupo.</p> : <ul className={`exercise-list ${onSelect ? 'exercise-list--compact' : ''}`}>
      {group.exercises.map(exercise => <li key={exercise.id} className={onSelect ? 'exercise-row' : 'exercise-card'}>
        <div className="exercise-info"><h3>{exercise.name}</h3><p className="secondary">{exercise.equipment_label}</p></div>
        <div className="exercise-row-actions">
          <DemonstrationButton exercise={exercise} onSessionExpired={onSessionExpired} />
          {onSelect && <button type="button" className="button button--secondary" disabled={selectionDisabled}
            onClick={() => onSelect(exercise)} aria-label={`Adicionar ${exercise.name} à ficha`}>Adicionar</button>}
        </div>
      </li>)}
    </ul>
  }

  return <div className="exercise-groups">
    {sections.map(section => {
      const count = section.groups.reduce((total, group) => total + group.exercises.length, 0)
      if (filtered && count === 0) return null
      const isParent = metadata.muscle_group_sections.some(parent => parent.value === section.value)
      return <details className="muscle-section" key={section.value} open={filtered && count > 0}>
        <summary><span>{section.label}</span><span className="group-count">{countLabel(count)}</span></summary>
        {isParent ? <div className="muscle-subgroups">{section.groups.map(group => filtered && group.exercises.length === 0 ? null :
          <details className="muscle-subgroup" key={group.value} open={filtered && group.exercises.length > 0}>
            <summary><span>{group.label}</span><span className="group-count">{countLabel(group.exercises.length)}</span></summary>
            {rows(group)}
          </details>)}</div> : rows(section.groups[0])}
      </details>
    })}
  </div>
}
