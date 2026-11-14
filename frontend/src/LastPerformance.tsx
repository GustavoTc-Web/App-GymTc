import { useEffect, useState } from 'react'
import { getLastPerformances, isSessionExpired } from './api'
import type { LastPerformance as Performance } from './api'

export function useLastPerformances(sessionId: number, onSessionExpired: () => void) {
  const [references, setReferences] = useState<Record<number, Performance | null>>({})
  const [loading, setLoading] = useState(true)
  const [failed, setFailed] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setLoading(true)
    setFailed(false)
    void getLastPerformances(sessionId, controller.signal).then(result => {
      if (active) setReferences(Object.fromEntries(result.references.map(item => [item.source_exercise_id, item.last_performance])))
    }).catch(error => {
      if (!active) return
      if (isSessionExpired(error)) onSessionExpired()
      else setFailed(true)
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [sessionId, attempt, onSessionExpired])

  return { references, loading, failed, retry: () => setAttempt(value => value + 1) }
}

type Props = {
  sourceId: number | null
  reference: Performance | null | undefined
  loading: boolean
  failed: boolean
  repeated: boolean
}

export default function LastPerformance({ sourceId, reference, loading, failed, repeated }: Props) {
  if (sourceId === null) return <p className="last-performance secondary">Referência histórica indisponível: exercício sem vínculo de origem.</p>
  if (loading) return <p className="last-performance secondary">Último treino: carregando referência histórica…</p>
  if (failed || reference === undefined) return <p className="last-performance secondary">Último treino: referência histórica indisponível.</p>
  if (reference === null) return <p className="last-performance secondary">Primeiro registro deste exercício</p>

  return <details className="last-performance">
    <summary>Último treino · <time dateTime={reference.ended_at}>{new Date(reference.ended_at).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })}</time>
      <span className="reference-caption">Referência histórica</span>
    </summary>
    <p className="secondary">Somente séries realizadas. Os campos do treino atual permanecem independentes.</p>
    {repeated && <p className="secondary">Este exercício se repete na ficha atual; as ocorrências usam a mesma referência.</p>}
    <ul className="reference-occurrences">
      {reference.occurrences.map(occurrence => <li key={occurrence.position}>
        {reference.occurrences.length > 1 && <p className="reference-position">Posição {occurrence.position} no último treino</p>}
        <ul className="reference-sets">
          {occurrence.sets.map(set => <li key={set.id}>Série {set.position}: {set.load_kg?.replace('.', ',')} kg · {set.repetitions} repetições</li>)}
        </ul>
      </li>)}
    </ul>
  </details>
}
