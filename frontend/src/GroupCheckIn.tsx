import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import type { CheckInDraft } from './groupTypes'

type Props = {
  groupName: string
  onPublish: (draft: CheckInDraft) => Promise<unknown>
  onPublished: () => void
  onCancel: () => void
  describeError: (failure: unknown) => string
}

export default function GroupCheckIn({ groupName, onPublish, onPublished, onCancel, describeError }: Props) {
  const [photo, setPhoto] = useState<File | null>(null)
  const [photoUrl, setPhotoUrl] = useState<string | null>(null)
  const [photoReady, setPhotoReady] = useState(false)
  const [photoError, setPhotoError] = useState('')
  const [camera, setCamera] = useState(false)
  const [caption, setCaption] = useState('')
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
    if (pending.current || !photo || !photoReady) return
    pending.current = true
    setBusy(true)
    setSubmitError('')
    try {
      await onPublish({ photo, caption: caption.trim() })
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
          <div className={`checkin-photo${photoUrl ? ' checkin-photo--with-image' : ''}`}>
            {photoUrl && <img src={photoUrl} alt="Prévia da foto do check-in" onLoad={() => setPhotoReady(true)} onError={() => { setPhotoReady(false); setPhotoError('Não foi possível abrir esta foto. Escolha outra imagem.') }} />}
            <div className="checkin-photo-actions">
              <input ref={gallery} type="file" aria-label="Foto da galeria" accept="image/jpeg,image/png,image/webp" hidden onChange={choosePhoto} />
              <input ref={cameraInput} type="file" aria-label="Foto da câmera" accept="image/*" capture="environment" hidden onChange={choosePhoto} />
              <button type="button" className="button button--secondary" onClick={() => gallery.current?.click()}>{photo ? 'Trocar foto' : 'Escolher da galeria'}</button>
              {camera && <button type="button" className="button button--secondary" onClick={() => cameraInput.current?.click()}>Usar câmera</button>}
              {photo && <button type="button" className="group-text-button" onClick={() => { setPhoto(null); setPhotoError(''); setPhotoReady(false) }}>Remover foto</button>}
            </div>
          </div>
          {photoError && <p role="alert" className="field-error">{photoError}</p>}
          <div className="field checkin-caption"><label htmlFor="checkin-caption">Legenda <span>(opcional)</span></label>
            <textarea id="checkin-caption" rows={2} maxLength={500} value={caption} onChange={event => setCaption(event.target.value)} placeholder="Como foi o treino?" />
          </div>
        {submitError && <p role="alert" className="notice notice--error checkin-error">{submitError}</p>}
        <div className="checkin-footer">
          <button type="button" className="button button--secondary" onClick={onCancel}>Cancelar</button>
          <button type="submit" className="button button--primary" disabled={!photo || !photoReady}>{busy ? 'Publicando…' : 'Publicar check-in'}</button>
        </div>
      </fieldset>
    </form>
  </section>
}
