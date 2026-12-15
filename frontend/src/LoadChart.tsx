import { useId } from 'react'
import type { ExerciseProgress } from './api'

const day = new Intl.DateTimeFormat('pt-BR', { day: '2-digit', month: '2-digit', timeZone: 'America/Sao_Paulo' })
const kg = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 3 })

// A API entrega ocorrências da mais recente para a mais antiga e só séries realizadas.
// Não unir origens removidas, equipamentos diferentes ou posições repetidas na sessão.
export default function LoadChart({ records }: { records: ExerciseProgress[] }) {
  const gradient = useId()
  const first = records[0]
  if (records.length < 2 || !first.source_exercise_id ||
    new Set(records.map(record => record.session_id)).size !== records.length ||
    records.some(record => record.source_exercise_id !== first.source_exercise_id ||
      record.equipment !== first.equipment || !record.sets.length)) return null

  const points = records.map(record => ({
    id: record.id,
    date: day.format(new Date(record.ended_at)),
    load: Number(record.sets[0].load_kg),
  })).reverse()
  const loads = points.map(point => point.load)
  const high = Math.max(...loads)
  const low = Math.min(...loads)
  const unit = first.equipment === 'dumbbell' ? 'kg por halter' : 'kg'
  const line = points.map((point, index) => ({
    ...point,
    x: index * 100 / (points.length - 1),
    y: high === low ? 50 : 10 + 80 * (high - point.load) / (high - low),
  }))
  const path = line.map(point => `${point.x},${point.y}`).join(' ')

  return <figure className="load-chart">
    <figcaption>
      <strong>Carga na primeira série realizada</strong>
      <span>{points.length} sessões nesta página · {unit}</span>
    </figcaption>
    <div className="load-plot" aria-hidden="true">
      <div className="load-scale">
        <span>{kg.format(high)}</span>
        {high !== low && <span>{kg.format(low)}</span>}
      </div>
      <div className="load-line">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none">
          <defs>
            <linearGradient id={gradient} x2="0" y2="1">
              <stop stopColor="currentColor" stopOpacity=".26" />
              <stop offset="1" stopColor="currentColor" stopOpacity=".02" />
            </linearGradient>
          </defs>
          <polygon points={`0,100 ${path} 100,100`} fill={`url(#${gradient})`} />
          <polyline points={path} fill="none" stroke="currentColor" strokeWidth="3" vectorEffect="non-scaling-stroke" />
        </svg>
        {line.map(point => <span key={point.id} style={{ left: point.x + '%', top: point.y + '%' }}
          title={`${point.date} · ${kg.format(point.load)} ${unit}`} />)}
      </div>
      <div className="load-dates"><span>{points[0].date}</span><span>{points[points.length - 1].date}</span></div>
    </div>
    <span className="sr-only">{points.map(point => `${point.date}, ${kg.format(point.load)} ${unit}`).join('. ')}</span>
  </figure>
}
