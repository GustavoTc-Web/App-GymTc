import { useEffect, useState } from 'react'
import { GroupAvatar } from './GroupFeed'
import type { GroupPreview, RankingRow } from './groupTypes'

function monthKey(date = new Date()) {
  return date.toLocaleDateString('sv-SE', { timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit' }).slice(0, 7)
}

function shiftMonth(key: string, step: number) {
  const [year, month] = key.split('-').map(Number)
  return new Date(Date.UTC(year, month - 1 + step, 1)).toISOString().slice(0, 7)
}

export default function GroupRanking({ groupId, load, version, describeError }: {
  groupId: number
  load?: GroupPreview['ranking']
  version: number
  describeError: (failure: unknown) => string
}) {
  const [month, setMonth] = useState(monthKey)
  const [rows, setRows] = useState<RankingRow[] | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    if (!load) return
    let active = true
    setRows(null)
    setError('')
    void load(groupId, month).then(result => {
      if (active) setRows(result)
    }).catch(failure => { if (active) setError(describeError(failure)) })
    return () => { active = false }
  }, [groupId, load, month, version, attempt, describeError])

  const label = new Date(`${month}-01T00:00:00Z`).toLocaleDateString('pt-BR', { month: 'long', year: 'numeric', timeZone: 'UTC' })
  return <section className="group-ranking" aria-labelledby="ranking-title">
    <div className="group-ranking-heading">
      <div><h2 id="ranking-title">Classificação mensal</h2><p className="group-ranking-month" aria-live="polite">{label}</p></div>
      {load && <div className="group-ranking-controls">
        <button type="button" className="button button--secondary" aria-label="Mês anterior" onClick={() => setMonth(current => shiftMonth(current, -1))}>‹</button>
        <button type="button" className="button button--secondary" aria-label="Próximo mês" disabled={month >= monthKey()} onClick={() => setMonth(current => shiftMonth(current, 1))}>›</button>
      </div>}
    </div>
    {!load ? <p className="group-empty">A classificação mensal aguarda integração.</p> : <>
      <p className="group-ranking-rule">Um check-in por pessoa, por dia de treino neste grupo.</p>
      {!rows && !error && <p role="status">Carregando classificação…</p>}
      {error && <div role="alert"><p className="notice notice--error">{error}</p><button type="button" className="button button--secondary" onClick={() => setAttempt(current => current + 1)}>Tentar novamente</button></div>}
      {rows && (rows.length === 0 ? <p className="group-empty">Nenhum membro para mostrar.</p> : <ol className="group-ranking-list">
        {rows.map(row => <li key={row.member_id}>
          <span className={`ranking-position${row.rank === 1 ? ' ranking-position--first' : ''}`}>{row.rank}º</span>
          <GroupAvatar name={row.display_name} photo={row.photo_url} color={row.display_name.length} />
          <strong className="ranking-name">{row.display_name}</strong>
          <span className="ranking-days"><strong>{row.check_in_days}</strong> {row.check_in_days === 1 ? 'dia' : 'dias'}</span>
        </li>)}
      </ol>)}
    </>}
  </section>
}
