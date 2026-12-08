# Pallet Optimizer — Product Roadmap & Slice 1 Design Spec

**Status:** **Approved v2** — Tyler approved the spec and confirmed all §0.2 defaults on 2026-10-21. v2 applies the architect, product and solver reviews (`specs/reviews/`, triage in §16). Approach B (raster-point recursive partitioning) and the three-part architecture approved by Tyler 2026-10-21. §0.2 defaults were proposed after a timed-out question round and **confirmed by Tyler 2026-10-21**. **Shipped: merged to `main` on 2026-10-22 (slice 1, `043b56f`).**

**Reference:** TOPS Pro 6.50 User Guide (628 pp.), digested into `docs/research/tops-pro-6.50-feature-digest.md`. Feasibility spikes: `docs/research/spike_layer.py`, `docs/research/spike_exact.py` (throwaway; results in §13).

---

## 0. Decisions

### 0.1 Owner decisions (answered 2026-10-21)

| # | Decision | Answer |
|---|---|---|
| D1 | Product | Commercial SaaS competing with TOPS Pro / Cape Pack |
| D2 | Target customers | CPG packaging engineers, 3PLs/warehouses, small-to-mid shippers (all) |
| D3 | Differentiator | Modern web UX + fast 3D + shareable links |
| D4 | Platform | Web app: browser UI with interactive 3D, Python solver API |
| D5 | Stack | Python (FastAPI, NumPy, OR-Tools) backend; React + TypeScript + Three.js frontend |
| D6 | Capabilities | All four (single-SKU pallet, product-in-case, mixed-SKU, vehicle + stacking strength), sequenced as phases (§2) |
| D7 | First slice | Solver core + single-SKU web app; single-user, local only; no auth/billing |
| D8 | Plan depth | Roadmap of every phase; step-by-step TDD tasks for slice 1 only |
| D9 | Location | New local git repo `~/workspace/pallet-optimizer` |
| D10 | Solver approach | B: raster-point guillotine DP + five-block (first-order non-guillotine) search, with exact CP-SAT proof phase; named block patterns as fast families |

### 0.2 Defaults (confirmed by Tyler 2026-10-21)

| # | Decision | Default |
|---|---|---|
| R1 | Units | Store metric (mm, kg); per-project display toggle imperial (in, lb) / metric |
| R2 | Pattern families | column, two-block, pinwheel (4/5-block), guillotine-optimal, optimized (five-block w/ guillotine sub-blocks + CP-SAT) |
| R3 | Outputs | PDF report, PNG snapshot, read-only share link (state in URL fragment) |
| R4 | Pallets | Standard presets (§4.4) + custom pallets saved locally |
| R5 | Name | `pallet-optimizer` (repo), Python packages `palletopt_solver` / `palletopt_api`, web package `palletopt-web` |

---

## 1. Goal, users, success

**Goal of the product:** the fastest way for a packaging or logistics person to get a correct, provably-good pallet configuration, see it in 3D, and share it with a link — replacing dated desktop tools (TOPS Pro, Cape Pack).

**Goal of slice 1:** a local web app where a user enters one case (shipcase) and one pallet plus limits, and within ~1 second sees a ranked list of pallet configurations, inspects any of them in an interactive 3D view, saves it as a project, exports a PDF/PNG, and copies a share link that reproduces the exact view.

**Slice 1 success criteria (all must hold):**
1. Worked example: pallet 48×40 in, 6 in tall, 48 lb; case 16×12×10 in, 22 lb, upright only; max load height 60 in; max gross 2200 lb; zero overhang → top solution is **10 cases/layer × 5 layers = 50 cases**, load height 56 in, gross 1148 lb, two-block pattern, column-stacked, `proven_optimal=true` (10 = UB). (Hand-verifiable: 40 = 16+12+12 → one row of 4 rotated + two rows of 3.)
2. Non-guillotine instances (dimensions in mm; pallet = container, overhang 0, height/weight limits non-binding; proven optimal by CP-SAT in §13): container 41×41 / case 13×7 → **18**; 45×34 / 12×3 → **41**; 41×31 / 13×3 → **32**; 42×26 / 9×4 → **30** (needs the exact phase) cases per layer.
3. The full solver never returns a layer count above the exact optimum and matches it on 100% of the committed oracle fixture (§11.1).
3a. Interlock: for the criterion-1 input, the solver also returns a `two_block`/`interlock` solution with 50 cases whose layer B ≠ layer A and whose `bridging_ratio` > 0.
4. Benchmarks on Tyler's Mac (M-series), all three uprights allowed, warm process: **standard** set (footprint dims ≥150 mm on any preset) ≤ 1.0 s per solve; **small** set (101×76×80 mm on GMA 48×40) ≤ 2.0 s; **pathological** (61×41×30 mm on GMA 48×40) ≤ 3.0 s with `search_complete=false` allowed. If an implementation misses a target, stop and report; don't loosen the target silently.
5. Same input → identical solver output (JSON-equal excluding `meta.timings_ms`), so share links reproduce exactly.
6. 3D view stays interactive (≥30 fps orbit) at 10,000 cases — verified manually with the dev-only FPS overlay (`?debug=1`) in the final task.
7. End-to-end Playwright test passes: enter inputs → solutions → select → 3D canvas → share link round-trip → PDF download.

