import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import Icon from './Icon'

export default function ActionMenu({ label, children }: { label: string; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  const container = useRef<HTMLDivElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const dropdown = useRef<HTMLDivElement>(null)

  useLayoutEffect(() => {
    const panel = dropdown.current
    if (!open || !panel || !trigger.current) return
    const { top, bottom } = trigger.current.getBoundingClientRect()
    const height = panel.offsetHeight + 8
    panel.dataset.above = String(window.innerHeight - bottom < height && top >= height)
  }, [open])

  useEffect(() => {
    if (!open) return
    const closeOutside = (event: Event) => {
      if (!container.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('pointerdown', closeOutside)
    document.addEventListener('focusin', closeOutside)
    return () => {
      document.removeEventListener('pointerdown', closeOutside)
      document.removeEventListener('focusin', closeOutside)
    }
  }, [open])

  function dismiss() {
    setOpen(false)
    trigger.current?.focus()
  }

  return <div className="action-menu" ref={container} onKeyDown={event => {
    if (open && event.key === 'Escape') dismiss()
  }}>
    <button className="menu-trigger" type="button" ref={trigger} aria-label={label} aria-expanded={open}
      onClick={() => setOpen(value => !value)}><Icon name="more" size={22} /></button>
    {open && <div className="action-dropdown" ref={dropdown} onClick={event => {
      if ((event.target as Element).closest('button:enabled')) dismiss()
    }}>{children}</div>}
  </div>
}
