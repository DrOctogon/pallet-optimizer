# Pallet Optimizer — Phase 2 Design Spec: Case Designer (boxes)

Status: approved design (Tyler, 2026-10-22, in chat); this document awaits written-spec review.
Builds on: `2026-10-21-pallet-optimizer-design.md` (the "slice 1 spec"). Everything there still holds unless this spec says otherwise, including the clean-room rule (§3 there), units and quantization (§4.1 there), the execution model (§12 there) and the lint gate.
Branch: `feat/phase-2-case-design` (worktree `../pallet-optimizer-phase2`), cut from `feat/slice-1` at `da0fe2b`. Slice 1 is not yet merged to `main`; this branch carries it.
Research (internal): `docs/research/phase2/1-feature-surface.md` … `5-competitors.md`.

---

## 0. Decisions

### 0.1 Owner decisions (Tyler, 2026-10-22)

| # | Decision | Answer |
|---|---|---|
| P1 | Product shapes | Boxes (cuboids) only. Cylinders, bottles, tapered nesting items: a later phase. |
| P2 | Sizing modes | All three: **Fixed case** (how many fit), **Case search** (count, count range or list → proposed case sizes), **My cases** (saved case library). |
| P3 | Ranking | Units per pallet first; sortable columns; a **best trade-off** badge on candidates no other candidate beats on units per pallet, case fill and board area per unit at once. |
| P4 | Case styles & board | RSC (FEFCO 0201), FOL (0203) and wrap-around; a board table (E, B, C, EB, BC) with editable caliper, grammage and allowances; optional cell dividers. |
| P5 | Sustainability | Board area and board weight per unit now. CO₂ later, once a cited emission factor is chosen. |
| P6 | Branching | Merge question unanswered (timed out); the reversible choice was taken: Phase 2 on its own branch from `feat/slice-1`. |

### 0.2 Controller decisions (from research; reversible, listed for review)

| # | Decision | Why |
|---|---|---|
| C1 | Arrangements inside a case are **grids only**: `nx × ny × nz` identical products, all in the same orientation. | Literature and practitioner sources treat grid factorization as the norm for identical products in one case (research 3, Q1). Mixed orientations inside a case: not in Phase 2. |
| C2 | The pallet stage reuses slice 1's `solve()` unchanged. | The spike measured it fast enough (research 4). No new pallet algorithm work. |
| C3 | Case-to-pallet results show the **best** pallet solution per candidate. The full pallet solution list for a selected candidate comes from the existing `/api/solve`. | Keeps the case-design result small and reuses the slice 1 pallet UI. |
| C4 | Defaults for board calipers, grammage, blank formulas and inside→outside allowances come from cited public sources where found and are **derived, labelled and editable** where not. | Sources disagree, and box plants calibrate their own (research 2 §3). |

---

## 1. Goal, users, success

**Goal of Phase 2:** a packaging engineer enters one product (a box) and gets, in about a second, a ranked list of shipping cases for it, showing how many units each case holds, how well each case fills a pallet, and how much board each uses. They can inspect any candidate in 3D (products in the case, then cases on the pallet), compare up to three, save a project, export a PDF and share a link.

**Success criteria (all must hold):**

1. **Case geometry, hand-checkable.** Product 100 × 50 × 200 mm (L × W × H), 0.5 kg, upright `H` only, clearance 0. Case RSC, board C (caliper 4.0 mm, grammage 481.6 g/m²), joint 35 mm, flap gap 3 mm, rounding 1 mm, no dividers. Arrangement 4 × 3 × 1 with the product's L along the case length gives:
   - inside 400 × 150 × 200 mm, and outside 408 × 158 × 216 mm (allowances 2t, 2t, 4t);
   - RSC blank 1151 × 355 mm, 0.408605 m² per case, 0.034050 m² per unit;
   - board weight 196.78 g per case, 16.40 g per unit;
   - case fill 100%;
   - case gross weight 6.197 kg (6.000 kg product + 0.197 kg board).