---

## 2. Product roadmap (phases)

Each phase is its own spec → plan → build cycle. Only Phase 1 is detailed here.

| Phase | Scope (one line) | TOPS reference chapters |
|---|---|---|
| **1. Solver core + single-SKU pallet web app** (this spec) | Case→pallet optimizer, ranked solutions, 3D, projects, PDF/PNG, share links | Ch.2, Ch.3 (partial), App. D (block patterns), App. I |
| 2. Product-in-case design | Primary packages (cuboid/cylinder) into shipcases with case-style wall allowances, inside↔outside dims, case-size sweep ranked by resulting pallet efficiency; staggered pattern for round containers | Ch.3 exercises 1–3, Ch.12, App. E |
| 3. Mixed-SKU pallets | Automatic mixed-pallet builder (by layer / by column) with SKU quantities, heavy-bottom and crush rules, plus a manual 3D editor (drag, snap, rotate, duplicate) | Ch.6, Ch.7, Ch.5 |
| 4. Vehicles + stacking strength | Pallets into trailers/containers (presets, weight limits, double-stacking, "optimize to vehicle") and corrugated stacking strength (simplified McKee BCT, environmental derating, safety factor, max loads high) | Ch.9, App. B vehicle dialogs |
| 5. SaaS platform | Auth, organizations/workspaces, Stripe billing, hosted short share links, deployment, telemetry | Ch.15, Ch.19 (multi-user analogue) |
| 6. Integrations | Public REST API keys, CSV/Excel SKU import, robotic palletizer per-layer export, ERP/WMS connectors | App. H, Ch.3 robotic export |

---

## 3. Clean-room rule (applies to every phase)

TOPS Pro is a competitor's copyrighted product. The guide is used **only** to learn the feature surface and domain vocabulary. No text, screenshots, icons, report layouts, proprietary formats, or constants unique to TOPS may be copied into code, UI, docs, or tests. Public engineering knowledge (block pattern names, the published McKee formula, ISO pallet sizes, operations-research literature) is fine. The word "TOPS" must not appear in product UI. `docs/research/` is internal.

---

## 4. Domain model (slice 1)

### 4.1 Units and numeric representation
- **API and storage:** lengths in millimetres (`float`, ≤3 decimals), weights in kilograms (`float`).
- **Solver geometry:** every length is quantized once on entry to **integer micrometres**, `q(mm) = int(round(mm * 1000))`, and every weight to **integer milligrams**, `qw(kg) = int(round(kg * 1_000_000))`. All geometric/weight comparisons, floor divisions, raster points, and placements are integers; outputs convert back to mm/kg at the boundary. Decimal inches to 0.01 in are exact in µm (0.01 in = 254 µm).
- **Never allocate arrays indexed by a raw length** (1.2 m = 1,200,000 µm). Index lookups use `np.searchsorted(R, v, side="right") - 1` on the raster array.
- **Display:** imperial = inches (2 dp) and pounds (1 dp); metric = mm (1 dp) and kg (1 dp). 1 in = 25.4 mm exactly; 1 lb = 0.45359237 kg exactly.
- **Imperial input parser** accepts `17.25`, `17 1/4`, `17-1/4`, `1/2`.

### 4.2 Entities

```
Case            id (string|null; client-assigned uuid4, ignored by the solver; reserved for multi-SKU phases)
                length_mm, width_mm, height_mm      (as the case sits upright, "this side up" = height vertical)
                weight_kg
                allowed_upright: list of "H" | "W" | "L"   (which case dimension may be vertical; default ["H"])
Pallet          name, length_mm (x axis), width_mm (y axis), height_mm, weight_kg
Constraints     max_load_height_mm        (includes pallet height; required)
                max_gross_weight_kg       (includes pallet weight; required)
                max_overhang_mm           {length, width}  per side, ≥0, default {0, 0}
                max_underhang_mm          {length, width}  per side, ≥0 or null (null = no limit), default {null, null}
                max_layers                int ≥1 or null (default null)
Inputs          schema_version (int, =1), mode ("single_sku_case"), case, pallet, constraints
Project         id (uuid4), name, unit_system ("imperial"|"metric"), inputs: Inputs,
                selected_solution_key (string|null), version (int ≥1, optimistic concurrency), created_at, updated_at
```

`SolveRequest` = `Inputs`. The API rejects (422) any `schema_version`/`mode` pair it doesn't recognise, both on requests and when loading stored rows (stored-row mismatch → 500 `{error: "unsupported_project_schema"}`, logged). It never silently coerces. Later phases add new `mode` values and/or bump `schema_version`.

Upright → footprint mapping (footprint `a × b`, vertical `h`): `H` → (L, W, H); `W` → (L, H, W); `L` → (W, H, L).

