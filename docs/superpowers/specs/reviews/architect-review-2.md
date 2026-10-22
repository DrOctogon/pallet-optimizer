# Architect Review — Pallet Optimizer Slice 1 Spec (2026-10-21)

Reviewing `docs/superpowers/specs/2026-10-21-pallet-optimizer-design.md` for interface boundaries, data-model fitness for phases 2–5, contract strategy, persistence, determinism, testability, and YAGNI/ambiguity.

## Critical

**C1 — §4.2/§7: `Project.inputs` has no schema version, so phases 2–5 can't evolve it without a silent rewrite.**
`inputs {case, pallet, constraints}` is a flat object with a single `case`. Phase 2 (product-in-case) nests a package inside the case; phase 3 (mixed SKU) needs an array of cases with quantities. With no discriminator, an API loading an old persisted row after a phase-2 deploy can't tell old-shape from new-shape JSON, and `PUT` full-document replace has no safe migration path. Note the share-link payload *does* carry `{v:1, ...}` (§8) but the persisted `Project.inputs` does not — inconsistent versioning between the two places that store the same shape.
**Fix:** change §4.2 to `inputs {schema_version: 1, mode: "single_sku_case", case, pallet, constraints}` and require the API to read `schema_version`/`mode` on load, rejecting (not silently coercing) rows it doesn't recognize. Mirror the same `schema_version` key name in the share-link payload (§8) so there is one versioning convention, not two.

**C2 — §12: the contract files are unversioned, so phase 2+ will break slice-1 tests or silently drift.**
`docs/contract/solve-request.example.json` / `solve-result.example.json` have no version in their filename or content. Once phase 2 changes the request shape, either the file is overwritten (losing the slice-1 regression fixture) or a second file is added ad hoc with no naming rule, and nothing stops the web and API lanes from drifting again in a later phase.
**Fix:** name them `solve-request.v1.example.json` / `solve-result.v1.example.json`, embed `schema_version`/`solver_version` inside, and add one sentence to §12: "a new phase adds `vN` files; it never edits a committed `vN-1` file."

## Important

**I1 — §4.2: `Case` and `Pallet` have no `id` field inside `inputs`.**
Phase 3 (mixed SKU) needs stable per-SKU identity (quantities, per-SKU rules) and phase 2 needs to reference a saved case-style across sweeps. Retrofitting an id onto an embedded object already round-tripped through persisted projects and share links is a breaking change to every stored row.
**Fix:** add `id: uuid4` to `Case` in §4.2 now (even though slice 1 only ever has one), e.g. `Case  id (uuid4), length_mm, ...`. Zero behavior change today, no migration needed in phase 3.

**I2 — §6/§7: no optimistic concurrency on `PUT /api/projects/{id}`.**
"full-document replace on PUT" with no version/etag means two tabs (or a share-link "Duplicate to edit" + the original) can silently clobber each other. Low risk for single-user slice 1, but the data model (no `version` column) forces a schema migration to fix later rather than just flipping on a check.
**Fix:** add `version INTEGER NOT NULL DEFAULT 1` to the `projects` table (§7) and require `PUT` to send `If-Match: version`; 409 on mismatch. Can be a no-op check in slice 1 (always version 1) but the column must exist now.

**I3 — §5.4: tie-break rule for interlock transform selection is ambiguous.**
"Choose the transform with the highest bridging ratio... ties in that order." It's unclear whether "that order" refers to the enumeration order given two sentences earlier (`rotate_180`, `mirror_length`, `mirror_width`) or some other ordering, and whether a transform that is identical to the untransformed layer (bridging ratio tie with "no transform") should still count as "interlock". An implementer could reasonably pick either reading.
**Fix:** replace with: "Ties are broken by first-found in the order `rotate_180`, `mirror_length`, `mirror_width`. If the highest-bridging transform yields a placement set identical to the untransformed layer, `interlock` is not offered for that layout (falls back to `column` only)."

**I4 — §6: no documented error path for internal solver failure (e.g., CP-SAT exception, OR-Tools infeasible model error).**
§4.3 covers validation 422s, §6 covers 404s and snapshot 422, but `POST /api/solve` has no stated behavior when the solver itself raises (vs. returning zero solutions, which is explicitly a 200). Leaving this unstated invites an implementer to either leak a stack trace or hang.
**Fix:** add to §6: "Any unhandled solver exception → 500 `{error: \"solve_failed\"}`; the exception is logged server-side only (no stack trace in the response body)."

## Minor

**M1 — §4.2: `Project` has no owner/tenant field placeholder.**
Phase 5 (SaaS auth) will need `owner_id`/`org_id` on `projects`. `ALTER TABLE ADD COLUMN ... DEFAULT NULL` is cheap in SQLite so this isn't a rewrite risk, but worth a one-line forward note in §7 so the phase-5 planner isn't surprised the column is nullable-by-default rather than backfilled.

**M2 — §5.1: `budget_cells`/`exact_phase` are "not exposed by the API" with no stated reason.**
Fine for slice 1, but phase 5 billing tiers will plausibly want to vary budget by plan. Worth one clause: "kept private because slice 1 has one tier; revisit when plan-based limits exist" — otherwise a reviewer in phase 5 may assume this was an oversight rather than a deliberate YAGNI call.

**M3 — §7: `custom_pallets` has no `schema_version`/versioning note, inconsistent with the C1 fix on `projects.inputs_json`.** Once C1 is applied, call out explicitly that `custom_pallets` rows don't need it (they're a flat, stable shape) so a reviewer doesn't ask why one table got a version column and the other didn't.

## Looks good

- Integer-µm quantization at one boundary (§4.1) plus determinism guarantees via fixed cell budgets and single-worker/seeded CP-SAT (§5.2–§5.3, §14) is the right call for reproducible share links — no wall-clock dependence anywhere in the solver.
- Solver/API/web boundary is clean: `palletopt_solver` has no I/O and no web imports (§5, §10), so extracting it into an async worker for phase-5 scale is a deployment change, not a code rewrite.
- Oracle fixture built by an *independent* CP-SAT script rather than the solver's own exact phase (§11.1) avoids circular correctness testing — good instinct.
- Report endpoint re-solving server-side rather than trusting client geometry (§6) closes an obvious tamper/drift vector for share-link PDFs.
- Clean-room rule (§3) and "Not in slice 1" exclusion list (§15) are both unambiguous and testable by a reviewer.
