import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

/**
 * The browser only ever calls relative `/api/*` URLs; Vite forwards them to the
 * FastAPI backend (default http://127.0.0.1:8000, override with NEXORA_API_URL).
 * If the backend isn't running the app falls back to its offline demo data.
 */
const api = { '/api': { target: process.env.NEXORA_API_URL ?? 'http://127.0.0.1:8000', changeOrigin: true, xfwd: true } }

export default defineConfig({
  plugins: [vue()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { host: '0.0.0.0', port: 5173, allowedHosts: true, proxy: api },
  preview: { host: '0.0.0.0', allowedHosts: true, proxy: api },
})
