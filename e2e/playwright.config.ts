import { defineConfig } from '@playwright/test'

// Ports default to the project's fixed dev ports (brief §1 criterion 7, §10/§11); overridable
// via env vars only so a local port conflict can be worked around for a single run without
// changing the committed defaults (global-constraints: "use 8766/5174 for that check only").
// `PALLETOPT_API_PORT`/`PALLETOPT_WEB_PORT` (Phase 6 task 18) are the project-wide names used
// everywhere else (scripts/dev.sh, web/vite.config.ts) and take priority when set, so a single
// e2e run can be pointed at non-default ports the same way a dev/visual-check run is
// (`PALLETOPT_API_PORT=8784 PALLETOPT_WEB_PORT=5194 npx playwright test ...`); the older
// `PALLETOPT_E2E_*` names keep working as the fallback so nothing committed here changes.
const API_PORT = process.env.PALLETOPT_API_PORT ?? process.env.PALLETOPT_E2E_API_PORT ?? '8765'
const WEB_PORT = process.env.PALLETOPT_WEB_PORT ?? process.env.PALLETOPT_E2E_WEB_PORT ?? '5173'
const WEB_HOST = `127.0.0.1:${WEB_PORT}`
const WEB_ORIGIN = `http://${WEB_HOST}`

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
      // Phase 6 task 18: `PALLETOPT_QUOTES_FAKE=1` plus a fresh per-run `PALLETOPT_CREDENTIALS`
      // file enable the deterministic fake carrier (C10) for phase6.spec.ts — it is never
      // enabled for `make dev` (scripts/dev.sh sets neither var), only here for e2e.
      // `PALLETOPT_ALLOWED_ORIGINS` must name this run's own web origin (quotes/security.py's
      // `origin_guard` default-denies everything else, spec §3.3/A-I1) since the web dev
      // server's own default port (5173) isn't necessarily this run's WEB_PORT.
      command: `cd .. && env -u PYTHONPATH PALLETOPT_DB=$(mktemp -d)/e2e.db PALLETOPT_CREDENTIALS=$(mktemp -d)/e2e-credentials.json PALLETOPT_QUOTES_FAKE=1 PALLETOPT_ALLOWED_ORIGINS=${WEB_ORIGIN} uv run uvicorn palletopt_api.main:app --host 127.0.0.1 --port ${API_PORT}`,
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
