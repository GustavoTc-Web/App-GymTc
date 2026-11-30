import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, postAuth } from './api'
import type { FieldErrors, User, UserResponse } from './api'
import { inviteHref } from './inviteLink'

type Props = {
  mode: 'login' | 'cadastro'
  initialEmail: string
  inviteToken: string
  onLogin: (user: User) => void
  onRegistered: (email: string) => void
}

export default function AuthForm({ mode, initialEmail, inviteToken, onLogin, onRegistered }: Props) {
  const registering = mode === 'cadastro'
  const switchMode = registering ? 'login' : 'cadastro'
  const [firstName, setFirstName] = useState('')
  const [email, setEmail] = useState(initialEmail)
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errors, setErrors] = useState<FieldErrors>({})
  const [message, setMessage] = useState('')
  const pending = useRef(false)
  const form = useRef<HTMLFormElement>(null)
  const alert = useRef<HTMLDivElement>(null)
  const title = useRef<HTMLHeadingElement>(null)

  useEffect(() => { title.current?.focus() }, [])
  useEffect(() => {
    const invalidField = form.current?.querySelector<HTMLInputElement>('[aria-invalid="true"]')
    if (invalidField) invalidField.focus()
    else if (message) alert.current?.focus()
  }, [errors, message])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current) return
    pending.current = true
    setSubmitting(true)
    setErrors({})
    setMessage('')
    try {
      if (registering) {
        await postAuth('register', { first_name: firstName, email, password, password_confirmation: confirmation })
        onRegistered(email.trim().toLowerCase())
      } else {
        const result = await postAuth<UserResponse>('login', { email, password })
        onLogin(result.user)
      }
    } catch (error) {
      if (error instanceof ApiError) {
        setErrors(error.fields)
        setMessage(error.fields.non_field_errors?.join(' ') ?? error.message)
      } else setMessage('Não foi possível concluir. Tente novamente.')
    } finally {
      pending.current = false
      setSubmitting(false)
    }
  }

  return (
    <section className="auth-card" aria-labelledby="auth-title">
      <p className="eyebrow">UM TREINO DE CADA VEZ</p>
      <h1 id="auth-title" className="page-title" ref={title} tabIndex={-1}>{registering ? 'Crie sua conta' : 'Bom ter você aqui.'}</h1>
      <p className="intro">{registering ? 'Dê o primeiro passo para acompanhar sua evolução.' : 'Entre para acessar seu espaço de treinos.'}</p>
      {message && <div className="notice notice--error" role="alert" tabIndex={-1} ref={alert}>{message}</div>}

      <form ref={form} onSubmit={submit} method="post" noValidate aria-busy={submitting}>
        {registering && <div className="field">
          <label htmlFor="first_name">Como você quer ser chamado?</label>
          <input id="first_name" name="first_name" type="text" autoComplete="given-name" required maxLength={150}
            value={firstName} onChange={event => setFirstName(event.target.value)} disabled={submitting}
            aria-invalid={Boolean(errors.first_name)} aria-describedby={errors.first_name ? 'first-name-error first-name-hint' : 'first-name-hint'} />
          <p id="first-name-hint" className="field-hint">Até 150 caracteres. Pode ser seu nome ou apelido.</p>
          {errors.first_name && <p id="first-name-error" className="field-error">{errors.first_name.join(' ')}</p>}
        </div>}
        <div className="field">
          <label htmlFor="email">E-mail</label>
          <input id="email" name="email" type="email" inputMode="email" autoComplete="username" autoCapitalize="none" spellCheck={false} required maxLength={254}
            value={email} onChange={event => setEmail(event.target.value)} disabled={submitting}
            aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? 'email-error' : undefined} />
          {errors.email && <p id="email-error" className="field-error">{errors.email.join(' ')}</p>}
        </div>
        <div className="field">
          <label htmlFor="password">Senha</label>
          <input id="password" name="password" type="password" autoComplete={registering ? 'new-password' : 'current-password'} required maxLength={4096}
            value={password} onChange={event => setPassword(event.target.value)} disabled={submitting}
            aria-invalid={Boolean(errors.password)} aria-describedby={errors.password ? 'password-error' : registering ? 'password-hint' : undefined} />
          {registering && <p id="password-hint" className="field-hint">Use ao menos 8 caracteres. Evite senhas comuns, só números ou dados do seu e-mail.</p>}
          {errors.password && <p id="password-error" className="field-error">{errors.password.join(' ')}</p>}
        </div>
        {registering && <div className="field">
          <label htmlFor="password_confirmation">Confirme a senha</label>
          <input id="password_confirmation" name="password_confirmation" type="password" autoComplete="new-password" required maxLength={4096}
            value={confirmation} onChange={event => setConfirmation(event.target.value)} disabled={submitting}
            aria-invalid={Boolean(errors.password_confirmation)} aria-describedby={errors.password_confirmation ? 'confirmation-error' : undefined} />
          {errors.password_confirmation && <p id="confirmation-error" className="field-error">{errors.password_confirmation.join(' ')}</p>}
        </div>}
        <button className="button button--primary submit-button" type="submit" disabled={submitting}>
          {submitting ? (registering ? 'Criando conta…' : 'Entrando…') : (registering ? 'Criar conta' : 'Entrar')}
        </button>
      </form>
      {!registering && <p className="auth-switch"><a href={inviteToken ? inviteHref(inviteToken, 'esqueci-senha') : '#/esqueci-senha'}>Esqueci minha senha</a></p>}
      <p className="auth-switch">{registering ? 'Já tem uma conta?' : 'Ainda não tem uma conta?'}{' '}
        <a href={inviteToken ? inviteHref(inviteToken, switchMode) : `#/${switchMode}`} aria-disabled={submitting} onClick={event => { if (submitting) event.preventDefault() }}>
          {registering ? 'Entrar' : 'Criar conta'}
        </a>
      </p>
    </section>
  )
}
