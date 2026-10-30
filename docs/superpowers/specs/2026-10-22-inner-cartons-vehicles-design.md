# Pallet Optimizer — Phase 3 Design Spec: Inner Cartons and Vehicles

Status: design approved by Tyler in chat (2026-10-22, "Approve: write the spec (keep the defaults above)"); revised after three independent reviews (`reviews/p3-{architect,product,solver}-review.md`, triage in §14); awaits Tyler's written-spec review. **Shipped: merged to `main` on 2026-10-27 (Phase 3).**
Builds on: `2026-10-21-pallet-optimizer-design.md` (the "slice 1 spec") and `2026-10-22-case-designer-design.md` (the "Phase 2 spec"). Everything there still holds unless this spec says otherwise: the clean-room rule, units and quantization (integer µm/mg inside the solver), the worker pool, the lint gate and the execution model.
Branch: `feat/phase-3-inner-vehicles` (worktree `../pallet-optimizer-phase3`), cut from `main` at `00a076d` (slice 1 and Phase 2 merged).
Research (internal): `docs/research/inner-vehicles/0-decisions.md` … `5-competitors.md`; earlier mixed-SKU research in `docs/research/mixed-sku/`. Timing spikes (throwaway, not committed): `~/.hermes/cache/scratch/p3iv-research/spike/{joint_sweep,vehicle_counts}.py` and the lane-4 spikes.

---

## 0. Decisions

### 0.1 Owner decisions (Tyler, 2026-10-22)

| # | Decision | Answer |
|---|---|---|
| D1 | Roadmap | This phase is **inner cartons + vehicles**. Mixed case sizes on one pallet (the old Phase 3) becomes **Phase 4**, right after this one. |
| D2 | Inner carton setup | Both: **Fixed inner** (enter a known inner carton) or **Designed inner** (the tool chooses units per inner and inners per case). |
| D3 | Inner pack types | **Folding carton (paperboard) only.** Corrugated inners, shrink bundles, trays and sleeves are later. |
| D4 | Vehicle contents | **Identical pallet loads** from the pallet tool (one load type per vehicle), single-high. |
| D5 | Vehicle rules (v1) | **Payload weight limit** and **door-opening check**. No double-stacking, axle weights, centre of gravity or box compression in this phase. |

### 0.2 Defaults adopted when the second question round timed out ("default, not your decision yet"; Tyler kept them at design approval)

| # | Default |
|---|---|
| O1 | Inner cartons are an optional **"Inner carton" step inside the Case Designer** (product → inner → case → pallet), not a separate tool. |
| O2 | Designed-inner counts are entered as **units per inner** and **inners per case**, each a number, a range or a list (`6`, `4-8`, `4, 6, 12`), with the Phase 2 count parser. |
| O3 | Built-in vehicles: **20', 40', 40' HC, 45' HC containers; 53' and 48' US dry vans; 13.6 m EU curtainsider and 13.6 m EU mega trailer**, plus saved custom vehicles. |
| O4 | An **"On vehicle" view** in both tools, plus **ranking by units per vehicle** when a vehicle is selected. |
| O5 | Door defaults use the **majority published figure**; for US dry vans the door is lower than the inside height (94 in vs 108 in). Every vehicle value is editable. |

### 0.3 Controller decisions (from research and spikes; reversible)

| # | Decision | Why |
|---|---|---|
| C1 | Inner carton dims use the **Level-1 rule**: outside = inside + 2 × caliper per axis, plus a separate insertion clearance. | Two independent sources agree (research 2 §1.4). The CAD-grade fold-loss model (separate inside loss / outside gain per board and style) needs calibrated board samples; it's recorded as a later refinement. |
| C2 | The vehicle floor is packed by **slice 1's `solve()` unchanged**: the unit-load footprint is the "case", the vehicle floor is the "pallet", one layer. | Measured on all 8 presets × 3 pallets: every result proven optimal, 1.3–62 ms each (§6.6). |
| C3 | Designed inners run as **one joint sweep** (inner shapes × case shapes) that reuses the Phase 2 stages, with one global static solve set of `MAX_PALLET_SOLVES = 200`. | The brute-force chain (one Phase 2 sweep per inner) took 23.4 s; the joint sweep measured 0.78 s for the same inputs and 1.39 s for a larger range (§5.6). |
| C4 | Ranking with an inner carton uses **total board weight per unit** (paperboard + corrugated) in the trade-off badge, not board area. | Two materials of different grammage; weight adds up meaningfully, area doesn't. Both are still shown. |
| C5 | Pallets on the vehicle floor are **pushed to the front wall (nose) and centred across the width**; payload trimming removes positions **from the door end**. | Matches how vehicles are loaded and keeps the trimmed load against the front wall. Weight distribution itself is out of scope (D5). |
| C6 | Optional **gap between pallets** on the vehicle floor (default 0 mm). | Without gaps the solver finds 34 EUR pallets in a 13.6 m trailer where practice quotes 33; the gap lets users model real handling space (§6.6). |
| C7 | New wire formats: **case-design v3** (`CaseDesignInputsV3` = v2 + `inner`) and **vehicle-load v1**. The v1 and v2 contract files stay byte-identical, and v2 requests keep producing v2 results. The Case Designer web client always sends v3 from now on (`inner: null` is the common case); v2 stays a legal, accepted variant for old projects and links. | Same contract discipline as Phase 2; one client format means vehicles and sharing work with or without an inner. |
| C8 | Vehicle floor solves keep slice 1's **exact phase on**. | Measured: without it a 20,000 × 3,500 mm floor gets 54 GMA pallets instead of the proven 55, and the 53' van's 30 is reported unproven (§6.5a). |

---

## 1. Goal, users, success

**Goal:** carry the packaging chain one level in and one level out. Inside: products → **folding-carton inner** → shipping case → pallet, with inners either entered or designed. Outside: identical pallet loads → **truck or container**, with payload and door checks and a "units per vehicle" ranking.

**Users:** the same as Phase 2 (packaging engineers, co-packers, brand owners, logistics planners), plus shippers who plan container and trailer fills.

