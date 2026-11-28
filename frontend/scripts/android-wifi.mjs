import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { isIPv4 } from 'node:net'

const ip = process.env.IRON_BOOK_WIFI_IP
const beta = process.env.IRON_BOOK_BETA_ORIGIN
let address
if (beta) {
  const url = new URL(beta)
  if (url.protocol !== 'https:' || url.username || url.password || url.pathname !== '/' || url.search || url.hash) {
    throw new Error('IRON_BOOK_BETA_ORIGIN deve ser uma origem HTTPS, sem caminho, credenciais ou fragmento.')
  }
  address = url.origin
} else {
  if (!isIPv4(ip ?? '')) {
    throw new Error('Defina IRON_BOOK_WIFI_IP para Wi-Fi ou IRON_BOOK_BETA_ORIGIN para o beta HTTPS.')
  }
  address = `http://${ip}:5173`
}

const app = new URL('../android/app/src/', import.meta.url)
const base = JSON.parse(readFileSync(new URL('main/assets/capacitor.config.json', app), 'utf8'))
const debugAssets = new URL('debug/assets/', app)
mkdirSync(debugAssets, { recursive: true })
writeFileSync(new URL('capacitor.config.json', debugAssets), JSON.stringify({
  ...base,
  appId: beta ? `${base.appId}.beta` : base.appId,
  server: { url: address, cleartext: !beta },
}, null, 2) + '\n')
