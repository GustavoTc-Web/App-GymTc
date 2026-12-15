// Contratos do cliente e separação inicial das áreas; sem simular interação.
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
const original = globalThis.fetch
globalThis.fetch = async (url, options) => {
  calls.push({ url, options })
  if (url === '/api/workouts/cardio/12/' && options.method === 'DELETE') {
    return new Response(JSON.stringify({ detail: 'Registro excluído.' }))
  }
  return new Response(JSON.stringify(url.endsWith('csrf/') ? { csrfToken: 'csrf-teste' } : { count: 0, next: null, previous: null, results: [] }))
}
try {
  await api.getSessionHistory(new AbortController().signal, 2)
  await api.getExerciseProgress('removed', 3, new AbortController().signal)
  await api.getProgressOrigins(new AbortController().signal)
  await api.getProgressWorkouts(new AbortController().signal)
  await api.getWorkoutProgress(7, '4', new AbortController().signal)
  await api.getCardio('running', 2, new AbortController().signal)
  const cardio = { modality: 'running', performed_on: '2026-11-30', duration_minutes: 30, distance_km: '5' }
  await api.saveCardio(null, cardio, 'chave-de-criacao')
  await api.saveCardio(12, cardio, 'chave-nao-usada-na-edicao')
  await api.saveWorkout(null, { name: 'Push', items: [] }, 'chave-da-ficha')
  assert.equal((await api.deleteCardio(12)).detail, 'Registro excluído.')
  await api.getWeeklyRoutine(new AbortController().signal)
  const routine = { name: 'PPL – Upper/Lower', days: [7, 8, 9, null, 10, 11, null] }
  await api.saveWeeklyRoutine(routine)
  await api.deleteWorkout(7)
  assert(calls.some(item => item.url === '/api/workouts/sessions/?page=2'))
  assert(calls.some(item => item.url === '/api/workouts/progress/workouts/'))
  assert(calls.some(item => item.url === '/api/workouts/progress/workouts/7/?weeks=4'))
  assert(calls.some(item => item.url === '/api/workouts/progress/exercises/?origin=removed&page=3'))
  assert(calls.some(item => item.url === '/api/workouts/routine/' && !item.options.method))
  const saveRoutine = calls.find(item => item.url === '/api/workouts/routine/' && item.options.method === 'PUT')
  assert.equal(saveRoutine.options.headers['X-CSRFToken'], 'csrf-teste')
  assert.deepEqual(JSON.parse(saveRoutine.options.body), routine)
  assert(calls.some(item => item.url === '/api/workouts/cardio/?page=2&modality=running'))
  for (const method of ['POST', 'PUT', 'DELETE']) {
    const url = `/api/workouts/cardio/${method === 'POST' ? '' : '12/'}`
    const call = calls.find(item => item.url === url && item.options.method === method)
    assert.equal(call.options.headers['X-CSRFToken'], 'csrf-teste')
    assert.equal(call.options.headers['Idempotency-Key'], method === 'POST' ? 'chave-de-criacao' : undefined)
    assert.deepEqual(JSON.parse(call.options.body), method === 'DELETE' ? {} : cardio)
  }
  const creation = calls.find(item => item.url === '/api/workouts/' && item.options.method === 'POST')
  assert.equal(creation.options.headers['Idempotency-Key'], 'chave-da-ficha')
  const deletion = calls.find(item => item.url === '/api/workouts/7/' && item.options.method === 'DELETE')
  assert.equal(deletion.url, '/api/workouts/7/')
  assert.equal(deletion.options.headers['X-CSRFToken'], 'csrf-teste')
  assert.deepEqual(JSON.parse(deletion.options.body), {})
  assert.equal(deletion.options.credentials, 'same-origin')
} finally { globalThis.fetch = original }

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const require = createRequire(resolve(root, 'package.json'))
const modules = new Map()
async function compile(name) {
  if (modules.has(name)) return modules.get(name)
  const source = await readFile(resolve(root, `src/${name}.tsx`), 'utf8')
  const markupSource = source.replace(/^import ['"][^'"]+\.css['"];?\r?$/gm, '')
  let { code } = await transformWithOxc(markupSource, `${name}.tsx`, { jsx: { runtime: 'automatic' } })
  for (const match of [...code.matchAll(/from ["']([^"']+)["']/g)]) {
    const dependency = match[1]
    const url = ['./api', './newRequestKey', './inviteLink', './sessionDraft'].includes(dependency)
      ? pathToFileURL(resolve(root, `src/${dependency.slice(2)}.ts`)).href
      : dependency.startsWith('./') ? await compile(dependency.slice(2)) : pathToFileURL(require.resolve(dependency)).href
    code = code.replace(match[0], `from ${JSON.stringify(url)}`)
  }
  const url = `data:text/javascript;base64,${Buffer.from(code).toString('base64')}`
  modules.set(name, url)
  return url
}
const { default: Training } = await import(await compile('Training'))
const { default: Progress } = await import(await compile('Progress'))
const { default: CardioProgress } = await import(await compile('CardioProgress'))
const html = renderToStaticMarkup(createElement(Training, { accountId: 1, disabled: false, onSessionExpired() {} }))
assert(html.includes('Fichas') && html.includes('Progresso') && html.includes('Criar treino'))
assert.match(html, />Fichas<\/button><button[^>]+>Cardio<\/button><button[^>]+>Progresso<\/button>/)
assert(html.includes('Rotina semanal'))
assert(!html.includes('Sessões concluídas') && !html.includes('Editar nome') && !html.includes('Histórico de treinos'))
const progress = renderToStaticMarkup(createElement(Progress, { version: 0, cardioVersion: 0, onSessionExpired() {} }))
assert(progress.includes('aria-pressed="true">Musculação</button>') && progress.includes('aria-pressed="false">Cardio</button>'))
assert(progress.includes('Por exercício') && progress.includes('Sessões') && progress.includes('Por ficha'))
assert(progress.includes('<label for="progress-origin">Exercício</label>') && progress.includes('hidden=""'))
const cardioProps = { active: true, version: 0, onSessionExpired() {} }
const manage = renderToStaticMarkup(createElement(CardioProgress, { ...cardioProps, mode: 'manage', onChanged() {} }))
const readOnly = renderToStaticMarkup(createElement(CardioProgress, { ...cardioProps, mode: 'progress' }))
assert(manage.includes('Registrar cardio'))
assert(readOnly.includes('Progresso de cardio') && !readOnly.includes('Registrar cardio'))
const editor = await readFile(resolve(root, 'src/WorkoutEditor.tsx'), 'utf8')
assert(editor.includes('beforeunload') && editor.includes('Descartar as alterações'))
const training = await readFile(resolve(root, 'src/Training.tsx'), 'utf8')
assert(training.includes('hidden={!running}') && training.includes('hidden={area'))

