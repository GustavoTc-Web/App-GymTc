import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { acceptInvitation, ApiError, closeGroup, createGroup, createGroupInvite, editGroup, getGroup, getGroupActivity, getGroupInvites, getGroups, isSessionExpired, leaveGroup, previewInvitation, removeGroupMember, removeGroupShare, revokeGroupInvite } from './api'
import type { ActivityPage, FriendGroup, GroupDetail, GroupInvite, InvitationPreview } from './api'

type Props = { onSessionExpired: () => void }
export function groupError(failure: unknown) {
  if (!(failure instanceof ApiError)) return 'Não foi possível concluir. Verifique a conexão e tente novamente.'
  return Object.values(failure.fields).flat().join(' ') || failure.message
}
function date(value: string) { return new Date(value).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) }

export default function Groups({ onSessionExpired, initialId }: Props & { initialId: number | null }) {
  const [groups, setGroups] = useState<FriendGroup[]>([])
  const [selected, setSelected] = useState<number | null>(initialId)
  const [creating, setCreating] = useState(false)
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [version, setVersion] = useState(0)
  const pending = useRef(false)
  const mounted = useRef(true)
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => { mounted.current = true; title.current?.focus(); return () => { mounted.current = false } }, [])
  useEffect(() => {
    if (selected !== null) return
    const controller = new AbortController()
    let active = true
    setLoading(true); setError('')
    void getGroups(controller.signal).then(result => { if (active) setGroups(result) }).catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(groupError(failure))
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [selected, version, onSessionExpired])

  async function create(event: FormEvent) {
    event.preventDefault()
    if (pending.current) return
    pending.current = true; setBusy(true); setError(''); setNotice('')
    try {
      const result = await createGroup(name, description)
      if (mounted.current) { setCreating(false); setName(''); setDescription(''); setNotice('Grupo criado com sucesso.'); setSelected(result.id) }
    } catch (failure) {
      if (mounted.current) {
        if (isSessionExpired(failure)) onSessionExpired()
        else setError(groupError(failure))
      }
    } finally { pending.current = false; if (mounted.current) setBusy(false) }
  }

  return <section aria-labelledby="groups-title" className="groups-page">
    <p className="eyebrow">ENTRE AMIGOS</p>
    <h1 id="groups-title" className="page-title" ref={title} tabIndex={-1}>Grupos</h1>
    <p className="secondary">Grupos privados. Participar não libera fichas, cargas ou histórico pessoal.</p>
    {notice && <p role="status" className="notice notice--success">{notice}</p>}
    {selected !== null ? <GroupDetails key={selected} id={selected} onSessionExpired={onSessionExpired} onBack={message => { setSelected(null); setNotice(message || ''); title.current?.focus() }} /> : <>
      {error && <div role="alert"><p className="notice notice--error">{error}</p><button type="button" className="button button--secondary" onClick={() => setVersion(value => value + 1)}>Tentar novamente</button></div>}
      {creating ? <form onSubmit={create} aria-busy={busy} className="group-form">
        <fieldset disabled={busy}>
          <legend>Criar grupo</legend>
          <GroupFields name={name} description={description} setName={setName} setDescription={setDescription} prefix="new-group" />
          <div className="group-actions"><button type="submit" className="button button--primary">{busy ? 'Criando…' : 'Criar grupo'}</button><button type="button" className="button button--secondary" onClick={() => setCreating(false)}>Cancelar</button></div>
        </fieldset>
      </form> : <button type="button" className="button button--primary" onClick={() => { setCreating(true); setError('') }}>Criar grupo</button>}
      {loading ? <p role="status">Carregando grupos…</p> : !error && (groups.length === 0 ? <p className="empty-state">Você ainda não participa de grupos. Crie um ou aceite um convite recebido.</p> : <ul className="workout-list">{groups.map(group => <li key={group.id} className="workout-card">
        <h2>{group.name}</h2>{group.description && <p className="group-description">{group.description}</p>}
        {group.is_responsible && <p className="secondary">Você é o responsável.</p>}
        <button type="button" className="button button--secondary" disabled={busy} onClick={() => { setSelected(group.id); setCreating(false) }}>Abrir grupo<span className="sr-only"> {group.name}</span></button>
      </li>)}</ul>)}
    </>}
  </section>
}

