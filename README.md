# Pallet Optimizer

Pallet Optimizer plans how product is packed and shipped, in four tools that share one
3D viewer, Save/Open projects, read-only share links and PDF reports:

- **Pallet**: one case size on a pallet. Given a case size/weight, a pallet and load
  constraints (max height, max gross weight, overhang/underhang, max layers), it enumerates
  the feasible stacking patterns and ranks the best ones.
- **Case design**: from a product size to a shipping case, optionally with an inner carton.
- **On vehicle**: how many identical pallets fit a truck or container.
- **Mixed pallet**: an order of many SKUs built into as few pallets as possible, with a
  build list for the warehouse floor.

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (Python 3.13, pinned via `.python-version`)
- Node 22+ (the installed toolchain here is v26, which also works)

## Setup

```sh
make setup
```

Installs the Python workspace (`solver` + `api`), the web app's npm dependencies, and the
e2e suite's npm dependencies plus the Playwright Chromium browser.

## Run it

```sh
make dev
```

Starts the API (Uvicorn, `--reload`, `127.0.0.1:8765`) and the web dev server
(Vite, `5173`) together; open **http://localhost:5173**. Ctrl-C stops both.

If port 8765 is taken, pick another API port; Vite's `/api` proxy follows it:

```sh
PALLETOPT_API_PORT=8780 make dev            # web stays on 5173
PALLETOPT_API_PORT=8780 PALLETOPT_WEB_PORT=5174 make dev
```

> **Data persistence:** `make dev` stores projects and custom pallets in SQLite at
> `api/data/palletopt.db` (gitignored) by default, so they survive a restart. Set the
> `PALLETOPT_DB` environment variable to point at a different file instead. `make e2e`
> always overrides this with a fresh temp database per run, so it never touches your
> dev data.

> **PYTHONPATH note:** the Makefile does `unexport PYTHONPATH` because a host-level
> `PYTHONPATH` pointing at a different Python's site-packages can break the project's
> `uv`-managed virtualenv. If you ever run a Python command outside `make` (e.g. `uv run
> pytest` by hand), prefix it with `env -u PYTHONPATH` for the same reason.

## Case Designer

Switch the **Case design** mode (top bar) to go from a product size to a case: enter the
product's dimensions/weight, then size the case by **Search** (scans count combinations
for the best board-efficient box), **Fixed** (a specific inside/outside size, with ISO/US
stock and "My cases" presets), or **My cases** (your saved custom cases — Search and Fixed
both let you save a candidate into this library; **My cases** case sizing works on top of a
Fixed inner carton too, but not a Designed one, since a Designed inner always drives case
sizing by Search). The ranked candidate table shows units/case, units/pallet, board use and
badges (best trade-off, proven-optimal, heavy); select a row to see it **In case** (3D, with
walls and dividers) or **On pallet** (the slice 1 solver run against that case). From there
you can save a candidate as a custom case, share a read-only link, or export a PDF report —
the same Save/Open/Share/PDF actions as the Pallet mode above, scoped to the case design.

### Inner cartons

Turn on **Inner carton** (between Product and Case) to add a folding-carton inner — reverse
tuck, straight tuck, seal end or auto-bottom, in a choice of paperboard grades — between the
product and the shipping case. **Fixed** lets you enter a known inner's size directly;
**Designed** has the tool search units-per-inner × inners-per-case combinations the same way
the case search does, up to a request-size cap (over the cap, the units-per-inner and
inners-per-case fields show an inline message naming the limit instead of a raw error). With
an inner on, the candidate table adds units/inner, inner arrangement, inner size and
paperboard-per-unit columns, and **In case** draws both levels — products inside their
inners, inners inside the case.

### On vehicle

