import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { getGroups, isSessionExpired, shareCompletion } from './api'
import type { FriendGroup } from './api'
import { groupError } from './Groups'

export default function ShareCompletion({ sessionId, onSessionExpired }: { sessionId: number; onSessionExpired: () => void }) {
  const [open, setOpen] = useState(false)
  const [groups, setGroups] = useState<FriendGroup[]>([])
  const [selected, setSelected] = useState('')
  const [loading, setLoading] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [attempt, setAttempt] = useState(0)
  const id = useId()
  const pending = useRef(false)
  const mounted = useRef(true)
  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    let active = true
    setLoading(true); setError('')
    void getGroups(controller.signal).then(result => { if (active) setGroups(result) }).catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(groupError(failure))
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [open, attempt, onSessionExpired])

  async function share(event: FormEvent) {
    event.preventDefault()
    if (!selected || pending.current) return
    pending.current = true; setBusy(true); setError('')
    try {
      await shareCompletion(Number(selected), sessionId)
      if (mounted.current) { setOpen(false); setSelected(''); setNotice('Conclusão compartilhada no grupo escolhido. Você pode removê-la em Grupos.') }
    } catch (failure) {
      if (mounted.current) {
        if (isSessionExpired(failure)) onSessionExpired()
        else setError(groupError(failure))
      }
    } finally { pending.current = false; if (mounted.current) setBusy(false) }
  }

  return <div className="share-completion">
    {notice && <p role="status" className="notice notice--success">{notice}</p>}
    {!open ? <button type="button" className="button button--secondary" onClick={() => { setOpen(true); setNotice('') }}>Compartilhar conclusão</button> : <>
      <p id={`${id}-hint`} className="secondary">Somente seu nome de exibição e a data da conclusão. Nome da ficha, exercícios, séries e cargas permanecem privados.</p>
      {loading && <p role="status">Carregando seus grupos…</p>}
      {error && <div role="alert"><p className="notice notice--error">{error}</p><button type="button" disabled={busy || loading} className="button button--secondary" onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button></div>}
      {!loading && groups.length === 0 && !error && <p>Você ainda não participa de grupos. Acesse <a href="#/grupos">Grupos</a> para criar ou aceitar um convite.</p>}
      {groups.length > 0 && <form onSubmit={share} aria-busy={busy}><fieldset disabled={busy || loading}><legend>Escolher grupo</legend><div className="field"><label htmlFor={`${id}-group`}>Compartilhar em</label><select id={`${id}-group`} required value={selected} aria-describedby={`${id}-hint`} onChange={event => setSelected(event.target.value)}><option value="">Selecione um grupo</option>{groups.map(group => <option key={group.id} value={group.id}>{group.name}</option>)}</select></div><button type="submit" className="button button--primary" disabled={!selected}>{busy ? 'Compartilhando…' : 'Confirmar compartilhamento'}</button></fieldset></form>}
      <button type="button" className="button button--secondary" disabled={busy} onClick={() => setOpen(false)}>Cancelar compartilhamento</button>
    </>}
  </div>
}
