import { createContext, useContext, useEffect, useId, useRef, useState } from 'react'
import type { KeyboardEvent, ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { getExerciseDemonstration, isSessionExpired } from './api'
import type { Demonstration, DemonstrationExercise } from './api'

type Selection = { exercise: DemonstrationExercise; trigger: HTMLElement; onSessionExpired: () => void }
const DemonstrationContext = createContext<(selection: Selection) => void>(() => {})

// One player for the whole app, outside forms and hidden navigation panels.
export function DemonstrationProvider({ children }: { children: ReactNode }) {
  const [selection, setSelection] = useState<Selection | null>(null)
  return <DemonstrationContext.Provider value={setSelection}>
    {children}
    {selection && createPortal(<DemonstrationModal key={selection.exercise.id} selection={selection} onDismiss={() => setSelection(null)} />, document.body)}
  </DemonstrationContext.Provider>
}

export function DemonstrationButton({ exercise, onSessionExpired }: {
  exercise: DemonstrationExercise | null; onSessionExpired: () => void
}) {
  const open = useContext(DemonstrationContext)
  const unavailableId = useId()
  const available = Boolean(exercise?.has_demonstration)
  return <span className="demonstration-action">
    <button type="button" className="button button--secondary demonstration-button" disabled={!available}
      aria-haspopup="dialog" aria-label={exercise ? `Ver execução de ${exercise.name}` : 'Ver execução deste exercício'}
      aria-describedby={!available ? unavailableId : undefined}
      onClick={event => {
        event.preventDefault()
        event.stopPropagation()
        if (exercise?.has_demonstration) open({ exercise, trigger: event.currentTarget, onSessionExpired })
      }}>Ver execução</button>
    {!available && <span id={unavailableId} className="demonstration-unavailable">Demonstração ainda não cadastrada</span>}
  </span>
}

function DemonstrationModal({ selection, onDismiss }: { selection: Selection; onDismiss: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const video = useRef<HTMLVideoElement>(null)
  const titleId = useId()
  const [media, setMedia] = useState<Demonstration | null>(null)
  const [error, setError] = useState('')
  const [failed, setFailed] = useState(false)
  const [playingGif, setPlayingGif] = useState(false)
  const { exercise, trigger, onSessionExpired } = selection

  useEffect(() => {
    const element = dialog.current!
    element.showModal()
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      // Removing the player/image also tears down playback and network activity.
      element.querySelector('video')?.pause()
      element.close()
      document.body.style.overflow = previousOverflow
      if (trigger.isConnected) trigger.focus()
    }
  }, [trigger])

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    void getExerciseDemonstration(exercise.id, controller.signal).then(result => {
      if (active) setMedia(result)
    }).catch(failure => {
      if (!active) return
      if (isSessionExpired(failure)) { onDismiss(); onSessionExpired() }
      else setError('Não foi possível carregar a demonstração. Feche esta janela para continuar; você pode tentar novamente depois.')
    })
    return () => { active = false; controller.abort() }
  }, [exercise.id, onSessionExpired])

  function close() {
    video.current?.pause()
    onDismiss()
  }

  function keepFocus(event: KeyboardEvent<HTMLDialogElement>) {
    if (event.key !== 'Tab') return
    const controls = Array.from(event.currentTarget.querySelectorAll<HTMLElement>(
      'button:enabled, a[href], video[controls], [tabindex="0"]',
    )).filter(element => element.getClientRects().length > 0)
    const first = controls[0]
    const last = controls[controls.length - 1]
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus() }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus() }
  }

  return <dialog ref={dialog} className="demonstration-modal" aria-labelledby={titleId}
    onKeyDown={keepFocus}
    onCancel={event => { event.preventDefault(); close() }}>
    <div className="demonstration-header">
      <h2 id={titleId}>Execução: {media?.name ?? exercise.name}</h2>
      <button type="button" autoFocus className="button button--secondary" onClick={close}>Fechar<span className="sr-only"> demonstração</span></button>
    </div>
    {!media && !error && <p role="status">Carregando demonstração…</p>}
    {error && <p className="notice notice--error" role="alert">{error}</p>}
    {media && <>
      {failed ? <p className="notice notice--error" role="alert">A mídia não pôde ser reproduzida. Você pode fechar e continuar seu treino normalmente.</p>
        : media.kind === 'video' ? <video ref={video} className="demonstration-player" src={media.url} controls playsInline preload="none" onError={() => setFailed(true)} aria-label={`Demonstração de ${media.name}`} />
        : <div>
          <button type="button" className="button button--secondary" onClick={() => setPlayingGif(value => !value)}>{playingGif ? 'Parar GIF' : 'Reproduzir GIF'}</button>
          <p className="secondary">Parar oculta a animação. Reproduzir começa do início.</p>
          {playingGif && <img className="demonstration-player" src={media.url} alt={`Demonstração de ${media.name}`} onError={() => setFailed(true)} />}
        </div>
        }
      {media.description && <p className="execution-description">{media.description}</p>}
      {(media.source || media.license) && <dl className="media-credits">
        {media.source && <><dt>Origem</dt><dd>{media.source}</dd></>}
        {media.license && <><dt>Licença/permissão</dt><dd>{media.license}</dd></>}
      </dl>}
    </>}
    <button type="button" className="button button--secondary" onClick={close}>Fechar janela</button>
  </dialog>
}