### 4.3 Validation (both API and solver)
All lengths > 0 and ≤ 20,000 mm; case weight > 0 and ≤ 10,000 kg; pallet weight ≥ 0; `max_load_height_mm > pallet.height_mm`; `max_gross_weight_kg > pallet.weight_kg`; overhang ≥ 0; underhang ≥ 0 or null; `allowed_upright` non-empty with no duplicates. Violations → HTTP 422 with field paths.

**Problem-size limits (build-time amendment 2026-10-22, from the whole-branch review).** Case and pallet length/width/height are ≥ 1 mm. For every allowed upright (footprint `p × q`, height `h`, in µm) on the container `Lc × Wc` (§5.1), the request is rejected with 422 when any of these hold: `⌊Lc·Wc / (p·q)⌋ > MAX_CASES_PER_LAYER`; `⌊Lc·Wc / (p·q)⌋ · ⌊(max_load_height − pallet.height) / h⌋ > MAX_CASES_PER_PALLET`; or the raster-point estimate `min((D//p'+1)·(D//q'+1), D//gcd(p,q)+1)` for either container axis `D` exceeds `MAX_RASTER_POINTS_PER_AXIS`. Values set by measurement (2026-10-22): `MAX_CASES_PER_LAYER = 1,200`, `MAX_CASES_PER_PALLET = 50,000`, `MAX_RASTER_POINTS_PER_AXIS = 1,220` (the provisional 2,500 / 5,000 missed the target; 1,220 is the smallest raster cap that keeps the §1.4 pathological input legal). Target: the slowest input inside the limits solves in ≤ 3.0 s (the pathological target, §1.4). The 422 detail loc is `["case"]` and the message names the upright and the limit in plain words. Reason: without a bound, small cases (e.g. 20×15×10 mm on GMA) take 14 s, and smaller ones never finish; auto-solve on a debounce makes that reachable while typing.

### 4.4 Pallet presets (read-only; height/weight are typical values the user can override per project)

| Key | Name | L × W (mm) | H (mm) | Weight (kg) |
|---|---|---|---|---|
| `gma-48x40` | GMA 48×40 in | 1219.2 × 1016 | 152.4 | 21.8 |
| `eur-1` | EUR 1 (EPAL) 1200×800 | 1200 × 800 | 144 | 25.0 |
| `iso-1200x1000` | ISO 1200×1000 | 1200 × 1000 | 144 | 30.0 |
| `au-1165` | Australian 1165×1165 | 1165 × 1165 | 150 | 30.0 |
| `us-half-48x20` | US half 48×20 in | 1219.2 × 508 | 152.4 | 11.0 |
| `us-quarter-24x20` | US quarter 24×20 in | 609.6 × 508 | 152.4 | 6.0 |
| `eur-6` | EUR 6 half 800×600 | 800 × 600 | 144 | 10.0 |
| `eur-quarter` | Quarter 600×400 | 600 × 400 | 144 | 5.0 |

Tests must not treat preset heights/weights as industry facts; they're editable defaults.

### 4.5 New-project defaults
Imperial: max load height 60 in (1524 mm), max gross 2200 lb (997.9032 kg), preset `gma-48x40`. Metric: 1500 mm, 1000 kg, preset `eur-1`. Overhang 0, underhang null, max layers null.

**Starter case** (so the first screen already shows a real result): a new project is pre-filled with the §1 criterion-1 case — 16 × 12 × 10 in (406.4 × 304.8 × 254 mm), 22 lb (9.97903214 kg), upright `H` only — in both unit systems, and the project name defaults to "Untitled project".

---

## 5. Solver design (`palletopt_solver`)

Pure Python 3.13 library: NumPy and OR-Tools; pydantic v2 for models (shared with the API). No I/O, no web imports, no global mutable state, no wall-clock-dependent results.

### 5.1 Pipeline
Public entry point: `solve(request: SolveRequest, *, exact_phase: bool = True, budget_cells: int = BUDGET_CELLS) -> SolveResult`. The keyword-only arguments are for tests and benchmarks and are not exposed by the API.

An upright whose `(sorted footprint, h)` duplicates an earlier upright's is skipped (e.g. a cube runs once, as H).

For each allowed upright `u` (order H, W, L):
1. Footprint `a × b`, vertical `h`. Container `Lc = q(pallet.L) + 2·q(oh.length)`, `Wc = q(pallet.W) + 2·q(oh.width)`.
2. **Layer search** (§5.2) → set of distinct layer layouts, each labelled with a family.
3. For each layout: **stacking** (§5.4) for stack modes `column` and, when effective, `interlock`.
4. Metrics (§5.5) and filters (underhang).
Then merge across uprights, **rank** (§5.6), and truncate to 50.

### 5.2 Layer search (manufacturer's pallet loading problem, identical rectangles with 90° rotation)
- **Raster points** `R(D) = sorted{ r·a + s·b ≤ D : r, s ≥ 0 integers }` (normal-pattern principle: an optimal packing exists with every item corner at such coordinates). Square footprints use one generator.
- **Upper bound** `UB = floor(Lc* · Wc* / (a·b))`, where `Lc* = max R(Lc)`, `Wc* = max R(Wc)`.
- **Homogeneous fill** `g0(x, y) = max(⌊x/a⌋·⌊y/b⌋, ⌊x/b⌋·⌊y/a⌋)`; ties choose `a` along x.
- `floor_idx(v)` = index of the largest raster point ≤ v (values at non-raster dimensions equal the value at that point).