2. **Case to pallet.** For every candidate, the pallet figures (cases per layer, layers, cases per pallet, proven-optimal flag) equal slice 1 `solve()` called directly on the candidate's derived case, outside dims and gross weight, with the request's pallet and constraints.
   - Worked example: the criterion-1 case on GMA 48×40 (152.4 mm, 21.8 kg; max load height 1524 mm; max gross 997.9032 kg) is 17 per layer × 6 layers = 102 cases = **1,224 units**, pinwheel, proven optimal. Measured with solver 0.1.0 on 2026-10-22.
3. **Search completeness.**
   - **Example:** for count 12, product upright `H` only and the case upright `H` only, the search lists every distinct case from the 18 ordered `nx × ny × nz` factorizations × 2 in-plane product rotations. That is 36 raw candidates, which become **14 distinct** cases after canonicalization (§5.3). No candidate is lost or duplicated.
   - **Oracle test:** a brute-force enumerator in the tests checks this on random products and counts.
4. **Fixed case.** Given a case inside size, the result is the maximum grid count over the allowed product orientations, cross-checked against a brute-force test oracle. Ties list every orientation that reaches the maximum.
5. **Ranking.**
   - **Sort order:** units per pallet descending, then case fill descending, then board area per unit ascending, then the canonical case key.
   - **Badge:** the best-trade-off badge is exactly the Pareto-non-dominated set over (units per pallet ↑, case fill ↑, board area per unit ↓), checked against a brute-force oracle.
