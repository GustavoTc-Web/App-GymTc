// Verificação de HTML real do React; não substitui interação/reprodução no navegador.
// Execute: node --experimental-strip-types tests/demonstrations.mjs, em frontend/.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { dirname, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { transformWithOxc } from 'vite'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const require = createRequire(resolve(root, 'package.json'))
const compiled = new Map()
async function compile(name) {
  if (compiled.has(name)) return compiled.get(name)
  const source = await readFile(resolve(root, `src/${name}.tsx`), 'utf8')
  let { code } = await transformWithOxc(source, `${name}.tsx`, { jsx: { runtime: 'automatic' } })
  const matches = [...code.matchAll(/from ["']([^"']+)["']/g)]
  for (const match of matches) {
    const dependency = match[1]
    const url = dependency === './api' ? pathToFileURL(resolve(root, 'src/api.ts')).href
      : dependency.startsWith('./') ? await compile(dependency.slice(2))
      : pathToFileURL(require.resolve(dependency)).href
    code = code.replace(match[0], `from ${JSON.stringify(url)}`)
  }
  const url = `data:text/javascript;base64,${Buffer.from(code).toString('base64')}`
  compiled.set(name, url)
  return url
}

const { DemonstrationButton } = await import(await compile('Demonstrations'))
const { default: ExerciseGroups } = await import(await compile('ExerciseGroups'))
const base = { id: 1, name: 'Padrão de teste', has_demonstration: true }
const renderButton = exercise => renderToStaticMarkup(createElement(DemonstrationButton, { exercise, onSessionExpired() {} }))
const available = renderButton(base)
assert(available.includes('Ver execução'))
assert(available.includes('type="button"'))
assert(available.includes('aria-haspopup="dialog"'))
assert(!available.includes('disabled'))
assert(!available.includes('Demonstração ainda não cadastrada'))
for (const exercise of [{ ...base, has_demonstration: false }, null]) {
  const html = renderButton(exercise)
  assert(html.includes('Ver execução'))
  assert(html.includes('disabled=""'))
  assert(html.includes('Demonstração ainda não cadastrada'))
  const describedBy = html.match(/aria-describedby="([^"]+)"/)[1]
  assert(html.includes(`id="${describedBy}"`))
  assert(!html.includes('<form'))
}

const exercises = [
  { ...base, muscle_group: 'chest', muscle_group_label: 'Peito', equipment: 'dumbbell', equipment_label: 'Halteres' },
  { ...base, id: 2, name: 'Sem mídia', has_demonstration: false, muscle_group: 'back', muscle_group_label: 'Costas', equipment: 'barbell', equipment_label: 'Barra' },
]
const metadata = { muscle_groups: [{ value: 'chest', label: 'Peito' }, { value: 'back', label: 'Costas' }], equipment: [], muscle_group_sections: [] }
const before = JSON.stringify({ exercises, metadata })
for (const picker of [false, true]) {
  const html = renderToStaticMarkup(createElement(ExerciseGroups, {
    exercises, metadata, filtered: true, selectionDisabled: false, onSessionExpired() {},
    ...(picker ? { onSelect() {}, selectedIds: [2] } : {}),
  }))
  assert.equal((html.match(/class="exercise-row"/g) || []).length, 2)
  assert.equal((html.match(/>Ver execução<\/button>/g) || []).length, 2)
  assert.equal((html.match(/Selecionar<\/button>/g) || []).length, picker ? 2 : 0)
  assert(html.includes('Demonstração ainda não cadastrada'))
  assert(html.includes('Peito') && html.includes('Costas'))
  if (picker) {
    assert(html.indexOf('Selecionar</button>') < html.indexOf('>Ver execução</button>'))
    assert(html.includes('aria-pressed="false" aria-label="Selecionar Padrão de teste · Halteres"'))
    assert(html.includes('aria-pressed="true" aria-label="1 Selecionar Sem mídia · Barra"'))
    assert(html.includes('class="exercise-selection-order" aria-hidden="true">1</span>'))
  } else assert(!html.includes('aria-pressed'))
}
assert.equal(JSON.stringify({ exercises, metadata }), before)
// Guardas de regressão do contrato do modal; não simulam foco ou reprodução.
const modal = await readFile(resolve(root, 'src/Demonstrations.tsx'), 'utf8')
assert(!modal.includes('Fechar janela'))
assert(!modal.includes('Parar oculta'))
assert(modal.includes("playingGif ? 'Parar animação' : 'Reproduzir animação'"))
assert(modal.includes('Animação parada'))
assert(modal.includes('onCancel=') && modal.includes('trigger.focus()'))
assert(modal.includes('controls playsInline') && modal.includes('video.current?.pause()'))
console.log('PASS: botões disponíveis/indisponíveis/origem nula, labels, type=button, catálogo/seletor compactos e dados preservados. Sem validação visual ou de teclado.')