Correctness basis: for identical rectangles with 90° rotation, some optimal packing (guillotine or not) has every item corner on raster points (Herz 1972; Christofides & Whitlock 1977; Scheithauer & Terno 1996; Birgin, Lobato & Morabito 2010, *J. Oper. Res. Soc.*, which this five-block design follows). This justifies the UB, the raster-only search, and "CP-SAT OPTIMAL over raster placements ⇒ optimal over all packings".

Families (each returns its best layout, or **no layout** if its candidate set is empty; ties are broken by the first-found in the fixed iteration order stated):
1. **column** — `g0(Lc, Wc)` as a grid from the origin.
2. **two_block** — one straight cut at raster position `x ∈ R(Lc), 0 < x < Lc` (vertical cuts first, ascending), then horizontal cuts `y ∈ R(Wc)` ascending; each side filled homogeneously.
3. **pinwheel** — five-block partition with homogeneous blocks (centre may be empty → classic 4-block pinwheel). Partition for `0 < x1 < x2 < Lc`, `0 < y1 < y2 < Wc`, all raster points:
   `B1=[0,x1]×[0,y2]`, `B2=[x1,Lc]×[0,y1]`, `B3=[x2,Lc]×[y1,Wc]`, `B4=[0,x2]×[y2,Wc]`, `B5=[x1,x2]×[y1,y2]`. Iterate x1 asc, x2 asc, y1 asc, y2 asc. **No symmetry reduction** (raster sets are not symmetric about the centre, so mirrored partitions are not equivalent). If either axis has fewer than 2 strictly-interior raster points, the family returns no layout (never an error; e.g. container 13×8 with a 4×4 footprint). A partition whose total is 0 is never emitted.
4. **guillotine** — exact guillotine DP over the raster grid: `G[i,j] = max(g0, max over vertical cuts x' ≤ x/2 of G[x'] + G[floor_idx(x−x')], same for horizontal)`; store the argmax for reconstruction. Vectorize over j (vertical cuts) as in the spike.
5. **optimized** — the best of (i) the same five-block partition as (3) with each block valued by `G` (guillotine-optimal sub-blocks, reconstructed via the stored argmaxes) and (ii) the exact-phase layout (§5.3), preferring (i) on equal counts. Emitted only if its count is strictly greater than every one of families 1–4.

Families 3 and 5 share **one five-block enumeration pass** that evaluates both block valuations (g0-sum and G-sum) on the same (x1, x2, y1, y2) cells.

**Work budgets (deterministic, per solve request):**
- Five-block: a total of `BUDGET_CELLS = 120_000_000` evaluated (x1,x2,y1,y2) cells per request, split evenly across the uprights that run the pass. Enumeration stops in the fixed order when an upright's share is spent → `search_complete=false`. (Spike throughput ≈ 140 M cells/s → ≈0.9 s worst case.)
- Guillotine/optimized/exact are skipped for an upright when `len(R(Lc)) · len(R(Wc)) > 60_000` (spike: 320×225 = 72,000 points took 0.56 s) → `search_complete=false`; column, two-block and pinwheel still run (pinwheel subject to the budget).
- No wall-clock limits affect results; `timings_ms` is informational.

### 5.3 Exact phase (CP-SAT)
Run only when best count < UB and candidate placements (`Σ over both orientations of positions on the raster grid that fit`) ≤ 2,500. Model (amended 2026-10-21 during build, see ledger): one Boolean per candidate placement; for every raster grid cell `[Rx[i], Rx[i+1]] × [Ry[j], Ry[j+1]]`, `AddAtMostOne` over the placements covering it (two raster-cornered rectangles overlap iff they share a raster cell, because R is closed under adding a or b); maximize count, constraint count ≤ UB, hint = the best heuristic layout's placements (value 1 only). Parameters: `num_workers=1`, `random_seed=0`, `linearization_level=2`, `max_deterministic_time=2.0` (deterministic). (The original `AddNoOverlap2D` model stayed FEASIBLE-only on 42×26/9×4 within this budget; the coverage model proves all 65 oracle instances optimal in ≤0.34 s.) If status OPTIMAL → `proven_optimal=true` on every solution of that upright whose `cases_per_layer` equals the proven optimum. A strictly better CP-SAT result is candidate (ii) of the `optimized` family. Solutions whose `cases_per_layer` = UB are also `proven_optimal=true`. Otherwise (exact phase disabled, skipped, or not OPTIMAL) `proven_optimal=false`.