6. **Speed** (Tyler's Mac, warm process): the typical sweep (count 12, all six product orientations, one pallet) takes ≤ 1.0 s, a count range of 6–24 with all orientations takes ≤ 2.0 s, and the worst legal sweep inside the §4.4 limits takes ≤ 5.0 s. If a target is missed: stop and report; don't loosen it silently (same rule as slice 1).
7. **Determinism.** The same request gives a JSON-equal result, excluding `meta.timings_ms`, with or without the worker pool, so share links reproduce exactly.
8. **End to end.** A Playwright test passes:
   - switch to Case design, enter a product, set count 12, and see results;
   - select a candidate and see the case contents in 3D;
   - open it on the pallet;
   - share-link round trip;
   - PDF download;
   - add a case to My cases and run My cases mode.
9. **Visual quality.** Real-GPU screenshots at 1440 and 1024 px for each new screen pass a controller visual check before the final review (slice 1 Task 25 lesson).

---

## 2. Scope

**In:** box products; grid arrangements; product orientation rules; per-axis clearance; RSC, FOL and wrap-around cases; board table; dividers; inside→outside conversion; rounding; three sizing modes; case library CRUD; case-to-pallet via `solve()`; ranking, badges, metrics; 3D of products in the case; compare; PDF; share links; projects (v2 inputs); imperial/metric.

**Not in Phase 2:**
- cylinders and staggered patterns;
- nesting;
- mixed orientations or non-grid layouts inside a case;
- inner packs (product → inner → case);
- CO₂;
- box compression or stacking strength (Phase 4);
- currency or cost per board area;
- CSV import of the case library (Phase 6);
- multi-pallet comparison in one sweep: one pallet per request, though the user can change it and re-run;
- die-line or CAD export.

---

## 3. Clean-room rule

Unchanged from the slice 1 spec §3. The competitor guide digest (`docs/research/phase2/1-feature-surface.md`) is used for feature vocabulary only. Formulas here come from the public sources cited in §4 and the research files, or are derived from geometry and labelled as derived. No competitor text, constants, layouts or formats.

---

## 4. Domain model (v2 wire format)

Units and quantization are as in the slice 1 spec §4.1: mm/kg on the wire and integer µm/mg in the solver. Board area is reported in m² and board grammage in g/m².

### 4.1 Entities

```
Product          name (string ≤80, optional), length_mm, width_mm, height_mm, weight_kg,
                 allowed_upright: list of "H"|"W"|"L"  (which product dimension may be vertical; default ["H"])
Clearance        length_mm, width_mm, height_mm  (≥0, total extra inside space per case axis; default 0,0,0)
Board            key (string), name, caliper_mm (>0), grammage_gsm (>0)
CaseStyle        "rsc" | "fol" | "wrap"
Allowances       length_t, width_t, height_t  (multiples of caliper added inside→outside; ≥0)
BlankParams      joint_mm (≥0, default 35), flap_gap_mm (≥0, default 3)
Dividers         enabled (bool), thickness_mm (>0), grammage_gsm (>0)   (cell dividers along both horizontal axes)
CaseSpec         style, board, allowances (default per style, §4.3), blank (BlankParams), dividers,
                 rounding_mm (≥0; 0 = none; default 1.0 metric, 1.5875 imperial = 1/16 in),
                 allowed_upright: list of "H"|"W"|"L"  (case orientations allowed on the pallet; default ["H"])
SearchLimits     max_inside_mm {length, width, height} (each null or >0),
                 max_case_gross_kg (null or >0; hard limit), warn_case_gross_kg (default 23.0),
                 max_aspect_ratio (null or ≥1; case outside length ÷ width, both horizontal)
Sizing           one of:
                 {"kind":"fixed",  "inside_mm": {length,width,height}}
                 {"kind":"search", "counts": list[int] (1..500, ≤ 60 entries) }   (a range in the UI expands to a list)
                 {"kind":"library","case_ids": list[str] (1..200)}               (cases are sent resolved, see below)
LibraryCase      id, name, inside_mm {length,width,height}, style, board (resolved Board), allowances,
                 blank, dividers, rounding_mm
CaseDesignInputs schema_version (=2), mode ("case_design"), product, clearance, case (CaseSpec),
                 sizing, limits (SearchLimits), library_cases (list[LibraryCase]; required iff sizing.kind=="library"),
                 pallet (Pallet, as slice 1), constraints (Constraints, as slice 1)
```

**Sent resolved.** The request is self-contained: library cases travel inside the request, not as database references. That way the solver needs no database and a share link reproduces the exact result. The web client resolves `case_ids` from the library before it sends.

### 4.2 Orientation rules

- **Product orientation in a case.** A product orientation is a permutation of (l, w, h) onto the case axes (x, y, z). It's allowed when the product dimension on case z is in `product.allowed_upright`. That gives up to 6 orientations: per allowed upright, 2 in-plane rotations.
- **Case orientation on the pallet.** For a candidate, case upright `u ∈ {H, W, L}` is allowed iff `u ∈ case.allowed_upright` **and** the product dimension that ends up vertical when the case stands on `u` is in `product.allowed_upright`. The case's `allowed_upright` passed to `solve()` is that intersection. If it's empty, the candidate is dropped with reason `NO_ALLOWED_CASE_UPRIGHT`.

### 4.3 Board, allowances, blanks (defaults; every value editable)

**Board table defaults.** Calipers come from cited public sources (cardboardshaper.com FEFCO 0201/0203 pages, allcustompackaging.co.uk, packwire.com; research 2 §2). Grammage uses the cited formula: Σ liners + Σ (medium × take-up factor) + 10 g/m² starch per fluted layer, with take-up factors E 1.27, B 1.32, C 1.43 and the paper line 150/120/150 (balajiinternationals.in). BC = 770 g/m² is that source's worked figure.

| key | name | caliper mm | grammage g/m² |
|---|---|---|---|
| `e` | E flute single wall | 1.5 | 462.4 |
| `b` | B flute single wall | 3.0 | 468.4 |
| `c` | C flute single wall | 4.0 | 481.6 |
| `eb` | EB double wall | 4.5 | 750.8 |
| `bc` | BC double wall | 7.0 | 770.0 |

The UI labels these "typical; edit to match your board".

**Inside → outside.** `outside_axis = inside_axis + allowance_t(axis) × caliper`, then rounded **up** to `rounding_mm` (outside only; inside stays exact).

| Style | length_t | width_t | height_t | Basis |
|---|---|---|---|---|
| RSC | 2 | 2 | 4 | One wall each side on L and W (FCBM: OD = ID + 2T). Top and bottom each carry two flap layers (inner and outer), so H gets 4T. **Derived**: sources disagree on H (+2T vs more), see research 2 §3. |
| FOL | 2 | 2 | 6 | Walls as RSC. Top and bottom each carry three layers (inner flaps plus two fully overlapping outer flaps). **Derived.** |
| Wrap | 4 | 2 | 2 | Wrap-around modelled as an RSC on its side: the wrap runs round W and H, and the closing end flaps sit at the L ends (two layers each). **Derived.** |

Length and width are case axes. The case's length is the larger horizontal outside dimension: after the arrangement is computed, the solver swaps x and y if needed so length ≥ width, and the product orientation is permuted to match.

**Blank (flat sheet) size** uses inside dims L, W, H, caliper t, joint g and flap gap s:

| Style | Blank length | Blank height | Source |
|---|---|---|---|
| RSC | `2L + 2W + 4t + g` | `H + W + 2t − s` | cardboardshaper.com/fefco-codes/0201 |
| FOL | `2L + 2W + 4t + g` | `H + 2W + 3t − 2s` | cardboardshaper.com/fefco-codes/0203 (structure also in packos.ai FOL page) |
| Wrap | `2W + 2H + 4t + g` | `L + min(W, H) + 2t − s` | **Derived**: RSC formula with the opening on the W × H face. Flagged in UI and PDF. |

`board_area_m2 = blank_length × blank_height / 1e6`. The UI shows that blank area is a first-order estimate; plants add trim. Dividers add `(nx − 1) × (W_in × H_in) + (ny − 1) × (L_in × H_in)` mm² of divider board, weighted by the divider grammage. `board_weight_kg` = case board area × board grammage + divider area × divider grammage.

**Inside dims of an arrangement** (product orientation (px, py, pz), counts (nx, ny, nz), clearance (cx, cy, cz), divider thickness d):
`L_in = nx·px + (nx−1)·d + cx`, `W_in = ny·py + (ny−1)·d + cy`, `H_in = nz·pz + cz`. With dividers off, d = 0.

**Case gross weight** = units × product weight + board weight.

### 4.4 Validation and problem-size limits

- Product dims: 1 ≤ x ≤ 5,000 mm; product weight > 0 and ≤ 1,000 kg.
- Counts: 1 ≤ count ≤ 500; at most 60 counts per search.
- Library: 1–200 cases.
- Calipers 0.1–20 mm; grammage 50–3,000 g/m²; allowances 0–10 t; rounding 0–25.4 mm.
- `allowed_upright` lists: non-empty, no duplicates.
- **Candidate cap.**
  - **Before enumeration:** for a search, the raw candidate count `Σ_counts (ordered factorizations of count into 3) × (allowed product orientations)` is computed up front, as a sum of divisor counts. If it exceeds `MAX_RAW_CANDIDATES = 20,000`, the request gets 422 with loc `["sizing"]`, and the message says how many candidates the request would produce. For scale: counts up to 500 have at most 189 ordered 3-factorizations each (at 480; 360 has 180). So 60 of the most composite counts × 6 orientations would be 30,678 raw candidates, and the cap rejects that (computed 2026-10-22).
  - **After canonicalization:** if distinct cases exceed `MAX_DISTINCT_CASES = 1,500`, the result keeps all upper bounds. Only the top `MAX_PALLET_SOLVES = 400` by upper bound get the pallet solve (§5.4), and `meta.search_complete = false`.
  - These constants are provisional, like slice 1's limits: the plan measures them against criterion 6 and records the final values here.
- **Per-candidate pallet limits.** Each candidate's derived case must pass slice 1's `check_problem_size` on the request's pallet. Candidates that fail are kept in the result as **excluded**, with reason `PALLET_PROBLEM_TOO_LARGE`. They are never solved and never crash.
- **Other per-candidate checks.** Cases over `max_inside_mm`, `max_aspect_ratio` or `max_case_gross_kg` are dropped from the ranking. They're counted in `meta.filtered` by reason, not listed.
- Violations of request-level rules → 422 with field paths, as in slice 1.

---

## 5. Solver design (`palletopt_solver.casedesign`)

New package `solver/src/palletopt_solver/casedesign/`. The slice 1 modules are imported, not changed. If a slice 1 function must become public, re-export it; don't edit its behaviour.

```
casedesign/
  models.py      v2 wire models (§4, §6)
  board.py       board table defaults, allowances per style, inside→outside, rounding, blank & board-area, weights
  arrange.py     product orientations, ordered factorizations, fixed-case max count, candidate canonicalization
  metrics.py     case fill, pallet fill, per-unit board area/weight, Pareto badge, sort key
  sweep.py       candidate pipeline: enumerate → canonicalize → filter → bound → pallet-solve → rank
  limits.py      §4.4 checks (closed-form, no enumeration)
```

### 5.1 Pipeline (`design_cases(inputs) -> CaseDesignResult`)

1. **Validate** (pydantic plus `limits.py`).
2. **Enumerate** raw candidates:
   - **Search:** for each count, every ordered factorization `nx·ny·nz = count` × every allowed product orientation.
   - **Fixed:** for each allowed product orientation, `n_axis = max n with n·p + (n−1)·d + c ≤ inside_axis` on each axis. Keep every orientation reaching the maximum product `nx·ny·nz` (≥ 1). If none fits, return `reason: "PRODUCT_DOES_NOT_FIT"`.
   - **Library:** fixed-case enumeration for each library case, with that case's own style, board, allowances and dividers.
3. **Derive** each candidate's case: inside, outside (rounded), blank, board area and weight, gross weight, allowed case uprights (§4.2).
4. **Canonicalize and dedup.**
   - **Key:** the canonical case key is `(style, board key, caliper, allowances, dividers, outside L, outside W, outside H in µm, units, allowed case uprights)` with L ≥ W. This is the controller's interpretation of "how case packs collapse" (research 4: 73% duplicates).
   - **Duplicates:** candidates with equal keys merge, keeping the first arrangement in deterministic enumeration order (count ↑, nx ↑, ny ↑, nz ↑, orientation index ↑). The rest are counted in `meta.duplicates`.
5. **Filter** by the §4.4 per-candidate limits.
6. **Bound.** `upper_bound_units = units × Σ_best-upright (raster.upper_bound(container, footprint) × layers_by_height)`. Here `layers_by_height = ⌊(max_load_height − pallet.height) / h⌋`, maximized over the allowed uprights. Cheap and closed-form: 0.03 ms measured.
7. **Pallet solve, no exact phase.**
   - **Which candidates:** for distinct candidates in descending `upper_bound_units` order, call `solve(case_inputs, exact_phase=False)`. Skip any candidate whose upper bound is below the best units already achieved by at least `MAX_RESULTS = 200` candidates. Skipped candidates show as "not solved" with their bound.
   - **Workers:** run on a worker pool of `min(4, os.cpu_count())` processes when there are more than 8 jobs; otherwise serial. Results are keyed by canonical key, so order never depends on the pool.
8. **Exact phase for the top 10.** Rank (§5.5), then re-solve the top 10 with `exact_phase=True` (serial) and re-rank. Candidates outside the top 10 show `proven_optimal = false` with "not proven (outside top 10)".
9. **Assemble** the result (§6.2) with meta timings, counts and `search_complete`.

### 5.2 Worker pool

- **Lifetime:** a module-level `concurrent.futures.ProcessPoolExecutor` using the `spawn` context, created lazily and shut down at exit. The API owns one per process.
- **Off switch:** tests run with the pool off (`PALLETOPT_CASEDESIGN_WORKERS=0`).
- **Determinism:** pool and serial runs must give identical output (criterion 7), enforced by a test that runs both.

### 5.3 Canonicalization details

- **Outside dims** are rounded before keying, so two arrangements that round to the same outside case are one candidate.
- **Swapping x and y** to make length ≥ width also swaps nx and ny, and the arrangement record's product orientation.
- **Arrangement record:** `{nx, ny, nz, product_axes: [p_x, p_y, p_z]}`, where each entry is "L", "W" or "H": the product dimension along each case axis.

### 5.4 Pallet stage inputs

Each candidate becomes slice 1 `Inputs`, with:
- **case:** length, width and height = candidate outside dims; weight = candidate gross kg; allowed_upright = the §4.2 intersection;
- **pallet and constraints:** copied from the request.

These inputs are what the web sends to `/api/solve` to show the full pallet solution list (C3). The client builds them with the same function as the server: the result includes the derived `pallet_case` for each candidate, so the client never re-derives.

### 5.5 Metrics and ranking

- `units_per_case = nx·ny·nz`.
- `case_fill = units × product volume / inside volume`.
- `units_per_pallet = units_per_case × cases_per_pallet` (best pallet solution).
- `pallet_cube_efficiency`: from the slice 1 solution.
- `board_area_per_unit_m2`, `board_weight_per_unit_g`.
- **Sort key:** units per pallet ↓, case fill ↓, board area per unit ↑, then canonical key ↑ (lexicographic on the µm tuple and strings).
- `best_tradeoff = true` iff no other ranked candidate is ≥ on units per pallet and case fill and ≤ on board area per unit, with at least one strict.
- **Warnings per candidate:**
  - `HEAVY_CASE` when gross weight > `warn_case_gross_kg` (default 23 kg, the NIOSH lifting-equation load constant; research 2 §5);
  - `DERIVED_BLANK` for wrap style;
  - `PALLET_NOT_PROVEN` outside the top 10.

---

## 6. API

### 6.1 Endpoints (new; v1 endpoints unchanged)

| Method & path | Body → response |
|---|---|
| `POST /api/case-design` | `CaseDesignInputs` → `CaseDesignResult` |
| `POST /api/case-design/report.pdf` | `{inputs: CaseDesignInputs, candidate_key, pallet_solution_key?, unit_system}` → PDF |
| `GET /api/boards` | board table defaults |
| `GET/POST /api/cases`, `PUT/DELETE /api/cases/{id}` | case library CRUD (`LibraryCase` minus resolution; optimistic `version` as projects) |

`POST /api/solve` (v1) is used unchanged for the selected candidate's full pallet solution list.

### 6.2 Result

```
CaseDesignResult  schema_version 2, solver_version,
                  candidates: list[Candidate] (ranked; ≤ MAX_RESULTS),
                  excluded:   list[{case_key, arrangement, reason}] (≤ 50, PALLET_PROBLEM_TOO_LARGE / NO_ALLOWED_CASE_UPRIGHT),
                  meta {search_complete, raw_candidates, distinct_candidates, duplicates, solved, not_solved,
                        filtered: {reason: count}, reason (e.g. PRODUCT_DOES_NOT_FIT | null), timings_ms}
Candidate         candidate_key (canonical, stable string), rank, source ("search"|"fixed"|"library"), library_case_id?,
                  arrangement {nx, ny, nz, product_axes}, units_per_case,
                  inside_mm, outside_mm, blank_mm {length, height}, board_area_m2, board_weight_kg,
                  gross_weight_kg, case_fill,
                  pallet_case (slice-1 Case used for the pallet stage),
                  pallet: {solution_key, family, cases_per_layer, layers, cases_per_pallet, upright,
                           proven_optimal, cube_efficiency, load_height_mm, gross_weight_kg, limiting_factor} | null,
                  units_per_pallet | null, upper_bound_units,
                  board_area_per_unit_m2, board_weight_per_unit_g,
                  best_tradeoff, warnings: list[str]
```

**Contract.** Add `docs/contract/case-design-request.v2.example.json` and `case-design-result.v2.example.json`, generated by `scripts/gen_contract.py`. As in slice 1, an API test asserts that solving the example gives the example result, and a web test parses it with zod. The v1 files are never edited.

## 7. Persistence

- **Database:** `db.py` schema version 1 → 2 through a forward-only migration on start. It adds `custom_cases (id, name, inside_l, inside_w, inside_h, spec_json, version, created_at, updated_at)`. The existing `projects` rows are untouched.
- **Projects:** `inputs_json` may now hold v1 or v2 inputs. The loader dispatches on `(schema_version, mode)`. Unknown pairs give 500 `unsupported_project_schema`, as in slice 1. `selected_solution_key` stores the `candidate_key` for v2 projects.
- **Library in projects:** a v2 project stores **resolved** library cases inside its inputs. Editing a library case later doesn't silently change a saved project; the UI offers "refresh from library".

## 8. Web app

- **Mode switch** in the top bar: **Pallet** (slice 1, unchanged) | **Case design**. The URL and share link carry the mode.
- **Case design layout:**
  - **Left panel:**
    - Product;
    - Case (style, board picker with editable values, allowances behind an "Advanced" disclosure, dividers, rounding, case uprights);
    - Sizing as tabs: Search (count field accepting `12`, `6-24`, `6, 12, 24`), Fixed (inside dims), My cases (pick from the library);
    - Limits;
    - Pallet and constraints (reuses the slice 1 components).
  - **Centre:** 3D, with a toggle between **In case** (products in a translucent case with walls drawn at caliper thickness; dividers shown) and **On pallet** (the slice 1 viewer fed by `/api/solve` for the candidate's `pallet_case`).
  - **Bottom:** candidate table. Columns: rank, units/pallet, units/case, arrangement (e.g. "4 × 3 × 1, L along length"), outside size, case fill, pallet fill, board/unit, board weight/unit, gross, badges (best trade-off, proven, heavy). Sortable; keyboard roving focus and compare checkboxes as in slice 1.
- **My cases dialog:** list, add, edit and delete; "Save this case" from any candidate.
- **Behaviour:**
  - **Auto-solve:** debounced, with the slice 1 `isCurrent` gating rules: settled, data, not a placeholder, key match.
  - **Validation:** zod schemas mirror §4.4.
  - **Units:** imperial display for board area is ft² and board weight is oz.
- **Share link:** the URL fragment carries the v2 inputs, the selected `candidate_key` and the view. Library cases are already resolved inside the inputs. If the encoded fragment exceeds 8,000 characters, the share button explains that the link is too long and offers "Save project" instead.
- **Design:** the Task 25 tokens and type scale; no new visual language.

## 9. Report (PDF)

- **Page 1, case spec:**
  - product;
  - arrangement drawing (plan and side views with counts);
  - inside, outside and blank dims;
  - style, board, allowances and dividers;
  - weights and fill;
  - board per unit;
  - a "derived" note when the style is wrap.
- **Page 2, pallet:** the slice 1 pallet page for the selected pallet solution.
- **Units:** imperial/metric labels throughout, with max(0, overhang) as in slice 1.

## 10. Testing strategy

- **Unit tests:**
  - **board.py:** every formula on the criterion-1 numbers, plus the FOL and wrap formulas on hand-computed cases.
  - **arrange.py:** factorization counts against a brute-force oracle (Hypothesis); orientation rules; fixed-case max against brute force.
  - **metrics.py:** Pareto badge against an O(n²) oracle; sort-key totality.
- **Sweep tests:**
  - criterion 2: equals direct `solve()` on every candidate of several sweeps;
  - criterion 3: completeness and dedup;
  - criterion 7: pool vs serial identical;
  - limits: 422 paths and excluded reasons.
- **Bench:** `-m bench` cases for criterion 6, plus a worst-legal case found by measurement.
- **Sabotage checks:** every new identity or oracle test is shown to fail on a deliberate bug before it's accepted.
- **API:**
  - contract example round trip;
  - CRUD with optimistic version;
  - migration v1→v2 on a copy of a real slice 1 database;
  - project load of v1 and v2 rows.
- **Web:** zod parse of the contract example; component tests for the inputs, count parser, table sorting and badges, the library dialog, mode switch and share round trip; e2e for criterion 8.
- **Lint gate** as in slice 1: `make lint-py` and `npm run lint` exit 0 at every commit.

## 11. Execution model

Same as the slice 1 spec §12:
- the Opus controller owns this spec, the plan, reviews and rulings;
- Sonnet implementers and reviewers use the Hermes role profiles (`backend-engineer`, `frontend-engineer`, `test-writer`, `code-reviewer`);
- two lanes, solver/API and web, run in parallel after the contract task;
- integration, e2e, the visual pass and the final whole-branch review come last.

Nothing touches a remote host. Git stays local.

## 12. Risks

1. **Board and allowance defaults are first-order.** Mitigation: everything is editable and the derived values are labelled. Calibrating against a real box maker is listed for later.
2. **Candidate blow-up for highly composite counts.** Mitigation: the closed-form cap before enumeration, plus measured constants.
3. **Process-pool startup on macOS (spawn) adds latency to the first request.** Mitigation: warm the pool at API start; serial below 8 jobs.
4. **Share-link length** with library cases inside. Mitigation: the 8,000-character guard and the save-project fallback.
5. **Top-10 exact only:** a candidate ranked 11th could gain from the exact phase. Mitigation: it's flagged "not proven" and the bound column shows the headroom. The user can open any candidate on the pallet, which runs the full `/api/solve` with the exact phase.