function GroupFields({ name, description, setName, setDescription, prefix }: {
  name: string; description: string; setName: (value: string) => void; setDescription: (value: string) => void; prefix: string
}) {
  return <>
    <div className="field"><label htmlFor={`${prefix}-name`}>Nome do grupo</label><input id={`${prefix}-name`} required maxLength={100} value={name} onChange={event => setName(event.target.value)} /></div>
    <div className="field"><label htmlFor={`${prefix}-description`}>Descrição (opcional)</label><textarea id={`${prefix}-description`} maxLength={2000} rows={3} value={description} onChange={event => setDescription(event.target.value)} /></div>
  </>
}

function GroupDetails({ id, onSessionExpired, onBack }: Props & { id: number; onBack: (message?: string) => void }) {
  const [group, setGroup] = useState<GroupDetail | null>(null)
  const [activity, setActivity] = useState<ActivityPage | null>(null)
  const [invites, setInvites] = useState<GroupInvite[]>([])
  const [newInvite, setNewInvite] = useState<(GroupInvite & { url: string }) | null>(null)
  const [page, setPage] = useState(1)
  const [version, setVersion] = useState(0)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState(false)
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const pending = useRef(false)
  const mounted = useRef(true)
  const title = useRef<HTMLHeadingElement>(null)
  const inviteField = useRef<HTMLInputElement>(null)
  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  useEffect(() => {
    let active = true
    const controller = new AbortController()
    setLoading(true); setError('')
    void (async () => {
      const [detail, feed] = await Promise.all([getGroup(id, controller.signal), getGroupActivity(id, page, controller.signal)])
      const links = detail.is_responsible ? await getGroupInvites(id, controller.signal) : []
      if (active) { setGroup(detail); setActivity(feed); setInvites(links) }
    })().catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else if (failure instanceof ApiError && failure.status === 404 && page > 1) {
        setPage(1); setNotice('A lista mudou. Voltamos à primeira página para atualizar as atividades.')
      }
      else { setError(groupError(failure)); if (failure instanceof ApiError && failure.status === 404) setGroup(null) }
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [id, page, version, onSessionExpired])
  useEffect(() => { if (group) title.current?.focus() }, [group?.id])

  async function act(operation: () => Promise<unknown>, message: string, exit = false) {
    if (pending.current) return
    pending.current = true; setBusy(true); setError(''); setNotice('')
    try {
      await operation()
      if (!mounted.current) return
      if (exit) onBack(message)
      else { setNotice(message); setVersion(value => value + 1) }
    } catch (failure) {
      if (mounted.current) {
        if (isSessionExpired(failure)) onSessionExpired()
        else setError(groupError(failure))
      }
    } finally { pending.current = false; if (mounted.current) setBusy(false) }
  }

  async function copy() {
    if (!newInvite) return
    try { await navigator.clipboard.writeText(newInvite.url); if (mounted.current) setNotice('Convite copiado. Envie somente para quem você deseja convidar.') }
    catch { inviteField.current?.focus(); inviteField.current?.select(); setNotice('Selecione o link e use Ctrl+C ou a opção Copiar do seu dispositivo.') }
  }

  return <div className="group-detail" aria-busy={busy || loading}>
    <button type="button" className="button button--secondary" disabled={busy} onClick={() => onBack()}>Voltar aos grupos</button>
    {loading && <p role="status">Carregando grupo…</p>}
    {error && <div role="alert"><p className="notice notice--error">{error}</p><button type="button" className="button button--secondary" disabled={busy || loading} onClick={() => setVersion(value => value + 1)}>Tentar novamente</button></div>}
    {notice && <p className="notice notice--success" role="status">{notice}</p>}
    {group && <>
      <h2 ref={title} tabIndex={-1} className="page-title">{group.name}</h2>
      {group.description && <p className="group-description">{group.description}</p>}
      {group.is_responsible && (editing ? <form className="group-form" aria-busy={busy} onSubmit={event => {
        event.preventDefault()
        void act(async () => { await editGroup(id, name, description); if (mounted.current) setEditing(false) }, 'Grupo atualizado.')
      }}><fieldset disabled={busy || loading}><legend>Editar grupo</legend><GroupFields prefix="edit-group" name={name} description={description} setName={setName} setDescription={setDescription} /><div className="group-actions"><button type="submit" className="button button--primary">{busy ? 'Salvando…' : 'Salvar alterações'}</button><button type="button" className="button button--secondary" onClick={() => setEditing(false)}>Cancelar</button></div></fieldset></form>
        : <button type="button" className="button button--secondary" disabled={busy || loading} onClick={() => { setName(group.name); setDescription(group.description); setEditing(true) }}>Editar grupo</button>)}

      <h3>Membros</h3>
      <ul className="group-members">{group.members.map(member => <li key={member.id}><span>{member.display_name}{member.is_responsible ? ' · Responsável' : ''}</span>
        {group.is_responsible && !member.is_responsible && <button type="button" className="button button--secondary" disabled={busy || loading} onClick={() => {
          if (window.confirm(`Remover ${member.display_name}? A pessoa perderá acesso e seus compartilhamentos serão retirados. Os treinos pessoais serão preservados. Convites ativos ainda permitem uma nova entrada; revogue-os se necessário.`)) void act(() => removeGroupMember(id, member.id), 'Membro removido.')
        }}>Remover<span className="sr-only"> {member.display_name}</span></button>}
      </li>)}</ul>

      {group.is_responsible && <section aria-labelledby="invites-title"><h3 id="invites-title">Convites</h3>
        <p className="secondary">Cada link vale por 7 dias. Quem o receber poderá confirmar a entrada após login. Copie e envie por sua conta.</p>
        <button type="button" className="button button--secondary" disabled={busy || loading} onClick={() => void act(async () => {
          const result = await createGroupInvite(id)
          if (mounted.current) setNewInvite(result)
        }, 'Convite gerado. Copie o link abaixo.')}>Gerar convite</button>
        {newInvite && <div className="invite-copy"><label htmlFor="invite-url">Link do convite (guarde antes de sair desta tela)</label><input ref={inviteField} id="invite-url" readOnly value={newInvite.url} onFocus={event => event.target.select()} /><button type="button" className="button button--primary" onClick={() => void copy()}>Copiar convite</button></div>}
        {invites.length === 0 ? <p>Nenhum convite gerado.</p> : <ul className="group-invites">{invites.map(invite => <li key={invite.id}>
          <span>Convite de {date(invite.created_at)} · {invite.status === 'active' ? `Válido até ${date(invite.expires_at)}` : invite.status === 'expired' ? 'Expirado' : 'Revogado'}</span>
          {invite.status === 'active' && <button type="button" className="button button--secondary" disabled={busy || loading} onClick={() => {
            if (window.confirm('Revogar este convite? O link deixará de permitir entradas.')) void act(async () => { await revokeGroupInvite(id, invite.id); if (newInvite?.id === invite.id && mounted.current) setNewInvite(null) }, 'Convite revogado.')
          }}>Revogar<span className="sr-only"> convite de {date(invite.created_at)}</span></button>}
        </li>)}</ul>}
      </section>}

      <section aria-labelledby="activity-title"><h3 id="activity-title">Atividades compartilhadas</h3>
        <p className="secondary">Somente conclusões compartilhadas por escolha de cada pessoa. Nenhuma ficha, exercício, série ou carga é exposta.</p>
        {activity && (activity.results.length === 0 ? <p className="empty-state">Nenhuma conclusão compartilhada neste grupo.</p> : <ul className="group-activities">{activity.results.map(item => <li key={item.id}>
          <span><strong>{item.display_name}</strong> concluiu um treino em <time dateTime={item.completed_at}>{date(item.completed_at)}</time>.</span>
          {item.is_own && <button type="button" className="button button--secondary" disabled={busy || loading} onClick={() => {
            if (window.confirm('Remover seu compartilhamento deste grupo? Seu treino pessoal será preservado.')) void act(async () => { await removeGroupShare(id, item.id); setPage(1) }, 'Compartilhamento removido.')
          }}>Remover compartilhamento</button>}
        </li>)}</ul>)}
        {activity && <div className="group-actions" aria-label="Paginação das atividades"><button type="button" className="button button--secondary" disabled={!activity.previous || busy || loading} onClick={() => setPage(value => value - 1)}>Anterior</button><span role="status">Página {page} · {activity.count} atividade(s)</span><button type="button" className="button button--secondary" disabled={!activity.next || busy || loading} onClick={() => setPage(value => value + 1)}>Próxima</button></div>}
      </section>

      <div className="group-exit">
        {group.is_responsible && group.members.length > 1 && <p id="owner-leave-hint" className="secondary">Como responsável, você não pode sair enquanto houver outros membros. Se necessário, encerre o grupo; todos perderão acesso, preservando seus treinos pessoais.</p>}
        <div className="group-actions"><button type="button" className="button button--secondary" disabled={busy || loading || (group.is_responsible && group.members.length > 1)} aria-describedby={group.is_responsible && group.members.length > 1 ? 'owner-leave-hint' : undefined} onClick={() => {
          if (window.confirm(group.is_responsible ? 'Sair e encerrar este grupo sem outros membros?' : 'Sair do grupo? Você perderá acesso e seus compartilhamentos nele serão retirados. Seus treinos pessoais serão preservados.')) void act(() => leaveGroup(id), 'Você saiu do grupo.', true)
        }}>Sair do grupo</button>
        {group.is_responsible && <button type="button" className="button button--secondary" disabled={busy || loading} onClick={() => {
          if (window.confirm(`Encerrar “${group.name}”? Todos perderão acesso e os convites serão revogados. Os treinos pessoais serão preservados.`)) void act(() => closeGroup(id), 'Grupo encerrado. Treinos pessoais preservados.', true)
        }}>Encerrar grupo</button>}</div>
      </div>
    </>}
  </div>
}

export function Invitation({ token, onSessionExpired, onJoined, onCancel }: Props & { token: string; onJoined: (group: FriendGroup) => void; onCancel: () => void }) {
  const [preview, setPreview] = useState<InvitationPreview | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const pending = useRef(false)
  const mounted = useRef(true)
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => { mounted.current = true; title.current?.focus(); return () => { mounted.current = false } }, [])
  useEffect(() => {
    let active = true
    setLoading(true); setError(''); setPreview(null)
    // Apenas prévia. Aceitar é outra operação, disparada só pelo botão.
    void previewInvitation(token).then(result => { if (active) setPreview(result) }).catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(failure instanceof ApiError && failure.status === 404 ? 'Convite indisponível ou expirado. Peça um novo link ao responsável.' : groupError(failure))
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [token, attempt, onSessionExpired])

  async function join() {
    if (pending.current || !preview) return
    pending.current = true; setBusy(true); setError('')
    try {
      const group = await acceptInvitation(token)
      if (mounted.current) onJoined(group)
    } catch (failure) {
      if (mounted.current) {
        if (isSessionExpired(failure)) onSessionExpired()
        else setError(groupError(failure))
      }
    } finally { pending.current = false; if (mounted.current) setBusy(false) }
  }
  return <section className="status-card" aria-labelledby="invitation-title">
    <h1 id="invitation-title" ref={title} tabIndex={-1} className="page-title">Convite para grupo</h1>
    {loading && <p role="status">Consultando convite…</p>}
    {error && <div role="alert"><p className="notice notice--error">{error}</p><button type="button" className="button button--secondary" disabled={busy || loading} onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button></div>}
    {preview && <><h2>{preview.name}</h2><p>Válido até {date(preview.expires_at)}.</p><p>Entrar não compartilha seus treinos. Outros membros verão seu nome de exibição. Somente uma conclusão escolhida por você poderá ser compartilhada depois.</p>
      {preview.is_member ? <p>Você já participa deste grupo.</p> : <p>Confirme abaixo se deseja entrar.</p>}
      <button type="button" className="button button--primary" disabled={busy || loading} onClick={() => void join()}>{busy ? 'Aguarde…' : preview.is_member ? 'Abrir meu grupo' : 'Confirmar entrada no grupo'}</button></>}
    <button type="button" className="button button--secondary" disabled={busy} onClick={onCancel}>Voltar sem entrar</button>
  </section>
}