### 5.4 Stacking
- Placements are reported relative to the pallet: the layout bounding box is centred on the pallet (pallet occupies `[0, L] × [0, W]`; overhanging placements have negative or > L/W coordinates). Integer centring: `offset_x = (L − bbox_L) // 2` in µm (likewise y).
- Per-side protrusion: `left = −x_min`, `right = x_max − L` (likewise width). Reported `overhang_mm.length = max(left, right)` (negative ⇒ the load sits inside the pallet edge). `underhang_mm.length = max(0, −min(left, right))`. Because `bbox_L ≤ Lc`, `max(left, right) = ceil((bbox_L − L)/2) ≤ oh.length` always holds.
- `layers k = min(⌊(H_max − H_pallet) / h⌋, ⌊(W_max − W_pallet) / (n · w_case)⌋, max_layers or ∞)` in integer µm/mg; full layers only in slice 1. If k = 0 → no solution for that layout (see §5.7 reasons).
- `limiting_factor` ∈ {`height`, `weight`, `max_layers`} = the term achieving the min (ties: height > weight > max_layers).
- **Stack modes:** `column` (all layers identical) is always produced. `interlock` is produced for a layout when at least one of the transforms about the layout's bounding-box centre — `rotate_180`, `mirror_length`, `mirror_width`, evaluated in that order — yields a placement set different from the untransformed layer. Among those differing transforms, pick the one with the highest **bridging ratio** (fraction of layer-B cases whose footprint overlaps ≥2 layer-A cases by positive area); ties are broken by first-found in the order above. If every transform yields an identical placement set, no `interlock` solution is emitted for that layout. Layer sequence: A, B, A, B, … from the bottom (layer 1 = A). With 1 layer an interlock solution is not emitted.

### 5.5 Solution metrics
`solution_key` (`"{upright}|{family}|{stack_mode}"`, unique per result), upright, family, stack_mode, interlock_transform|null, cases_per_layer, layers, cases_per_pallet, load_length_mm, load_width_mm (bounding box), load_height_mm (`H_pallet + k·h`), gross_weight_kg, overhang_mm {length, width} and underhang_mm {length, width} (§5.4), area_efficiency (`n·a·b / (L·W)`, may exceed 1 with overhang), cube_efficiency (`n·k·(a·b·h) / (L·W·(H_max − H_pallet))`), bridging_ratio, limiting_factor, layer_upper_bound, proven_optimal, layer_a and layer_b placements (`[{x_mm, y_mm, dx_mm, dy_mm}]`), layer_sequence.

### 5.6 Dedup, filter, rank
- **Dedup** happens at the **layer stage, before stacking** (between §5.1 steps 2 and 3), per upright: layer layouts with identical normalized placement sets (translated so the bbox min is 0) keep the simplest family (column < two_block < pinwheel < guillotine < optimized). Column and interlock solutions built from one surviving layout are never merged.
- **Underhang filter:** drop solutions whose `underhang_mm` exceeds `max_underhang` on either axis; count them in `meta.hidden_by_underhang`.
- **Rank** (default order; UI may re-sort): cases_per_pallet desc → load_height asc → family simplicity asc → stack_mode (column before interlock) → upright order (H, W, L). Truncate to 50.

### 5.7 Result envelope
`SolveResult { solver_version, solutions[], meta { search_complete, hidden_by_underhang, infeasible: [{upright, reason}], timings_ms (informational only; excluded from determinism comparisons) } }`. An `infeasible` entry is recorded for each upright that yields zero solutions, with the first applicable reason in this order: `NO_FIT` (footprint doesn't fit the container in either rotation), `CASE_TOO_TALL` (`h > H_max − H_pallet`), `LAYER_TOO_HEAVY` (even the best layout's single full layer exceeds the weight allowance; slice 1 builds full layers only), `ALL_HIDDEN_BY_UNDERHANG`. Zero solutions is a 200 response, not an error.

---

## 6. API (`palletopt_api`, FastAPI)

Bind `127.0.0.1:8765`. The web dev server proxies `/api` (no CORS in slice 1).

| Method | Path | Body → Response |
|---|---|---|
| GET | `/api/health` | → `{status: "ok", solver_version}` |
| POST | `/api/solve` | `Inputs` (§4.2) → `SolveResult` |
| GET | `/api/pallets` | → `{presets: Pallet[], custom: CustomPallet[]}` |
| POST | `/api/pallets` | `Pallet` → 201 `CustomPallet{id,...}` |
| DELETE | `/api/pallets/{id}` | → 204; unknown → 404 |
| GET | `/api/projects` | → `ProjectSummary[]` (id, name, updated_at), newest first |
| POST | `/api/projects` | `ProjectIn` → 201 `Project` |
| GET/PUT/DELETE | `/api/projects/{id}` | full-document replace on PUT; 404 if unknown |
| POST | `/api/report.pdf` | `{project_name?, unit_system, inputs, solution_key, snapshot_png_base64?}` → `application/pdf` |

The report endpoint **re-solves server-side** and never trusts client geometry; an unknown `solution_key` → 404. Snapshot ≤ 5 MB decoded, PNG signature checked, else 422.

**Concurrency:** `PUT /api/projects/{id}` body carries the `version` the client last read. Mismatch → 409 `{error: "version_conflict", current_version}`; success increments `version` and returns the new document. POST creates with `version = 1`.

