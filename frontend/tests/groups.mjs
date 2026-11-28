// Contratos do cliente HTTP e HTML inicial; não simula interação/layout de navegador.
// node --experimental-strip-types tests/groups.mjs
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { dirname, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { transformWithOxc } from 'vite'
import * as api from '../src/api.ts'

const calls = []
const fetchBefore = globalThis.fetch
globalThis.fetch = async (url, options) => {
  calls.push({ url, options })
  return new Response(JSON.stringify(url.endsWith('auth/csrf/') ? { csrfToken: 'csrf-de-teste' } : { ok: true }), { status: 200, headers: { 'Content-Type': 'application/json' } })
}
const token = 'a'.repeat(43)
try {
  await api.getGroups()
  await api.createGroup('Amigos', 'Privado')
  await api.getGroup(7)
  await api.editGroup(7, 'Outro', '')
  await api.getGroupInvites(7)
  await api.createGroupInvite(7)
  await api.revokeGroupInvite(7, 3)
  await api.previewInvitation(token)
  await api.acceptInvitation(token)
  await api.getGroupActivity(7, 2)
  await api.shareCompletion(7, 12)
  await api.removeGroupShare(7, 4)
  await api.removeGroupMember(7, 8)
  await api.leaveGroup(7)
  await api.closeGroup(7)
  for (let index = 0; index < calls.length; index++) {
    const { url, options } = calls[index]
    assert(url.startsWith('/api/'))
    assert(!url.includes(token))
    assert.equal(options.credentials, 'same-origin')
    assert.equal(options.cache, 'no-store')
    if (options.method) {
      assert.equal(calls[index - 1].url, '/api/auth/csrf/')
      assert.equal(options.headers['X-CSRFToken'], 'csrf-de-teste')
      assert.equal(options.headers['Content-Type'], 'application/json')
    }
  }
  const call = url => calls.find(item => item.url === url && item.options.method)
  assert.deepEqual(JSON.parse(call('/api/groups/').options.body), { name: 'Amigos', description: 'Privado' })
  assert.equal(call('/api/groups/7/').options.method, 'PATCH')
  assert.deepEqual(JSON.parse(call('/api/groups/invitation/accept/').options.body), { token })
  assert.deepEqual(JSON.parse(call('/api/groups/invitation/preview/').options.body), { token })
  assert.deepEqual(JSON.parse(call('/api/groups/7/activity/').options.body), { session_id: 12 })
  assert(calls.some(item => item.url === '/api/groups/7/activity/?page=2'))
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: 'Entre novamente.', code: 'not_authenticated' }), { status: 403 })
  await assert.rejects(api.getGroups(), api.isSessionExpired)
} finally { globalThis.fetch = fetchBefore }

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const require = createRequire(resolve(root, 'package.json'))
const compiled = new Map()
async function compile(name) {
  if (compiled.has(name)) return compiled.get(name)
  const source = await readFile(resolve(root, `src/${name}.tsx`), 'utf8')
  let { code } = await transformWithOxc(source, `${name}.tsx`, { jsx: { runtime: 'automatic' } })
  for (const match of [...code.matchAll(/from ["']([^"']+)["']/g)]) {
    const dependency = match[1]
    const url = ['./api', './inviteLink'].includes(dependency) ? pathToFileURL(resolve(root, `src/${dependency.slice(2)}.ts`)).href
      : dependency.startsWith('./') ? await compile(dependency.slice(2)) : pathToFileURL(require.resolve(dependency)).href
    code = code.replace(match[0], `from ${JSON.stringify(url)}`)
  }
  const url = `data:text/javascript;base64,${Buffer.from(code).toString('base64')}`
  compiled.set(name, url)
  return url
}
const { default: Groups, Invitation } = await import(await compile('Groups'))
const { default: ShareCompletion } = await import(await compile('ShareCompletion'))
const props = { onSessionExpired() {} }
const groups = renderToStaticMarkup(createElement(Groups, { ...props, initialId: null, onInvite() {} }))
assert(groups.includes('Carregando grupos…') && groups.includes('Criar grupo') && groups.includes('Entrar com convite'))
assert(groups.includes('tabindex="-1"') && groups.includes('Grupos'))
assert(!groups.includes('<form'))
const groupDetail = renderToStaticMarkup(createElement(Groups, { ...props, initialId: 7 }))
assert(groupDetail.includes('Voltar aos grupos') && groupDetail.includes('Carregando grupo…'))
assert.equal((groupDetail.match(/<h1\b/g) || []).length, 1)
assert(!groupDetail.includes('id="groups-title"') && !groupDetail.includes('Criar grupo'))
const invitation = renderToStaticMarkup(createElement(Invitation, { ...props, token, onJoined() {}, onCancel() {} }))
assert(invitation.includes('Consultando convite…') && invitation.includes('Voltar aos grupos'))
assert(!invitation.includes('Entrar no grupo')) // só após prévia válida

const { inviteHref, readInviteHash, tokenFromInviteLink } = await import('../src/inviteLink.ts')
assert.deepEqual(readInviteHash(inviteHref(token, 'cadastro')), { token, step: 'cadastro' })
assert.equal(tokenFromInviteLink(`  https://iron-book.example.test/${inviteHref(token)}\n`), token)
assert.equal(tokenFromInviteLink(`http://localhost:5173/${inviteHref(token)}`), token)
assert.equal(tokenFromInviteLink('https://iron-book.example.test/#/convite/curto'), null)
assert.equal(tokenFromInviteLink(`https://user@example.test/${inviteHref(token)}`), null)
assert.equal(tokenFromInviteLink(`file:///${inviteHref(token)}`), null)
const sharing = renderToStaticMarkup(createElement(ShareCompletion, { ...props, sessionId: 12 }))
assert(sharing.includes('type="button"') && sharing.includes('Compartilhar conclusão'))
assert(!sharing.includes('<form')) // nenhuma seleção/confirmação automática
console.log('PASS: contratos HTTP de grupos, CSRF por escrita, token fora das URLs, payload mínimo de compartilhamento, paginação, sessão expirada e HTML inicial. Sem validação visual/interativa.')
