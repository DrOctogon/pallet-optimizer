<div align="center">

# 📦 Pallet Optimizer

**Plan how product gets packed and shipped: from a single unit, to a case, to a pallet, to a truck, and what it costs to send.**

![Python 3.13](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Three.js](https://img.shields.io/badge/Three.js-3D-000000?logo=threedotjs&logoColor=white)
![Release v0.6.0](https://img.shields.io/badge/release-v0.6.0-2563eb)
![Tests](https://img.shields.io/badge/tests-3%2C100%2B%20passing-16a34a)

<img src="docs/images/mixed-pallet.png" alt="A mixed pallet of eight SKUs built layer by layer in the 3D viewer" width="820">

</div>

---

## What it does

Four tools share one 3D viewer, one project file, read-only share links and PDF reports.

| | Tool | Give it | Get back |
|---|---|---|---|
| 🧱 | **Pallet** | One case size, a pallet, load limits | Every feasible stacking pattern, ranked, with proven-optimal badges |
| 📐 | **Case design** | A product's size and weight | Shipping cases ranked by how well they fill a pallet, with optional inner cartons |
| 🚚 | **On vehicle** | A pallet load and a truck or container | How many pallets fit, with payload, door and height checks |
| 🎨 | **Mixed pallet** | An order of up to 150 SKUs | As few pallets as possible, and a layer-by-layer build list for the warehouse floor |

On top of all four, **shipping quotes** turn a design into a price: billable weight and
surcharge flags with no account, then live parcel rates from your own carrier accounts.

<table>
  <tr>
    <td width="50%"><img src="docs/images/pallet.png" alt="Pallet tool: ranked stacking patterns and a 3D view"><br><sub><b>Pallet:</b> 7 patterns for a 16×12×10 in case on a GMA pallet; the top four are proven optimal.</sub></td>
    <td width="50%"><img src="docs/images/case-design.png" alt="Case Designer: ranked case candidates"><br><sub><b>Case design:</b> candidate cases ranked by units per pallet, with board use and parcel flags.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/vehicle.png" alt="On vehicle: 30 pallets in a 53 ft dry van"><br><sub><b>On vehicle:</b> 30 pallets in a 53' dry van, turned to fit, limited by floor space.</sub></td>
    <td width="50%"><img src="docs/images/freight-quotes.png" alt="Freight panel with LTL, truckload and parcel quotes"><br><sub><b>Freight:</b> NMFC class, linear feet and LTL / truckload / parcel quotes compared per unit (test carrier shown).</sub></td>
  </tr>
</table>

## Quick start

You need [uv](https://docs.astral.sh/uv/) (Python 3.13 is pinned in `.python-version`) and Node 22+.

```sh
make setup   # Python workspace, web and e2e packages, Playwright's Chromium
make dev     # API on 127.0.0.1:8765 + web on 5173
```

Open **http://localhost:5173**. Ctrl-C stops both servers.

> [!NOTE]
> Projects and custom pallets, cases and vehicles are saved in SQLite at `api/data/palletopt.db`
> (git-ignored), so they survive a restart. Point `PALLETOPT_DB` at another file to use a different
> database. Ports busy? `PALLETOPT_API_PORT=8780 PALLETOPT_WEB_PORT=5180 make dev`.

## How it fits together

```mermaid
flowchart LR
    W["🖥️ Web app<br/>React · Three.js · zustand"] -- "/api (JSON)" --> A["⚡ API<br/>FastAPI"]
    A --> S["🧮 Solver<br/>pure Python, no I/O"]
    A --> D[("🗄️ SQLite<br/>projects · libraries<br/>lanes · quote history")]
    A --> R["📄 PDF reports"]
    A --> K["🔐 credentials.json<br/>API side only, 0600"]
    A -- "allow-listed HTTPS" --> C["📮 EasyPost · USPS · FedEx"]
```

- **`solver/`** is a plain library: pallet patterns (raster-point recursive partitioning; a pattern
  is *proven optimal* when it reaches the layer upper bound or an exact CP-SAT check confirms it), case and inner-carton search, vehicle
  loading, the mixed-pallet builder and the shipping-estimate rules. No web or API imports.
- **`api/`** wraps the solver in FastAPI, stores projects and libraries in SQLite, renders PDFs and
  talks to carriers. Carrier keys never leave it.
- **`web/`** is the React app. Wire types are zod schemas checked against generated contract
  files in [`docs/contract/`](docs/contract/), so the two sides can't drift.

## Features in depth

<details>
<summary><b>🧱 Pallet</b>: one case size on a pallet</summary>

Given a case size and weight, a pallet and load limits (max height, max gross weight,
overhang/underhang, max layers), the solver enumerates the feasible stacking patterns and ranks
them. Each result shows cases per pallet and per layer, layers, height, gross weight, cube and area
use, pattern family (column, two-block, pinwheel, guillotine, optimized), stacking (column or
interlock) and badges. View it in 3D or top, front and side views with a layer slider, compare up
to three patterns side by side, and export a PDF or PNG.
</details>

<details>
<summary><b>📐 Case design</b>: from a product size to a shipping case</summary>

Enter the product's dimensions and weight, then size the case by:

- **Search:** scans count combinations for the best board-efficient box.
- **Fixed:** a specific inside or outside size, with ISO/US stock and "My cases" presets.
- **My cases:** your saved custom cases. Search and Fixed can both save a candidate into this
  library. My cases sizing works on top of a Fixed inner carton too, but not a Designed one, since
  a Designed inner always drives case sizing by Search.

The ranked table shows units per case, units per pallet, board use, billable weight, parcel flags
and badges (best trade-off, proven optimal, heavy). Select a row to see it **In case** (3D, with
walls and dividers), **On pallet** (the pallet solver run against that case) or **On vehicle**.
Save, Open, Share and PDF work the same as in the Pallet tool.

**Inner cartons.** Turn on *Inner carton* to add a folding-carton inner (reverse tuck, straight
tuck, seal end or auto-bottom, in a choice of paperboard grades) between product and case.
*Fixed* takes a known inner size; *Designed* searches units-per-inner × inners-per-case the same
way the case search does, up to a request-size cap (over the cap, the fields say which limit was
hit instead of showing a raw error). With an inner on, the table adds units per inner, inner
arrangement, inner size and paperboard per unit, and *In case* draws both levels.
</details>

<details>
<summary><b>🚚 On vehicle</b>: identical pallets in a truck or container</summary>

From a pallet load (Pallet tool) or a case candidate *On pallet* (Case design), switch to
**On vehicle** to see how many identical pallets fit:

- Built-in presets: 20', 40', 40' HC and 45' HC containers, 53' and 48' US dry vans, and the
  13.6 m EU curtainsider and mega trailer. Or add your own vehicle.
- Payload, door-opening and inside-size checks, an optional gap between pallets, and a 3D plan
  with the door end marked in amber.
- **Rank by units per vehicle** re-sorts the results by `count × units per pallet`, so you can see
  which pattern actually ships the most product.

Vehicle settings round-trip through share links, projects and PDFs. Weight distribution and axle
loads aren't assessed yet, and mixed pallets can't go on a vehicle yet.
</details>

<details>
<summary><b>🎨 Mixed pallet</b>: an order of many SKUs</summary>

Enter one row per SKU (name, length, width, height, weight, quantity, orientation, optional
**Max weight on top** and **Top only**), or bring rows in with **Import CSV file** or
**Paste rows** (replace or append, with per-row errors). Set the pallet and limits (max load
height, max gross weight, optional **Max off-centre**) and the tool works out how many pallets the
order needs and how to build each one.

- **How pallets are built:** full single-SKU layers first, mixed layers on top, heavy cases low.
  Every case needs at least 75% support from flush case tops beneath it, per-SKU crush limits are
  respected, and Top only items never carry anything.
- **Results:** a summary (pallets, cases, the theoretical minimum, volume used) and a build table
  where identical pallets are grouped ("B1 × 12"), each with copies, layers, height, gross
  weight, off-centre and SKUs. Select a build for its 3D view, with a layer slider showing the stack
  going up, and a layer-by-layer build list. SKUs that can't go on any pallet are listed with a
  reason instead of failing the order.
- **Load balance:** *Off-centre* is the horizontal distance from the load's centre of gravity to
  the centre of the deck (cases treated as uniformly dense), and it's always shown. Set
  **Max off-centre** to keep every stack within that distance at every layer, which may cost extra
  pallets. A one-layer pallet can't be rebalanced by stacking, so it's still built and marked
  "over limit".
- **Size limits:** up to 150 SKUs, 20,000 cases and 2,000 pallets per order. Orders up to 4,000
  cases rebuild as you edit; larger ones wait for **Build pallets**. Results that no longer match
  the order are dimmed and exports stay disabled until you rebuild.
- **Exports:** a PDF for the whole order or one build (inputs, summary, build table, per-build
  drawings with the layer list and load centre), a PNG of the 3D view, projects and share links.
</details>

<details>
<summary><b>📮 Shipping quotes</b>: what it costs to send</summary>

Every tool can show what a shipment will cost. Quotes only: nothing is booked or bought.

- **No account needed (estimates):** billable weight per carrier (FedEx, UPS and USPS, using the
  2026 DIM divisor of 139; USPS applies it only above 1 ft³), Additional Handling, oversize and
  USPS non-standard flags, and for pallets the density, NMFC class (an estimate), linear feet and
  trucks needed for a 53' dry van. Every rule and its source is dated in
  [`rules.py`](solver/src/palletopt_solver/shipping/rules.py).
- **Carriers** (top bar): connect your own accounts. **EasyPost**, **USPS** and **FedEx** give
  parcel rates. **FedEx Freight** (LTL) and **Loadsmart** (truckload) save credentials now and
  show "quotes coming soon" until their API access is confirmed.
- **Case design:** *Billable wt* and *Parcel flags* columns, plus a Shipping panel that quotes one
  case or the top 5 and ranks them by shipping cost per unit.
- **Pallet and Mixed pallet:** a Freight panel that lists handling units with class and density,
  quotes LTL, truckload (at 6+ pallets, 10,000+ lb, or on request) and parcel, and compares the
  modes per unit.
- **History and lanes:** saved lanes, a quote history tab and a CSV export that can't run
  spreadsheet formulas.

**Your keys stay on the server.** They are stored only in `api/data/credentials.json` (mode 0600,
git-ignored), never in the browser, projects, share links, PDFs, history or CSV. Carrier error
text is scrubbed of any key it echoes back, outbound calls go only to each carrier's allow-listed
hosts, and changes to carrier settings are accepted only from the app's own origin.

| Setting | Does |
|---|---|
| `PALLETOPT_CREDENTIALS` | Path of the credential file |
| `PALLETOPT_ALLOWED_ORIGINS` | Browser origins allowed to change settings (`make dev` sets it to the web port's origins) |
| `PALLETOPT_QUOTES_FAKE=1` | Enables a fake test carrier. Used by e2e and screenshots; never in normal use |

</details>

## Development

```sh
make test    # solver + API (pytest) and web (Vitest)
make lint    # ruff check + format check, oxlint, tsc -b
make e2e     # Playwright end-to-end flows (starts the API and web itself, fresh temp DB)
make bench   # solver performance benchmarks
```

Last full run (v0.6.0): **1,767** Python tests, **1,346** web tests, **31** benchmarks and **11**
end-to-end flows passing, and the contract files match the code
(`env -u PYTHONPATH uv run python scripts/gen_contract.py --check`).

> [!TIP]
> The Makefile unsets `PYTHONPATH`, because a host-level `PYTHONPATH` that points at another
> Python's site-packages can break the uv-managed virtualenv. Outside `make`, prefix Python
> commands with `env -u PYTHONPATH` (e.g. `env -u PYTHONPATH uv run pytest`).

## Repo layout

```
solver/   pallet-loading solver library (pure: no I/O, no web or API imports)
api/      FastAPI app (palletopt_api)
            solve · case-design · vehicle-load · mixed-pallet · PDF reports
            libraries: pallets · cases · vehicles · projects
            shipping: estimate · quotes (parcel, freight) · carriers · lanes · history (+ CSV)
web/      React + Vite + Three.js front end (see web/README.md)
e2e/      Playwright end-to-end tests
scripts/  dev server runner, contract generator
docs/     specs, plans, reviews, wire contracts, research, screenshots (see docs/README.md)
```

## Docs

Each phase has a design spec (the source of truth for behaviour) and the plan it was built from.
The full map, including reviews, wire contracts and research, is in [`docs/README.md`](docs/README.md).

| Phase | Spec | Plan |
|---|---|---|
| 1. Pallet | [spec](docs/superpowers/specs/2026-10-21-pallet-optimizer-design.md) | [plan](docs/superpowers/plans/2026-10-21-pallet-optimizer-slice1.md) |
| 2. Case design | [spec](docs/superpowers/specs/2026-10-22-case-designer-design.md) | [plan](docs/superpowers/plans/2026-10-22-case-designer.md) |
| 3. Inner cartons and vehicles | [spec](docs/superpowers/specs/2026-10-22-inner-cartons-vehicles-design.md) | [plan](docs/superpowers/plans/2026-10-22-inner-cartons-vehicles.md) |
| 4. Mixed pallet | [spec](docs/superpowers/specs/2026-10-26-mixed-pallet-design.md) | [plan](docs/superpowers/plans/2026-10-26-mixed-pallet.md) |
| 4.1 Load balance | [spec](docs/superpowers/specs/2026-10-27-mixed-balance-design.md) | in the spec, §4 |
| 6. Shipping quotes | [spec](docs/superpowers/specs/2026-10-29-shipping-quotes-design.md) | [plan](docs/superpowers/plans/2026-10-29-shipping-quotes.md) |

## Status and roadmap

**v0.6.0:** Phases 1–4.1 and 6 are merged on `main`. The app runs locally, for one user, with no
accounts.

Open on shipping quotes:

- [ ] **Live carrier checks.** The EasyPost, USPS and FedEx parcel adapters are tested against
  recorded and doc-derived responses and the fake carrier only; none has been run against a live
  carrier API yet. Live USPS and FedEx rates need free developer registrations.
- [ ] **FedEx Freight (LTL):** needs the request schema from a logged-in FedEx developer account.
- [ ] **Loadsmart (truckload):** needs quote-API access from its account manager.

Next up:

- [ ] **Phase 5, the SaaS layer:** accounts and sign-in, organisations with shared case and pallet
  libraries, billing and plan limits, hosting with backups and monitoring, and CI. Waiting on
  product decisions: sign-in provider, hosting, billing model, product name and domain.
- [ ] Mixed pallets on vehicles
- [ ] Moving cases by hand in the 3D view
- [ ] An axle-load check
