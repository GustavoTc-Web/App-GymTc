import { ConfirmationProvider } from './Confirmation'
import './confirmation.css'
import Icon from './Icon'
import { Fragment, useCallback, useEffect, useRef, useState } from 'react'
import AuthForm from './AuthForm'
import { AccountMenu, PasswordRecovery, Profile, Security } from './Account'
import ExerciseCatalog from './ExerciseCatalog'
import Training from './Training'
import Groups, { Invitation } from './Groups'
import { ApiError, getMe, isSessionExpired, postAuth } from './api'
import type { User } from './api'
import { inviteHref, readInviteHash } from './inviteLink'
import { About, Brand } from './Brand'
import './access.css'

type Page = 'sobre' | 'login' | 'cadastro' | 'meus-treinos' | 'exercicios' | 'grupos' | 'convite' | 'perfil' | 'seguranca' | 'esqueci-senha' | 'redefinir-senha'
type Notice = { kind: 'success' | 'warning'; text: string }

function currentPage(): Page {
  const invitation = readInviteHash(window.location.hash)
  if (invitation) return invitation.step ?? 'convite'
  if (window.location.hash === '#/cadastro') return 'cadastro'
  if (window.location.hash === '#/login') return 'login'
  if (window.location.hash === '#/exercicios') return 'exercicios'
  if (window.location.hash === '#/grupos') return 'grupos'
  if (window.location.hash === '#/sobre') return 'sobre'
  if (window.location.hash === '#/perfil') return 'perfil'
  if (window.location.hash === '#/seguranca') return 'seguranca'
  if (window.location.hash === '#/esqueci-senha') return 'esqueci-senha'
  if (window.location.hash.startsWith('#/redefinir-senha/')) return 'redefinir-senha'
  if (window.location.hash.startsWith('#/convite/')) return 'convite'
  return 'meus-treinos'
}

