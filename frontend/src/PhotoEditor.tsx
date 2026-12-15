import Icon from './Icon'
import { useEffect, useId, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'
import { createPortal } from 'react-dom'
import { ApiError, isSessionExpired } from './api'
import { centerCrop, moveCrop, preparePhotoPreview, zoomCrop } from './photoCrop'
import type { PhotoCrop, PhotoPreview } from './photoCrop'

type Props = {
  file: File; savedPhoto: boolean; trigger: HTMLElement
  onSave: (file: File, crop: PhotoCrop) => Promise<void>
  onCancel: () => void; onSessionExpired: () => void
}

export default function PhotoEditor(props: Props) {
  return createPortal(<Editor {...props} />, document.body)
}

function Editor({ file, savedPhoto, trigger, onSave, onCancel, onSessionExpired }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [preview, setPreview] = useState<PhotoPreview | null>(null)
  const [crop, setCrop] = useState<PhotoCrop>({ x: 0, y: 0, size: 1 })
  const [zoom, setZoom] = useState(1)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [preparing, setPreparing] = useState(true)
  const [attempt, setAttempt] = useState(0)
  const pending = useRef(false)
  const alive = useRef(true)
  const drag = useRef<{ id: number; x: number; y: number; crop: PhotoCrop; scale: number } | null>(null)
  const titleId = useId(), hintId = useId()

  useEffect(() => {
    alive.current = true
    const element = dialog.current!
    element.showModal()
    element.querySelector('h2')?.focus()
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      alive.current = false
      element.close()
      document.body.style.overflow = overflow
      if (trigger.isConnected) trigger.focus()
    }
  }, [trigger])

  useEffect(() => {
    let active = true, url = ''
    setPreparing(true); setError('')
    void preparePhotoPreview(file).then(result => {
      url = result.url
      if (!active) { URL.revokeObjectURL(url); return }
      setPreview(result); setCrop(centerCrop(result)); setZoom(1)
    }).catch(() => {
      if (active) setError('Não foi possível abrir a imagem. Use JPEG, PNG ou WebP, sem animação, de até 3 MB e 4096 × 4096 pixels.')
    }).finally(() => { if (active) setPreparing(false) })
    return () => { active = false; if (url) URL.revokeObjectURL(url) }
  }, [file, attempt])

  function move(dx: number, dy: number) {
    if (preview && !pending.current) setCrop(current => moveCrop(preview, current, dx, dy))
  }
  function changeZoom(value: number) {
    if (!preview || pending.current) return
    const next = Math.max(1, Math.min(4, Math.round(value * 10) / 10))
    setZoom(next); setCrop(current => zoomCrop(preview, current, next))
  }
  function center() { if (preview && !pending.current) setCrop(current => centerCrop(preview, current.size)) }
  function positionKey(event: KeyboardEvent<HTMLDivElement>) {
    const step = Math.max(1, Math.round(crop.size / (event.shiftKey ? 10 : 50)))
    const moves: Record<string, [number, number]> = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }
    if (moves[event.key]) { event.preventDefault(); move(...moves[event.key]) }
    else if (event.key === '+' || event.key === '=') { event.preventDefault(); changeZoom(zoom + 0.1) }
    else if (event.key === '-') { event.preventDefault(); changeZoom(zoom - 0.1) }
    else if (event.key === 'Home') { event.preventDefault(); center() }
  }
  function startDrag(event: PointerEvent<HTMLDivElement>) {
    if (!preview || pending.current || (event.pointerType === 'mouse' && event.button !== 0) || drag.current) return
    const side = event.currentTarget.getBoundingClientRect().width
    drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY, crop, scale: crop.size / side }
    event.currentTarget.focus(); event.currentTarget.setPointerCapture(event.pointerId)
  }
  function dragging(event: PointerEvent<HTMLDivElement>) {
    const start = drag.current
    if (!start || !preview || start.id !== event.pointerId || pending.current) return
    // Arrastar a foto para a direita desloca o recorte para a esquerda na origem.
    setCrop(moveCrop(preview, start.crop, (start.x - event.clientX) * start.scale, (start.y - event.clientY) * start.scale))
  }
  function endDrag(event: PointerEvent<HTMLDivElement>) { if (drag.current?.id === event.pointerId) drag.current = null }
  async function save() {
    if (!preview || pending.current) return
    pending.current = true; setBusy(true); setError('')
    try { await onSave(file, crop) }
    catch (failure) {
      if (alive.current) {
        if (isSessionExpired(failure)) onSessionExpired()
        else setError(failure instanceof ApiError ? Object.values(failure.fields).flat().join(' ') || failure.message : 'Não foi possível salvar a foto. Seu ajuste foi mantido; tente novamente.')
      }
    } finally { pending.current = false; if (alive.current) setBusy(false) }
  }
  function close() { if (!pending.current) onCancel() }

  return <dialog ref={dialog} className="photo-editor" aria-labelledby={titleId}
    onCancel={event => { event.preventDefault(); close() }}>
    <h2 id={titleId} tabIndex={-1}>Enquadrar foto</h2>
    {savedPhoto && <p className="field-hint">Esta é a foto já salva. Áreas descartadas e qualidade perdida não podem ser recuperadas; para isso, selecione o arquivo original novamente.</p>}
    {preparing && <p role="status">Preparando foto…</p>}
    {preview && <>
      <div className="photo-crop-viewport" tabIndex={0} role="group" aria-label="Posicionar foto" aria-describedby={hintId}
        aria-disabled={busy} onKeyDown={positionKey} onPointerDown={startDrag} onPointerMove={dragging}
        onPointerUp={endDrag} onPointerCancel={endDrag} onLostPointerCapture={endDrag}>
        <img src={preview.url} alt="Prévia do enquadramento da sua foto" draggable={false} style={{
          width: `${preview.width / crop.size * 100}%`, height: `${preview.height / crop.size * 100}%`,
          left: `${-crop.x / crop.size * 100}%`, top: `${-crop.y / crop.size * 100}%`,
        }} />
      </div>
      <p id={hintId} className="field-hint">Arraste para posicionar. No teclado: setas movem, + e − ajustam o zoom e Home centraliza.</p>
      <fieldset disabled={busy} className="photo-crop-controls"><legend className="sr-only">Ajustes do enquadramento</legend>
        <label htmlFor={`${titleId}-zoom`}>Zoom: {zoom.toFixed(1)}×</label>
        <input id={`${titleId}-zoom`} type="range" min={1} max={4} step={0.1} value={zoom} onChange={event => changeZoom(Number(event.target.value))} />
        <div className="photo-position-controls" role="group" aria-label="Mover área do recorte">
          <button type="button" className="button button--secondary" onClick={() => move(-Math.max(1, Math.round(crop.size / 20)), 0)} aria-label="Mover recorte para a esquerda"><Icon name="left" /></button>
          <button type="button" className="button button--secondary" onClick={() => move(0, -Math.max(1, Math.round(crop.size / 20)))} aria-label="Mover recorte para cima"><Icon name="up" /></button>
          <button type="button" className="button button--secondary" onClick={() => move(0, Math.max(1, Math.round(crop.size / 20)))} aria-label="Mover recorte para baixo"><Icon name="lower" /></button>
          <button type="button" className="button button--secondary" onClick={() => move(Math.max(1, Math.round(crop.size / 20)), 0)} aria-label="Mover recorte para a direita"><Icon name="right" /></button>
          <button type="button" className="button button--secondary" onClick={center}>Centralizar</button>
        </div>
      </fieldset>
    </>}
    {error && <p className="notice notice--error" role="alert">{error}</p>}
    {!preparing && !preview && <button type="button" className="button button--secondary" onClick={() => setAttempt(value => value + 1)}>Tentar abrir novamente</button>}
    <div className="account-actions photo-editor-actions" aria-busy={busy}>
      <button type="button" className="button button--primary" disabled={!preview || busy || preparing} onClick={() => void save()}>{busy ? 'Salvando foto…' : 'Salvar foto'}</button>
      <button type="button" className="button button--secondary" disabled={busy} onClick={close}>Cancelar</button>
    </div>
  </dialog>
}