**Errors:** any unhandled exception in a handler → 500 `{error: "solve_failed"}` for `/api/solve` and `/api/report.pdf`, `{error: "internal_error"}` elsewhere; the traceback is logged server-side only, never returned. `budget_cells`/`exact_phase` stay private because slice 1 has one tier; revisit when plan-based limits exist (Phase 5).

---

## 7. Persistence
SQLite via stdlib `sqlite3`; file at `$PALLETOPT_DB` (default `api/data/palletopt.db`, gitignored). Tables `projects(id TEXT PK, name TEXT NOT NULL, unit_system TEXT NOT NULL, inputs_json TEXT NOT NULL, selected_solution_key TEXT, version INTEGER NOT NULL DEFAULT 1, created_at TEXT, updated_at TEXT)` and `custom_pallets(id TEXT PK, name, length_mm, width_mm, height_mm, weight_kg, created_at)`; `schema_version` table; `CREATE TABLE IF NOT EXISTS` on startup. `inputs_json` carries its own `schema_version`/`mode` (§4.2); `custom_pallets` rows are a flat, stable shape and need none. Phase 5 adds nullable `owner_id`/`org_id` columns via `ALTER TABLE … ADD COLUMN`. Timestamps are ISO-8601 UTC. Each request uses its own connection; writes in a transaction.

---

## 8. Web app (`web/`, React + TypeScript + Vite)

**Libraries:** React 19, `@react-three/fiber` 9, `@react-three/drei` 10, three, `@tanstack/react-query` 5, zustand 5, zod 4, lz-string. Use the versions the Vite `react-ts` template pins (as of 2026-10-21: TypeScript ~6.0.3, oxlint, Vite 8); don't upgrade them. Tests: Vitest 5 + jsdom + Testing Library (verified installable together with the above, no peer conflicts, 2026-10-21).

**Layout:** top bar (project name, New, Open, Save, Share link, PDF, PNG, unit toggle) · left input panel (Case, Pallet, Limits) · centre 3D viewer · bottom solution table.

**Behaviour:**
- Inputs are validated with zod and mirror §4.3. Valid input changes auto-solve after a 300 ms debounce. The query key is a stable hash of the canonical inputs, so stale responses never overwrite newer ones (TanStack Query).
- Solution table: columns cases/pallet, cases/layer, layers, height, gross weight, cube %, area %, pattern, stack (column/interlock), upright, badges (Proven optimal, Search incomplete). Sortable on every column, fully keyboard-operable (arrow keys move the selection), row selection drives the 3D view. Default order is the solver's.
- **Pattern filter:** checkbox chips (column / two-block / pinwheel / guillotine / optimized) above the table filter the returned list client-side (for palletizers limited to simple patterns). Filters are view state only; they're not saved in projects or share links. If the selected row is filtered out, the first visible row is selected.
- **Compare:** a checkbox column lets the user pick up to 3 solutions; a comparison strip above the 3D view shows cases/pallet, cases/layer, layers, height, gross weight, cube %, max overhang/underhang, pattern and stack for each, with a click-to-view link. A fourth checkbox is disabled with a tooltip.
- **Hidden results notice:** when `meta.hidden_by_underhang > 0`, show "N solutions hidden by the underhang limit" with a button that focuses the underhang inputs. When `search_complete` is false, show a notice that some families hit the search budget.
- **Number fields:** parse and solve on the debounce, but reformat the displayed text (e.g. `17 1/4` → `17.25`) only on blur, never while typing.
- 3D viewer: one `InstancedMesh` per layer type (A/B), pallet as a simple deck block, orbit controls, presets for 3D/Top/Front/Side views (orthographic for Top/Front/Side), a layer slider (show layers 1..k), edges visible, overhang highlighted. `preserveDrawingBuffer: true` for PNG export. A fallback message appears if WebGL is unavailable.
- Units toggle converts display only; the stored values stay metric.
- Empty/infeasible state shows reasons in plain words.
- Accessibility: every input labelled, errors linked with `aria-describedby`, table semantics, visible focus.

**Share links:** `#s=<payload>`, payload = `lz-string.compressToEncodedURIComponent(JSON.stringify(payloadObject))`. The payload key is `schema_version` (same convention as `Inputs`): `{schema_version:1, solver_version, unit_system, inputs, sel}`. On load: decode → zod validate → read-only mode (inputs disabled, banner "Shared view — Duplicate to edit"). **Duplicate** POSTs the decoded inputs as a new project (name "Copy of shared view"), clears the hash, and opens the new project in edit mode. The share link itself is unchanged and stays read-only. A malformed link shows an error banner and falls back to a new project. If the solver_version differs, show a non-blocking notice. If `sel` is missing after re-solve, select the top solution and show a notice.

---

## 9. Reports
- **PDF** (ReportLab, server-side): header (project name, date, unit system), inputs table, selected solution metrics, vector top views of layer A and layer B (cases outlined on the pallet outline, overhang visible), vector side elevation with layer lines and dimensions, optional 3D snapshot image, footer "Generated by Pallet Optimizer · solver vX". Letter size for imperial, A4 for metric.
- **PNG:** client-side canvas capture of the current 3D view.

---

## 10. Repo layout & tooling

