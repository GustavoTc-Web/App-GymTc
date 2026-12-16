import { createContext, useContext, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import Icon from './Icon'
import { ApiError } from './api'

type Confirmation = {
  title: string
  description: string
  cancel: string
  accept: string
  destructive?: boolean
  run: () => void | Promise<void>
}

const ConfirmContext = createContext<(options: Confirmation) => void>(() => {})
export const useConfirm = () => useContext(ConfirmContext)

export function ConfirmationProvider({ children }: { children: ReactNode }) {
  const [request, setRequest] = useState<Confirmation | null>(null)
  return <ConfirmContext.Provider value={setRequest}>
    {children}
    {request && <ConfirmationDialog request={request} dismiss={() => setRequest(null)} />}
  </ConfirmContext.Provider>
}

function ConfirmationDialog({ request, dismiss }: { request: Confirmation; dismiss: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const running = useRef(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const element = dialog.current!
    const trigger = document.activeElement
    element.showModal()
    const leave = () => { if (!running.current) dismiss() }
    window.addEventListener('hashchange', leave)
    return () => {
      window.removeEventListener('hashchange', leave)
      element.close()
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus({ preventScroll: true })
    }
  }, [])

  async function submit() {
    if (running.current) return
    running.current = true
    setBusy(true)
    setError('')
    try {
      await request.run()
      dismiss()
    } catch (failure) {
      setError(failure instanceof ApiError ? failure.message : 'Não foi possível concluir. Tente novamente.')
      running.current = false
      setBusy(false)
    }
  }

  return <dialog className="confirmation" ref={dialog} aria-labelledby="confirm-title" aria-describedby="confirm-description"
    onCancel={event => { event.preventDefault(); if (!running.current) dismiss() }}>
    <div className={request.destructive ? 'confirm-icon danger' : 'confirm-icon'}>
      <Icon name={request.destructive ? 'warning' : 'check'} size={24} />
    </div>
    <h2 id="confirm-title">{request.title}</h2>
    <p id="confirm-description">{request.description}</p>
    {error && <p className="notice notice--error" role="alert">{error}</p>}
    <div className="confirm-actions">
      <button className="button button--secondary" type="button" autoFocus disabled={busy} onClick={dismiss}>{request.cancel}</button>
      <button className={'button ' + (request.destructive ? 'confirm-destructive' : 'button--primary')}
        type="button" disabled={busy} onClick={submit}>{busy ? 'Aguarde…' : request.accept}</button>
    </div>
  </dialog>
}