// O gráfico não mistura sessões, unidades ou exercícios sem vínculo.
const { default: LoadChart } = await import(await compile('LoadChart'))
const chart = records => renderToStaticMarkup(createElement(LoadChart, { records }))
const latest = { id: 2, session_id: 2, source_exercise_id: 7, ended_at: '2026-12-10T18:00:00Z',
  equipment: 'dumbbell', sets: [{ load_kg: '12.500' }, { load_kg: '15.000' }] }
const earlier = { ...latest, id: 1, session_id: 1, ended_at: '2026-12-01T18:00:00Z', sets: [{ load_kg: '0.000' }] }
const records = [latest, earlier]
const trend = chart(records)
assert(trend.includes('01/12, 0 kg por halter. 10/12, 12,5 kg por halter'))
assert.equal(records[0], latest)
const steady = chart([latest, { ...earlier, sets: latest.sets }])
assert(steady.includes('points="0,50 100,50"'))
assert.equal(chart([]), '')
assert.equal(chart([latest]), '')
for (const incompatible of [{ session_id: 2 }, { source_exercise_id: null }, { source_exercise_id: 3 }, { equipment: 'barbell' }, { sets: [] }]) {
  assert.equal(chart([latest, { ...earlier, ...incompatible }]), '')
}

console.log('PASS: fichas sem histórico empilhado, gráfico de carga, áreas de progresso, paginação, DELETE/CSRF e guardas de preservação de rascunhos. Sem teste de interação/layout.')
