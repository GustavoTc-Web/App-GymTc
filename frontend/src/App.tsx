import { useCallback, useEffect, useRef, useState } from 'react'
import AuthForm from './AuthForm'
import NameEditor from './NameEditor'
import ExerciseCatalog from './ExerciseCatalog'
import Training from './Training'
import { ApiError, getMe, isSessionExpired, postAuth } from './api'
import type { User } from './api'

type Page = 'login' | 'cadastro' | 'meus-treinos' | 'exercicios'
type Notice = { kind: 'success' | 'warning'; text: string }

function currentPage(): Page {
  if (window.location.hash === '#/cadastro') return 'cadastro'
  if (window.location.hash === '#/login') return 'login'
  if (window.location.hash === '#/exercicios') return 'exercicios'
  return 'meus-treinos'
}

export default function App() {
  const [page, setPage] = useState<Page>(currentPage)
  const [user, setUser] = useState<User | null>(null)
  const [sessionStatus, setSessionStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [notice, setNotice] = useState<Notice | null>(null)
  const [initialEmail, setInitialEmail] = useState('')
  const [sessionWarning, setSessionWarning] = useState('')
  const [loggingOut, setLoggingOut] = useState(false)
  const [logoutError, setLogoutError] = useState('')
  const sessionVersion = useRef(0)
  const logoutPending = useRef(false)
  const pageTitle = useRef<HTMLHeadingElement>(null)

  const navigate = useCallback((next: Page) => {
    window.history.replaceState(null, '', `#/${next}`)
    setPage(next)
  }, [])

  const expireSession = useCallback(() => {
    sessionVersion.current += 1
    setUser(null)
    setNotice({ kind: 'warning', text: 'Sua sessão expirou. Entre novamente para continuar.' })
  }, [])

  useEffect(() => {
    const update = () => { setPage(currentPage()); setNotice(null) }
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])

  const checkSession = useCallback(async (initial = false) => {
    if (!initial && logoutPending.current) return
    const version = ++sessionVersion.current
    if (initial) setSessionStatus('loading')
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
        setSessionWarning('')
        setSessionStatus('ready')
        if (!initial) setNotice({ kind: 'warning', text: 'Sua sessão expirou. Entre novamente para continuar.' })
      } else if (initial) setSessionStatus('error')
      else setSessionWarning('Não foi possível confirmar sua sessão. Verifique a conexão.')
    }
  }, [])

  useEffect(() => {
    void checkSession(true)
    return () => { sessionVersion.current += 1 }
  }, [checkSession])

  useEffect(() => {
    if (sessionStatus !== 'ready') return
    if (user && (page === 'login' || page === 'cadastro')) navigate('meus-treinos')
    else if (!user && (page === 'meus-treinos' || page === 'exercicios')) navigate('login')
  }, [user, page, sessionStatus, navigate])

  useEffect(() => {
    document.title = `GymTC · ${user ? (page === 'exercicios' ? 'Exercícios' : 'Meus treinos') : page === 'cadastro' ? 'Criar conta' : 'Entrar'}`
    // Mantém o destino acessível após a navegação; o CSS distingue título de controle.
    if (user && page !== 'exercicios') pageTitle.current?.focus()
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
    navigate('meus-treinos')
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
      setNotice({ kind: 'success', text: 'Você saiu da sua conta.' })
      navigate('login')
    } catch (error) {
      if (isSessionExpired(error)) {
        setUser(null)
        setNotice({ kind: 'warning', text: 'Sua sessão expirou. Entre novamente para continuar.' })
        navigate('login')
      } else setLogoutError(error instanceof ApiError ? error.message : 'Não foi possível sair. Tente novamente.')
    } finally {
      logoutPending.current = false
      setLoggingOut(false)
    }
  }

  return (
    <div className={`app ${user ? 'app--signed-in' : ''}`}>
      <header className="site-header">
        <a className="brand" href={user ? '#/meus-treinos' : '#/login'} aria-label="GymTC, início">
          <span className="brand-mark" aria-hidden="true">G</span><span>Gym<span className="brand-accent">TC</span></span>
        </a>
        {user && <button type="button" className="button button--secondary" onClick={signOut} disabled={loggingOut}>{loggingOut ? 'Saindo…' : 'Sair'}</button>}
      </header>

      {user && sessionStatus === 'ready' && <nav className="area-nav" aria-label="Área autenticada">
        <a href="#/meus-treinos" aria-current={page === 'meus-treinos' ? 'page' : undefined}>Meus treinos</a>
        <a href="#/exercicios" aria-current={page === 'exercicios' ? 'page' : undefined}>Exercícios</a>
      </nav>}

      <main id="main-content">
        {sessionStatus === 'loading' && <section className="status-card" role="status"><h1>Um instante…</h1><p>Preparando seu espaço.</p></section>}
        {sessionStatus === 'error' && <section className="status-card">
          <h1>Não foi possível conectar</h1><p className="notice notice--error" role="alert">Não conseguimos verificar sua sessão. Confira a conexão e tente novamente.</p>
          <button type="button" className="button button--primary" onClick={() => void checkSession(true)}>Tentar novamente</button>
        </section>}

        {sessionStatus === 'ready' && <>
          {notice && <div className={`notice notice--${notice.kind}`} role="status">{notice.text}</div>}
          {user ? <>
            {sessionWarning && <p className="notice notice--warning" role="status">{sessionWarning}</p>}
            {logoutError && <p className="notice notice--error" role="alert">{logoutError}</p>}
            {page === 'exercicios' && <ExerciseCatalog onSessionExpired={expireSession} />}
            <section className="workouts" aria-labelledby="workouts-title" hidden={page === 'exercicios'}>
            <p className="eyebrow">SEU ESPAÇO</p>
            <p className="greeting">{user.first_name.trim() ? <>Olá, <span>{user.first_name.trim()}</span>!</> : 'Olá!'}</p>
            <h1 id="workouts-title" className="page-title" ref={pageTitle} tabIndex={-1}>Meus treinos</h1>
            <NameEditor user={user} disabled={loggingOut} onSaved={updatedUser => {
              sessionVersion.current += 1
              setUser(current => current?.id === updatedUser.id ? updatedUser : current)
            }} onSessionExpired={expireSession} />
            <Training disabled={loggingOut} onSessionExpired={expireSession} />
          </section>
          </> : <AuthForm key={page} mode={page === 'cadastro' ? 'cadastro' : 'login'} initialEmail={initialEmail} onLogin={onLogin}
            onRegistered={email => {
              setInitialEmail(email)
              setNotice({ kind: 'success', text: 'Conta criada com sucesso. Entre com seu e-mail e senha.' })
              navigate('login')
            }} />}
        </>}
      </main>

      <footer>GymTC <span aria-hidden="true">·</span> Sua evolução, um treino de cada vez.</footer>
    </div>
  )
}