```
pallet-optimizer/
  pyproject.toml            uv virtual workspace (members: solver, api); dev group: pytest, hypothesis, ruff
  solver/pyproject.toml     palletopt-solver  (deps: numpy, ortools==9.15.6755 exact pin, pydantic). Changing the ortools pin requires bumping `solver_version`.
  solver/src/palletopt_solver/…   solver/tests/…
  api/pyproject.toml        palletopt-api     (deps: palletopt-solver[workspace], fastapi, uvicorn, reportlab)
  api/src/palletopt_api/…   api/tests/…
  web/                      Vite react-ts app (npm)
  e2e/                      Playwright tests (starts both servers via webServer config)
  Makefile                  setup | dev | test | lint | e2e | bench
  docs/superpowers/{specs,plans}/   docs/research/
```
Python 3.13 via uv (every Python command runs with `PYTHONPATH` unset — the Hermes host exports one pointing at a Python 3.14 site-packages, which breaks the project venv). Lint: ruff (Python), the template's oxlint + `tsc -b` (web). The solver may not import from the API or web.

---

## 11. Testing strategy

### 11.1 Solver (pytest + Hypothesis)
- Unit tests per function: raster points, UB, g0, each family, reconstruction, stacking math, limiting factor, transforms and bridging, metrics, dedup, rank, quantization (incl. weight floor-division at exact multiples, e.g. 10 cases × 2.2 kg against a 22.0 kg allowance → exactly 1 layer).
- **Property tests (Hypothesis)** over random case/pallet/constraint inputs. For every solution: placements are pairwise non-overlapping (integer µm), lie inside the container, the count equals `len(placements)`, `cases_per_layer ≤ layer_upper_bound`, the best count ≥ column count, height ≤ max, weight ≤ max, and the output is deterministic (solving twice gives equal output, excluding timings).
- **Oracle fixture:** `solver/tests/fixtures/oracle_instances.json` holds ≥60 seeded small instances (container ≤ 45×45, items ≤ 14) whose exact optima are computed by an independent CP-SAT script (`solver/tests/oracle/build_fixture.py`, unit-cell coverage model, **not** the solver's own exact phase). The builder keeps an instance only if CP-SAT returns `OPTIMAL` (retrying once with 4× the time limit, else discarding it), and always includes the known hard instances 42×26/9×4 (opt 30), 41×41/13×7 (18), 45×34/12×3 (41), 41×31/13×3 (32), 13×8/4×4 (6). Assertions: with the exact phase **disabled**, solver count ≤ exact count for every instance (the heuristic alone is not guaranteed optimal: 42×26/9×4 gives 29 vs 30); with it **enabled**, solver count == exact count for every instance.
- Acceptance tests for §1 criteria 1–2.
- Benchmark (`pytest -m bench`, not in the default run): the timings in criterion 4.

### 11.2 API
pytest + FastAPI `TestClient`: every endpoint, the 422 paths (incl. unknown `schema_version`/`mode`), 404s, 409 version conflict, 500 body shape with no traceback (solver monkeypatched to raise), persistence round-trip on a temp DB, PDF starting with `%PDF-` with ≥1 page, report rejecting a bad snapshot, and the v1 contract example (solve the example request ⇒ equals the example result excluding timings).

### 11.3 Web
Vitest + React Testing Library: unit parsing/conversion, share codec round-trip and malformed input, table sorting/keyboard, form validation, stale-response handling (mocked fetch). Playwright e2e for criterion 7.

---

## 12. Execution model (opusplan)

- **Opus main session:** owns this spec, the plan, the per-task review gates, the cross-lane contract, and the final whole-branch review.
- **Contract (no codegen dependency):** `docs/contract/solve-request.v1.example.json` + `docs/contract/solve-result.v1.example.json` (both embed `schema_version`; the result embeds `solver_version`). A later phase adds `vN` files and never edits a committed earlier version. An API test asserts that solving the example request produces exactly the example result (excluding timings); a web test parses the example result with the web's zod schema. Either side drifting fails CI. (`openapi-typescript` was rejected: its peer range is TypeScript ^5 and may conflict with the template's pinned TypeScript.)
- **Sonnet subagents** (Hermes `delegation.model = claude-sonnet-5`), each briefed with the matching Hermes profile's role charter (`~/.hermes/profiles/<role>/SOUL.md`):
  - `backend-engineer` — solver and API tasks
  - `frontend-engineer` — web tasks
  - `test-writer` — the oracle fixture builder, property tests, e2e
  - `code-reviewer` — spec + quality review of every task diff
- **Lanes:** after the contract task, the solver/API lane and the web lane run in parallel (the web lane builds against the committed example JSON). Integration and e2e come last.
- Nothing in slice 1 touches a remote host, DNS, deploys, or secrets, so no main-session-only external actions exist; git operations stay local.

---

## 13. Evidence (spikes, 2026-10-21, Tyler's Mac, Python 3.13 + NumPy, OR-Tools 9.15)

