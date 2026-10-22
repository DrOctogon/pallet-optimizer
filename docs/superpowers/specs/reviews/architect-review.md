# Architect Review — Pallet Optimizer Slice 1 Design Spec

Reviewing `2026-10-21-pallet-optimizer-design.md`. Citations are section numbers (`§`).

## Critical

**C1 — §5.4: variable-name collision makes the layers formula ambiguous/wrong.**
`layers k = min(⌊(H_max − H_pallet)/h⌋, ⌊(W_max − W_pallet)/(n·w_case)⌋, max_layers or ∞)`. `W` is already `Pallet.width_mm` / container width everywhere else in the doc, but here the second term is clearly a **weight** budget (it's divided by `n·w_case`, weight per layer). An implementer could take "W_max − W_pallet" literally and invent a nonexistent `max_load_width_mm` constraint. Replace with:
`layers k = min(⌊(max_load_height_mm − pallet.height_mm)/h⌋, ⌊(max_gross_weight_kg·1_000_000 − qw(pallet.weight_kg))/(n·qw(case.weight_kg))⌋, max_layers or ∞)` — all terms in integer mg per §4.1, `n` = cases_per_layer.

**C2 — §4.2/§7: `Project.inputs` has no schema discriminator, blocking phases 2–3 by construction.**
The task brief for this review asks explicitly whether `inputs` needs versioning — it does. Slice 1's `inputs {case, pallet, constraints}` is single-SKU-shaped. Phase 2 (product-in-case) and Phase 3 (mixed-SKU, multiple cases+quantities) need structurally different payloads, but they'll land in the same `inputs_json TEXT` column with no tag to tell them apart on read. Fix §4.2:
`Project … inputs {kind: "single_sku", schema_version: 1, case, pallet, constraints}, …` and add to §7: "the API dispatches pydantic model selection on `inputs.kind`/`schema_version`, so later phases' input shapes coexist in the same table without migrating old rows." Note the share-link payload (§8) already does this (`v:1`) — mirror that pattern here instead of inventing a second convention.

**C3 — §6: no API versioning, yet the contract (§12) and six-phase roadmap (§2) guarantee the request/response shape changes repeatedly.** Unversioned `/api/solve` means every phase-2+ shape change is a breaking change to a URL that share links, PDF reports, and (phase 6) third-party API keys all depend on. Cost to fix now is a prefix; cost to fix later is a migration across every client. Change the route table header to bind under `/api/v1/...` (`/api/v1/solve`, `/api/v1/pallets`, `/api/v1/projects`, `/api/v1/report.pdf`); health check can stay unversioned.

**C4 — §5.1 vs §5.6: the top-level pipeline omits/contradicts dedup and underhang-filter ordering.** §5.1 step 3–4 end with "Then merge across uprights, rank (§5.6), and truncate to 50" — it never mentions dedup or the underhang filter, both defined under §5.6. §5.6 then says "Dedup **per upright**," implying dedup must happen *before* the merge across uprights that §5.1 describes. As written, an implementer could dedup after merging (silently collapsing two genuinely different uprights that happen to produce the same placement set) or before (correct). Replace the §5.1 tail with: "Then, per upright: dedup (§5.6) and apply the underhang filter (§5.6). Merge across uprights, rank (§5.6), and truncate to 50."

## Important

**I1 — §4.3 omits the `max_layers ≥ 1` validation implied by §4.2.** The entity definition says `max_layers int ≥1 or null`, but the §4.3 validation list never checks it, so a client sending `max_layers: 0` either silently reaches the solver (contradicting the entity's own constraint) or is rejected by an unspecified rule. Add to §4.3: "`max_layers` null or ≥ 1."

**I2 — §5.7: `MAX_LAYERS_ZERO` infeasibility reason is mislabeled.** Per §5.4, `k=0` can result from the height term, the weight term, *or* the `max_layers` term being the binding minimum — not only from a user-supplied `max_layers`. Given I1 forbids `max_layers=0` as input, the reason as named looks unreachable from its own name. Rename to `ZERO_LAYERS_FIT` and add: "the binding term is reported separately via `limiting_factor` for layouts that got far enough to compute it."

**I3 — §4.2/§7: is `Project.inputs.pallet` a snapshot or a live reference to `custom_pallets`?** `DELETE /api/pallets/{id}` (§6) has no stated effect on projects that used that pallet. If `inputs.pallet` stores only an id, deleting the custom pallet breaks every project referencing it with no documented error path. Add one sentence to §4.2: "`inputs.pallet` is always a fully materialized `Pallet` (or preset snapshot), never a reference by id — deleting a custom pallet never affects existing projects."

**I4 — §7: no repository abstraction named, so SQLite→Postgres (phase 5, multi-tenant) risks a rewrite instead of a swap.** The spec describes tables and raw SQL shape but not where queries live. If route handlers embed `sqlite3` calls directly, adding `org_id`/auth in phase 5 touches every handler. Add to §7: "API route handlers call a `ProjectRepository`/`PalletRepository` interface (plain Python, sync, one method per query); the SQLite implementation is the only thing phase 5 needs to replace."

**I5 — §7: `schema_version` table exists with no migration mechanism.** `CREATE TABLE IF NOT EXISTS` only handles the from-scratch case; nothing describes what happens when phase 2+ adds a column/table to an existing local DB. Add: "on startup, the API runs any `migrations/NNN_*.sql` files whose number exceeds the stored `schema_version`, then updates it — even slice 1 ships migration `001_init.sql` so the mechanism exists before it's needed."

**I6 — §1 criterion 3: "layer count" is an undefined, overloaded term.** Elsewhere `layers` = vertical stack count `k` (§5.4/§5.5) and `cases_per_layer` = count within one layer (the thing CP-SAT proves optimal in §5.3). Criterion 3 ("the solver never returns a layer count above the exact optimum") is almost certainly about `cases_per_layer`, but as worded a reader could check `layers` (k) instead, which is pure arithmetic and never approximate. Reword to: "the solver never returns a `cases_per_layer` above the exact optimum for that footprint."

## Minor

**M1 — §6: pallets endpoints have no PUT, unlike projects.** Likely intentional (pallets are immutable; edit = delete+recreate), but say so: add "custom pallets are immutable once created; there is no update endpoint by design" to §6's intro line.

**M2 — §4.2 never formally defines `CustomPallet`'s shape**, only implied via §6's response type and §7's table. Add a one-line entity block: `CustomPallet = Pallet + {id (uuid4), created_at}`.

**M3 — `solver_version` (used in §5.7, §8, §12 determinism checks) has no stated source.** Add one line to §5: "`solver_version` is the `palletopt_solver` package's `__version__` string."

## Looks good

- Solver/API/web boundaries are crisp: solver has no I/O and may not import API/web (§10); report endpoint re-solves server-side and never trusts client geometry (§6) — correct trust boundary.
- Determinism strategy is thorough and matched to the actual risk: integer µm/mg quantization at one boundary (§4.1), single-worker deterministic CP-SAT (§5.3), `solver_version` embedded in every result, and a dedicated Hypothesis property test for it (§11.1) — this directly protects the share-link reproducibility promise (§1.5).
- Contract strategy (§12) is appropriately lightweight: a committed example request/result pair tested on both sides, with a documented, specific reason for rejecting codegen (TS peer-range conflict) rather than a vague "simpler is better." Good trade-off discipline.
- Phase roadmap (§2) keeps each phase's own spec/plan/build cycle instead of pre-designing phases 2–6 inline — correctly resists speculative generality while still naming the eventual shapes (vehicles, mixed-SKU, auth) so slice 1 doesn't accidentally foreclose them, aside from the gaps above.
- Share-link payload already versions itself (`v:1`, §8) and degrades gracefully on `solver_version` mismatch or a missing `sel` — this is the right pattern; C2 just asks for the same discipline on persisted `Project.inputs`.