export default function App() {
  const [page, setPage] = useState<Page>(currentPage)
  const [recovery, setRecovery] = useState(() => window.location.hash.split('/').slice(2))
  const [inviteToken, setInviteToken] = useState(() => readInviteHash(window.location.hash)?.token ?? '')
  const [joinedGroup, setJoinedGroup] = useState<number | null>(null)
  const [user, setUser] = useState<User | null>(null)
  const [sessionStatus, setSessionStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [notice, setNotice] = useState<Notice | null>(null)
  const [initialEmail, setInitialEmail] = useState('')
  const [connectionError, setConnectionError] = useState('')
  const [slow, setSlow] = useState(false)
  const [sessionWarning, setSessionWarning] = useState('')
  const [loggingOut, setLoggingOut] = useState(false)
  const [logoutError, setLogoutError] = useState('')
  const sessionVersion = useRef(0)
  const logoutPending = useRef(false)
  const pageTitle = useRef<HTMLHeadingElement>(null)

  const navigate = useCallback((next: Page, token = inviteToken) => {
    const authStep = next === 'login' || next === 'cadastro' || next === 'esqueci-senha' ? next : undefined
    const keptToken = next === 'convite' || authStep ? token : ''
    window.history.replaceState(null, '', keptToken ? inviteHref(keptToken, authStep) : `#/${next}`)
    setInviteToken(keptToken)
    setPage(next)
  }, [inviteToken])

  const expireSession = useCallback(() => {
    sessionVersion.current += 1
    setUser(null)
    setJoinedGroup(null)
    setNotice({ kind: 'warning', text: 'Sua sessão expirou. Entre novamente para continuar.' })
  }, [])

  useEffect(() => {
    const update = () => {
      setRecovery(window.location.hash.split('/').slice(2))
      setInviteToken(readInviteHash(window.location.hash)?.token ?? '')
      if (currentPage() !== 'grupos') setJoinedGroup(null)
      setPage(currentPage()); setNotice(null)
    }
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])

  const checkSession = useCallback(async (initial = false) => {
    if (!initial && logoutPending.current) return
    const version = ++sessionVersion.current
    if (initial) { setSessionStatus('loading'); setSlow(false) }
    try {
      const result = await getMe()
      if (version !== sessionVersion.current) return
      setUser(result.user)
      setSessionWarning('')
      setSessionStatus('ready')
    } catch (error) {
      if (version !== sessionVersion.current) return
      if (isSessionExpired(error)) {
        setUser(null)
        setJoinedGroup(null)
        setSessionWarning('')
        setSessionStatus('ready')
        if (!initial) setNotice({ kind: 'warning', text: 'Sua sessão expirou. Entre novamente para continuar.' })
      } else {
        const reason = !navigator.onLine ? 'Sem conexão. Reconecte seu dispositivo e tente novamente.'
          : error instanceof ApiError && error.status >= 500 ? 'O servidor está indisponível ou iniciando. Tente novamente em instantes.'
          : 'O servidor não respondeu. Verifique a conexão e tente novamente.'
        if (initial) { setConnectionError(reason); setSessionStatus('error') }
        else setSessionWarning(reason)
      }
    }
  }, [])

  useEffect(() => {
    void checkSession(true)
    return () => { sessionVersion.current += 1 }
  }, [checkSession])

  useEffect(() => {
    if (sessionStatus !== 'loading') return
    const timer = window.setTimeout(() => setSlow(true), 4000)
    return () => window.clearTimeout(timer)
  }, [sessionStatus])

  useEffect(() => {
    if (sessionStatus !== 'ready') return
    if (user && (page === 'login' || page === 'cadastro')) navigate(inviteToken ? 'convite' : 'meus-treinos')
    else if (!user && ['meus-treinos', 'exercicios', 'grupos', 'perfil', 'seguranca', 'sobre'].includes(page)) navigate('login')
  }, [user, page, sessionStatus, navigate, inviteToken])

  useEffect(() => {
    const labels: Record<Page, string> = { sobre: 'Sobre o Iron Book', login: 'Entrar', cadastro: 'Criar conta', 'meus-treinos': 'Meus treinos', exercicios: 'Exercícios', grupos: 'Grupos', convite: 'Convite', perfil: 'Meu perfil', seguranca: 'Segurança', 'esqueci-senha': 'Esqueci minha senha', 'redefinir-senha': 'Redefinir senha' }
    document.title = `Iron Book · ${labels[page]}`
    // Mantém o destino acessível após a navegação; o CSS distingue título de controle.
    if (user && page === 'meus-treinos') pageTitle.current?.focus()
  }, [user?.id, page])

  useEffect(() => {
    if (!user || loggingOut) return
    const verify = () => { if (document.visibilityState === 'visible') void checkSession() }
    const interval = window.setInterval(verify, 60000)
    window.addEventListener('focus', verify)
    window.addEventListener('pageshow', verify)
    document.addEventListener('visibilitychange', verify)
    return () => {
      window.clearInterval(interval)
      window.removeEventListener('focus', verify)
      window.removeEventListener('pageshow', verify)
      document.removeEventListener('visibilitychange', verify)
    }
  }, [user?.id, loggingOut, checkSession])

  function onLogin(authenticatedUser: User) {
    sessionVersion.current += 1
    setUser(authenticatedUser)
    setSessionStatus('ready')
    setSessionWarning('')
    setLogoutError('')
    setNotice(null)
    navigate(inviteToken ? 'convite' : 'meus-treinos')
  }

  async function signOut() {
    if (logoutPending.current) return
    logoutPending.current = true
    sessionVersion.current += 1
    setLoggingOut(true)
    setLogoutError('')
    try {
      await postAuth('logout')
      sessionVersion.current += 1
      setUser(null)
      setJoinedGroup(null)
      setNotice({ kind: 'success', text: 'Você saiu da sua conta.' })
      navigate('login', '')
    } catch (error) {
      if (isSessionExpired(error)) {
        setUser(null)
        setNotice({ kind: 'warning', text: 'Sua sessão expirou. Entre novamente para continuar.' })
        navigate('login', '')
      } else setLogoutError(error instanceof ApiError ? error.message : 'Não foi possível sair. Tente novamente.')
    } finally {
      logoutPending.current = false
      setLoggingOut(false)
    }
  }

  if (sessionStatus !== 'ready') return <main className="startup">
    <Brand />
    {sessionStatus === 'loading' ? <div role="status">
      <div className="connection-line" />
      <p>{slow ? 'O servidor pode estar iniciando. Aguarde um instante…' : 'Conectando ao Iron Book…'}</p>
    </div> : <>
      <p role="alert">{connectionError}</p>
      <button type="button" className="button button--primary" onClick={() => void checkSession(true)}>Tentar novamente</button>
    </>}
  </main>

  return (
    <div className={user ? 'app app--signed-in' : 'app access' + (page === 'cadastro' ? ' access--register' : '')}>
      <ConfirmationProvider key={user?.id}>
        <header className="site-header">
          <a className="brand-link" href={user ? '#/meus-treinos' : '#/login'}>
            <Brand />
          </a>
          {user && <AccountMenu key={user.id} user={user} busy={loggingOut} onLogout={() => void signOut()} />}
        </header>

        {user && <nav className="area-nav" aria-label="Área autenticada">
          <a href="#/meus-treinos" aria-current={page === 'meus-treinos' ? 'page' : undefined}><Icon name="dumbbell" />Meus treinos</a>
          <a href="#/exercicios" aria-current={page === 'exercicios' ? 'page' : undefined}><Icon name="layers" />Exercícios</a>
          <a href="#/grupos" aria-current={page === 'grupos' ? 'page' : undefined}><Icon name="people" />Grupos</a>
        </nav>}

        <main id="main-content">
          {notice && <div className={`notice notice--${notice.kind}`} role="status">{notice.text}</div>}
          {(page === 'esqueci-senha' || page === 'redefinir-senha') && <PasswordRecovery uid={page === 'redefinir-senha' ? recovery[0] : undefined} token={page === 'redefinir-senha' ? recovery[1] : undefined} loginHref={inviteToken ? inviteHref(inviteToken, 'login') : undefined} onReset={text => {
            sessionVersion.current += 1; setUser(null); setNotice({ kind: 'success', text }); navigate('login')
          }} />}
          {user ? <Fragment key={user.id}>
            {sessionWarning && <div className="notice notice--warning" role="status">{sessionWarning}{' '}<button type="button" className="text-button" onClick={() => void checkSession()}>Tentar novamente</button></div>}
            {logoutError && <p className="notice notice--error" role="alert">{logoutError}</p>}
            {page === 'exercicios' && <ExerciseCatalog onSessionExpired={expireSession} />}
            {page === 'sobre' && <About />}
            {page === 'perfil' && <Profile user={user} onSessionExpired={expireSession} onSaved={updatedUser => { sessionVersion.current += 1; setUser(current => current?.id === updatedUser.id ? updatedUser : current) }} />}
            {page === 'seguranca' && <Security onSessionExpired={expireSession} />}
            {page === 'grupos' && <Groups onSessionExpired={expireSession} initialId={joinedGroup} onInvite={token => {
              setNotice(null); setJoinedGroup(null); navigate('convite', token)
            }} />}
            {page === 'convite' && <Invitation key={inviteToken} token={inviteToken} onSessionExpired={expireSession} onJoined={(group, alreadyMember) => {
              setJoinedGroup(group.id)
              setNotice({ kind: 'success', text: alreadyMember ? 'Você já participa deste grupo.' : 'Você entrou no grupo. Seus treinos continuam privados.' })
              navigate('grupos')
            }} onCancel={() => { setJoinedGroup(null); navigate('grupos') }} />}
            <section className="workouts" aria-labelledby="workouts-title" hidden={page !== 'meus-treinos'}>
              <div className="training-heading">
                <p className="greeting">{user.first_name.trim() ? <>Olá, <span>{user.first_name.trim()}</span>!</> : 'Olá!'}</p>
                <h1 id="workouts-title" className="page-title" ref={pageTitle} tabIndex={-1}>Meus treinos</h1>
              </div>
              <Training accountId={user.id} disabled={loggingOut} onSessionExpired={expireSession} />
            </section>
          </Fragment> : page !== 'esqueci-senha' && page !== 'redefinir-senha' && <>
          {inviteToken && <p className="notice notice--warning">Entre ou crie uma conta para consultar o convite. Você só entrará no grupo após confirmar.</p>}
          <AuthForm key={page} mode={page === 'cadastro' ? 'cadastro' : 'login'} initialEmail={initialEmail} inviteToken={inviteToken} onLogin={onLogin}
            onRegistered={email => {
              setInitialEmail(email)
              setNotice({ kind: 'success', text: 'Conta criada com sucesso. Entre com seu e-mail e senha.' })
              navigate('login')
            }} /></>}
        </main>

        <footer>Iron Book{user && <> <span aria-hidden="true">·</span> Sua evolução, um treino de cada vez.</>}</footer>
      </ConfirmationProvider>
    </div>
  )
}
