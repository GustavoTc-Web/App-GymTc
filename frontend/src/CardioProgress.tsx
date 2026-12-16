import { useConfirm } from './Confirmation'
import Icon from './Icon'
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, deleteCardio, getCardio, isSessionExpired, saveCardio } from './api'
import type { CardioPage, CardioSession, CardioWeek } from './api'
import { newRequestKey } from './newRequestKey'
import './cardio.css'

type Draft = { id: number | null; key: string; modality: string; date: string; duration: string; distance: string }
type Props = { active: boolean; version: number; onSessionExpired: () => void } & (
  { mode: 'manage'; onChanged: () => void } | { mode: 'progress' }
)

function formatDate(date: string, showYear = true) {
  const [year, month, day] = date.split('-')
  return showYear ? `${day}/${month}/${year}` : `${day}/${month}`
}

function formatPace(seconds: number) {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')} min/km`
}

function formatDistance(distance: string) {
  return Number(distance).toLocaleString('pt-BR', { maximumFractionDigits: 3, useGrouping: false })
}

function CardioWeeks({ weeks }: { weeks: CardioWeek[] }) {
  const max = Math.max(1, ...weeks.map(week => week.minutes))
  return <section className="cardio-panel cardio-trend" aria-labelledby="cardio-trend-title">
    <h4 id="cardio-trend-title">Minutos por semana</h4>
    <p className="secondary">Últimas {weeks.length} semanas</p>
    <ol className="cardio-bars">
      {weeks.map(week => <li key={week.starts_on}>
        <span className="cardio-bar-track" aria-hidden="true">
          <span style={{ height: `${week.minutes / max * 100}%` }} data-current={week === weeks.at(-1) || undefined} />
        </span>
        <span className="cardio-bar-number">{week.minutes}<span className="sr-only"> minutos na semana de </span></span>
        <time dateTime={week.starts_on} aria-label={formatDate(week.starts_on)}>{formatDate(week.starts_on, false)}</time>
      </li>)}
    </ol>
  </section>
}

