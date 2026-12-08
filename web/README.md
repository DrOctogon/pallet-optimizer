# web — Pallet Optimizer front end

React 19 + Vite + Three.js (react-three-fiber). Talks to the FastAPI app in `../api` through Vite's
`/api` proxy. For setup and the full picture, see the [root README](../README.md).

## Commands

Run these from the repo root with `make` (preferred), or here with npm:

| Task | From the root | From `web/` |
|---|---|---|
| Dev server (with the API) | `make dev` | `npm run dev` (web only) |
| Tests (Vitest + jsdom) | `make test-web` | `npm test` |
| Lint + typecheck | `make lint-web` | `npm run lint && npx tsc -b` |
| Production build | | `npm run build` |

`npm run dev` alone serves the web on `5173` and proxies `/api` to `127.0.0.1:8765`. Override the
ports with `PALLETOPT_WEB_PORT` and `PALLETOPT_API_PORT`.

## Layout

```
src/
  App.tsx            mode switch: Pallet / Case design / Mixed pallet
  components/        top bar, input panels, tables, 3D viewer
    case/            Case Designer (candidates, inner cartons, My cases)
    mixed/           Mixed pallet (order grid, builds, layer list)
    vehicle/         On vehicle (presets, custom vehicles, ranking)
    shipping/        Carriers dialog, parcel/freight panels, quote history
  lib/               API clients, zod wire schemas, units, share links, CSV
  state/             zustand stores (app, case, mixed, shipping)
  three/             Three.js scene helpers
  test/              fixtures and factories for tests
```

Wire types are zod schemas in `src/lib/*Schema*.ts`. `docs/contract/*.example.json` (generated
by `scripts/gen_contract.py`) pins them to the API, and the contract tests in `src/lib`
(`contract*.test.ts`, `caseContract.test.ts`, `shippingContract.test.ts`) check both sides agree.
