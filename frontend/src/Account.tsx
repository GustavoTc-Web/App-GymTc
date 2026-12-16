import { useConfirm } from './Confirmation'
import AccessInput from './AccessInput'
import Icon from './Icon'
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import NameEditor from './NameEditor'
import PhotoEditor from './PhotoEditor'
import type { PhotoCrop } from './photoCrop'
import { ApiError, changePassword, confirmPasswordReset, getPasswordResetAvailability, getPhotoForEditing, isSessionExpired, removePhoto, requestPasswordReset, uploadPhoto } from './api'
import type { User } from './api'

type Props = { user: User; onSaved: (user: User) => void; onSessionExpired: () => void }
function message(error: unknown) { return error instanceof ApiError ? Object.values(error.fields).flat().join(' ') || error.message : 'Não foi possível concluir. Tente novamente.' }

export function Avatar({ user, large = false }: { user: User; large?: boolean }) {
  const [failed, setFailed] = useState(false)
  useEffect(() => { setFailed(false) }, [user.photo_url])
  const initials = user.first_name.trim().split(/\s+/).filter(Boolean).slice(0, 2).map(part => Array.from(part)[0]).join('').toLocaleUpperCase('pt-BR') || 'G'
  return <span className={`account-avatar ${large ? 'account-avatar--large' : ''}`} aria-hidden="true">
    {user.photo_url && !failed ? <img src={user.photo_url} alt="" onError={() => setFailed(true)} /> : initials}
  </span>
}

export function AccountMenu({ user, busy, onLogout }: { user: User; busy: boolean; onLogout: () => void }) {
  const [open, setOpen] = useState(false)
  const menu = useRef<HTMLDetailsElement>(null)
  const trigger = useRef<HTMLElement>(null)
  useEffect(() => {
    if (!open) return
    const outside = (event: MouseEvent) => { if (!menu.current?.contains(event.target as Node)) setOpen(false) }
    document.addEventListener('click', outside)
    return () => document.removeEventListener('click', outside)
  }, [open])
  return <details ref={menu} className="account-menu" open={open} onKeyDown={event => { if (event.key === 'Escape') { setOpen(false); trigger.current?.focus() } }}>
    <summary ref={trigger} onClick={event => { event.preventDefault(); if (!busy) setOpen(value => !value) }} aria-expanded={open} aria-disabled={busy}>
      <Avatar user={user} /><span className="account-menu-name">{user.first_name.trim() || 'Minha conta'}</span><Icon name="down" size={16} />
    </summary>
    <nav aria-label="Conta" className="account-dropdown">
      <a href="#/perfil" onClick={() => setOpen(false)}>Meu perfil</a>
      <a href="#/seguranca" onClick={() => setOpen(false)}>Segurança</a>
      <a href="#/sobre" onClick={() => setOpen(false)}>Sobre o Iron Book</a>
      <button type="button" disabled={busy} onClick={() => { setOpen(false); onLogout() }}>{busy ? 'Saindo…' : 'Sair'}</button>
    </nav>
  </details>
}

