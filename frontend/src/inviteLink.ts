type InviteStep = 'login' | 'cadastro' | 'esqueci-senha'

export function readInviteHash(hash: string) {
  const match = /^#\/convite\/([A-Za-z0-9_-]{43})(?:\/(login|cadastro|esqueci-senha))?$/.exec(hash)
  return match ? { token: match[1], step: match[2] as InviteStep | undefined } : null
}

export function inviteHref(token: string, step?: InviteStep) {
  return `#/convite/${token}${step ? '/' + step : ''}`
}

export function tokenFromInviteLink(input: string) {
  try {
    const url = new URL(input.trim())
    if (['https:', 'http:'].includes(url.protocol) && !url.username && !url.password && url.pathname === '/') {
      // O endereço colado nunca é aberto. O token vai para a API desta instalação.
      return readInviteHash(url.hash)?.token ?? null
    }
  } catch {
    // Um texto que não é URL não representa um convite.
  }
  return null
}
