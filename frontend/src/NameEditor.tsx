import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, isSessionExpired, updateName } from './api'
import type { User } from './api'

type Props = {
  user: User
  disabled: boolean
  onSaved: (user: User) => void
  onSessionExpired: () => void
}

export default function NameEditor({ user, disabled, onSaved, onSessionExpired }: Props) {
  const [editing, setEditing] = useState(false)
  const [name, setName] = useState(user.first_name)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [fieldError, setFieldError] = useState('')
  const [success, setSuccess] = useState('')
  const pending = useRef(false)
  const mounted = useRef(true)
  const wasEditing = useRef(false)
  const input = useRef<HTMLInputElement>(null)
  const errorAlert = useRef<HTMLParagraphElement>(null)
  const editButton = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])

  useEffect(() => {
    if (editing) input.current?.focus()
    else if (wasEditing.current) editButton.current?.focus()
    wasEditing.current = editing
  }, [editing])

  useEffect(() => {
    if (saving) return
    if (fieldError) input.current?.focus()
    else if (error) errorAlert.current?.focus()
  }, [fieldError, error, saving])

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending.current || disabled) return
    pending.current = true
    setSaving(true)
    setError('')
    setFieldError('')
    try {
      const result = await updateName(name)
      if (!mounted.current) return
      onSaved(result.user)
      setEditing(false)
      setSuccess('Nome atualizado com sucesso.')
    } catch (failure) {
      if (!mounted.current) return
      if (isSessionExpired(failure)) onSessionExpired()
      else if (failure instanceof ApiError && failure.fields.first_name) {
        setFieldError(failure.fields.first_name.join(' '))
      } else setError(failure instanceof ApiError ? failure.message : 'Não foi possível salvar o nome. Tente novamente.')
    } finally {
      pending.current = false
      if (mounted.current) setSaving(false)
    }
  }

  return (
    <div className="name-editor">
      {success && <p className="notice notice--success" role="status">{success}</p>}
      {editing ? <form className="name-editor-form" onSubmit={save} noValidate aria-busy={saving}>
        <div className="field">
          <label htmlFor="display-name">Como você quer ser chamado?</label>
          <input ref={input} id="display-name" name="first_name" type="text" autoComplete="given-name" required maxLength={150}
            value={name} onChange={event => setName(event.target.value)} disabled={saving || disabled}
            aria-invalid={Boolean(fieldError)} aria-describedby={fieldError ? 'display-name-hint display-name-error' : 'display-name-hint'} />
          <p id="display-name-hint" className="field-hint">Até 150 caracteres. Pode ser seu nome ou apelido.</p>
          {fieldError && <p id="display-name-error" className="field-error" role="alert">{fieldError}</p>}
        </div>
        {error && <p ref={errorAlert} className="notice notice--error" role="alert" tabIndex={-1}>{error}</p>}
        <div className="name-editor-actions">
          <button className="button button--primary" type="submit" disabled={saving || disabled}>{saving ? 'Salvando…' : 'Salvar nome'}</button>
          <button className="button button--secondary" type="button" disabled={saving || disabled} onClick={() => setEditing(false)}>Cancelar</button>
        </div>
      </form> : <button ref={editButton} className="button button--secondary" type="button" disabled={disabled} onClick={() => {
        setName(user.first_name)
        setError('')
        setFieldError('')
        setSuccess('')
        setEditing(true)
      }}>Editar nome</button>}
    </div>
  )
}
