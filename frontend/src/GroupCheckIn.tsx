import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import type { PageResult, SessionSummary } from './api'
import type { CheckInDraft } from './groupTypes'

type Props = {
  groupName: string
  acceptsPhoto: boolean
  sessions: (signal: AbortSignal, page: number) => Promise<PageResult<SessionSummary>>
  onPublish: (draft: CheckInDraft) => Promise<unknown>
  onPublished: () => void
  onCancel: () => void
  describeError: (failure: unknown) => string
}

function sessionLabel(session: SessionSummary) {
  return new Date(session.ended_at ?? session.started_at).toLocaleString('pt-BR', { dateStyle: 'medium', timeStyle: 'short' })
}

export default function GroupCheckIn({ groupName, acceptsPhoto, sessions, onPublish, onPublished, onCancel, describeError }: Props) {
  const [photo, setPhoto] = useState<File | null>(null)
  const [photoUrl, setPhotoUrl] = useState<string | null>(null)
  const [photoReady, setPhotoReady] = useState(false)
  const [photoError, setPhotoError] = useState('')
  const [camera, setCamera] = useState(false)
  const [caption, setCaption] = useState('')
  const [linked, setLinked] = useState<SessionSummary | null>(null)
  const [picking, setPicking] = useState(false)
  const [page, setPage] = useState(1)
  const [choices, setChoices] = useState<PageResult<SessionSummary> | null>(null)
  const [choiceError, setChoiceError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [busy, setBusy] = useState(false)
  const [submitError, setSubmitError] = useState('')
  const title = useRef<HTMLHeadingElement>(null)
  const gallery = useRef<HTMLInputElement>(null)
  const cameraInput = useRef<HTMLInputElement>(null)
  const pending = useRef(false)
  const mounted = useRef(false)

  useEffect(() => {
    mounted.current = true
    title.current?.focus()
    const mobileCameraPicker = 'capture' in document.createElement('input') || /Android|iPhone|iPad/i.test(navigator.userAgent)
    setCamera(navigator.maxTouchPoints > 0 && mobileCameraPicker)
    return () => { mounted.current = false }
  }, [])
  useEffect(() => {
    if (!photo) { setPhotoUrl(null); return }
    const url = URL.createObjectURL(photo)
    setPhotoUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [photo])
  useEffect(() => {
    if (!picking) return
    const controller = new AbortController()
    setChoices(null)
    setChoiceError('')
    void sessions(controller.signal, page).then(result => {
      if (!controller.signal.aborted) setChoices(result)
    }).catch(failure => {
      if (!controller.signal.aborted) setChoiceError(describeError(failure))
    })
    return () => controller.abort()
  }, [sessions, page, picking, attempt, describeError])

  function choosePhoto(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    if (file.type && !['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      setPhotoError('Escolha uma foto JPEG, PNG ou WebP.')
      return
    }
    if (!file.size || file.size > 5 * 1024 * 1024) {
      setPhotoError('Escolha uma foto de até 5 MB.')
      return
    }
    setPhotoError('')
    setPhotoReady(false)
    setPhoto(file)
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current || (!linked && !photo) || (photo && !photoReady)) return
    pending.current = true
    setBusy(true)
    setSubmitError('')
    try {
      await onPublish({ photo, caption: caption.trim(), sessionId: linked?.id ?? null })
      if (mounted.current) onPublished()
    } catch (failure) {
      if (mounted.current) setSubmitError(describeError(failure))
    } finally {
      pending.current = false
      if (mounted.current) setBusy(false)
    }
  }

  return <section className="group-checkin" aria-labelledby="checkin-title">
    <header><h2 id="checkin-title" ref={title} tabIndex={-1} className="page-title">Fazer check-in</h2>
      <p>Publicando em <strong>{groupName}</strong></p>
    </header>
    <form onSubmit={submit} aria-busy={busy}>
      <fieldset className="form-fields" disabled={busy}>
        <legend className="sr-only">Conteúdo da publicação</legend>
        {acceptsPhoto ? <>
          <div className={`checkin-photo${photoUrl ? ' checkin-photo--with-image' : ''}`}>
            {photoUrl && <img src={photoUrl} alt="Prévia da foto do check-in" onLoad={() => setPhotoReady(true)} onError={() => { setPhotoReady(false); setPhotoError('Não foi possível abrir esta foto. Escolha outra imagem.') }} />}
            <div className="checkin-photo-actions">
              <input ref={gallery} type="file" aria-label="Foto da galeria" accept="image/jpeg,image/png,image/webp" hidden onChange={choosePhoto} />
              <input ref={cameraInput} type="file" aria-label="Foto da câmera" accept="image/*" capture="environment" hidden onChange={choosePhoto} />
              <button type="button" className="button button--secondary" onClick={() => gallery.current?.click()}>{photo ? 'Trocar foto' : 'Escolher foto'}</button>
              {camera && <button type="button" className="button button--secondary" onClick={() => cameraInput.current?.click()}>Usar câmera</button>}
              {photo && <button type="button" className="group-text-button" onClick={() => { setPhoto(null); setPhotoError(''); setPhotoReady(false) }}>Remover foto</button>}
            </div>
          </div>
          {photoError && <p role="alert" className="field-error">{photoError}</p>}
          <div className="field checkin-caption"><label htmlFor="checkin-caption">Legenda <span>(opcional)</span></label>
            <textarea id="checkin-caption" rows={2} maxLength={500} value={caption} onChange={event => setCaption(event.target.value)} placeholder="Como foi o treino?" />
          </div>
        </> : <p className="secondary checkin-availability">Compartilhe um treino concluído. Foto e legenda aguardam integração.</p>}
        <div className="checkin-session-choice">
          {linked && <div className="checkin-linked"><strong>{linked.workout_name}</strong><span>{sessionLabel(linked)}</span></div>}
          <div className="checkin-photo-actions">
            <button type="button" className="button button--secondary" aria-expanded={picking} onClick={() => setPicking(current => !current)}>{picking ? 'Fechar seleção' : linked ? 'Trocar treino' : 'Vincular treino'}</button>
            {linked && <button type="button" className="group-text-button" onClick={() => setLinked(null)}>Desvincular</button>}
          </div>
          {picking && <div className="checkin-session-picker">
            {!choices && !choiceError && <p role="status">Carregando treinos concluídos…</p>}
            {choiceError && <><p className="field-error" role="alert">{choiceError}</p><button type="button" className="group-text-button" onClick={() => setAttempt(current => current + 1)}>Tentar novamente</button></>}
            {choices && (choices.results.length === 0 ? <p className="secondary">Você ainda não tem treinos concluídos.</p> : <>
              <ul>{choices.results.filter(item => item.status === 'completed').map(session => <li key={session.id}>
                <button type="button" className="checkin-session-option" onClick={() => { setLinked(session); setPicking(false) }}><strong>{session.workout_name}</strong><span>{sessionLabel(session)}</span></button>
              </li>)}</ul>
              {(choices.previous || choices.next) && <div className="checkin-photo-actions">
                <button type="button" className="group-text-button" disabled={!choices.previous} onClick={() => setPage(current => current - 1)}>Anterior</button>
                <button type="button" className="group-text-button" disabled={!choices.next} onClick={() => setPage(current => current + 1)}>Próxima</button>
              </div>}
            </>)}
          </div>}
        </div>
        {linked && <p className="field-hint">O grupo verá apenas que o treino foi concluído.</p>}
        {submitError && <p role="alert" className="notice notice--error checkin-error">{submitError}</p>}
        <div className="checkin-footer">
          <button type="button" className="button button--secondary" onClick={onCancel}>Cancelar</button>
          <button type="submit" className="button button--primary" disabled={(!linked && !photo) || (!!photo && !photoReady)}>{busy ? 'Publicando…' : 'Publicar check-in'}</button>
        </div>
      </fieldset>
    </form>
  </section>
}
