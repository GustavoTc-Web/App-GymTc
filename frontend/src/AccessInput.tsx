import { useState } from 'react'
import type { ComponentProps } from 'react'
import Icon from './Icon'

export default function AccessInput({ type, ...props }: ComponentProps<'input'>) {
  const [visible, setVisible] = useState(false)
  const password = type === 'password'
  const label = props.id?.includes('confirm') ? 'confirmação da senha'
    : props.id === 'current-password' ? 'senha atual' : props.id === 'new-password' ? 'nova senha' : 'senha'

  return <div className="access-input">
    <Icon name={password ? 'lock' : type === 'email' ? 'mail' : 'user'} size={19} />
    <input {...props} type={password && visible ? 'text' : type} />
    {password && <button type="button" disabled={props.disabled} aria-controls={props.id}
      aria-label={(visible ? 'Ocultar ' : 'Mostrar ') + label} onClick={() => setVisible(value => !value)}>
      <Icon name={visible ? 'eyeOff' : 'eye'} />
    </button>}
  </div>
}