export default function CardioProgress({ active, version, onSessionExpired, ...screen }: Props) {
  const managing = screen.mode === 'manage'
  const [result, setResult] = useState<{ key: string; data: CardioPage } | null>(null)
  const [filter, setFilter] = useState('')
  const [page, setPage] = useState(1)
  const [attempt, setAttempt] = useState(0)
  const [failure, setFailure] = useState<{ key: string; message: string } | null>(null)
  const [writeError, setWriteError] = useState('')
  const [notice, setNotice] = useState('')
  const [draft, setDraft] = useState<Draft | null>(null)
  const [working, setWorking] = useState(false)
  const pending = useRef(false)
  const modalityField = useRef<HTMLSelectElement>(null)
  const register = useRef<HTMLButtonElement>(null)
  const queryKey = `${version}:${filter}:${page}:${attempt}`
  const data = result?.data
  // As duas telas compartilham a revisão. Depois de gravar, um resultado anterior não é exibido.
  const ready = result?.key === queryKey ? result.data : null
  const loadError = failure?.key === queryKey ? failure.message : ''
  const loading = !ready && !loadError

  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    void getCardio(filter, page, controller.signal).then(result => {
      if (controller.signal.aborted) return
      setResult({ key: queryKey, data: result })
      setFailure(null)
    }).catch(error => {
      if (controller.signal.aborted) return
      if (isSessionExpired(error)) onSessionExpired()
      else if (error instanceof ApiError && error.status === 404 && page > 1) setPage(1)
      else setFailure({ key: queryKey, message: error instanceof ApiError ? error.message : 'Não foi possível carregar o cardio.' })
    })
    return () => controller.abort()
  }, [active, filter, page, queryKey, onSessionExpired])

  function openForm(session?: CardioSession) {
    if (!data || pending.current) return
    setWriteError('')
    setNotice('')
    setDraft({
      id: session?.id ?? null,
      key: newRequestKey(),
      modality: session?.modality ?? '',
      date: session?.performed_on ?? data.today,
      duration: session ? String(session.duration_minutes) : '',
      distance: session?.distance_km ? formatDistance(session.distance_km) : '',
    })
    requestAnimationFrame(() => modalityField.current?.focus())
  }

  function closeForm() {
    setDraft(null)
    requestAnimationFrame(() => register.current?.focus())
  }

  function showWriteError(failure: unknown) {
    if (isSessionExpired(failure)) onSessionExpired()
    else setWriteError(failure instanceof ApiError
      ? [failure.message, ...Object.values(failure.fields).flat()].join(' ')
      : 'Não foi possível concluir. Tente novamente.')
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (screen.mode !== 'manage' || !draft || pending.current) return
    setWriteError('')
    const distance = draft.distance.trim().replace(',', '.')
    if (distance && !/^\d+(?:\.\d{1,3})?$/.test(distance)) {
      setWriteError('Informe a distância em km com até três casas decimais, por exemplo 5 ou 3,250.')
      return
    }
    pending.current = true
    setWorking(true)
    try {
      await saveCardio(draft.id, {
        modality: draft.modality, performed_on: draft.date,
        duration_minutes: Number(draft.duration), distance_km: distance || null,
      }, draft.key)
      closeForm()
      setNotice(draft.id === null ? 'Cardio registrado.' : 'Registro atualizado.')
      setPage(1)
      screen.onChanged()
    } catch (failure) {
      showWriteError(failure)
    } finally {
      pending.current = false
      setWorking(false)
    }
  }

  const confirm = useConfirm()
  function remove(session: CardioSession) {
    confirm({
      title: 'Excluir registro de cardio?', cancel: 'Manter registro', accept: 'Excluir registro', destructive: true,
      description: session.modality_label + ' de ' + formatDate(session.performed_on) + ' sairá do histórico e dos totais da semana.',
      run: () => removeRecord(session),
    })
  }
  async function removeRecord(session: CardioSession) {
    if (screen.mode !== 'manage' || pending.current) return
    pending.current = true
    setWorking(true)
    setWriteError('')
    setNotice('')
    try {
      const result = await deleteCardio(session.id)
      setNotice(result.detail)
      setPage(current => data?.results.length === 1 ? Math.max(1, current - 1) : current)
      screen.onChanged()
    } catch (failure) {
      if (isSessionExpired(failure)) onSessionExpired()
      else throw failure
    } finally {
      pending.current = false
      setWorking(false)
    }
  }

  const currentWeek = ready?.weeks.at(-1)
  const titleId = managing ? 'cardio-management-title' : 'cardio-progress-title'
  return <section className="cardio-progress" aria-labelledby={titleId}>
    {managing ? <div className="cardio-heading">
      <h3 id={titleId}>Cardio</h3>
      <button ref={register} type="button" className="button button--primary" disabled={!data || Boolean(draft) || working}
        onClick={() => openForm()}><Icon name="add" />Registrar cardio</button>
    </div> : <h3 id={titleId} className="sr-only">Progresso de cardio</h3>}
    {notice && <p className="notice notice--success" role="status">{notice}</p>}
    {draft && data ? <form className="cardio-panel cardio-form" onSubmit={save} aria-busy={working}>
      <h4>{draft.id === null ? 'Novo registro' : 'Editar registro'}</h4>
      <fieldset className="form-fields cardio-form-fields" disabled={working}>
        <legend className="sr-only">Dados do cardio</legend>
        <div className="field">
          <label htmlFor="cardio-modality">Modalidade</label>
          <select ref={modalityField} id="cardio-modality" value={draft.modality} required
            onChange={event => setDraft({ ...draft, modality: event.target.value })}>
            <option value="">Escolha uma modalidade</option>
            {data.modalities.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="cardio-date">Data</label>
          <input id="cardio-date" type="date" max={data.today} value={draft.date} required
            onChange={event => setDraft({ ...draft, date: event.target.value })} />
        </div>
        <div className="field">
          <label htmlFor="cardio-duration">Duração (min)</label>
          <input id="cardio-duration" type="number" inputMode="numeric" min={1} max={2147483647} value={draft.duration} required
            onChange={event => setDraft({ ...draft, duration: event.target.value })} />
        </div>
        <div className="field">
          <label htmlFor="cardio-distance">Distância (km, opcional)</label>
          <input id="cardio-distance" type="text" inputMode="decimal" maxLength={9} value={draft.distance}
            onChange={event => setDraft({ ...draft, distance: event.target.value })} />
        </div>
      </fieldset>
      {writeError && <p className="notice notice--error" role="alert">{writeError}</p>}
      <div className="cardio-actions">
        <button type="button" className="button button--secondary" disabled={working} onClick={() => { setWriteError(''); closeForm() }}>Cancelar</button>
        <button type="submit" className="button button--primary" disabled={working}>{working ? 'Salvando…' : 'Salvar cardio'}</button>
      </div>
    </form> : writeError && <p className="notice notice--error" role="alert">{writeError}</p>}

    {!managing && data && <div className="field cardio-filter">
      <label htmlFor="cardio-filter">Filtrar por modalidade</label>
      <select id="cardio-filter" value={filter} onChange={event => { setFilter(event.target.value); setPage(1) }}>
        <option value="">Todas as modalidades</option>
        {data.modalities.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}
      </select>
    </div>}
    <div aria-busy={loading}>
      {loading && <p role="status">Carregando cardio…</p>}
      {loadError && <div role="alert"><p className="notice notice--error">{loadError}</p>
        <button type="button" className="button button--secondary" onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button>
      </div>}
      {ready && !loadError && <>
        {!managing && currentWeek && <div className="cardio-overview">
          <section className="cardio-panel cardio-week" aria-labelledby="cardio-week-title">
            <h4 id="cardio-week-title">Esta semana</h4>
            <div className="cardio-totals" role="status">
              <p><strong>{currentWeek.minutes}</strong> min</p>
              <p><strong>{currentWeek.sessions}</strong> {currentWeek.sessions === 1 ? 'sessão' : 'sessões'}</p>
            </div>
          </section>
          <CardioWeeks weeks={ready.weeks} />
        </div>}
        <h4 className="cardio-history-title">{managing ? 'Atividades' : 'Histórico de cardio'}</h4>
        {ready.results.length === 0 ? <p className="empty-state">{filter ? 'Nenhum registro nesta modalidade.' : 'Nenhum cardio registrado.'}</p> :
          <ul className="cardio-history">{ready.results.map(session => <li key={session.id} className="cardio-panel">
            <div className="cardio-record-heading">
              <h5><Icon name="pulse" />{session.modality_label}</h5>
              <time dateTime={session.performed_on}>{formatDate(session.performed_on)}</time>
            </div>
            <dl className="cardio-record-metrics">
              <div><dt>Duração</dt><dd>{session.duration_minutes} min</dd></div>
              {session.distance_km !== null && <div><dt>Distância</dt><dd>{formatDistance(session.distance_km)} km</dd></div>}
              {session.pace_seconds_per_km !== null && <div><dt>Ritmo médio</dt><dd>{formatPace(session.pace_seconds_per_km)}</dd></div>}
            </dl>
            {managing && <div className="cardio-actions">
              <button type="button" className="button button--secondary" disabled={working || Boolean(draft)} onClick={() => openForm(session)}>
                <Icon name="edit" size={17} />Editar<span className="sr-only"> {session.modality_label} de {formatDate(session.performed_on)}</span>
              </button>
              <button type="button" className="button button--secondary cardio-delete" disabled={working || Boolean(draft)} onClick={() => void remove(session)}>
                <Icon name="delete" size={17} />Excluir<span className="sr-only"> {session.modality_label} de {formatDate(session.performed_on)}</span>
              </button>
            </div>}
          </li>)}</ul>}
        {(ready.previous || ready.next) && <div className="progress-pages" aria-label="Paginação de cardio">
          <button type="button" className="button button--secondary" disabled={!ready.previous || working} onClick={() => setPage(value => value - 1)}>Anterior</button>
          <span>Página {page} · {ready.count} registros</span>
          <button type="button" className="button button--secondary" disabled={!ready.next || working} onClick={() => setPage(value => value + 1)}>Próxima</button>
        </div>}
      </>}
    </div>
  </section>
}
