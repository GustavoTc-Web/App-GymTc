import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { isIPv4 } from 'node:net'

const ip = process.env.IRON_BOOK_WIFI_IP
if (!isIPv4(ip ?? '')) {
  throw new Error('Defina IRON_BOOK_WIFI_IP com o IPv4 do notebook na rede Wi-Fi.')
}

const app = new URL('../android/app/src/', import.meta.url)
const base = JSON.parse(readFileSync(new URL('main/assets/capacitor.config.json', app), 'utf8'))
const debugAssets = new URL('debug/assets/', app)
mkdirSync(debugAssets, { recursive: true })
writeFileSync(new URL('capacitor.config.json', debugAssets), JSON.stringify({
  ...base,
  server: { url: `http://${ip}:5173` },
}, null, 2) + '\n')