| Container × case (mm) | Raster pts | Guillotine | Five-block | UB | Time (guill / total) |
|---|---|---|---|---|---|
| 1219×1016 / 406×305 | 10×8 | 9 | 9 | 9 | <1 ms |
| 1219×1016 / 300×200 | 12×10 | 20 | 20 | 20 | 1 ms |
| 1200×1000 / 250×160 | 24×19 | 28 | 28 | 29 | 2 ms |
| 1219×1016 / 152×102 | 58×42 | 77 | 77 | 79 | 6 / 28 ms |
| 1219×1016 / 101×76 | 113×81 | 160 | 160 | 160 | 32 / 321 ms |
| 1219×1016 / 61×41 | 320×225 | 481 | 481 | 485 | 557 ms / 15.8 s ⇒ budget required |

60 random small instances, all solved to OPTIMAL by CP-SAT: guillotine alone matched the optimum on 56/60; guillotine + five-block matched on **60/60**; the heuristic exceeded the exact optimum on **0** instances. Five-block beat guillotine on (41,31,13,3) 31→32, (45,34,12,3) 39→41, (41,41,13,7) 17→18.

Solver review re-test (110 new instances, seed 4242, incl. square and multiple-of-width items): 106 OPTIMAL; heuristic above exact **0**; heuristic below exact **1** (42×26/9×4: 29 vs 30, which the exact phase closes: 480 candidate placements ≤ 2,500 and 29 < UB 30). CP-SAT did not reach OPTIMAL in 8 s on 4/110, which is why the fixture builder requires OPTIMAL.

---

## 14. Risks

| Risk | Mitigation |
|---|---|
| Five-block search blows up on tiny cases | Deterministic cell budget + 400-raster-point cap; `search_complete=false` badge; bench test |
| Nondeterminism breaks share links | No wall-clock-dependent results; CP-SAT single worker + deterministic time; determinism property test; solver_version in payload |
| Float drift in geometry | Integer µm everywhere in the solver; one quantization point |
| IP exposure vs TOPS | Clean-room rule §3; reviewer checks for it |
| Web/solver contract drift | Committed example request/result JSON tested on both sides (§12) |
| TS/linter major-version churn | Pin to the template's versions; no upgrades in slice 1 |
| WebGL unavailable or slow | Fallback message; instanced meshes; 10k-case perf check |

## 15. Not in slice 1 (deliberate)
Partial top layers; mixed upright orientations within one load (multi-dimension); soldiered/diagonal/staggered patterns; layer pads/slipsheets/caps/trays; clampability; double-stack views; pallet→vehicle; stacking strength; product-in-case; mixed SKUs; auth/orgs/billing/hosting; CSV import; palletizer exports; i18n.


## 16. Review triage (v2)

| Source | Finding | Decision |
|---|---|---|
| Architect C1 | `inputs` unversioned | **Accepted:** `Inputs.schema_version` + `mode`, strict rejection (§4.2); share payload uses the same key (§8) |
| Architect C2 | Contract files unversioned | **Accepted:** `*.v1.example.json`, never edited by later phases (§12) |
| Architect I1 | No case id | **Accepted:** optional client-assigned `Case.id`, ignored by solver (§4.2) |
| Architect I2 | No optimistic concurrency | **Accepted:** `version` column, 409 on mismatch (§6, §7) |
| Architect I3 | Interlock tie-break ambiguous | **Accepted:** rewritten (§5.4) |
| Architect I4 | No solver-failure path | **Accepted:** 500 bodies, no traceback (§6) |
| Architect M1–M3 | Tenant column, private knobs, pallets versioning | **Accepted** as notes (§6, §7) |
| Solver Critical | Heuristic-only oracle equality is false (42×26/9×4: 29 vs 30) | **Accepted:** `≤` without exact phase, `==` with it; instance pinned (§1, §11.1) |
| Solver I | Five-block empty candidate set | **Accepted:** returns no layout (§5.2) |
| Solver I | Fixture must require OPTIMAL | **Accepted** (§11.1) |
| Solver I | ortools unpinned | **Accepted:** exact pin, bump `solver_version` on change (§10) |
| Solver I | Dedup scope ambiguous | **Accepted:** layer-stage dedup (§5.6) |
| Solver M | Uncited raster theorem | **Accepted:** citations (§5.2) |
| Solver M | Throughput is a spike estimate | **Accepted:** the bench task re-measures; targets in §1.4 stand and missing them stops the task |
| Product Must 1–3 | First-run state, comparison, hidden-count notice | **Accepted** (§4.5, §8) |
| Product Should 1–3 | Pattern filter, Duplicate semantics, fraction input | **Accepted** (§8) |
| Product Should 4 | Automated FPS assertion | **Declined:** headless Chromium renders WebGL in software (SwiftShader), so FPS numbers in CI don't reflect real GPUs and would be flaky. Manual check with the debug overlay stays (§1.6). |
| Product Cut | Drop interlock | **Declined:** interlocking layers are table-stakes in palletizing (layer rotation is a core control in the reference tool). Instead, the missing test coverage is fixed with acceptance criterion 3a. |
| Whole-branch API review Critical | Unbounded solve time for tiny cases (hang) | **Accepted:** ≥ 1 mm dims + problem-size limits (§4.3 amendment) |
