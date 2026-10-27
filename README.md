# Pallet Optimizer

Pallet Optimizer computes case-on-pallet loading arrangements: given a case size/weight,
a pallet and a set of load constraints (max height, max gross weight, overhang/underhang,
max layers), it enumerates the feasible stacking patterns and shows the best ones in an
interactive table with a 3D viewer, so you can pick an arrangement, save it as a project,
share a read-only link, or export a PDF report.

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
Weight distribution and axle loads aren't assessed (a later-phase item, same deferral as
mixed-SKU pallets, which was already out of scope in Phase 2's roadmap).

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
api/        FastAPI app (palletopt_api): /api/solve, /api/pallets, /api/projects, /api/report.pdf
web/        React + Vite + Three.js front end
e2e/        Playwright end-to-end test for the full browser flow
docs/       design spec, plan and architecture reviews
```

## Docs

- Spec: [`docs/superpowers/specs/2026-10-21-pallet-optimizer-design.md`](docs/superpowers/specs/2026-10-21-pallet-optimizer-design.md)
- Plan: [`docs/superpowers/plans/2026-10-21-pallet-optimizer-slice1.md`](docs/superpowers/plans/2026-10-21-pallet-optimizer-slice1.md)