**Success criteria (acceptance):**
1. **Fixed inner, worked example.** Product 100 × 50 × 200 mm, 0.5 kg, upright H only; Fixed inner with inside basis 301 × 101 × 201 mm, 6 units, SBS 18 pt (caliper 0.457 mm after µm quantization, 396 g/m²), reverse tuck end, glue flap 15 mm, tuck flap 15 mm. The derived inner outside is **301.914 × 101.914 × 201.914 mm**, blank **820.828 × 434.371 mm**, blank area **0.356544 m²**, paperboard **141.191 g** (23.532 g per unit), inner gross **3.141191 kg** (computed 2026-10-22 in integer µm/mg with Phase 2's rounding, §4.4). Seal end on the same inner: blank 820.828 × 404.371 mm, 0.331919 m², 131.440 g (21.907 g per unit). Auto-bottom: 820.828 × 419.371 mm, 0.344231 m², 136.316 g (22.719 g per unit). A Case search on top of it (inners per case 4, RSC C flute, GMA pallet) ranks candidates whose `units_per_case = 24`.
2. **Designed inner.** For every ranked candidate, `units_per_pallet = units_per_inner × inners_per_case × cases_per_pallet`, and `cases_per_pallet` equals a direct slice 1 `solve()` of that candidate's `pallet_case` (exact phase on for the top 10, as Phase 2). Checked by an independent test over several sweeps.
3. **Inner arrangement correctness.** Each inner's products fit its inside dims exactly as arranged (grid identity, as Phase 2 §4.3), and each case's inners fit its inside dims. Checked by an oracle that rebuilds both levels from the result alone.
4. **Vehicle counts.** With the §6.3 presets, gap 0 and both pallet orientations allowed, the pallets-per-vehicle counts equal the §6.6 table (computed 2026-10-22), all `proven_optimal`.
5. **Door and height checks.** A unit load taller than the inside height gets count 0 with reason `TOO_TALL`; taller than the door (but not the inside), `DOOR_TOO_LOW`. A load whose both horizontal sides are wider than the door gets `DOOR_TOO_NARROW`. A load where only one side passes the door is packed in that single orientation (§6.4). A failing load never fails the other loads in the request.
6. **Payload.** When `floor_count × gross > max_payload`, `count = ⌊max_payload / gross⌋`, `limiting = "payload"`, and the removed positions are the ones nearest the door (C5).
7. **Units-per-vehicle ranking.** With a vehicle selected, sorting by units per vehicle orders rows by `count × units per pallet` ↓; a pallet too tall for the door ranks below every pallet that fits.
8. **Speed** (Tyler's Mac, warm process, shipped API configuration with the 4-worker pool):
   - Fixed inner: the Phase 2 targets (typical ≤ 1.0 s, count range 6–24 ≤ 2.0 s, worst legal ≤ 5.0 s), with inners as the unit.
   - Designed inner: typical (6 per inner × 4 per case, upright product) ≤ 2.0 s; range (units per inner 2–12 × inners per case 2–12, upright) ≤ 3.0 s; worst legal under §4.6 ≤ 5.0 s.
   - Vehicle: one vehicle × one standard pallet load ≤ 0.2 s; worst legal vehicle request (§6.5) ≤ 5.0 s (measured 3.3 s, §6.5a).
   - If a target is missed: stop and report; don't loosen it silently.
   - **R11 (controller ruling):** these Designed/Fixed targets apply to the spec's own reference products. The R10 tiny-product stress rows (30×20×10 mm product on a full GMA pallet, Designed 6×4 upright and all-uprights [2,4]×[2,4]) are recorded measurements with regression ceilings (25 s, 200 s) rather than product speed targets, measured at 10.86 s and 135.21 s respectively after I6's three exact-output speedups; the web client shows a long-search notice for these; further speedup is follow-up work.
9. **Determinism.** The same request gives a JSON-equal result (excluding `meta.timings_ms`) with or without the pool, for both new endpoints.
10. **Back-compat.** The v1 and v2 contract example files are byte-identical; every slice 1 and Phase 2 test stays green; a v2 request returns a v2 result; v1 and v2 share links and projects still open.
11. **End to end** (Playwright): Case design → turn on Inner carton → Designed with units per inner `6` and inners per case `4` → results show units/inner and inner size → select the top row → **In case** shows inners with products → **On vehicle** → pick 40' container → the summary shows pallets per vehicle and units per vehicle → toggle "Rank by units per vehicle" → share link opens the same view in a new page → PDF contains the vehicle page → in the pallet tool, pick 53' dry van → **On vehicle** shows "30 pallets" for the starter case on GMA → back in the Case Designer with the inner switched **off**, On vehicle + share link round-trips too (v3 with `inner: null`).
12. **Failure states are legible.** A Designed-inner request over the cap shows the inline message on the count fields, not a raw error; a `DOOR_TOO_NARROW` result names the load's and the door's widths; On vehicle before a vehicle is picked shows the empty-state prompt (§9.1), not a blank canvas. Covered by component tests and one e2e step.

---

## 2. Scope

**In:**
- Folding-carton inner cartons, Fixed or Designed, in the Case Designer, with all three Phase 2 case sizing modes (Search, Fixed, My cases) on top of a Fixed inner, and Search on top of a Designed inner.
- Paperboard grade table, closing styles, blank and weight estimates, per-unit paperboard and total board metrics.
- Vehicles: 8 presets, saved custom vehicles, identical single-high pallet loads, payload, door and height checks, gap between pallets, units-per-vehicle ranking, 3D vehicle view, PDF vehicle page, share and project persistence.

**Not in this phase:** mixed case sizes on a pallet (Phase 4); corrugated inners, shrink bundles, trays, sleeves; Designed inner with Fixed or My-cases case sizing (a designed inner always uses case Search); double-stacking; axle loads and centre of gravity; loose cases floor-loaded; box compression strength; several load types in one vehicle; load sequencing.

**Roadmap after this phase** (updates the slice 1 spec §2): 4. Mixed-SKU pallets → 5. Stacking strength + double-stacking + axle/CoG → 6. SaaS platform → 7. Integrations.

## 3. Clean-room rule

Unchanged (slice 1 spec §3). The competitor guide is used only for feature surface and vocabulary. Board, vehicle and formula values come from the public sources cited here. "TOPS" never appears in product code, UI or tests.

---

## 4. Inner cartons — domain model (case-design v3)

### 4.1 Entities

```
PaperBoard     key, name, caliper_mm (0.1..3.0), grammage_gsm (50..2000), derived (bool: grammage estimated, not cited)
InnerStyle     "rte" | "ste" | "seal_end" | "auto_bottom"
InnerBlank     glue_mm (≥0, default 15), tuck_mm (≥0, default 15)
InnerSpec      style, board (PaperBoard), blank (InnerBlank),
               clearance_mm {length, width, height} (≥0, default 1, 1, 1; insertion clearance inside the carton),
               allowed_upright: list "H"|"W"|"L" (how the inner may stand in the case; default ["H","W","L"]),
               sizing: one of
                 {"kind":"fixed", "basis":"inside"|"outside", "dims_mm":{length,width,height}, "units": int 1..200}
                 {"kind":"designed", "units_per_inner": list[int] (1..200, ≤ 30 entries)}
CaseDesignInputsV3   = the v2 fields (the v2 class `CaseDesignInputs` in casedesign/models.py is imported, never modified)
                       with schema_version: Literal[3], plus  inner: InnerSpec | null
```

With `inner = null` a v3 request behaves exactly as v2 (same candidates, same ranking) but answers with a v3 result. With an inner, the Phase 2 `product` stays the product, and the case-level `sizing` counts mean **inners per case**. A Designed inner requires case `sizing.kind == "search"` (422 on `["inner","sizing"]` otherwise).

### 4.2 Paperboard table (defaults; every value editable)

Caliper: 1 pt = 0.0254 mm (research 2 §1.1, three sources), stored rounded to whole µm because the solver works in µm (§0 parent rule); the UI shows pt. Grammage: packwire.com's SBS rule `gsm ≈ 22 × pt`. A second source (tealpackaging.com) gives about 12% more; both say it's mill-dependent (research 2 §1.2.1). The UI labels grammage "typical; edit to match your board".

| key | name | caliper mm | grammage g/m² | derived |
|---|---|---|---|---|
| `sbs-16` | SBS 16 pt | 0.406 | 352 | no |
| `sbs-18` | SBS 18 pt (default) | 0.457 | 396 | no |
| `sbs-24` | SBS 24 pt | 0.610 | 528 | no |
| `fbb-18` | Folding boxboard 18 pt | 0.457 | 396 | **yes** (SBS rule applied; FBB is bulkier, so real grammage is usually lower) |
| `ccnb-20` | Recycled CCNB 20 pt | 0.508 | 440 | **yes** (SBS rule applied) |

`derived: true` rows show a "derived — check with your mill" note in the UI and the PDF.

### 4.3 Orientation rules

- **Product in the inner:** as Phase 2 §4.2 (product dimension on inner z must be in `product.allowed_upright`; up to 6 orientations).
- **Inner in the case:** an inner may stand on its upright `u` iff `u ∈ inner.allowed_upright` and the product dimension that ends up vertical is in `product.allowed_upright`. This is Phase 2's §4.2 rule applied one level up. The empty set drops the inner candidate with reason `NO_ALLOWED_INNER_UPRIGHT`.
- **Case on the pallet:** Phase 2 §4.2, composed through both levels: a case upright is allowed iff it's in `case.allowed_upright` and the product dimension that ends up vertical, through the inner's orientation in the case, is in `product.allowed_upright`.

### 4.4 Inside → outside, blank, weight

The inner's axes are fixed on inside dims like Phase 2 (§4.3 there: swap x/y so inside length ≥ inside width). With inside dims L, W, H (H = the axis between the two closures), caliper t, glue flap G and tuck flap T:

- **Inside dims of an arrangement:** `L_in = nx·px + cx`, `W_in = ny·py + cy`, `H_in = nz·pz + cz` (no dividers in inners).
- **Outside:** `L_out = L_in + 2t`, `W_out = W_in + 2t`, `H_out = H_in + 2t` (C1). No rounding.
- **Blank** (flat sheet; panel = inside + one caliper, from the public tube-carton layout in the Oliver Inc folding-carton training guide and the automateprint.com allowance notes):

| Style | Blank length | Blank height | Source |
|---|---|---|---|
| Reverse tuck end (RTE) | `2L + 2W + 4t + G` | `H + 2W + 3t + 2T` | Oliver Inc guide p.14–15 (closure panel W + tuck T at each end); research 2 §1.3–1.4 |
| Straight tuck end (STE) | `2L + 2W + 4t + G` | `H + 2W + 3t + 2T` | Oliver Inc guide p.16 (same panel set, flaps hinged from one panel) |
| Seal end (full overlap) | `2L + 2W + 4t + G` | `H + 2W + 3t` | Oliver Inc guide p.19 (end flaps ≈ W, glued); **derived** flap length |
| Auto-bottom (crash lock) | `2L + 2W + 4t + G` | `H + 2W + 3t + T` | Top tuck as RTE; bottom crash-lock flaps estimated as W. **Derived** |

Dust flaps sit inside the blank's bounding rectangle and add nothing. `inner_board_area_m2 = blank_length × blank_height / 1e6` (a bounding-rectangle estimate, like Phase 2). `inner_board_weight = area × grammage`. **Inner gross** = units × product weight + inner board weight. Derived styles add warning `DERIVED_INNER_BLANK`.

**Worked check (criterion 1):** 3 × 2 × 1 of 100 × 50 × 200 mm, clearance 1 mm → inside 301 × 101 × 201; t = 457 µm → outside 301.914 × 101.914 × 201.914; RTE, G = T = 15 → blank 820.828 × 434.371 mm, area 0.356544 m², weight `round(area × 396 × 1000)` = 141,191 mg, gross 3,141,191 mg. Board weight uses Phase 2's `board_weight_mg` rounding.

### 4.5 Fixed inner

- `basis: "outside"` → `inside = outside − 2t` per axis; an axis ≤ 0 gives `meta.reason = "INNER_DOES_NOT_FIT"`.
- The product grid is found as Phase 2's Fixed case (`fixed_counts`, every allowed orientation, no dividers). The orientation with the largest grid count ≥ `units` is used, ties broken by orientation order. If no orientation holds `units`, the result is empty with `meta.reason = "INNER_DOES_NOT_FIT"`.
- **Partial fill is allowed:** `units` ≤ the grid count. The arrangement record keeps the grid (`nx, ny, nz`) and `units`; the 3D view fills the grid in x, then y, then z order.
- Weight, blank and the inner's allowed uprights follow §4.3–4.4.
- The inner is then the "product" of an ordinary Phase 2 case sweep (Search, Fixed or My cases). One inner shape means the Phase 2 limits and speed apply unchanged.

### 4.6 Validation and problem-size limits

- Inner dims 1–5,000 mm; units per inner 1–200; ≤ 30 entries in `units_per_inner`; caliper 0.1–3.0 mm; grammage 50–2,000 g/m²; clearance 0–100 mm; glue and tuck flaps 0–100 mm.
- **Designed-inner cap, before enumeration** (closed form, same discipline as Phase 2 §4.4):
  `joint_raw = (Σ_{u ∈ units_per_inner} F(u) × O_p) × (Σ_{c ∈ inners_per_case} F(c) × O_i)`,
  where `F(n)` = ordered 3-factorizations of n, `O_p = 2 × |product.allowed_upright|` and `O_i = 2 × |inner.allowed_upright|`. If `joint_raw > MAX_JOINT_RAW = 30,000`, the request gets 422 on `["inner","sizing"]` with the message "This would check up to {joint_raw:,} inner and case combinations, over the limit of 30,000; narrow the ranges." `joint_raw` is a deliberately loose upper bound (it counts inner shapes before dedup, like Phase 2's raw count): measured 1.24× the true enumeration for upright-only ranges and 1.68× for all-orientation ranges. It doubles as the speed gate. For scale (computed 2026-10-22): units 2–12 × inners 2–12 with upright-only product and inner gives 146 × 146 = 21,316 (legal; measured 1.4 s); units 2–8 × inners 2–8 with all orientations gives 222 × 222 = 49,284 (rejected; measured 4.0 s).
- The Phase 2 cap (`MAX_RAW_CANDIDATES = 20,000`) still applies to the case level of a Fixed inner. In the Designed path it's implied by the joint cap and isn't checked again: the inner side is always ≥ 2 (`O_p ≥ 2`), so `joint_raw ≤ 30,000` keeps every inner shape's case-level raw count ≤ 15,000.
- Per-candidate pallet limits, filters and `MAX_PALLET_SOLVES = 200`: as Phase 2.
- These constants are provisional: the plan measures them against criterion 8 and records the final values here.

---

## 5. Inner cartons — solver design

New package `solver/src/palletopt_solver/innerdesign/`:

```
innerdesign/
  models.py      v3 wire models (InnerSpec, PaperBoard, v3 inputs/result)
  paperboard.py  board table, inside→outside, blanks per style, weights
  inner.py       inner enumeration (designed), fixed-inner fit, inner orientation rules, inner canonical key;
                 imports ordered_factorizations, product_orientations and fixed_counts from casedesign.arrange
                 (never reimplements them)
  sweep.py       design_inner_cases(inputs, *, executor=None) -> CaseDesignResultV3
  limits.py      §4.6 closed-form cap
```

**Seam in `casedesign`** (the only change there, and behaviour-neutral). `casedesign/sweep.py` exposes the stages it already runs, with the product passed as primitives so `inputs.product` is never read inside the stage:

```
@dataclass(frozen=True)
class ProductLike:            # what the case stage needs to know about the thing it packs
    dims_um: tuple[int, int, int]        # length, width, height (outside dims for an inner)
    weight_mg: int                       # per unit (inner gross for an inner)
    allowed_upright: tuple[str, ...]     # §4.3
    volume_um3: int                      # for case_fill

case_stage(product: ProductLike, clearance_um, case: CaseSpec, sizing: Sizing, limits: SearchLimits,
           library_cases: list[LibraryCase], pallet: Pallet, constraints: Constraints)
    -> list[tuple[str, _Candidate]]      # enumerate → derive → canonicalize → filter → bound
select_solve_set(survivors, pallet, constraints) -> (solve_set, excluded, not_solved)
solve_all(jobs, *, exact, executor) -> (results, pool_degraded)
run_exact_phase(working) -> None
rank(working) -> list[key]               # §5.5 sort + Pareto flags
```

`design_cases()` (v2) builds `ProductLike` from `inputs.product` and calls these in today's order. The v2 contract test, the pool-vs-serial determinism test and every Phase 2 test must stay green and byte-identical; a dedicated test pins `design_cases()` output for a fixed set of requests before and after the refactor (identity gate, computed from the pre-refactor commit).

### 5.1 Pipeline

1. **Validate** (pydantic + §4.6).
2. **Inner shapes.**
   - **Fixed:** one inner shape (§4.5).
   - **Designed:** for each `u` in `units_per_inner`, each ordered factorization `nx·ny·nz = u`, each allowed product orientation: derive the inner (§4.4); fix axes; dedup by the inner canonical key, keeping the first in order (u ↑, nx ↑, ny ↑, nz ↑, orientation index ↑). String form: `"inner|<style>|<board>|<caliper_um>|<glue_um>,<tuck_um>|<cx_um>,<cy_um>,<cz_um>|<L_um>x<W_um>x<H_um>|<units>|<sorted uprights>"`. Dedup loses nothing: equal outside dims with equal caliper and clearance imply equal inside dims, blank, weight and fill.
3. **Case stage per inner shape:** call `case_stage(ProductLike(inner outside µm, inner gross mg, inner allowed uprights (§4.3), inner outside volume), …)` with the request's clearance, case spec, sizing, limits, pallet and constraints. Each case candidate gets the composite key `"<inner key>#<case key>"`.
4. **Bound** (per candidate, in product units): `upper_bound_units = units_per_inner × (Phase 2 bound in inners)`.
5. **Static global solve set:** merge all inner shapes' survivors, sort by `upper_bound_units` ↓ then composite key ↑, apply the lazy pallet limits, take the first 200. Determinism as Phase 2: the set depends only on bounds and keys.
6. **Pallet solve** (pool when > 8 jobs), **exact phase** for the top 10 (≤ 3 rounds), **rank** (§5.3), **completeness** flag (Phase 2 §5.1 step 9, on the merged set).

A Fixed inner skips step 2's enumeration and is exactly one Phase 2 sweep with the inner as the product.

### 5.2 Case canonicalization with inners

The case key is Phase 2's key, with "units" meaning inners per case. Two candidates with the same case key but different inners are different candidates (the composite key includes the inner key). Inners with equal outside dims but different arrangements are deduped at step 2 (first kept), so the result never shows two rows that differ only by how products sit inside identical inners.

### 5.3 Metrics and ranking (v3)

- `units_per_inner`, `inners_per_case`, `units_per_case = units_per_inner × inners_per_case`.
- `inner_fill = units × product volume / inner inside volume`; `case_fill` (v3) = inners × inner outside volume / case inside volume.
- `units_per_pallet = units_per_case × cases_per_pallet`.
- Per unit, always per **product** unit: `paperboard_weight_per_unit_g = inner.board_weight_kg × 1000 / units_per_inner` (equivalently the case's total paperboard `inner.board_weight_kg × inners_per_case` over `units_per_case`); `corrugated_weight_per_unit_g = case board_weight_kg × 1000 / units_per_case`; `board_weight_per_unit_g` = their sum. The `_area_` fields follow the same denominators. A unit test asserts the sum on the §4.4 example carried through a case.
- **Sort key:** units per pallet ↓, case fill ↓, total board weight per unit ↑, composite key ↑.
- **Best trade-off** (C4): no other ranked candidate is ≥ on units per pallet and case fill and ≤ on total board weight per unit, with at least one strict.
- Warnings: Phase 2's, plus `DERIVED_INNER_BLANK` and `DERIVED_PAPERBOARD` (board row has `derived: true`).

### 5.4 Result (v3)

```
CaseDesignResultV3  schema_version 3, solver_version, candidates, excluded, meta (Phase 2 meta, including pool_degraded, +
                    inner_shapes_raw, inner_shapes_distinct, reason ∈ {PRODUCT_DOES_NOT_FIT, INNER_DOES_NOT_FIT, null})
CandidateV3         every v2 Candidate field (with units_per_case meaning products per case), plus
                    inner: null | {inner_key, source ("fixed"|"designed"), arrangement {nx, ny, nz, product_axes, units},
                                   inside_mm, outside_mm, blank_mm {length, height}, board_area_m2, board_weight_kg,
                                   gross_weight_kg, inner_fill, style, board_key},
                    inners_per_case, case_arrangement {nx, ny, nz, inner_axes},
                    paperboard_area_per_unit_m2, paperboard_weight_per_unit_g,
                    corrugated_area_per_unit_m2, corrugated_weight_per_unit_g, board_weight_per_unit_g
```

With `inner = null`, `inner` is null and `inners_per_case` equals `units_per_case`.

### 5.5 API pool

The Phase 2 pool is reused (same lifespan-owned `ProcessPoolExecutor`, same off switch, same degraded-pool fallback).

### 5.6 Measured feasibility (spike, 2026-10-22; 4-worker pool, exact phase included; noisy laptop)

| Request | joint raw (actual) | distinct cases | solved | total |
|---|---|---|---|---|
| 6 per inner × 4 per case, upright | 174 | 88 | 88 | 1.31 s |
| same, all orientations | 1,188 | 600 | 200 | 2.80 s |
| units {2,3,4,6} × inners 2–12, upright | 4,891 | 2,468 | 200 | 0.78 s |
| units 2–12 × inners 2–12, upright | 17,155 | 8,630 | 200 | 1.39 s |
| units 2–8 × inners 2–8, all orientations | 29,341 | 14,783 | 200 | 4.05 s (over the cap) |
| units 2–12 × inners 2–12, all orientations | 118,333 | 59,444 | 200 | 8.5 s (over the cap) |
| R10/R11: 30×20×10 mm product, 6×4 upright, full GMA pallet | — | — | — | 10.86 s measured min (4-worker pool, post-speedup; regression ceiling 25 s) |
| R10/R11: 30×20×10 mm product, all uprights [2,4]×[2,4], full GMA pallet | — | — | — | 135.21 s measured min (4-worker pool, post-speedup; regression ceiling 200 s) |

The brute-force alternative (one Phase 2 sweep per inner shape) took 23.4 s for the third row's inputs (research 4 §3). Enumeration in pure Python dominates the big rows (~20–65 µs per raw case candidate); the plan profiles and, if needed, vectorizes `case_stage` before the speed gate.

---

## 6. Vehicles

New package `solver/src/palletopt_solver/vehicle/`: `models.py` (wire types), `presets.py` (§6.3), `load.py` (`load_vehicle`, §6.4), `limits.py` (§6.5). It depends only on slice 1's `solve()` and `limits`, never on `casedesign` or `innerdesign`.

### 6.1 Entities (vehicle-load v1)

```
Vehicle          key (string), name, kind ("container"|"trailer"|"custom"),
                 inside_mm {length 1,000..20,000, width 1,000..3,500, height 1,000..4,500},
                 door_mm {width, height} (each 500..5,000; ≤ inside width/height),
                 max_payload_kg (> 0, ≤ 60,000), source (string, presets only)
UnitLoad         key (string ≤ 120), length_mm, width_mm (footprint), height_mm (incl. pallet),
                 gross_weight_kg (> 0), units (int ≥ 1; products or cases carried, for units per vehicle).
                 Footprint sides 300..5,000 mm; height 1..4,500 mm.
VehicleLoadInputs  schema_version 1, mode "vehicle_load", vehicle, loads: list[UnitLoad] (1..200),
                   gap_mm (0..200, default 0), allow_rotation (bool, default true)
```

**Unit-load footprint.** The web builds each `UnitLoad` from a slice 1 `Solution`: `length = max(pallet.length, solution.load_length_mm)`, `width = max(pallet.width, solution.load_width_mm)`, `height = solution.load_height_mm`, `gross = solution.gross_weight_kg`, `units = cases_per_pallet` (pallet tool) or `units_per_pallet` (Case Designer).

### 6.2 Result

```
VehicleLoadResult  schema_version 1, solver_version,
                   loads: list[{key, count, floor_count, payload_count, units_per_vehicle, limiting
                                ("floor"|"payload"|"door"|"height"|null), reason (null|"DOOR_TOO_NARROW"|"DOOR_TOO_LOW"|"TOO_TALL"|"FOOTPRINT_TOO_FINE"),
                                turned_count (placements with the footprint's length across the vehicle),
                                orientations ("both"|"length_across"|"width_across"|null),
                                payload_used_kg, payload_used_frac, floor_used_frac, cube_used_frac, layout_key (null when count 0)}],
                   layouts: {layout_key: {family, proven_optimal, placements: list[{x_mm, y_mm, dx_mm, dy_mm}] (count entries,
                             vehicle coordinates: x from the front wall toward the door, y across)}},
                   meta {distinct_footprints, pool_degraded, timings_ms}
```

Loads with equal `(length, width, gap, allow_rotation, door-orientation set)` share one floor solve. The footprint key is `"<length_um>x<width_um>|g<gap_um>|<both|length_across|width_across>"`; `layout_key` is `"<footprint key>:<count>"`, so two loads on the same footprint share a layout only when their payload-trimmed counts are equal, and a trimmed load never shows extra pallets.

### 6.3 Presets (values editable; the conservative end of each published range, research 2 §2)

| key | name | inside L × W × H mm | door W × H mm | max payload kg | Sources |
|---|---|---|---|---|---|
| `iso-20` | 20' container | 5,898 × 2,352 × 2,393 | 2,340 × 2,274 | 28,200 | Maersk and Hapag-Lloyd spec sheets (research 2 §2.1); payload: lower of the two |
| `iso-40` | 40' container | 12,032 × 2,352 × 2,393 | 2,340 × 2,274 | 26,700 | same; Hapag-Lloyd 26,700 vs Maersk 28,800 |
| `iso-40hc` | 40' high cube | 12,032 × 2,352 × 2,698 | 2,340 × 2,577 | 26,460 | same; lower ends |
| `iso-45hc` | 45' high cube | 13,556 × 2,352 × 2,698 | 2,340 × 2,585 | 25,660 | Hapag-Lloyd ranges, lower ends |
| `us-53-van` | 53' dry van | 16,002 × 2,489.2 × 2,743.2 (630 × 98 × 108 in) | 2,387.6 × 2,387.6 (94 × 94 in) | 18,143.69 (40,000 lb) | migway, repackify, otrucking, cargo-planner (research 2 §2.2); door: majority view (O5) |
| `us-48-van` | 48' dry van | 14,478 × 2,489.2 × 2,743.2 (570 × 98 × 108 in) | 2,387.6 × 2,387.6 | 18,143.69 | same |
| `eu-136-curtain` | 13.6 m curtainsider | 13,600 × 2,450 × 2,600 | 2,450 × 2,600 | 24,000 | loadoptima, calcargo, loadplan (research 2 §2.3); side loading, so the door equals the inside cross-section |
| `eu-136-mega` | 13.6 m mega trailer | 13,600 × 2,480 × 3,000 | 2,480 × 3,000 | 22,000 | same |

Served by `GET /api/vehicles` with the saved custom vehicles. The UI labels the group "Typical; check your equipment's spec plate".

### 6.4 Checks and packing (`palletopt_solver.vehicle.load_vehicle(inputs, *, executor=None)`)

Per distinct footprint, in integer µm/mg:
1. **Height:** `height > inside.height` → count 0, `TOO_TALL`, `limiting = "height"`. Else `height > door.height` → count 0, `DOOR_TOO_LOW`, `limiting = "door"`.
2. **Door width:** a load enters through the rear door in the orientation it will keep. Orientation "length across" (footprint length along the vehicle width) is allowed iff `length ≤ door.width`; "width across" iff `width ≤ door.width`. Neither → count 0, `DOOR_TOO_NARROW`, `limiting = "door"`. `allow_rotation = false` keeps only "width across" (the pallet's length runs along the vehicle).
3. **Floor:**
   - **Size check first:** slice 1's `check_problem_size` on the floor problem below. A failure gives that load count 0, reason `FOOTPRINT_TOO_FINE`, `limiting = null`, and the message "This load's footprint is too small to plan on this vehicle floor (about N positions along the floor; the limit is 1,220)." Other loads are unaffected. All 15 standard footprints tried (600 × 400 up to 1,300 × 1,100 mm, with and without a 25 mm gap) pass on every preset and on the largest custom floor; near-square footprints under about 500 mm on 12–20 m floors don't (§6.5a).
   - Both orientations allowed → slice 1 `solve()` (exact phase on, C8) with case = `(length + gap) × (width + gap) × height`, pallet = vehicle floor `(inside.length + gap) × (inside.width + gap)` with pallet height 1 mm and weight 0, `max_load_height = 1 + height`, `max_layers = 1`, gross limit off (payload is step 4), overhang 0, uprights `["H"]`. Packing on the pitch `(a + g) × (b + g)` is the standard minimum-gap construction (`⌊(L + g)/(a + g)⌋` is the largest N with `N·a + (N−1)·g ≤ L`). Each reported placement keeps its true `length × width` (x, y unchanged), so neighbours end up exactly `gap` apart.
   - One orientation → the grid `⌊(L + g)/(a + g)⌋ × ⌊(W + g)/(b + g)⌋`, `proven_optimal = true`, family `column`. It's optimal for a fixed orientation: any guillotine or block split of a side into p₁ + p₂ gives `⌊p₁/a⌋ + ⌊p₂/a⌋ ≤ ⌊(p₁ + p₂)/a⌋`. Don't replace it with slice 1's two-orientation `homogeneous_count`, which would ignore the door.
   - Placements are translated so the load touches the front wall (x = 0) and is centred across the width (C5).
4. **Payload:** `payload_count = ⌊max_payload / gross⌋`; `count = min(floor_count, payload_count)`; `limiting = "payload"` when payload binds, else `"floor"`. Trimming drops the placements with the largest x (nearest the door), ties broken by larger y.
5. **Metrics:** `turned_count` = placements whose footprint length runs across the vehicle; `units_per_vehicle = count × units`; `payload_used_kg = count × gross`; `floor_used_frac = count × length × width / (inside.length × inside.width)`; `cube_used_frac = count × length × width × height / inside volume`.

### 6.5 Limits

`loads` ≤ 200 and distinct floor footprints per request ≤ 50, both checked before any solving (422 on `["loads"]`). Per-load size failures are a per-load reason, not a 422 (§6.4 step 3). Floor solves use the shared pool when there are more than 8 distinct footprints, with Phase 2's `BrokenProcessPool` → serial fallback and `meta.pool_degraded`.

### 6.5a Measured limits (2026-10-22, `spike/vehicle_limits.py`, 4-worker pool)

- Smallest footprint passing `check_problem_size` on near-square odd shapes (a × (a + 1.3) mm): 300 mm fails on the 53' van and a 20,000 × 3,500 floor; 400 mm fails on the 53'; 500 mm passes the 53' and fails 20,000 × 3,500; 600 mm passes everywhere. The 20' container passes from 300 mm.
- Exact phase: GMA on 20,000 × 3,500 gives 54 without it and a proven 55 with it (139 ms); GMA in the 53' van is 30 either way but only proven with it (13.7 ms).
- Worst request measured: 50 distinct near-minimum footprints on the 20,000 × 3,500 floor (20 legal) took 3.26 s with the exact phase (max single solve 1.97 s); on the 53' van (33 legal), 2.08 s. Hence criterion 8's 5.0 s worst-legal target. The plan re-measures and records the final values here; if a target is missed, the footprint cap is lowered, never the target.

### 6.6 Measured counts (slice 1 `solve()`, gap 0, both orientations, computed 2026-10-22; all proven optimal, 1.3–61.7 ms each)

| Vehicle | GMA 1219.2 × 1016 | EUR 1200 × 800 | 1200 × 1000 |
|---|---|---|---|
| 20' | 10 | 11 | 10 |
| 40' | 21 | 25 | 22 |
| 40' HC | 21 | 25 | 22 |
| 45' HC | 24 | 27 | 24 |
| 53' van | 30 | 40 | 32 |
| 48' van | 28 | 36 | 28 |
| 13.6 m curtainsider | 26 | 34 | 26 |
| 13.6 m mega | 26 | 34 | 26 |

Published practice: 26 GMA in a 53' van loaded straight and 30 turned; 33 EUR in 13.6 m (research 2 §2.4). The solver's 34 EUR needs zero gaps (17 × 800 = 13,600 mm exactly); with `gap_mm = 25` it drops. The UI explains turned pallets with the result's `turned_count` (§9), and the gap field is next to the vehicle picker. Measured with `gap_mm = 25` (controller, 2026-10-22): 33 EUR in the 13.6 m curtainsider (all lengthwise), 30 GMA in the 53' van, 21 GMA in the 40', 11 EUR in the 20'. The 53' van's 30 GMA are all turned (15 rows of 2, the 1,219.2 mm side across).

---

## 7. API

| Method & path | Body → response |
|---|---|
| `POST /api/case-design` | now accepts `CaseDesignInputs` (v2) **or** `CaseDesignInputsV3` (discriminated on `schema_version`) → v2 or v3 result; v2 unchanged |
| `POST /api/case-design/report.pdf` | v2 or v3 inputs; optional `vehicle_load: {vehicle, gap_mm, allow_rotation} \| null` adds a vehicle page |
| `GET /api/paperboards` | §4.2 table |
| `POST /api/vehicle-load` | `VehicleLoadInputs` → `VehicleLoadResult` |
| `GET /api/vehicles`, `POST /api/vehicles`, `DELETE /api/vehicles/{id}` | presets + custom vehicles (like `/api/pallets`) |
| `POST /api/report.pdf` (v1) | gains optional `vehicle_load`; when absent, the PDF's text is unchanged (test) |

**Contracts:** `docs/contract/case-design-request.v3.example.json` / `case-design-result.v3.example.json` (the criterion 1 inputs with a Designed inner of 6 and inners 4), `vehicle-load-request.v1.example.json` / `vehicle-load-result.v1.example.json` (GMA starter load in the 53' van and 40' container). Generated by `scripts/gen_contract.py`; API round-trip tests and web zod parse tests as before. v1/v2 files never edited.

## 8. Persistence

- `custom_vehicles (id TEXT PRIMARY KEY, name, spec_json, created_at)` — `CREATE TABLE IF NOT EXISTS`, like custom pallets.
- `project_vehicle (project_id TEXT PRIMARY KEY, vehicle_json, gap_mm, allow_rotation, rank_by_vehicle INTEGER)` — `CREATE TABLE IF NOT EXISTS`; no `ALTER TABLE` on existing tables. The project API body gains an optional `vehicle_load: {vehicle, gap_mm, allow_rotation, rank_by_vehicle} | null`, written to that table in the same transaction as the project row, read back with it, and deleted with it.
- **Duplicate** (from a shared view, slice 1 §8) sends the payload's `vehicle_load` with the inputs, so the copy keeps its vehicle settings.
- Projects' `inputs` union gains `CaseDesignInputsV3`.
- A test opens a copy of a real Phase 2 database: old rows load and both new tables are created.

## 9. Web app

- **Level stepper:** a compact line above the Case Designer's left panel, always visible: "Product · Inner carton (optional) · Case · Pallet · Vehicle (optional)". Clicking a segment scrolls to and focuses that section; the optional segments show "off" until used.
- **Inner carton section** (Case Designer, between Product and Case), collapsed by default with a "Use an inner carton" switch:
  - Fixed | Designed tabs. Fixed: inside/outside toggle, dims, units. Designed: "Units per inner" count field (Phase 2 parser).
  - Board picker (§4.2, editable caliper and grammage, `derived` note), style picker with a small diagram per style, clearance; glue and tuck flaps behind "Advanced".
  - When on, the case Search count field is labelled **"Inners per case"**. Fixed and My cases case sizing are disabled with a note while Designed is selected.
  - Inner uprights under Advanced.
- **Candidate table with inners:** added columns units/inner, inner arrangement, inner size, paperboard/unit, total board/unit. The Phase 2 "board/unit" column is renamed "case board/unit" and keeps its meaning (corrugated only). Badges: best trade-off, proven, heavy (as Phase 2) plus **derived** (either `DERIVED_INNER_BLANK` or `DERIVED_PAPERBOARD`; the tooltip says which). The best-trade-off tooltip names its three metrics.
- **In case 3D:** the case walls, inner cartons as translucent boxes, products inside each inner (instanced). Above 20,000 product instances, products are hidden and inners shown solid, with a note.
- **On vehicle view** (third toggle next to In case / On pallet in the Case Designer; a second toggle next to the 3D in the pallet tool):
  - Vehicle dropdown grouped Containers / US trailers / EU trailers / My vehicles; "New vehicle…" opens a dialog (name, inside dims, door, payload) like the custom pallet dialog.
  - Gap between pallets and "Allow turned pallets" next to the dropdown.
  - Editing a preset's values changes them for this project only (like pallet presets, slice 1 §4.4); the dropdown then shows "<preset name> (edited)" and the source note changes to "edited from <source>". "Save as my vehicle" stores it.
  - New-vehicle dialog validates inline: door width ≤ inside width, door height ≤ inside height, every field in its §6.1 range.
  - Summary line, e.g. for the pallet tool's starter case (406.4 × 304.8 × 254 mm, 9.97903214 kg; 50 per GMA pallet, gross 21.77243376 + 50 × 9.97903214 = 520.72 kg) in a 53' van: "30 pallets · 50 cases each · 1,500 cases · payload 15,622 of 18,144 kg (86%) · limited by floor". Every number comes from the result; 18,144 is the display rounding of the preset's 18,143.69 kg. When `turned_count > 0` the line adds "· 30 of 30 pallets turned to fit more" (the actual counts).
  - Count-0 reasons, in words with the numbers: `TOO_TALL` "This load is 2,800 mm tall; the vehicle is 2,743 mm inside."; `DOOR_TOO_LOW` "This load is 2,450 mm tall; the door opening is 2,388 mm."; `DOOR_TOO_NARROW` "This load is 2,400 × 2,450 mm; the door is 2,340 mm wide, so it can't go in either way round."; `FOOTPRINT_TOO_FINE` as §6.4.
  - 3D: vehicle inside as a wireframe box, door end marked, pallets drawn with their cases (instanced from the selected pallet solution's layers; above 50,000 case instances, unit loads are drawn as solid boxes).
- **Rank by units per vehicle:** a switch above the results table (both tools) appears when a vehicle is selected. On: the client sends one `/api/vehicle-load` with every visible row's unit load (deduped), adds "pallets/vehicle" and "units/vehicle" columns, and sorts by units per vehicle ↓ then the existing sort. Rows with count 0 sort last with the reason as a tooltip.
- **isCurrent gating** as slice 1/Phase 2 for every vehicle and inner view, Share, PDF and Save.
- **Units:** imperial shows caliper in pt (and in), grammage as lb/MSF, vehicle inside and door dims in ft-in, payload in lb, pallet gap in inches.
- **Accessibility** (restating slice 1 §8 for every new component): every input labelled, errors linked with `aria-describedby`, table semantics, visible focus. The vehicle dropdown uses grouped native `<select>`/`<optgroup>` (or full combobox semantics); the Fixed/Designed tabs are a proper tablist; each closing-style option carries a text label and a one-line description (e.g. "Reverse tuck end — the end tucks fold in from opposite panels"), the diagram is decorative (`alt=""`).
- **Share link:** the Case Designer always writes v3 (C7). v3 payload = v2 payload with `schema_version: 3` plus `vehicle_load: {vehicle, gap_mm, allow_rotation, rank_by_vehicle} | null` and `view` gaining `"vehicle"`. The v1 pallet-tool payload gains the same optional `vehicle_load` and `view`; old v1 links (without it) still decode. Custom vehicles travel resolved inside the payload. The 8,000-character guard stays.
- **Design:** the existing tokens and type scale; the visual pass covers every new view at 1440 and 1024 px.

### 9.1 Empty, no-fit and too-large states

- **Fixed inner, `INNER_DOES_NOT_FIT`:** the table is replaced by "This product doesn't fit inside the inner carton you entered", with the product dims next to the inner's inside dims and a button "Let the tool design the inner" (switches to Designed with the same product).
- **Designed inner, nothing ranked:** as Phase 2's "nothing ranked" state, naming the top one or two filter or exclusion reasons in plain words, with a button to the relevant inputs.
- **Designed inner over the cap (422 on `["inner","sizing"]`):** inline under the units-per-inner and inners-per-case fields: "This would check up to N inner and case combinations (limit 30,000); narrow the ranges."
- **Vehicle request over the caps (422 on `["loads"]`):** next to the rank switch: "Too many different pallet footprints to rank at once (N, limit 50); filter the table or turn off overhang." The rank switch turns off.
- **On vehicle, no vehicle picked:** a dashed floor outline with "Pick a vehicle to see how many pallets fit"; the summary line and the rank switch stay hidden.
- **Count 0 in the ranked table:** the row sorts last; pallets/vehicle shows "—" and the reason sentence (§9) is the cell's tooltip and accessible description.

## 10. Report (PDF)

- **Case Designer with an inner:** page 1 gains an inner block (inner style, board, inside/outside/blank, units per inner, paperboard per unit, a "derived" note when relevant) and a two-level arrangement drawing (products in inner, inners in case).
- **Vehicle page** (both tools, when `vehicle_load` is sent): plan view of the floor with pallets numbered from the front wall, the door end marked, vehicle and door dims, count, units per vehicle, payload used, limiting factor, the gap and rotation settings, and the line "Weight distribution and axle loads: not assessed (planned for a later phase)".
- Imperial/metric labels throughout.

## 11. Testing strategy

- **paperboard.py:** every formula on the §4.4 worked check; each style on hand-computed cases; derived flags.
- **inner.py:** inner enumeration counts vs a brute-force oracle; fixed-inner fit vs brute force; orientation composition (product → inner → case) vs an oracle enumerating all 3-level rotations.
- **sweep (inner):** criterion 2 and 3 oracles; determinism pool vs serial; cap 422 paths; the casedesign seam identity gate (pre-refactor outputs pinned).
- **vehicle:** criterion 4 table; door/height/payload paths with the `limiting` value each sets; `FOOTPRINT_TOO_FINE` as a per-load outcome next to a normal load in one request; exact phase on (the 20,000 × 3,500 GMA case gives 55); single-orientation grid vs brute force; trimming order; `turned_count`; gap (placements exactly `gap` apart); dedup of footprints; pool vs serial and the `BrokenProcessPool` fallback.
- **Bench (`-m bench`):** criterion 8 cases, plus worst-legal inner and vehicle requests found by measurement.
- **API:** contract round trips (v3, vehicle v1); v2 requests still return the v2 example byte-for-byte; vehicles CRUD; project_vehicle persistence including Duplicate with `vehicle_load` (one transaction); real-DB copy test; v1 PDF text unchanged without `vehicle_load`; the casedesign seam identity gate.
- **Web:** zod parse of both new examples; component tests for the stepper, inner section, vehicle picker and dialog (inline validation, edited presets), rank switch, On vehicle summary and every §9.1 state; an App-level integration test for isCurrent through the parent (Phase 2 lesson); share round trips for v1-with-vehicle, v3 with an inner and v3 with `inner: null`; Duplicate keeps vehicle settings; accessibility checks (labels, tablist, grouped select) with Testing Library roles; e2e for criteria 11 and 12.
- **Sabotage checks** on every oracle and identity test. **Lint gate** at every commit.

## 12. Execution model

As before: the Opus controller owns this spec, the plan, reviews and rulings; Sonnet subagents (`claude-sonnet-5`, `delegation.model`) implement and review, each briefed with a Hermes role profile (`backend-engineer` for solver/API, `frontend-engineer` for web, `test-writer` for oracles/e2e, `code-reviewer` for per-task reviews; `architect`, `product` and `code-reviewer` for this spec's review). Two lanes (solver/API and web) run in parallel after the contract task; the casedesign seam refactor runs alone first. Integration, e2e, the visual pass (real-GPU screenshots the controller checks), the final gate and whole-branch reviews come last. Nothing touches a remote host; git stays local.

## 13. Risks

1. **Folding-carton allowances and blanks are first-order** (Level-1 rule, bounding-rectangle blanks, two derived styles, derived grammage rows). Mitigation: everything editable and labelled; calibrated fold-loss later.
2. **Designed-inner enumeration cost** in pure Python near the cap. Mitigation: closed-form cap; the plan profiles `case_stage` and vectorizes before the speed gate if needed.
3. **The casedesign refactor** could change Phase 2 output. Mitigation: it runs alone, first, behind a pinned-output identity gate.
4. **Vehicle counts above common practice** (turned pallets, zero gaps). Mitigation: gap field, "turned pallets" note, `allow_rotation` switch.
5. **Door figures disagree across sources.** Mitigation: majority default, editable per vehicle, source shown.
6. **Payload ignores axle limits**, so a legal payload can still overload an axle. Mitigation: the PDF and UI say weight distribution isn't assessed; axle loads are Phase 5.
7. **Share-link length** with custom vehicles and inner specs. Mitigation: the 8,000-character guard; the plan measures a worst realistic v3 payload.
8. **Phase 5 (double-stacking, axle loads) needs a `vehicle-load v2`**: a stacking layer can't be added to v1 `placements` without editing a frozen contract. Expected, not a blocker.

## 14. Review triage (2026-10-22)

| Source | Finding | Outcome |
|---|---|---|
| Solver C1, I2 / Architect I3 | Slice 1's size check rejects small footprints on long floors; whole request failed; pallet wording | **Accepted, measured** (§6.5a): footprints ≥ 300 mm, custom vehicle bounds, per-load `FOOTPRINT_TOO_FINE` with vehicle wording; all standard footprints pass. |
| Solver I1 | Joint cap overstates the real count | Accepted: "up to" wording and measured looseness (§4.6). |
| Solver I3, M2 | Summary example not self-contained; 18,144 vs 18,143.69 | Accepted (§9). |
| Solver M1 | Single-orientation grid optimality unexplained | Accepted: one-line proof (§6.4). |
| Solver M3 | No worked numbers for derived styles | Accepted (criterion 1). |
| Architect C1 | No aggregate vehicle time budget; exact phase unstated | **Partly accepted:** measured worst case 3.26 s, target 5.0 s (§6.5a, criterion 8). **Declined** turning the exact phase off: measured 54 vs proven 55 (C8). |
| Architect C2 | v3 inputs class name collides | Accepted: `CaseDesignInputsV3`. |
| Architect C3 | Which version the Case Designer sends without an inner | Accepted: always v3 (C7), plus an e2e step (criterion 11). |
| Architect C4 | Duplicate drops vehicle settings | Accepted: `vehicle_load` in the project body, one transaction (§8). |
| Architect I1 | `case_stage` seam ambiguous | Accepted: `ProductLike` primitives signature (§5). |
| Architect I2 | Phase 2 cap in Designed path | Accepted: implied, stated (§4.6). |
| Architect I4 | No pool fallback for vehicles | Accepted (§6.4, §6.2 meta). |
| Architect I5 | Reuse `casedesign.arrange` | Accepted (§5 tree). |
| Architect I6 | Per-unit formulas | Accepted (§5.3). |
| Architect M1–M4 | Key formats, vehicle tree, gap transform, Phase 5 contract | Accepted (§5.1, §6, §6.4, §13). |
| Product C1, C2, C4, I9 | Too-large, empty and no-fit states; failure-state criterion | Accepted (§9.1, criterion 12). |
| Product C3, M4 | Accessibility for new components | Accepted (§9). |
| Product I1, I2, I3, I6, M5 | Turned-pallet copy, door-narrow copy, `limiting` for count 0, absolute payload, turned count | Accepted (§6.2, §6.4, §9). |
| Product I4, I5 | Board column meaning; derived badge | Accepted (§9). |
| Product I7 | Imperial gap and door | Accepted (§9). |
| Product I8 | Level stepper | Accepted (§9), extended to the optional Vehicle step. |
| Product M1–M3 | Dialog validation, preset edits scoped, "edited" note | Accepted (§9). |
| Controller (plan writing) | Worked numbers assumed an unquantized 0.4572 mm caliper; the solver stores µm | Corrected: calipers in §4.2 are whole µm and criterion 1 / §4.4 use 457 µm (outside 301.914, 141.191 g). Recomputed with the real `q()` and `board_weight_mg`. |
