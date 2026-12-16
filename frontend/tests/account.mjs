// Contratos HTTP e HTML; não substitui interação ou layout no navegador.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { existsSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { transformWithOxc } from 'vite'
import * as api from '../src/api.ts'

const calls = []
const originalFetch = globalThis.fetch
globalThis.fetch = async (url, options) => {
  calls.push({ url, options })
  return new Response(JSON.stringify(url.endsWith('csrf/') ? { csrfToken: 'csrf-de-teste' } : { detail: 'OK' }))
}
const secret = 'token-de-teste-que-nao-deve-ir-na-url'
try {
  await api.postAuth('login', { email: 'conta@example.test', password: 'teste', remember_me: true })
  assert.equal(JSON.parse(calls.at(-1).options.body).remember_me, true)
  await api.uploadPhoto(new File(['image'], 'foto.png', { type: 'image/png' }), { x: 20, y: 40, size: 100 })
  await api.removePhoto()
  await api.changePassword('atual', 'nova', 'nova')
  await api.requestPasswordReset('pessoa@example.test')
  await api.confirmPasswordReset('uid', secret, 'nova', 'nova')
  for (const [index, call] of calls.entries()) {
    assert(!call.url.includes(secret))
    assert.equal(call.options.credentials, 'same-origin')
    if (call.options.method) {
      assert(calls[index - 1].url.endsWith('auth/csrf/'))
      assert.equal(call.options.headers['X-CSRFToken'], 'csrf-de-teste')
    }
  }
  const upload = calls.find(call => call.url === '/api/auth/photo/' && call.options.method === 'POST')
  assert(upload.options.body instanceof FormData)
  assert(!upload.options.headers['Content-Type'])
  assert.equal(upload.options.body.get('crop_x'), '20')
  assert.equal(upload.options.body.get('crop_y'), '40')
  assert.equal(upload.options.body.get('crop_size'), '100')
  assert(calls.some(call => call.url.endsWith('auth/photo/') && call.options.method === 'DELETE'))
  const reset = calls.find(call => call.url.endsWith('password/reset/confirm/'))
  assert.equal(JSON.parse(reset.options.body).token, secret)
} finally { globalThis.fetch = originalFetch }

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const require = createRequire(resolve(root, 'package.json'))
const compiled = new Map()
async function compile(name) {
  if (compiled.has(name)) return compiled.get(name)
  const filename = `src/${name}.${existsSync(resolve(root, `src/${name}.tsx`)) ? 'tsx' : 'ts'}`
  let { code } = await transformWithOxc(await readFile(resolve(root, filename), 'utf8'), filename, { jsx: { runtime: 'automatic' } })
  for (const match of [...code.matchAll(/from ["']([^"']+)["']/g)]) {
    const dependency = match[1]
    const url = dependency === './api' ? pathToFileURL(resolve(root, 'src/api.ts')).href : dependency.startsWith('./') ? await compile(dependency.slice(2)) : pathToFileURL(require.resolve(dependency)).href
    code = code.replace(match[0], `from ${JSON.stringify(url)}`)
  }
  const url = `data:text/javascript;base64,${Buffer.from(code).toString('base64')}`
  compiled.set(name, url)
  return url
}
const { AccountMenu, Profile, Security, PasswordRecovery } = await import(await compile('Account'))
const user = { id: 1, first_name: 'Ágata Silva', email: 'pessoa@example.test', photo_url: null }
const menu = renderToStaticMarkup(createElement(AccountMenu, { user, busy: false, onLogout() {} }))
assert(menu.includes('ÁS') && menu.includes('Meu perfil') && menu.includes('Segurança') && menu.includes('Sair'))
assert(menu.includes('Sobre o Iron Book') && menu.includes('#/sobre'))
assert(!menu.includes(user.email))
const profile = renderToStaticMarkup(createElement(Profile, { user, onSaved() {}, onSessionExpired() {} }))
assert(profile.includes(user.email) && profile.includes('Editar nome') && profile.includes('type="file"'))
assert(!profile.includes('type="email"'))
const withPhoto = renderToStaticMarkup(createElement(Profile, { user: { ...user, photo_url: '/api/auth/photo/version/' }, onSaved() {}, onSessionExpired() {} }))
assert(withPhoto.includes('Ajustar enquadramento') && withPhoto.includes('/api/auth/photo/version/'))
const security = renderToStaticMarkup(createElement(Security, { onSessionExpired() {} }))
assert(security.includes('current-password') && security.includes('new-password') && security.includes('Confirme a nova senha'))
const reset = renderToStaticMarkup(createElement(PasswordRecovery, { uid: 'uid', token: secret, onReset() {} }))
assert(reset.includes('Redefinir senha') && !reset.includes(secret))
console.log('PASS: menu/perfil/segurança, e-mail somente leitura, foto multipart, CSRF por escrita e token de redefinição fora da URL da API. Sem teste visual/interativo.')
