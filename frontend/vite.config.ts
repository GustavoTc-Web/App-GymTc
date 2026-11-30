import { fileURLToPath } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, fileURLToPath(new URL('..', import.meta.url)), '')
  const proxy = {
    '/api': {
      target: process.env.BACKEND_PROXY_TARGET ?? env.BACKEND_PROXY_TARGET ?? 'http://127.0.0.1:8000',
      changeOrigin: true,
    },
  }

  return {
    plugins: [react()],
    server: {
      port: 5173,
      strictPort: true,
      allowedHosts: ['localhost', '127.0.0.1'],
      cors: false,
      proxy,
      // Facilita detectar alterações em bind mounts no Docker Desktop.
      watch: { usePolling: true, ignored: ['**/android/**'] },
    },
    preview: { port: 5173, strictPort: true, proxy },
  }
})
