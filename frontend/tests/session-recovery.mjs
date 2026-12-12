import assert from 'node:assert/strict'
import { getExercises } from '../src/api.ts'
import { readSessionDraft, writeSessionDraft } from '../src/sessionDraft.ts'

const storage = new Map()
globalThis.localStorage = {
  setItem: (key, value) => storage.set(key, value),
  getItem: key => storage.get(key),
  removeItem: key => storage.delete(key),
}
const sets = [{ id: 5, load: '22,5', repetitions: '8', completed: true }]
const draft = { sessionId: 2, revision: 1, sets }
writeSessionDraft('conta-1:2', draft)
assert.deepEqual(readSessionDraft('conta-1:2', 2, sets), draft)
assert.equal(readSessionDraft('conta-2:2', 2, sets), null)
assert.equal(readSessionDraft('conta-1:2', 3, sets), null)
assert.equal(readSessionDraft('conta-1:2', 2, [{ ...sets[0], id: 7 }]), null)
writeSessionDraft('conta-1:2', { ...draft, sets: [{ ...sets[0], repetitions: 8 }] })
assert.equal(readSessionDraft('conta-1:2', 2, sets), null)
writeSessionDraft('conta-1:2', null)
assert.equal(storage.size, 0)

const originalFetch = globalThis.fetch
const { any, timeout } = AbortSignal
AbortSignal.any = undefined
AbortSignal.timeout = undefined
try {
  globalThis.fetch = async () => Response.json({ results: [] })
  const options = { search: '', muscleGroup: '', equipment: '' }
  assert.deepEqual(await getExercises(options, new AbortController().signal), { results: [] })
  globalThis.fetch = (_, { signal }) => new Promise((resolve, reject) => {
    if (signal.aborted) reject(signal.reason)
    else signal.addEventListener('abort', () => reject(signal.reason), { once: true })
  })
  const parent = new AbortController()
  const pending = getExercises(options, parent.signal)
  parent.abort()
  await assert.rejects(pending, { status: 0 })
} finally {
  globalThis.fetch = originalFetch
  AbortSignal.any = any
  AbortSignal.timeout = timeout
}
console.log('PASS: rascunhos por conta e sessão, formato inválido e API sem AbortSignal.any/timeout.')