Once you have a pallet load (Pallet mode) or a case candidate **On pallet** (Case Designer),
switch to **On vehicle** to see how many identical pallets fit a truck or container: pick a
built-in preset (20'/40'/40' HC/45' HC containers, 53'/48' US dry vans, 13.6 m EU
curtainsider/mega trailer) or add a custom vehicle, with payload, door-opening and inside-size
checks, an optional gap between pallets, and a 3D plan view with the door end marked. **Rank
by units per vehicle** re-sorts the results table by `count × units per pallet` once a vehicle
is selected, so you can see which pallet pattern actually ships the most product. Vehicle
settings round-trip through share links, projects and PDF exports alongside everything else.
Weight distribution and axle loads aren't assessed yet, and mixed pallets can't be loaded
onto a vehicle yet (both later-phase items).

## Mixed pallet

Switch to **Mixed pallet** (top bar) to turn an order into pallets. Enter one row per SKU
(name, length, width, height, weight, quantity, orientation, optional **Max weight on top**
and **Top only**), or bring rows in with **Import CSV file** / **Paste rows** (replace or
append, with per-row errors). Set the **Pallet** and **Limits** (max load height, max gross
weight, and optional **Max off-centre**), and the tool works out how many pallets the order
needs and how to build each one.

- **How pallets are built:** full single-SKU layers first, mixed layers on top, heavy cases
  low. Every case needs at least 75% support from cases whose tops are flush beneath it,
  per-SKU crush limits are respected, and Top only items never carry anything.
- **Results:** a summary (pallets, cases, the theoretical minimum, volume used), then a
  build table where identical pallets are grouped ("B1 × 12"). Each build shows copies,
  layers, height, gross weight, **Off-centre** and SKUs. Select a build for its 3D view (a
  layer slider shows the stack building up) and a layer-by-layer build list. SKUs that can't
  go on any pallet are listed with a reason instead of failing the order.
- **Load balance:** **Off-centre** is the horizontal distance from the load's centre of
  gravity to the centre of the pallet deck (cases treated as uniformly dense). It's always
  shown. Set **Max off-centre** to make the solver keep every stack within that distance at
  every layer, which may cost extra pallets. Leave it blank and results are unchanged. A
  one-layer pallet can't be rebalanced by stacking, so it's still built and marked "over
  limit. Single layer — can't be rebalanced by stacking".
- **Size limits:** up to 150 SKUs, 20,000 cases and 2,000 pallets per order. Orders up to
  4,000 cases rebuild automatically as you edit; larger ones wait for **Build pallets**.
  Results that no longer match the order are dimmed, and exports are disabled until you
  rebuild.
- **Exports:** a PDF for the whole order or a single build (inputs, summary, build table,
  and per-build drawings with the layer list and load centre), a PNG of the 3D view,
  projects and share links.

## Shipping quotes

Every tool can show what a shipment will cost. Quotes only: nothing is booked or bought.

- **No account needed (estimates):** billable weight per carrier (FedEx, UPS, USPS, using the
  2026 DIM divisor 139; USPS applies it only above 1 ft³), Additional Handling / oversize /
  USPS non-standard flags, and for pallets the density, NMFC class (an estimate),
  linear feet and trucks needed for a 53' dry van. Rules and sources are dated in
  `solver/src/palletopt_solver/shipping/rules.py`.
- **Carriers** (top bar): connect your own accounts. **EasyPost**, **USPS** and **FedEx**
  give live parcel rates. **FedEx Freight** (LTL) and **Loadsmart** (truckload) save
  credentials now and show "quotes coming soon" until their API access is confirmed.
  Keys are stored only on the API side in `api/data/credentials.json` (mode 0600, git-ignored),
  never in the browser, projects, share links, PDFs, history or CSV. Carrier error text is
  scrubbed of any key it echoes back.
- **Case design:** *Billable wt* and *Parcel flags* columns; the Shipping panel quotes one case
  or the top 5 and ranks them by shipping cost per unit.
- **Pallet / Mixed pallet:** the Freight panel lists handling units with class and density,
  quotes LTL, truckload (6+ pallets, 10,000+ lb, or on request) and parcel, and compares the
  modes per unit.
