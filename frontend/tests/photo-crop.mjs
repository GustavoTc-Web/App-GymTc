import assert from 'node:assert/strict'
import { centerCrop, clampCrop, moveCrop, zoomCrop, preparePhotoPreview } from '../src/photoCrop.ts'
import { ApiError, getPhotoForEditing } from '../src/api.ts'

// Todas as operações mantêm o quadrado dentro da origem; são as mesmas funções da UI.
for (const image of [{ width: 400, height: 900 }, { width: 1200, height: 600 }, { width: 512, height: 512 }, { width: 1, height: 80 }, { width: 7, height: 13 }]) {
  const initial = centerCrop(image)
  assert.equal(initial.size, Math.min(image.width, image.height))
  for (let zoom = 1; zoom <= 4; zoom += 0.1) {
    const crop = zoomCrop(image, initial, zoom)
    for (const [dx, dy] of [[-10000, -10000], [10000, 10000], [10.4, -24.6]]) {
      const next = moveCrop(image, crop, dx, dy)
      assert(Object.values(next).every(Number.isInteger))
      assert(next.size >= 1 && next.x >= 0 && next.y >= 0)
      assert(next.size * 4 >= Math.min(image.width, image.height))
      assert(next.x + next.size <= image.width && next.y + next.size <= image.height)
      assert.deepEqual(clampCrop(image, next), next)
      if (dx === -10000) assert.deepEqual([next.x, next.y], [0, 0])
      if (dx === 10000) assert.deepEqual([next.x, next.y], [image.width - next.size, image.height - next.size])
    }
  }
  assert.deepEqual(zoomCrop(image, initial, 0), initial)
  assert.deepEqual(zoomCrop(image, initial, 50), zoomCrop(image, initial, 4))
}
const image = { width: 1000, height: 800 }
const offCenter = { x: 100, y: 160, size: 400 }
assert.deepEqual(zoomCrop(image, offCenter, 4), { x: 200, y: 260, size: 200 })
assert.deepEqual(centerCrop(image, 200), { x: 400, y: 300, size: 200 })

// A prévia usa o bitmap orientado, sem reenviar o PNG/canvas no lugar do original.
let closed = false, drawn = false
const file = new File(['original'], 'vertical.jpg', { type: 'image/jpeg' })
globalThis.createImageBitmap = async (actual, options) => {
  assert.equal(actual, file); assert.deepEqual(options, { imageOrientation: 'from-image' })
  return { width: 600, height: 900, close() { closed = true } }
}
globalThis.document = { createElement(name) {
  assert.equal(name, 'canvas')
  return { getContext() { return { fillRect() {}, drawImage(bitmap) { drawn = bitmap.width === 600 && bitmap.height === 900 } } }, toBlob(callback) { callback(new Blob(['preview'], { type: 'image/png' })) } }
} }
const preview = await preparePhotoPreview(file)
assert.deepEqual([preview.width, preview.height], [600, 900])
assert(drawn && closed)
URL.revokeObjectURL(preview.url)
for (const bad of [new File(['x'], 'a.gif'), new File([], 'a.png'), new File([new Uint8Array(3 * 1024 * 1024 + 1)], 'a.png')]) await assert.rejects(preparePhotoPreview(bad))
closed = false
globalThis.createImageBitmap = async () => ({ width: 4097, height: 2, close() { closed = true } })
await assert.rejects(preparePhotoPreview(file)); assert(closed)

const originalFetch = globalThis.fetch
try {
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/api/auth/photo/version/'); assert.equal(options.credentials, 'same-origin'); assert.equal(options.cache, 'no-store')
    return new Response('saved JPEG', { headers: { 'Content-Type': 'image/jpeg' } })
  }
  const saved = await getPhotoForEditing('/api/auth/photo/version/', new AbortController().signal)
  assert.equal(saved.name, 'foto-salva.jpg'); assert.equal(saved.type, 'image/jpeg')
  await assert.rejects(getPhotoForEditing('https://other.example/photo.jpg', new AbortController().signal))
  globalThis.fetch = async () => new Response(JSON.stringify({ code: 'not_authenticated' }), { status: 403 })
  await assert.rejects(getPhotoForEditing('/api/auth/photo/version/', new AbortController().signal), error => error instanceof ApiError && error.code === 'not_authenticated')
} finally { globalThis.fetch = originalFetch; delete globalThis.document; delete globalThis.createImageBitmap }
console.log('PASS: recortes vertical/horizontal/quadrado, limites, zoom/centro, prévia orientada, liberação do bitmap e leitura privada da foto salva. Sem interação de navegador.')
