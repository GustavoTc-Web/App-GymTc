import assert from 'node:assert/strict'

// Página Playwright autenticada com dados descartáveis. Não opera no beta.
export async function testConfirmation(page, capture = async () => {}) {
  assert(['localhost', '127.0.0.1'].includes(new URL(page.url()).hostname))
  const btn = name => page.getByRole('button', { name, exact: true })
  const name = 'Upper teste ' + Date.now()
  await btn('Criar treino').click()
  await page.fill('#workout-name', name)
  await btn('Cancelar').click()
  const modal = page.getByRole('dialog')
  await modal.waitFor()
  await page.keyboard.press('Escape')
  await modal.waitFor({ state: 'hidden' })
  assert.equal(await page.evaluate(() => document.activeElement.textContent), 'Cancelar')
  assert.equal(await page.inputValue('#workout-name'), name)
  await btn('Salvar treino').click()
  const menu = btn('Mais ações de ' + name)
  await menu.click()
  await btn('Excluir ficha').click()
  await modal.waitFor()
  await capture('confirmacao')
  assert.equal(await page.evaluate(() => document.activeElement.textContent), 'Manter ficha')
  await page.keyboard.press('Tab')
  assert.equal(await page.evaluate(() => document.activeElement.textContent), 'Excluir ficha')
  await page.keyboard.press('Escape')
  await modal.waitFor({ state: 'hidden' })
  assert.equal(await page.evaluate(() => document.activeElement.getAttribute('aria-label')), 'Mais ações de ' + name)
  await menu.click()
  await btn('Excluir ficha').click()

  let calls = 0
  const pattern = '**/api/workouts/*/'
  const simulateFailure = async route => {
    if (route.request().method() !== 'DELETE') return route.continue()
    calls++
    if (calls === 1) return route.fulfill({ status: 503, body: 'unavailable' })
    return route.continue()
  }
  await page.route(pattern, simulateFailure)
  try {
    const submit = modal.getByRole('button', { name: 'Excluir ficha', exact: true })
    await submit.evaluate(el => { el.click(); el.click() })
    await modal.getByRole('alert').waitFor()
    assert.equal(calls, 1)
    await submit.click()
    await modal.waitFor({ state: 'hidden' })
    assert.equal(calls, 2)
    await menu.waitFor({ state: 'hidden' })
  } finally {
    await page.unroute(pattern, simulateFailure)
  }
}
