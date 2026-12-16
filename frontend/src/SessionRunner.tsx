import { useConfirm } from './Confirmation'
import Icon from './Icon'
import { DemonstrationButton } from './Demonstrations'
import { useLastPerformances } from './LastPerformance'
import { useEffect, useRef, useState } from 'react'
import { ApiError, endWorkoutSession, getWorkoutSession, isSessionExpired, saveSessionProgress } from './api'
import type { SetInput, WorkoutSession } from './api'
import { readSessionDraft, writeSessionDraft } from './sessionDraft'
import type { Draft } from './sessionDraft'

type Props = { accountId: number; session: WorkoutSession; disabled: boolean; onBack: () => void; onSessionExpired: () => void; onEnded: (session: WorkoutSession) => void }

function draftsFrom(session: WorkoutSession): Draft[] {
  return session.exercises.flatMap(exercise => exercise.sets.map(set => ({ id: set.id, load: set.load_kg ?? '', repetitions: set.repetitions?.toString() ?? '', completed: set.completed })))
}
function payload(drafts: Draft[]): SetInput[] {
  return drafts.map(set => ({ id: set.id, load_kg: set.load.trim() === '' ? null : set.load.trim().replace(',', '.'), repetitions: set.repetitions.trim() === '' ? null : set.repetitions, completed: set.completed }))
}
function signatureOf(sets: SetInput[]) {
  const numeric = (value: string | null) => value !== null && /^\d+(?:\.\d+)?$/.test(value) ? String(Number(value)) : value
  return JSON.stringify(sets.map(set => ({
    ...set, load_kg: numeric(set.load_kg), repetitions: numeric(set.repetitions),
  })))
}
export function sessionDate(value: string) {
  return new Date(value).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Sao_Paulo' })
}
export function duration(seconds: number | null) {
  if (seconds === null) return 'Em andamento'
  const minutes = Math.floor(seconds / 60)
  return minutes < 60 ? `${minutes} min ${seconds % 60} s` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`
}
function message(failure: unknown) {
  if (!(failure instanceof ApiError)) return 'Não foi possível salvar. Tente novamente.'
  return [failure.message, ...Object.values(failure.fields).flat()].join(' ')
}

export default function SessionRunner({ accountId, session, disabled, onBack, onSessionExpired, onEnded }: Props) {
  const { references, loading: referencesLoading, failed: referencesFailed, retry: retryReferences } = useLastPerformances(session.id, onSessionExpired)
  const localKey = `iron-book:session-draft:${accountId}:${session.id}`
  const [initial] = useState(() => {
    const server = draftsFrom(session)
    const local = readSessionDraft(localKey, session.id, server)
    const saved = signatureOf(payload(server))
    const changed = local && signatureOf(payload(local.sets)) !== saved
    return { saved, drafts: changed ? local.sets : server, conflict: Boolean(changed && local.revision !== session.revision) }
  })
  const [drafts, setDrafts] = useState(initial.drafts)
  const draftRef = useRef(drafts)
  const revision = useRef(session.revision)
  const [saved, setSaved] = useState(initial.saved)
  const savedRef = useRef(saved)
  const [saving, setSaving] = useState(false)
  const [ending, setEnding] = useState(false)
  const [error, setError] = useState(initial.conflict ? 'Há séries deste aparelho pendentes e o treino mudou no servidor. Confira os valores antes de carregar a versão salva.' : '')
  const [failedAction, setFailedAction] = useState<'completed' | 'cancelled' | null>(null)
  const [conflict, setConflict] = useState(initial.conflict)
  const pending = useRef<Promise<boolean> | null>(null)
  const feedback = useRef<HTMLDivElement>(null)
  const endPending = useRef(false)
  const mounted = useRef(true)
  const signature = signatureOf(payload(drafts))
  const dirty = signature !== saved

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])
  useEffect(() => {
    if (!dirty && !saving) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty, saving])

  function change(id: number, values: Partial<Draft>) {
    const updated = draftRef.current.map(set => set.id === id ? { ...set, ...values } : set)
    draftRef.current = updated
    persistDraft()
    setDrafts(updated)
    if (!conflict) { setError(''); setFailedAction(null) }
  }

  function persistDraft(writePending = Boolean(pending.current)) {
    const same = !writePending && signatureOf(payload(draftRef.current)) === savedRef.current
    writeSessionDraft(localKey, same ? null : { sessionId: session.id, revision: revision.current, sets: draftRef.current })
  }

  async function save(): Promise<boolean> {
    if (pending.current) return pending.current
    if (conflict) return false
    const snapshot = payload(draftRef.current)
    const key = signatureOf(snapshot)
    if (key === savedRef.current) return true
    setSaving(true)
    setError('')
    setFailedAction(null)
    const operation = (async () => {
      try {
        const result = await saveSessionProgress(session.id, revision.current, snapshot)
        revision.current = result.revision
        savedRef.current = key
        if (mounted.current) {
          persistDraft(false)
          setSaved(key)
        }
        return true
      } catch (failure) {
        if (mounted.current) {
          if (isSessionExpired(failure)) onSessionExpired()
          else {
            setError(message(failure))
            if (failure instanceof ApiError && failure.status === 409) setConflict(true)
          }
        }
        return false
      } finally {
        pending.current = null
        if (mounted.current) setSaving(false)
      }
    })()
    pending.current = operation
    return operation
  }

  useEffect(() => {
    if (!dirty || saving || ending || error || disabled || conflict) return
    const timer = window.setTimeout(() => { void save() }, 800)
    return () => window.clearTimeout(timer)
  })

  const confirm = useConfirm()
  function end(action: 'completed' | 'cancelled') {
    if (endPending.current || disabled || conflict) return
    const run = () => finish(action)
    confirm(action === 'completed' ? {
      title: 'Finalizar treino?', cancel: 'Continuar treinando', accept: 'Finalizar treino',
      description: 'Somente as séries marcadas como concluídas contarão no histórico. A ficha planejada continuará igual.', run,
    } : {
      title: 'Cancelar treino?', cancel: 'Voltar ao treino', accept: 'Cancelar treino', destructive: true,
      description: 'A sessão ficará como cancelada e não contará no histórico de concluídos. Alterações ainda não salvas serão descartadas. Sua ficha será mantida.', run,
    })
  }

  async function finish(action: 'completed' | 'cancelled') {
    if (endPending.current || disabled || conflict) return
    endPending.current = true
    setEnding(true)
    setError('')
    setFailedAction(null)
    try {
      // Aguarda inclusive uma gravação anterior; salva a edição mais recente.
      const previousSaved = pending.current ? await pending.current : true
      if (action === 'completed' && (!previousSaved || !await save())) return
      const result = await endWorkoutSession(session.id, revision.current, action)
      writeSessionDraft(localKey, null)
      if (mounted.current) onEnded(result)
    } catch (failure) {
      if (mounted.current) {
        if (isSessionExpired(failure)) onSessionExpired()
        else {
          setError(message(failure))
          setFailedAction(action)
          if (failure instanceof ApiError && failure.status === 409) setConflict(true)
        }
      }
    } finally {
      endPending.current = false
      if (mounted.current) {
        setEnding(false)
        // O aviso pode estar acima das séries, fora da tela ao fechar o diálogo.
        requestAnimationFrame(() => feedback.current?.scrollIntoView({ block: 'center' }))
      }
    }
  }

  function reload() {
    confirm({
      title: 'Carregar valores do servidor?', cancel: 'Manter valores locais', accept: 'Substituir valores', destructive: true,
      description: 'As séries salvas no servidor substituirão os campos deste aparelho, inclusive alterações não salvas.', run: loadServerValues,
    })
  }
  async function loadServerValues() {
    setSaving(true)
    try {
      const result = await getWorkoutSession(session.id)
      if (!mounted.current) return
      writeSessionDraft(localKey, null)
      if (result.status !== 'in_progress') { onEnded(result); return }
      const updated = draftsFrom(result)
      const key = signatureOf(payload(updated))
      draftRef.current = updated
      savedRef.current = key
      revision.current = result.revision
      setDrafts(updated)
      setSaved(key)
      setConflict(false)
      setError('')
      setFailedAction(null)
    } catch (failure) {
      if (mounted.current) {
        if (isSessionExpired(failure)) onSessionExpired()
        else setError(message(failure))
      }
    } finally { if (mounted.current) setSaving(false) }
  }

  const byId = new Map(drafts.map(set => [set.id, set]))
  return <section className="session-runner" aria-labelledby="current-training">
    <button type="button" className="text-button session-back" onClick={onBack}><Icon name="back" size={17} /> Voltar às fichas</button>
    <p className="eyebrow">TREINO EM ANDAMENTO</p>
    <h2 id="current-training">{session.workout_name}</h2>
    <p className="secondary">Início: {sessionDate(session.started_at)} · {drafts.filter(set => set.completed).length}/{drafts.length} séries marcadas</p>
    <p className="secondary">Use 0 para séries sem carga adicional.</p>
    <p role="status" aria-live="polite" className={`notice ${error ? 'notice--error' : dirty || saving ? 'notice--warning' : 'notice--success'}`}>
      {error ? (failedAction ? 'Não foi possível encerrar o treino. Seus campos foram preservados nesta página.' : 'Falha ao salvar. Seus campos foram preservados nesta página.') : saving ? 'Salvando progresso…' : dirty ? 'Alterações ainda não salvas.' : 'Progresso salvo.'}
    </p>
    {error && <div role="alert" ref={feedback}><p className="notice notice--error">{error}</p>
      <button type="button" className="button button--secondary" disabled={saving || ending || disabled} onClick={() => {
        if (conflict) void reload()
        else if (failedAction) void end(failedAction)
        else void save()
      }}>{conflict ? 'Carregar valores do servidor' : failedAction === 'completed' ? 'Tentar finalizar novamente' : failedAction === 'cancelled' ? 'Tentar cancelar novamente' : 'Tentar salvar novamente'}</button>
    </div>}
    {referencesFailed && <div className="reference-error" role="status">
      <p>Não foi possível carregar as referências históricas. Você pode continuar registrando suas séries.</p>
      <button type="button" className="button button--secondary" onClick={retryReferences}>Tentar carregar referências</button>
    </div>}
    <form onSubmit={event => { event.preventDefault(); void save() }}>
      <fieldset className="form-fields" disabled={disabled || ending || conflict}>
        <legend className="sr-only">Registro das séries</legend>
        <ol className="planned-items">
          {session.exercises.map(exercise => {
            const reference = exercise.source_exercise === null ? null : references[exercise.source_exercise]
            const occurrences = reference?.occurrences ?? []
            const previous = occurrences.length === 1 ? occurrences[0] : occurrences.find(item => item.position === exercise.position)
            const unit = exercise.equipment === 'dumbbell' ? 'kg por halter' : 'kg'
            return <li className="planned-item" key={exercise.id}>
            <div className="session-exercise-heading">
              <h3>{exercise.position}. {exercise.exercise_name}</h3>
              <DemonstrationButton exercise={exercise.demonstration_exercise} onSessionExpired={onSessionExpired} />
            </div>
            <p className="secondary">{exercise.equipment_label} · Previsto: {exercise.planned_sets} séries de {exercise.repetitions_min}–{exercise.repetitions_max} repetições</p>
            {referencesLoading && <p className="secondary">Carregando referência…</p>}
            <div className="quick-sets">
              <div className="quick-row quick-labels" aria-hidden="true">
                <span>Série</span><span>Última vez</span><span>{unit}</span><span>Reps.</span><span>Feita</span>
              </div>
              {exercise.sets.map(set => {
                const draft = byId.get(set.id)!
                const last = previous?.sets.find(item => item.position === set.position)
                const label = `série ${set.position} de ${exercise.exercise_name}`
                return <div className="quick-row" role="group" aria-label={label} key={set.id}>
                  <strong>{set.position}</strong>
                  <span className="quick-reference"><span className="sr-only">Última vez: </span>{last?.load_kg != null && last.repetitions != null
                    ? `${Number(last.load_kg).toLocaleString('pt-BR', { maximumFractionDigits: 3 })} kg × ${last.repetitions}` : '—'}</span>
                  <input type="text" inputMode="decimal" aria-label={`Carga em ${unit}, ${label}`} value={draft.load} onChange={event => change(set.id, { load: event.target.value })} />
                  <input type="number" inputMode="numeric" min="1" step="1" aria-label={`Repetições, ${label}`} value={draft.repetitions} onChange={event => change(set.id, { repetitions: event.target.value })} />
                  <button type="button" className="quick-done" aria-pressed={draft.completed} aria-label={`Concluir ${label}`} onClick={() => change(set.id, { completed: !draft.completed })}><Icon name="check" /></button>
                </div>
              })}
            </div>
          </li>})}
        </ol>
        <button type="submit" className="button button--secondary" disabled={saving || !dirty}>Salvar progresso agora</button>
      </fieldset>
    </form>
    <div className="workout-actions session-end-actions">
      <button type="button" className="button button--primary" disabled={disabled || ending || conflict} onClick={() => void end('completed')}>{ending ? 'Aguarde…' : 'Finalizar treino'}</button>
      <button type="button" className="button button--secondary" disabled={disabled || ending || conflict} onClick={() => void end('cancelled')}>Cancelar treino</button>
    </div>
  </section>
}
