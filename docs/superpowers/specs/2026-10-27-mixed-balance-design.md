# Phase 4.1 — Load balance for mixed pallets (design)

Status: approved by the controller, 2026-10-27. This builds on `2026-10-26-mixed-pallet-design.md` (Phase 4). Everything there still holds unless this file changes it. **Shipped: merged to `main` on 2026-10-29 (Phase 4.1).**

## 1. Problem

Flush-only support (Phase 4 C3) lets a pallet continue only above the tallest cases of the layer below. When those cases sit in a strip, the upper layers stack there and the load leans. Order-8 (`e2e/fixtures/order-8.csv`), build B1 has its centre of gravity (CoG) 167.9 mm from the deck centre on a 1,219 × 1,016 mm deck. Users can't see this today, and they can't limit it.

## 2. Decisions

| # | Decision |
|---|---|
| B1 | **Metric.** For every build, compute the load's centre of gravity: the weight-weighted mean of the case centres (`x + dx/2`, `y + dy/2`) over every placement on the pallet. The pallet's own weight is excluded (it is centred and doesn't move the offset). `cog_offset_mm` is the horizontal Euclidean distance from the load's CoG to the deck centre (`L/2`, `W/2`). A build with no placements has offset 0. |
| B2 | **Optional limit.** `constraints.max_cog_offset_mm: float \| None`, default `None` (no limit), `ge=0`, `le=5000`. With `None`, the solver's choices are byte-identical to Phase 4: same plans, same pallets, same placements. |
| B3 | **Where the limit is enforced.** In `stacking.can_add`, only when the pallet is **non-empty**: the stack *after* adding the layer must satisfy the limit. Because every addition is checked, every intermediate stack during building also satisfies it, and an intermediate stack is a real state on the warehouse floor. A single layer on an empty pallet is always accepted, so the R15 "layer can't start a fresh pallet" guard never fires because of balance. |
| B4 | **Exact integer test.** With µm and mg integers: `W = Σ wᵢ`, `Mx = Σ wᵢ·(2xᵢ + dxᵢ)`, `My = Σ wᵢ·(2yᵢ + dyᵢ)`. The load is within limit L (µm, floored with `q_floor`) iff `(Mx − W·Lx)² + (My − W·Ly)² ≤ (2·W·L)²`, where `Lx`, `Ly` are the deck length and width in µm (the deck centre doubled). No floats appear in any comparison. |
| B5 | **Single-layer exception is visible.** A one-layer pallet over the limit is still built (B3). Its build carries `cog_within_limit: false`, and the web and PDF say "Single layer — can't be rebalanced by stacking". With no limit set, `cog_within_limit` is `null`. |
| B6 | **Wire fields (v4, additive).** `PalletBuild.cog_offset_mm: float` (mm, rounded like other mm fields) and `PalletBuild.cog_within_limit: bool \| None`. `MixedSummary.max_cog_offset_mm: float` (the maximum over builds; 0 for no builds). `MixedConstraints.max_cog_offset_mm: float \| None = None`. `schema_version` stays 4: old requests without the field are valid, and the server always sends the new result fields. |
| B7 | **Performance.** Each `LayerPlan`'s `(W, Mx, My)` is computed once and memoised by identity, using the same guard as the R21 overlap cache. `can_add` sums cached per-layer moments. Criterion 8 targets are unchanged: 60 SKUs ≤ 1.0 s, worst legal ≤ 5.0 s pooled. |
| B8 | **Web.** The limits panel gets a field **"Max off-centre"** (length units; blank = no limit). The build table gets an **"Off-centre"** column (formatted length). When a build is over the limit, the column shows a warning style and the text "over limit". The build-list header for each build shows "Load centre: N mm off centre". Share links and projects (v4) round-trip the new constraint; old links without it load as "no limit". |
| B9 | **PDF.** Page 1 inputs list "Max off-centre: none" or the value. Each build page shows "Load centre of gravity: N mm from the deck centre" (plus "over limit" or "Single layer — can't be rebalanced by stacking" when it applies). The footer's approximation sentence also covers this ("assumes uniform density within each case"). |

## 3. Acceptance criteria

1. **No limit is the identity.** For all 110 golden instances, the result with the three new fields removed hashes exactly to the Phase 4 golden hash at `736e7b3`.
2. **Metric.** Order-8 at HEAD reports B1 `cog_offset_mm` = 167.9 (± 0.1) and B2 = 114.6 (± 0.1). These are the S8 report numbers; recompute them if they differ, and explain why.
3. **Limit holds.** For 300 seeded property instances, each with a random limit in {25, 50, 100, 200} mm:
   - every build with ≥ 2 layers has `cog_within_limit = true`;
   - every intermediate stack prefix is within the limit, checked by the independent oracle (§4, T2);
   - pallet counts are ≥ the no-limit count;
   - no case is lost.
4. **Order-8 with a 50 mm limit.** Every multi-layer build is within 50 mm, and the result is oracle-clean. Record the pallet count; the expectation is ≥ 2.
5. **Speed.** Benches unchanged and passing with no limit. With a 100 mm limit on the worst legal instance, ≤ 5.0 s pooled; report the number.
6. **Web.** Field validation: negative → error; blank → `null`; unit toggle reformats. Build table column with over-limit styling, build-list header line, share and project round-trips (old v4 link without the field → no limit). Checked visually with ego lite at 1440 × 900.
7. **PDF.** Inputs line, per-build line, over-limit and single-layer wording. A real-pipeline render is inspected.

## 4. Tasks

- **S9 (solver):**
  - B1–B7 in `mixed/{models,geom,stacking,build,builds}.py`. `Budget` gains `max_cog_um: int | None = None` as its **last** field, with a default.
  - Criterion 1 identity proof, then re-pin the golden hashes. Regenerate the contract files with `scripts/gen_contract.py`.
  - Criterion 2, 4 and 5 tests.
- **T2 (oracle, independent):** extend `solver/tests/mixed/oracle.py` from this spec only, without reading `stacking.py` or `builds.py`.
  - Recompute `cog_offset_mm` and check it within 0.1 mm.
  - When a limit is set, check every multi-layer build, bottom-up, at every prefix.
  - Check that `cog_within_limit` matches.
  - Wire the criterion 3 property test.
- **W13 (web):** B8. Code against the field names in B6; hand fixtures get the new fields. The real-contract test may fail until S9 regenerates `docs/contract/`; the controller re-runs it after the wave.
- **A4 (API/PDF):** B9 in `report_mixed.py`, plus API tests for the constraint (422 on a negative value). Wave 2, after S9.
- **Reviews:** S9 + T2, W13, A4. Then the controller gate (lint, tsc, full suites, bench, e2e, `gen_contract --check`, frozen diff) and an ego lite pass.