export function Profile({ user, onSaved, onSessionExpired }: Props) {
  const [editing, setEditing] = useState<{ file: File; savedPhoto: boolean; trigger: HTMLElement } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const pending = useRef(false)
  const mounted = useRef(true)
  const input = useRef<HTMLInputElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const controller = useRef<AbortController | null>(null)
  useEffect(() => { mounted.current = true; title.current?.focus(); return () => { mounted.current = false; controller.current?.abort() } }, [])

  const confirm = useConfirm()
  function remove() {
    confirm({
      title: 'Remover foto de perfil?', cancel: 'Manter foto', accept: 'Remover foto', destructive: true,
      description: 'Seu perfil e os grupos passarão a mostrar suas iniciais.', run: deletePhoto,
    })
  }
  async function deletePhoto() {
    if (pending.current) return
    pending.current = true; setBusy(true); setError(''); setNotice('')
    try {
      const result = await removePhoto()
      if (mounted.current) { onSaved(result.user); setNotice('Foto removida.') }
    } catch (failure) {
      if (mounted.current) { if (isSessionExpired(failure)) onSessionExpired(); else throw failure }
    } finally { pending.current = false; if (mounted.current) setBusy(false) }
  }
  async function adjust(trigger: HTMLElement) {
    if (pending.current || !user.photo_url) return
    pending.current = true; setBusy(true); setError(''); setNotice('')
    const abort = new AbortController(); controller.current = abort
    try {
      const file = await getPhotoForEditing(user.photo_url, abort.signal)
      if (mounted.current) setEditing({ file, savedPhoto: true, trigger })
    } catch (failure) {
      if (mounted.current) { if (isSessionExpired(failure)) onSessionExpired(); else setError(message(failure)) }
    } finally { pending.current = false; if (mounted.current) setBusy(false) }
  }
  async function save(file: File, crop: PhotoCrop) {
    const result = await uploadPhoto(file, crop)
    if (mounted.current) { onSaved(result.user); setEditing(null); setNotice('Foto atualizada.') }
  }
  return <section className="account-page" aria-labelledby="profile-title">
    <h1 id="profile-title" className="page-title" tabIndex={-1} ref={title}>Meu perfil</h1>
    <dl className="account-email"><dt>E-mail cadastrado</dt><dd>{user.email}</dd></dl>
    <NameEditor user={user} disabled={busy || !!editing} onSaved={onSaved} onSessionExpired={onSessionExpired} />
    <section className="account-panel" aria-labelledby="photo-title"><h2 id="photo-title">Foto de perfil</h2><Avatar user={user} large />
      <div aria-busy={busy}>
        <div className="field"><label htmlFor="profile-photo">{user.photo_url ? 'Substituir foto' : 'Escolher foto'}</label><input ref={input} id="profile-photo" type="file" accept="image/jpeg,image/png,image/webp" disabled={busy || !!editing} aria-describedby="photo-hint" onChange={event => {
          const file = event.target.files?.[0]
          if (file) { setError(''); setNotice(''); setEditing({ file, savedPhoto: false, trigger: event.currentTarget }) }
          event.target.value = ''
        }} /><p id="photo-hint" className="field-hint">JPEG, PNG ou WebP, sem animação. Até 3 MB e 4096 × 4096 pixels. Ajuste o enquadramento antes de salvar.</p></div>
        {user.photo_url && <div className="account-actions"><button type="button" className="button button--secondary" disabled={busy || !!editing} onClick={event => void adjust(event.currentTarget)}>Ajustar enquadramento</button><button type="button" className="button button--secondary" disabled={busy || !!editing} onClick={() => void remove()}>Remover foto</button></div>}
        {busy && <p role="status">Aguarde…</p>}
      </div>
      {error && <p className="notice notice--error" role="alert">{error}</p>}{notice && <p className="notice notice--success" role="status">{notice}</p>}
    </section>
    {editing && <PhotoEditor {...editing} onSave={save} onCancel={() => setEditing(null)} onSessionExpired={onSessionExpired} />}
  </section>
}

export function Security({ onSessionExpired }: { onSessionExpired: () => void }) {
  return <PasswordScreen mode="change" onSessionExpired={onSessionExpired} />
}
export function PasswordRecovery({ uid, token, onReset, loginHref }: { uid?: string; token?: string; onReset: (message: string) => void; loginHref?: string }) {
  return <PasswordScreen key={`${uid || ''}/${token || ''}`} mode={uid && token ? 'confirm' : 'request'} uid={uid} token={token} onReset={onReset} loginHref={loginHref} />
}

