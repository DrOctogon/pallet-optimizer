/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
// `make dev` (scripts/dev.sh) and e2e set these; the defaults are the
// project's fixed dev ports. The /api proxy always follows the API port.
const API_PORT = process.env.PALLETOPT_API_PORT ?? '8765'
const WEB_PORT = Number(process.env.PALLETOPT_WEB_PORT ?? '5173')

export default defineConfig({
  plugins: [react()],
  server: { port: WEB_PORT, strictPort: true, proxy: { '/api': `http://127.0.0.1:${API_PORT}` } },
  test: { environment: 'jsdom', setupFiles: ['src/test/setup.ts'] },
})
