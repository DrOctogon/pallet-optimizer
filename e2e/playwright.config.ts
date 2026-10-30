import { defineConfig } from '@playwright/test'

// Ports default to the project's fixed dev ports (brief §1 criterion 7, §10/§11); overridable
// via env vars only so a local port conflict can be worked around for a single run without
// changing the committed defaults (global-constraints: "use 8766/5174 for that check only").
const API_PORT = process.env.PALLETOPT_E2E_API_PORT ?? '8765'
const WEB_PORT = process.env.PALLETOPT_E2E_WEB_PORT ?? '5173'
const WEB_HOST = `127.0.0.1:${WEB_PORT}`

export default defineConfig({
  testDir: './tests',
  fullyParallel: false,
  retries: 0,
  reporter: 'list',
  use: {
    baseURL: `http://${WEB_HOST}`,
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { browserName: 'chromium' } }],
  webServer: [
    {
      // `env -u PYTHONPATH` keeps the host's Python 3.14 PYTHONPATH from leaking into the
      // venv (global-constraints); a fresh temp dir per run gives each e2e run its own DB.
      command: `cd .. && env -u PYTHONPATH PALLETOPT_DB=$(mktemp -d)/e2e.db uv run uvicorn palletopt_api.main:app --host 127.0.0.1 --port ${API_PORT}`,
      url: `http://127.0.0.1:${API_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      // PALLETOPT_API_PORT points web/vite.config.ts's /api proxy at this run's API.
      command: `cd ../web && PALLETOPT_API_PORT=${API_PORT} npm run dev -- --host 127.0.0.1 --port ${WEB_PORT} --strictPort`,
      url: `http://${WEB_HOST}`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
})