function PasswordScreen({ mode, uid = '', token = '', onReset, onSessionExpired, loginHref = '#/login' }: {
  mode: 'change' | 'request' | 'confirm'; uid?: string; token?: string; onReset?: (message: string) => void; onSessionExpired?: () => void; loginHref?: string
}) {
  const [email, setEmail] = useState('')
  const [current, setCurrent] = useState('')
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [checkingEmail, setCheckingEmail] = useState(mode === 'request')
  const [emailUnavailable, setEmailUnavailable] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const pending = useRef(false)
  const mounted = useRef(true)
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => { mounted.current = true; title.current?.focus(); return () => { mounted.current = false } }, [])
  useEffect(() => {
    if (mode !== 'request') return
    const controller = new AbortController()
    void getPasswordResetAvailability(controller.signal).then(result => {
      if (!controller.signal.aborted && !result.available) setEmailUnavailable(result.detail)
    }).catch(() => {
      // Em caso de falha na consulta, o envio ainda pode ser tentado.
    }).finally(() => {
      if (!controller.signal.aborted) setCheckingEmail(false)
    })
    return () => controller.abort()
  }, [mode])
  async function save(event: FormEvent) {
    event.preventDefault()
    if (pending.current || checkingEmail || emailUnavailable) return
    pending.current = true; setBusy(true); setError(''); setNotice('')
    try {
      const result = mode === 'request' ? await requestPasswordReset(email) : mode === 'change' ? await changePassword(current, password, confirmation) : await confirmPasswordReset(uid, token, password, confirmation)
      if (mounted.current) {
        setCurrent(''); setPassword(''); setConfirmation('')
        if (mode === 'confirm') onReset?.(result.detail)
        else setNotice(result.detail)
      }
    } catch (failure) {
      if (mounted.current) {
        if (mode === 'request' && failure instanceof ApiError && failure.code === 'password_reset_email_unavailable') setEmailUnavailable(failure.message)
        else if (isSessionExpired(failure)) onSessionExpired?.()
        else setError(message(failure))
      }
    } finally { pending.current = false; if (mounted.current) setBusy(false) }
  }
  return <section className="account-page" aria-labelledby="security-title"><h1 id="security-title" className="page-title" tabIndex={-1} ref={title}>{mode === 'change' ? 'Segurança' : mode === 'request' ? 'Esqueci minha senha' : 'Redefinir senha'}</h1>
    {checkingEmail && <p role="status">Verificando disponibilidade…</p>}
    {emailUnavailable && <p className="notice notice--warning" role="status">{emailUnavailable}</p>}
    {!checkingEmail && !emailUnavailable && <form onSubmit={save} aria-busy={busy} className="account-panel"><fieldset disabled={busy} className="form-fields"><legend className="sr-only">{mode === 'change' ? 'Alterar senha' : 'Recuperar acesso'}</legend>
      {mode === 'request' ? <div className="field"><label htmlFor="reset-email">E-mail cadastrado</label><AccessInput id="reset-email" type="email" autoComplete="email" required maxLength={254} value={email} onChange={event => setEmail(event.target.value)} /></div> : <>
        {mode === 'change' && <div className="field"><label htmlFor="current-password">Senha atual</label><AccessInput id="current-password" type="password" autoComplete="current-password" required maxLength={4096} value={current} onChange={event => setCurrent(event.target.value)} /></div>}
        <div className="field"><label htmlFor="new-password">Nova senha</label><AccessInput id="new-password" type="password" autoComplete="new-password" required maxLength={4096} value={password} onChange={event => setPassword(event.target.value)} aria-describedby="new-password-hint" /><p id="new-password-hint" className="field-hint">Use ao menos 8 caracteres; evite senhas comuns ou dados pessoais.</p></div>
        <div className="field"><label htmlFor="confirm-password">Confirme a nova senha</label><AccessInput id="confirm-password" type="password" autoComplete="new-password" required maxLength={4096} value={confirmation} onChange={event => setConfirmation(event.target.value)} /></div>
      </>}
      <button className="button button--primary" type="submit">{busy ? 'Aguarde…' : mode === 'request' ? 'Solicitar link de redefinição' : mode === 'change' ? 'Alterar senha' : 'Salvar nova senha'}</button>
    </fieldset></form>}
    {error && <p role="alert" className="notice notice--error">{error}</p>}{notice && <p role="status" className="notice notice--success">{notice}</p>}
    {mode === 'change' ? <p className="secondary">A troca mantém esta sessão e exige novo login nas demais.</p> : <a href={loginHref}>Voltar para entrar</a>}
  </section>
}