- **History and lanes:** saved lanes, a quote history tab and a CSV export (formula-safe).
- **Dev/test:** `PALLETOPT_QUOTES_FAKE=1` enables a fake carrier (used by e2e; never in
  normal use). Other settings: `PALLETOPT_CREDENTIALS` (credential file path),
  `PALLETOPT_ALLOWED_ORIGINS` (browser origins allowed to change settings; `make dev` sets it
  to the web port's origins).

## Tests, lint, e2e, bench

```sh
make test      # solver + api pytest, web vitest
make lint       # ruff (check + format --check) and oxlint + tsc -b
make e2e        # Playwright end-to-end flow (starts the API and web dev server itself)
make bench      # solver performance benchmarks
```

## Repo layout

```
solver/     pure-library pallet-loading solver (no I/O, no web/API imports)
api/        FastAPI app (palletopt_api): /api/solve, /api/case-design, /api/vehicle-load,
            /api/mixed-pallet, PDF reports (/api/report.pdf, /api/case-design/report.pdf,
            /api/mixed-pallet/report.pdf), and the /api/pallets, /api/cases, /api/vehicles,
            /api/projects libraries; shipping: /api/shipping/estimate, /api/quotes/parcel|freight,
            /api/carriers, /api/lanes, /api/quotes/history(.csv)
web/        React + Vite + Three.js front end
e2e/        Playwright end-to-end test for the full browser flow
docs/       specs, plans, reviews, wire-contract examples (docs/contract) and research notes
```

## Docs

Each phase has a design spec (the source of truth for behaviour) and an implementation plan:

| Phase | Spec | Plan |
|---|---|---|
| 1. Pallet (single case) | [spec](docs/superpowers/specs/2026-10-21-pallet-optimizer-design.md) | [plan](docs/superpowers/plans/2026-10-21-pallet-optimizer-slice1.md) |
| 2. Case Designer | [spec](docs/superpowers/specs/2026-10-22-case-designer-design.md) | [plan](docs/superpowers/plans/2026-10-22-case-designer.md) |
| 3. Inner cartons and vehicles | [spec](docs/superpowers/specs/2026-10-22-inner-cartons-vehicles-design.md) | [plan](docs/superpowers/plans/2026-10-22-inner-cartons-vehicles.md) |
| 4. Mixed pallet | [spec](docs/superpowers/specs/2026-10-26-mixed-pallet-design.md) | [plan](docs/superpowers/plans/2026-10-26-mixed-pallet.md) |
| 4.1 Load balance | [spec](docs/superpowers/specs/2026-10-27-mixed-balance-design.md) | (in the spec, §4) |
| 6. Shipping quotes | [spec](docs/superpowers/specs/2026-10-29-shipping-quotes-design.md) | [plan](docs/superpowers/plans/2026-10-29-shipping-quotes.md) |

Wire contracts: `docs/contract/*.example.json` are generated by `scripts/gen_contract.py`;
run `env -u PYTHONPATH uv run python scripts/gen_contract.py --check` to confirm they match
the code.

## Status and next steps

Phases 1–4.1 and 6 (shipping quotes) are merged on `main` and pass the full gate (lint,
typecheck, Python and web test suites, benchmarks, end-to-end tests). The app runs locally
only, with a single user and no accounts.

Shipping-quote provider gates still open (see the spec §3.1a): **FedEx Freight** needs the
request schema from a logged-in FedEx developer account; **Loadsmart** needs quote-API access
from its account manager. Live USPS/FedEx parcel rates need free developer registrations.
The EasyPost, USPS and FedEx parcel adapters are tested against recorded and doc-derived
responses and the fake carrier only; none has yet been checked against a live carrier API.

Next is **Phase 5, the SaaS layer**: accounts and sign-in, organisations with shared case and
pallet libraries, billing and plan limits, hosting with backups and monitoring, and CI on the
GitHub repo. It's waiting on product decisions (sign-in provider, hosting, billing model,
product name and domain). Smaller candidates: mixed pallets on vehicles, manual editing of
cases in the 3D view, and an axle-load check.
