import { duration, sessionDate } from './SessionRunner'
import type { WorkoutSession } from './api'

export function HistorySeries({ sets, equipment }: {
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

export default function WorkoutSessionSummary({ session }: { session: WorkoutSession }) {
  const date = session.ended_at || session.started_at
  return <article className="progress-card">
    <header className="progress-card-heading">
      <h4>{session.workout_name}</h4>
      <time dateTime={date}>{sessionDate(date)}</time>
    </header>
    <p className="secondary">{duration(session.duration_seconds)}</p>
    {session.exercises.map(exercise => <section className="progress-card-exercise" key={exercise.id}>
      <h4>{exercise.position}. {exercise.exercise_name}</h4>
      <p>{exercise.equipment_label}{exercise.source_exercise === null ? ' · Origem removida' : ''}</p>
      <HistorySeries sets={exercise.sets} equipment={exercise.equipment} />
    </section>)}
  </article>
}
