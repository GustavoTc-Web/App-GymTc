import { useConfirm } from './Confirmation'
import Icon from './Icon'
import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { acceptInvitation, ApiError, closeGroup, createGroup, createGroupInvite, editGroup, getGroup, getGroupActivity, getGroupInvites, getGroupRanking, getGroups, isSessionExpired, leaveGroup, previewInvitation, publishGroupCheckIn, removeGroupMember, removeGroupPhoto, removeGroupShare, revokeGroupInvite, updateGroupPhoto } from './api'
import type { ActivityPage, FriendGroup, GroupDetail, GroupInvite, InvitationPreview } from './api'
import GroupCheckIn from './GroupCheckIn'
import GroupFeed, { GroupAvatar } from './GroupFeed'
import GroupRanking from './GroupRanking'
import type { GroupPreview } from './groupTypes'
import { tokenFromInviteLink } from './inviteLink'

type Props = { onSessionExpired: () => void }
export function groupError(failure: unknown) {
  if (!(failure instanceof ApiError)) return 'Não foi possível concluir. Verifique a conexão e tente novamente.'
  return Object.values(failure.fields).flat().join(' ') || failure.message
}
function date(value: string) { return new Date(value).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) }

export default function Groups({ onSessionExpired, initialId, demo, onInvite }: Props & { initialId: number | null; demo?: GroupPreview; onInvite?: (token: string) => void }) {
  const confirm = useConfirm()
  const [groups, setGroups] = useState<FriendGroup[]>([])
  const [selected, setSelected] = useState<number | null>(initialId)
  const [creating, setCreating] = useState(false)
  const [entering, setEntering] = useState(false)
  const [inviteLink, setInviteLink] = useState('')
  const [inviteError, setInviteError] = useState('')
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
  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  useEffect(() => { title.current?.focus() }, [selected, creating, entering])
  useEffect(() => {
    if (selected !== null) return
    const controller = new AbortController()
    let active = true
    setLoading(true); setError('')
    void (demo ? demo.groups() : getGroups(controller.signal)).then(result => { if (active) setGroups(result) }).catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else setError(groupError(failure))
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [demo, selected, version, onSessionExpired])

  async function create(event: FormEvent) {
    event.preventDefault()
    if (pending.current) return
    pending.current = true; setBusy(true); setError(''); setNotice('')
    try {
      const result = await createGroup(name, description)
      if (mounted.current) { setCreating(false); setName(''); setDescription(''); setNotice('Grupo criado com sucesso.'); setSelected(result.id) }
    } catch (failure) {
      if (mounted.current) { if (isSessionExpired(failure)) onSessionExpired(); else setError(groupError(failure)) }
    } finally { pending.current = false; if (mounted.current) setBusy(false) }
  }

  if (selected !== null) return <GroupDetails key={selected} id={selected} demo={demo} initialNotice={notice} onSessionExpired={onSessionExpired} onBack={message => { setSelected(null); setNotice(message || '') }} />

  if (entering) return <section className="groups-page group-form-page" aria-labelledby="groups-title">
    <h1 id="groups-title" className="page-title" ref={title} tabIndex={-1}>Entrar com convite</h1>
    <form className="group-form" onSubmit={event => {
      event.preventDefault()
      const token = tokenFromInviteLink(inviteLink)
      if (token) onInvite?.(token)
      else setInviteError('Cole o link completo do convite do Iron Book.')
    }}>
      <div className="field"><label htmlFor="group-invite-link">Link do convite</label>
        <input id="group-invite-link" type="text" inputMode="url" autoCapitalize="none" autoComplete="off" spellCheck={false} maxLength={2048}
          aria-invalid={!!inviteError} aria-describedby={inviteError ? 'group-invite-error' : 'group-invite-hint'} value={inviteLink} onChange={event => { setInviteLink(event.target.value); setInviteError('') }} />
        <p id="group-invite-hint" className="field-hint">Cole o link que recebeu, por exemplo pelo WhatsApp.</p>
        {inviteError && <p id="group-invite-error" className="field-error" role="alert">{inviteError}</p>}
      </div>
      <div className="group-actions"><button type="submit" className="button button--primary">Consultar convite</button>
        <button type="button" className="button button--secondary" onClick={() => { setEntering(false); setInviteLink(''); setInviteError('') }}>Voltar aos grupos</button></div>
    </form>
  </section>

  if (creating) return <section className="groups-page group-form-page" aria-labelledby="groups-title">
    <h1 id="groups-title" className="page-title" ref={title} tabIndex={-1}>Criar grupo</h1>
    <form onSubmit={create} aria-busy={busy} className="group-form"><fieldset disabled={busy}><legend className="sr-only">Dados do grupo</legend>
      <GroupFields name={name} description={description} setName={setName} setDescription={setDescription} prefix="new-group" />
      {error && <p className="notice notice--error" role="alert">{error}</p>}
      <div className="group-actions"><button type="submit" className="button button--primary">{busy ? 'Criando…' : 'Criar grupo'}</button><button type="button" className="button button--secondary" onClick={() => {
        const discard = () => { setCreating(false); setName(''); setDescription(''); setError('') }
        if (!name && !description) discard()
        else confirm({
          title: 'Descartar novo grupo?', cancel: 'Continuar editando', accept: 'Descartar grupo', destructive: true,
          description: 'O grupo não será criado e os dados preenchidos serão perdidos.', run: discard,
        })
      }}>Cancelar</button></div>
    </fieldset></form>
  </section>

  return <section aria-labelledby="groups-title" className="groups-page">
    <div className="groups-toolbar"><h1 id="groups-title" className="page-title" ref={title} tabIndex={-1}>Grupos</h1>{!demo && <div className="groups-toolbar-actions">
      <button type="button" className="button button--primary" onClick={() => { setCreating(true); setError(''); setNotice('') }}><Icon name="add" />Criar grupo</button>
      {onInvite && <button type="button" className="button button--secondary" onClick={() => setEntering(true)}><Icon name="invite" />Entrar com convite</button>}
    </div>}</div>
    {notice && <p role="status" className="notice notice--success">{notice}</p>}
    {error && <div role="alert"><p className="notice notice--error">{error}</p><button type="button" className="button button--secondary" onClick={() => setVersion(value => value + 1)}>Tentar novamente</button></div>}
    {loading ? <p role="status">Carregando grupos…</p> : !error && (groups.length === 0 ? <p className="empty-state">Você ainda não participa de grupos. Crie um ou aceite um convite recebido.</p> : <ul className="group-directory">{groups.map(group => <li key={group.id}>
      <div className="group-entry">
        <GroupAvatar name={group.name} photo={group.photo_url} color={group.name.length} />
        <div className="group-entry-content">
          <strong>{group.name}</strong>
          <button type="button" aria-label={`Abrir grupo ${group.name}`} aria-describedby={`group-info-${group.id}`}
            onClick={() => { setSelected(group.id); setNotice('') }} />
          <div id={`group-info-${group.id}`}>
            {group.description && <span>{group.description}</span>}
            <small><Icon name={group.is_responsible ? 'shield' : 'user'} size={15} />{group.is_responsible ? 'Responsável' : 'Membro'}</small>
          </div>
        </div>
        <Icon name="next" />
      </div>
    </li>)}</ul>)}
  </section>
}

function GroupFields({ name, description, setName, setDescription, prefix }: {
  name: string; description: string; setName: (value: string) => void; setDescription: (value: string) => void; prefix: string
}) {
  return <>
    <div className="field"><label htmlFor={prefix + '-name'}>Nome do grupo</label><input id={prefix + '-name'} required maxLength={100} value={name} onChange={event => setName(event.target.value)} /></div>
    <div className="field"><label htmlFor={prefix + '-description'}>Descrição (opcional)</label><textarea id={prefix + '-description'} maxLength={2000} rows={3} value={description} onChange={event => setDescription(event.target.value)} /></div>
  </>
}

function GroupDetails({ id, demo, initialNotice, onSessionExpired, onBack }: Props & { id: number; demo?: GroupPreview; initialNotice: string; onBack: (message?: string) => void }) {
  const confirm = useConfirm()
  const [group, setGroup] = useState<GroupDetail | null>(null)
  const [tab, setTab] = useState<'activities' | 'ranking' | 'members' | 'settings'>('activities')
  const [composing, setComposing] = useState(false)
  const [activity, setActivity] = useState<ActivityPage | null>(null)
  const [invites, setInvites] = useState<GroupInvite[]>([])
  const [newInvite, setNewInvite] = useState<(GroupInvite & { url: string }) | null>(null)
  const [page, setPage] = useState(1)
  const [version, setVersion] = useState(0)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState(false)
  const [cover, setCover] = useState<File | null>(null)
  const [coverPreview, setCoverPreview] = useState<string | null>(null)
  const [coverReady, setCoverReady] = useState(false)
  const [coverError, setCoverError] = useState('')
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [loadError, setLoadError] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState(initialNotice)
  const pending = useRef(false)
  const mounted = useRef(true)
  const title = useRef<HTMLHeadingElement>(null)
  const checkInButton = useRef<HTMLButtonElement>(null)
  const inviteField = useRef<HTMLInputElement>(null)
  const coverInput = useRef<HTMLInputElement>(null)
  const actionError = useRef<HTMLParagraphElement>(null)
  const inSettings = tab === 'settings'
  const dirty = editing && group !== null && (name !== group.name || description !== group.description)
  const describeError = useCallback((failure: unknown) => {
    if (isSessionExpired(failure)) onSessionExpired()
    return groupError(failure)
  }, [onSessionExpired])
  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  useEffect(() => { title.current?.focus() }, [group?.id, editing, inSettings])
  useEffect(() => {
    if (!cover) { setCoverPreview(null); return }
    const url = URL.createObjectURL(cover)
    setCoverPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [cover])
  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])
  useEffect(() => {
    let active = true
    const controller = new AbortController()
    setLoading(true); setLoadError('')
    void (async () => {
      const detail = await (demo ? demo.group(id) : getGroup(id, controller.signal))
      const feed = tab === 'activities' ? await (demo ? demo.feed(id, page) : getGroupActivity(id, page, controller.signal)) : null
      const links = !demo && tab === 'settings' && detail.is_responsible ? await getGroupInvites(id, controller.signal) : null
      if (active) { setGroup(detail); if (feed) setActivity(feed); if (links) setInvites(links) }
    })().catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else if (failure instanceof ApiError && failure.status === 404 && page > 1 && tab === 'activities') { setPage(1); setNotice('A lista mudou. Voltamos à primeira página.') }
      else { setLoadError(groupError(failure)); if (failure instanceof ApiError && failure.status === 404) setGroup(null) }
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [demo, id, tab, page, version, onSessionExpired])

  async function act(operation: () => Promise<unknown>, message: string, exit = false) {
    if (pending.current) return
    pending.current = true; setBusy(true); setError(''); setNotice('')
    try {
      await operation()
      if (!mounted.current) return
      if (exit) onBack(message)
      else { setNotice(message); setVersion(value => value + 1) }
    } catch (failure) {
      if (!mounted.current) return
      if (isSessionExpired(failure)) onSessionExpired()
      else {
        setError(groupError(failure))
        requestAnimationFrame(() => actionError.current?.scrollIntoView({ block: 'center' }))
      }
    } finally { pending.current = false; if (mounted.current) setBusy(false) }
  }
  async function copy() {
    if (!newInvite) return
    try { await navigator.clipboard.writeText(newInvite.url); if (mounted.current) setNotice('Convite copiado.') }
    catch { inviteField.current?.focus(); inviteField.current?.select(); setNotice('Use Ctrl+C ou a opção Copiar do dispositivo para copiar o link selecionado.') }
  }
  function cancelEdit() {
    const discard = () => { setEditing(false); setError('') }
    if (!dirty) discard()
    else confirm({
      title: 'Descartar alterações?', cancel: 'Continuar editando', accept: 'Descartar alterações', destructive: true,
      description: 'O nome e a descrição do grupo voltarão aos valores salvos.', run: discard,
    })
  }
  function selectTab(value: typeof tab) {
    if (inSettings && value !== 'settings') resetCover()
    setTab(value)
    setError('')
    setNotice('')
  }
  function closeComposer() {
    setComposing(false)
    requestAnimationFrame(() => checkInButton.current?.focus())
  }
  function resetCover() {
    setCover(null)
    setCoverReady(false)
    setCoverError('')
  }
  function changeCover(operation: () => Promise<unknown>, message: string) {
    return act(async () => {
      await operation()
      if (mounted.current) resetCover()
    }, message)
  }
  const unavailable = busy || loading
  const activeInvites = invites.filter(invite => invite.status === 'active')
  const pastInvites = invites.filter(invite => invite.status !== 'active')

  if (editing && group?.is_responsible) return <section className="groups-page group-form-page" aria-labelledby="group-edit-title">
    <h1 id="group-edit-title" className="page-title" ref={title} tabIndex={-1}>Editar grupo</h1>
    <p className="secondary">{group.name}</p>
    <form className="group-form" aria-busy={busy} onSubmit={event => {
      event.preventDefault()
      void act(async () => { await editGroup(id, name, description); if (mounted.current) setEditing(false) }, 'Grupo atualizado.')
    }}><fieldset disabled={unavailable}><legend className="sr-only">Nome e descrição</legend><GroupFields prefix="edit-group" name={name} description={description} setName={setName} setDescription={setDescription} />
      {error && <p ref={actionError} role="alert" className="notice notice--error">{error}</p>}
      <div className="group-actions"><button type="submit" className="button button--primary">{busy ? 'Salvando…' : 'Salvar alterações'}</button><button type="button" className="button button--secondary" onClick={cancelEdit}>Cancelar</button></div>
    </fieldset></form>
  </section>

  return <section className="groups-page group-detail group-hub" aria-labelledby="group-detail-title" aria-busy={unavailable}>
    {inSettings ? <header className="group-settings-heading">
      <button type="button" className="text-button" disabled={busy} onClick={() => selectTab('activities')}><Icon name="back" size={17} /> Voltar ao grupo</button>
      <h1 id="group-detail-title" ref={title} tabIndex={-1} className="page-title">Configurações</h1>
    </header> : <>
    <div className="group-hub-top">
      <button type="button" className="text-button" disabled={busy || composing} onClick={() => onBack()}><Icon name="back" size={17} /> Voltar aos grupos</button>
      {group && !demo && <button type="button" className="text-button" disabled={busy || composing} onClick={() => selectTab('settings')}>Configurações</button>}
    </div>
    <header className="group-hub-header">
      <div className="group-hub-intro">
        {group && <GroupAvatar name={group.name} photo={group.photo_url} color={group.name.length} />}
        <div><h1 id="group-detail-title" ref={title} tabIndex={-1} className="page-title">{group?.name || 'Grupo'}</h1>
          {group?.description && <p className="group-hub-description">{group.description}</p>}
          {group && <p className="group-hub-count">{group.members.length} {group.members.length === 1 ? 'membro' : 'membros'}</p>}
        </div>
      </div>
      {group && !composing && <button ref={checkInButton} type="button" className="button button--primary group-checkin-trigger" disabled={unavailable} onClick={() => { selectTab('activities'); setComposing(true) }}><Icon name="add" /> Fazer check-in</button>}
    </header>
    {group && !composing && <nav className="group-hub-tabs" aria-label="Áreas do grupo">{([['activities', 'Feed'], ['ranking', 'Classificação'], ['members', 'Membros']] as const).map(([value, label]) => <button key={value} type="button" className="button" disabled={busy} aria-pressed={tab === value} onClick={() => selectTab(value)}>{label}</button>)}</nav>}
    </>}
    {loading && <p role="status">Carregando grupo…</p>}
    {(error || loadError) && <div role="alert"><p ref={actionError} className="notice notice--error">{error || loadError}</p><button type="button" className="button button--secondary" disabled={unavailable} onClick={() => setVersion(value => value + 1)}>Tentar novamente</button></div>}
    {notice && <p className="notice notice--success" role="status">{notice}</p>}
    {group && composing && <GroupCheckIn groupName={group.name} describeError={describeError}
      onCancel={closeComposer} onPublish={draft => demo ? demo.publish(id, draft) : publishGroupCheckIn(id, draft)}
      onPublished={() => {
        closeComposer()
        setNotice(demo ? 'Check-in adicionado à prévia local.' : 'Check-in publicado no grupo.')
        setPage(1)
        setVersion(value => value + 1)
      }} />}
    {group && !composing && !loading && !loadError && <>
      {tab === 'activities' && activity && <GroupFeed activity={activity} page={page} busy={unavailable} onPage={setPage} onRemove={activityId => {
        confirm({
          title: 'Remover publicação?', cancel: 'Manter publicação', accept: 'Remover publicação', destructive: true,
          description: 'O check-in sairá do feed e da classificação deste grupo. Seu treino pessoal será preservado.',
          run: () => act(async () => {
            if (demo) await demo.remove(id, activityId)
            else await removeGroupShare(id, activityId)
            if (mounted.current) setPage(1)
          }, demo ? 'Publicação removida da prévia.' : 'Publicação removida.')
        })
      }} />}
      {tab === 'ranking' && <GroupRanking groupId={id} load={demo?.ranking ?? getGroupRanking} version={version} describeError={describeError} />}

      {tab === 'members' && <section aria-labelledby="members-title"><h2 id="members-title">Membros</h2><ul className="group-members group-hub-members">{group.members.map(member => <li key={member.id}><span className="group-member-name"><GroupAvatar name={member.display_name} photo={member.photo_url} color={member.display_name.length} profile /><span>{member.display_name}{member.is_responsible && <small>Responsável</small>}</span></span>
        {!demo && group.is_responsible && !member.is_responsible && <button type="button" className="button button--secondary group-danger-button" disabled={unavailable} onClick={() => {
          confirm({
            title: 'Remover membro?', cancel: 'Manter membro', accept: 'Remover membro', destructive: true,
            description: member.display_name + ' perderá acesso e suas publicações serão removidas. Os treinos pessoais serão preservados. Convites ativos ainda permitem a entrada.',
            run: () => act(() => removeGroupMember(id, member.id), 'Membro removido.'),
          })
        }}>Remover<span className="sr-only"> {member.display_name}</span></button>}
      </li>)}</ul></section>}

      {inSettings && <div className="group-settings-content">
        <section className="group-settings-card group-settings-identity" aria-labelledby="group-data-title">
          <h2 id="group-data-title">Dados do grupo</h2>
          <div className="group-settings-profile">
            {coverPreview ? <span className="group-avatar"><img src={coverPreview} alt="Prévia da foto do grupo" onLoad={() => setCoverReady(true)} onError={() => {
              setCoverReady(false); setCoverError('Não foi possível abrir esta imagem. Escolha outra foto.')
            }} /></span> : <GroupAvatar name={group.name} photo={group.photo_url} color={group.name.length} />}
            <div><h3>{group.name}</h3>
              {group.description && <p className="secondary">{group.description}</p>}
              {cover && <p className="group-cover-preview-label">Prévia da nova foto</p>}
            </div>
          </div>
          {group.is_responsible && <>
            <form className="group-cover-form" onSubmit={event => {
              event.preventDefault()
              if (cover && coverReady) changeCover(() => updateGroupPhoto(id, cover), 'Foto do grupo atualizada.')
            }}>
              <input ref={coverInput} type="file" aria-label="Arquivo da foto do grupo" accept="image/jpeg,image/png,image/webp" hidden onChange={event => {
                const file = event.target.files?.[0]
                event.target.value = ''
                if (!file) return
                if (!file.size || file.size > 5 * 1024 * 1024) {
                  setCoverError('Escolha uma imagem de até 5 MB.')
                  return
                }
                setCoverError(''); setCoverReady(false); setCover(file)
              }} />
              {coverError && <p role="alert" className="field-error">{coverError}</p>}
              <div className="group-cover-actions">
                {cover && <button type="submit" className="button button--primary" disabled={!coverReady || unavailable}>Salvar foto</button>}
                <button type="button" className={cover ? 'button button--secondary' : 'button button--primary'} disabled={unavailable} onClick={() => coverInput.current?.click()}>{cover ? 'Trocar imagem' : 'Alterar foto do grupo'}</button>
                {cover ? <button type="button" className="text-button" disabled={unavailable} onClick={resetCover}>Cancelar</button> :
                  group.photo_url && <button type="button" className="text-button group-cover-remove" disabled={unavailable} onClick={() => {
                    confirm({
                      title: 'Remover foto do grupo?', cancel: 'Manter foto', accept: 'Remover foto', destructive: true,
                      description: 'O grupo voltará a mostrar as iniciais do nome para todos os membros.',
                      run: () => changeCover(() => removeGroupPhoto(id), 'Foto do grupo removida.'),
                    })
                  }}>Remover foto</button>}
              </div>
            </form>
            <button type="button" className="text-button" disabled={unavailable} onClick={() => { resetCover(); setName(group.name); setDescription(group.description); setEditing(true); setError('') }}>Editar nome e descrição</button>
          </>}
        </section>
        {group.is_responsible &&
          <section className="group-settings-card group-invite-settings" aria-labelledby="invites-title">
            <div className="group-settings-row"><div><h2 id="invites-title">Convites</h2><p className="secondary">Links válidos por 7 dias.</p></div>
              <button type="button" className="button button--secondary" disabled={unavailable} onClick={() => void act(async () => { const result = await createGroupInvite(id); if (mounted.current) setNewInvite(result) }, 'Convite gerado. Copie o link abaixo.')}>Gerar convite</button>
            </div>
            {newInvite && <div className="invite-copy"><label htmlFor="invite-url">Link do convite (guarde antes de sair)</label><input ref={inviteField} id="invite-url" readOnly value={newInvite.url} onFocus={event => event.target.select()} /><button type="button" className="button button--primary" onClick={() => void copy()}>Copiar convite</button></div>}
            {activeInvites.length === 0 ? <p>Nenhum convite ativo.</p> : <ul className="group-invites">{activeInvites.map(invite => <li key={invite.id}><span>Válido até {date(invite.expires_at)}</span><button type="button" className="button button--secondary group-danger-button" disabled={unavailable} onClick={() => {
              confirm({
                title: 'Revogar convite?', cancel: 'Manter convite', accept: 'Revogar convite', destructive: true,
                description: 'Este link deixará de permitir entradas. Quem já entrou continuará no grupo.',
                run: () => act(async () => {
                  await revokeGroupInvite(id, invite.id)
                  if (mounted.current && newInvite?.id === invite.id) setNewInvite(null)
                }, 'Convite revogado.'),
              })
            }}>Revogar<span className="sr-only"> convite de {date(invite.created_at)}</span></button></li>)}</ul>}
            {pastInvites.length > 0 && <details className="group-invite-history"><summary>Convites anteriores ({pastInvites.length})</summary><ul className="group-invites">{pastInvites.map(invite => <li key={invite.id}><span>Convite de {date(invite.created_at)} · {invite.status === 'expired' ? 'Expirado' : 'Revogado'}</span></li>)}</ul></details>}
          </section>}
        <section className="group-settings-card group-danger-zone" aria-labelledby="group-exit-title"><h2 id="group-exit-title">Saída e encerramento</h2>
          {group.is_responsible && group.members.length > 1 && <p id="owner-leave-hint" className="secondary">O responsável não pode sair enquanto houver outros membros. Você pode encerrar o grupo com confirmação.</p>}
          <div className="group-actions"><button type="button" className="button button--secondary group-danger-button" disabled={unavailable || (group.is_responsible && group.members.length > 1)} aria-describedby={group.is_responsible && group.members.length > 1 ? 'owner-leave-hint' : undefined} onClick={() => {
            confirm({
              title: group.is_responsible ? 'Sair e encerrar grupo?' : 'Sair do grupo?', cancel: 'Permanecer',
              accept: group.is_responsible ? 'Sair e encerrar' : 'Sair do grupo', destructive: true,
              description: group.is_responsible ? 'O grupo será encerrado, os convites revogados e as publicações e a foto do grupo removidas. Seus treinos serão preservados.'
                : 'Você perderá acesso e suas publicações serão retiradas. Seus treinos pessoais serão preservados.',
              run: () => act(() => leaveGroup(id), 'Você saiu do grupo.', true),
            })
          }}>Sair do grupo</button>
          {group.is_responsible && <button type="button" className="button button--secondary group-danger-button" disabled={unavailable} onClick={() => {
            confirm({
              title: 'Encerrar grupo?', cancel: 'Manter grupo', accept: 'Encerrar grupo', destructive: true,
              description: 'Todos perderão acesso a “' + group.name + '”. Os convites serão revogados e as publicações e a foto do grupo removidas. Os treinos pessoais serão preservados.',
              run: () => act(() => closeGroup(id), 'Grupo encerrado. Treinos pessoais preservados.', true),
            })
          }}>Encerrar grupo</button>}</div>
        </section>
      </div>}
    </>}
  </section>
}

export function Invitation({ token, onSessionExpired, onJoined, onCancel }: Props & { token: string; onJoined: (group: FriendGroup, alreadyMember: boolean) => void; onCancel: () => void }) {
  const [preview, setPreview] = useState<InvitationPreview | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [retry, setRetry] = useState(false)
  const pending = useRef(false)
  const mounted = useRef(true)
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => { mounted.current = true; title.current?.focus(); return () => { mounted.current = false } }, [])
  useEffect(() => {
    if (!token) {
      setLoading(false); setError('Link de convite inválido. Peça o link completo ao responsável.')
      return
    }
    let active = true
    setLoading(true); setError(''); setPreview(null); setRetry(false)
    // Apenas prévia. Aceitar é outra operação, disparada só pelo botão.
    void previewInvitation(token).then(result => { if (active) setPreview(result) }).catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) onSessionExpired()
      else { setError(groupError(failure)); setRetry(!(failure instanceof ApiError) || failure.status === 429 || failure.status >= 500) }
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [token, attempt, onSessionExpired])

  async function join() {
    if (pending.current || !preview) return
    pending.current = true; setBusy(true); setError('')
    try {
      const group = await acceptInvitation(token)
      if (mounted.current) onJoined(group, preview.is_member)
    } catch (failure) {
      if (mounted.current) {
        if (isSessionExpired(failure)) onSessionExpired()
        else { setError(groupError(failure)); if (failure instanceof ApiError && failure.status === 404) setPreview(null) }
      }
    } finally { pending.current = false; if (mounted.current) setBusy(false) }
  }
  return <section className="status-card" aria-labelledby="invitation-title">
    <h1 id="invitation-title" ref={title} tabIndex={-1} className="page-title">Convite para grupo</h1>
    {loading && <p role="status">Consultando convite…</p>}
    {error && <div role="alert"><p className="notice notice--error">{error}</p>{retry && <button type="button" className="button button--secondary" disabled={busy || loading} onClick={() => setAttempt(value => value + 1)}>Tentar novamente</button>}</div>}
    {preview && <><h2>{preview.name}</h2><p>Válido até {date(preview.expires_at)}.</p>
      {preview.is_member ? <p>Você já participa deste grupo.</p> : <p>Os membros verão seu nome e a foto do perfil. Seus treinos ficam privados.</p>}
    </>}
    <div className="group-actions">{preview && <button type="button" className="button button--primary" disabled={busy || loading} onClick={() => void join()}>{busy ? 'Aguarde…' : preview.is_member ? 'Abrir grupo' : 'Entrar no grupo'}</button>}
      <button type="button" className="button button--secondary" disabled={busy} onClick={onCancel}>Voltar aos grupos</button></div>
  </section>
}
