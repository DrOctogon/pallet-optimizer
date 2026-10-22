# Architecture review — Phase 2 Case Designer design spec

Reviewer: architect (read-only). Spec: `docs/superpowers/specs/2026-10-22-case-designer-design.md`.
Checked against code on `feat/phase-2-case-design` as it actually is today (not the pre-slice-1
research spike in `docs/research/phase2/4-integration.md`, which was written against an earlier
commit and is cited below only where still accurate).

Counts: **3 Critical, 5 Important, 2 Minor.**

---

## Critical

### C1 — Adaptive "skip by achieved units" pruning (§5.1 step 7) cannot be both pool-parallel and deterministic

**Spec:** §5.1 step 7: "for distinct candidates in descending `upper_bound_units` order, call
`solve(case_inputs, exact_phase=False)`. Skip any candidate whose upper bound is below the best
units already achieved by at least `MAX_RESULTS = 200` candidates." Combined with §5.2: "pool and
serial runs must give identical output (criterion 7)."

**Problem:** the skip decision for candidate *N* depends on the *solved* results of earlier
candidates ("best units already achieved" — a branch-and-bound style cutoff, not a static property
computed in step 6). That is inherently a function of *completion order*. Under
`ProcessPoolExecutor`, several candidates run concurrently and complete in wall-clock order, not
submission order — the pool genuinely cannot guarantee that candidate *N*'s skip/no-skip decision
sees the same "already achieved" state every run, let alone the same state as the serial path. So
either (a) the adaptive skip is disabled under the pool and every candidate gets solved (in which
case pool output already differs structurally from serial, which *does* skip), or (b) someone
implements an adaptive skip against the pool too, in which case it is not reproducible run-to-run
even holding the request fixed — directly contradicting criterion 7, which this very feature is
supposed to satisfy for share links. No amount of careful coding resolves this; the rule itself is
order-dependent and the transport (pool) is order-nondeterministic.

**Fix (spec wording):** remove the "achieved so far" condition. Replace step 7 with a cutoff that is
computable entirely from the **step-6 cheap bounds**, before any `solve()` call is dispatched, e.g.:
"Rank all distinct candidates by `upper_bound_units` descending. Solve (no-exact) the first
`MAX_RESULTS = 200` of them, full stop, regardless of what any solve returns. Candidates ranked
201+ by bound are `not_solved` with their bound; this is a static top-K by bound, not a function of
any solve's result." This is now a precomputed partition, safe to hand to the pool in one batch, and
identical for serial and pool runs. Add a determinism test with two candidates whose bounds are
close enough that true branch-and-bound would make the solve-vs-skip line debatable, to pin the
static rule down.

### C2 — `check_problem_size` is wired to *raise*, not return, at the exact place the spec needs it to return

**Spec:** §4.4: "Each candidate's derived case must pass slice 1's `check_problem_size` on the
request's pallet. Candidates that fail are kept in the result as excluded... They are never solved
and never crash."

**Code:** `check_problem_size` (`solver/src/palletopt_solver/limits.py:186-230`) is a pure function
that returns `list[tuple[str,str]]` — fine on its own. But the *only* place it is wired into slice 1
today is inside `Inputs._cross_field_rules` (`models.py:122-138`), which **raises**
`pydantic_core.ValidationError` the moment a violating `Inputs` is constructed. Per §5.4, each
candidate becomes a slice-1 `Inputs(case=derived_case, pallet=request.pallet,
constraints=request.constraints)` — constructing *that* object is exactly what triggers the raise.
There is no code path today that calls `check_problem_size` and gets a quiet `[]`/non-empty answer
back without also risking the `Inputs(...)` constructor throwing. For a sweep building hundreds of
per-candidate `Inputs` instances, this forces either (a) wrapping every candidate's `Inputs(...)` in
`try/except ValidationError`, string/location-sniffing the error to tell "problem too big" apart from
the (already-satisfied, request-level) height/weight cross-checks — fragile and slow as routine
control flow — or (b) some other, unstated path. Two implementers will diverge here; one will use
exceptions as control flow per candidate (hundreds of times per request), the other will find a
cleaner route, and nothing in the spec picks between them.

**Fix (spec wording):** add to §5.1 step 5/§5.4: "Before constructing the validated slice-1 `Inputs`
for a candidate, call `limits.check_problem_size()` directly on an **unvalidated** object with the
right shape (e.g. `palletopt_solver.models.Inputs.model_construct(case=derived_case,
pallet=request.pallet, constraints=request.constraints)`, which skips `model_validator`s). If it
returns violations, mark the candidate excluded with `PALLET_PROBLEM_TOO_LARGE` and skip
construction of the real `Inputs` entirely. Only candidates that pass get the real, validated
`Inputs` passed to `solve()`." This also sidesteps the fact that `Case.length_mm`/`width_mm`/
`height_mm` have a hard `le=20000` field ceiling and `weight_kg` has `le=10000` (`models.py:32-35`)
— a candidate whose outside dims or gross weight exceed those (possible since `max_inside_mm` and
`max_case_gross_kg` in `SearchLimits` are both optional/nullable, §4.1) would otherwise blow up on
field validation, a crash path with no named reason in §4.4's filtered-reason list. The spec should
state explicitly that candidates are checked against `Case`'s and `Pallet`'s own field bounds too,
before any `Inputs` construction, with a named exclusion reason (today's `PALLET_PROBLEM_TOO_LARGE`
is the closest fit; the spec should say so).

### C3 — The project (and share-link) persistence layer is hardcoded to slice-1's `Inputs` type; nothing in the spec changes that

**Spec:** §7: "Projects: `inputs_json` may now hold v1 or v2 inputs. The loader dispatches on
`(schema_version, mode)`. Unknown pairs give 500 `unsupported_project_schema`, as in slice 1."

**Code, verified:**
- `api/src/palletopt_api/models.py:28-45` — `ProjectIn.inputs: Inputs`, `Project(ProjectIn)`,
  `ProjectUpdate(ProjectIn)` all type the `inputs` field as the slice-1 `Inputs` class, full stop.
  FastAPI/pydantic will 422-reject a v2 `CaseDesignInputs` body at `POST /api/projects` before it
  ever reaches `db.py`, because `schema_version: Literal[1]` and `mode: Literal["single_sku_case"]`
  don't match.
- `api/src/palletopt_api/routes_projects.py:25-30` (`_row_to_project`) unconditionally does
  `Inputs.model_validate_json(row["inputs_json"])` — one hardcoded type, no branching on
  `schema_version`/`mode` at all. Any v2 row (hypothetically inserted straight into SQLite, bypassing
  the 422 above) would always raise `ValidationError` → always return the 500
  `unsupported_project_schema`, i.e. a v2 project can **never** load, not just "unknown pairs."

The spec's sentence describes the *desired* behavior but does not say anyone has to touch these two
files, and nothing elsewhere in §6/§7/§8 names them. Given the "import, don't change" instruction is
written for the *solver* package (§5), an implementer reading only §7 could reasonably believe the
existing dispatch described there already exists — it doesn't; today there is exactly one type, and
exactly one unconditional parse.

**Fix (spec wording):** add to §7, explicitly naming files: "`api/src/palletopt_api/models.py`'s
`ProjectIn.inputs`/`Project.inputs`/`ProjectUpdate.inputs` fields become `Inputs | CaseDesignInputs`
(a pydantic `Union`, left-to-right try order, since the two variants discriminate cleanly on
`mode`). `routes_projects.py::_row_to_project` must parse the raw `inputs_json` once (e.g.
`json.loads` to peek `mode`), choose the matching model, then `model_validate`; replace the single
hardcoded `Inputs.model_validate_json(...)` call. `ReportRequest.inputs` on the v1
`/api/report.pdf` route is unaffected (v2 reporting uses the new `/api/case-design/report.pdf`
endpoint with its own request model per §6.1)." Also extend this note to the web side: `share.ts`'s
`SharePayload`/`sharePayloadSchema` (`web/src/lib/share.ts:6-22`) likewise hardcode
`schema_version: z.literal(1)` and a single `inputs: Inputs` shape — §8's "the URL fragment carries
the v2 inputs" needs the same explicit instruction to turn this into a discriminated union (or a
second, mode-tagged payload type) rather than leaving the reader to infer it.

---

## Important

### I1 — Worker-pool lifecycle and ownership is underspecified for a `uvicorn --reload` + FastAPI process

**Spec:** §5.2: "a module-level `concurrent.futures.ProcessPoolExecutor` using the `spawn` context,
created lazily and shut down at exit. The API owns one per process."

**Problem:** there is no `ProcessPoolExecutor`/`multiprocessing` anywhere in the current codebase
(confirmed: no matches in `solver/` or `api/`), so this is 100% new infrastructure with no existing
pattern to anchor it. "Created lazily... shut down at exit" doesn't say *which* exit hook (a bare
module-level global with `atexit.register` behaves differently from a FastAPI `lifespan` context
manager tied to app startup/shutdown — the latter is the idiomatic choice and the only one that
cleanly supports "start the pool once per app instance, not once per process-wide import"). Two
concrete risks this leaves open:
1. `uvicorn --reload` restarts the app object (not necessarily the OS process) on file changes; a
   bare module-level executor created once at import time can survive a reload while holding worker
   processes pointed at stale code, or conversely get re-created and leak the old pool's workers if
   the module is re-imported. A `lifespan`-scoped pool avoids both.
2. pytest with the pool "off switch" (`PALLETOPT_CASEDESIGN_WORKERS=0`) must have that env var read
   **before** the module that defines the lazy singleton is first imported in a given process; under
   parallel test execution (`pytest -xdist`) each worker process needs it set independently. The spec
   doesn't say where this gets read or enforced, risking a flaky dependency on import order.

**Fix (spec wording):** "The pool is owned by a FastAPI `lifespan` context manager in `main.py`'s
`create_app()`, created on startup and `shutdown(wait=True)` on app shutdown — not a bare
module-level global. The off switch is read once at `create_app()` time, not at arbitrary import
time, so it is safe under both `uvicorn --reload` and parallel pytest workers." Also specify exit
behavior for a crashed worker (OOM, SIGKILL) mid-sweep: the spec should say whether a
`BrokenProcessPool` is caught and the sweep falls back to serial for the remaining candidates, or the
whole request 500s — today's `/api/solve` precedent (`routes_solve.py:21-28`) catches broad
`Exception` and returns a generic `solve_failed`, which would silently swallow a worker crash as
"solve failed" with no distinction from a normal bug; §5.1/§6.2's `meta` should probably carry a
flag if the pool degraded mid-request.

### I2 — "Not solved" (skipped) candidates have no defined place in the ranked `candidates` list's sort order

**Spec:** §6.2: `candidates: list[Candidate]` is sorted by the §5.5 key, whose primary term is "units
per pallet descending." But §5.1 step 7 also produces "not solved" candidates (via the C1 mechanism
above) whose `units_per_pallet` is `null` (per the `Candidate` schema: `units_per_pallet | null`).

**Problem:** a sort key that starts with `units_per_pallet` has no defined ordering for entries where
that field is `null`. The spec doesn't say whether not-solved candidates appear in `candidates` at
all (interleaved somewhere, defeating the primary sort key), get appended after all solved ones
ordered by `upper_bound_units` as a fallback, or are entirely omitted from `candidates` and only
reflected in `meta.not_solved`'s count. `candidates` is capped at `MAX_RESULTS` (≤200, §6.2), and
`MAX_RESULTS` is also the cutoff used for step 7's solve budget — suggesting the intent is that
not-solved candidates never make it into `candidates` at all — but §5.1 step 7's own sentence
("Skipped candidates show as 'not solved' with their bound") implies they *are* shown somewhere.

**Fix (spec wording):** state explicitly: "`candidates` contains only solved (or exact-phase-pending)
candidates, always ≤ `MAX_RESULTS`; not-solved candidates are never added to `candidates` or
`excluded` — they exist only as a count, `meta.not_solved`, since their bound was already outside the
top `MAX_RESULTS` by construction (per the C1 fix, this is now a hard, static guarantee, not an
adaptive one)."

### I3 — Database "migration" framework referenced in §7 does not exist in the codebase

**Spec:** §7: "`db.py` schema version 1 → 2 through a forward-only migration on start."

**Code, verified:** `api/src/palletopt_api/db.py` has no migration runner of any kind. `_SCHEMA_SQL`
(`db.py:17-42`) is one block of idempotent `CREATE TABLE IF NOT EXISTS` statements, run unconditionally
on every `init_db()` call. `SCHEMA_VERSION = 1` (`db.py:15`) is written once to a `schema_version`
table (`db.py:50-52`, only `if count == 0`) and is **never read or compared anywhere** in `db.py`,
`routes_projects.py`, or `routes_pallets.py` — it is dead data today. Adding `custom_cases` is, in
reality, just one more `CREATE TABLE IF NOT EXISTS` block appended to `_SCHEMA_SQL` — the existing
pattern already handles "run this against an old DB that doesn't have the table yet" with zero new
machinery. Calling this "a forward-only migration" implies something more than that exists or must be
built, and leaves open whether the dead `SCHEMA_VERSION` constant/row is expected to become live
(bumped to 2, with an `UPDATE schema_version SET version = 2` added, and — if so — whether that
matters to anything, since nothing consumes it).

**Fix (spec wording):** "Add one more `CREATE TABLE IF NOT EXISTS custom_cases (...)` statement to
`db.py`'s existing `_SCHEMA_SQL` block, following the same idempotent pattern already used for
`custom_pallets`/`projects`. No migration runner is needed — the existing bootstrap already handles
upgrading an old database that lacks the table. Leave the `schema_version` table and
`SCHEMA_VERSION` constant as they are; they are not read anywhere today and this phase does not
change that." (Or, if the controller actually wants the version row to become meaningful: say so and
specify what reads it.)

### I4 — Share-link payload shape for v2 doesn't say what "the view" is, or whether a drilled-into (non-best) pallet solution is carried

**Spec:** §8: "the URL fragment carries the v2 inputs, the selected `candidate_key` and the view."
§9 (PDF request): `{inputs, candidate_key, pallet_solution_key?, unit_system}`.

**Problem:** §8 names "the view" without defining its values (presumably "In case" vs "On pallet," per
the centre-panel toggle described earlier in §8, but that's an inference, not a stated enum) and
doesn't mention `pallet_solution_key` at all, even though §9's PDF request has it as a distinct,
optional field from `candidate_key`. Per §5.4, a `Candidate.pallet` is "the **best** pallet solution"
found by the sweep, but §0.2 C3 says the full pallet solution list for a selected candidate comes
from a live `/api/solve` call — meaning a user can select a *different* (non-best) pallet layout for
the same case candidate while on the "On pallet" view. If they do that and then share, does the link
reproduce their chosen pallet layout, or always snap back to the sweep's best? Today's v1
`SharePayload` has no analogous concept (one case, one pallet result list, one `sel`); v2 needs an
explicit answer.

**Fix (spec wording):** define the v2 share payload fields exactly, e.g.: `{schema_version: 2,
solver_version, case_solver_version, unit_system, inputs: CaseDesignInputs, candidate_key: string |
null, pallet_solution_key: string | null, view: "case" | "pallet"}`, and state the reload behavior:
"On load, re-run `/api/case-design` to get `candidate_key`'s candidate, then (if `pallet_solution_key`
is set and `view == "pallet"`) re-run `/api/solve` on that candidate's `pallet_case` to restore the
exact selected layout; otherwise show the candidate's own best `pallet` result."

### I5 — `casedesign/limits.py`'s pre-enumeration candidate cap and the pallet-stage `check_problem_size` cap are two independent gates with no stated interaction

**Spec:** §4.4 describes `MAX_RAW_CANDIDATES` (pre-enumeration, closed-form, 422 on violation) and
separately `check_problem_size` (per-candidate, post-derivation, excludes rather than rejects). These
are fine individually, but the spec doesn't say what happens when a request is *legal* under
`MAX_RAW_CANDIDATES` (e.g. 15,000 raw candidates) yet produces, after canonicalization, more than
`MAX_DISTINCT_CASES = 1,500` distinct cases *and* most of those fail `check_problem_size` — is the
`meta.filtered` bucket for `PALLET_PROBLEM_TOO_LARGE` bounded by anything, or could a pathological
but technically-legal request spend its entire time budget constructing-and-discarding thousands of
oversized candidates before ever reaching step 6's cheap bound (which is supposed to be the fast
reject)? Re-reading §5.1, step 5 (filter by §4.4 limits, which includes the per-candidate pallet-size
check per §4.4's own text) happens *before* step 6 (bound) and step 7 (solve) — so the expensive-ish
per-candidate `check_problem_size`/`Inputs` construction work (C2 above) runs on **every** canonicalized
candidate, not just the top-ranked ones, which could itself be the dominant cost for a
highly-composite count sweep, undermining the "cheap bound first" ordering that Part 2 of the
research spike recommends (dedup → cheap bound → no-exact solve, in that order, specifically because
the bound is ~2,600× cheaper than anything else). The spec's own pipeline order in §5.1 puts the
`check_problem_size` filter (step 5) *before* the bound (step 6), the opposite of the research's
recommended cheapest-first ordering.

**Fix (spec wording):** either justify why §5.1's step 5 (filter, including the pallet-size check)
must precede step 6 (bound), or reorder: compute the O(1) bound for every canonicalized candidate
first (cheapest, no `Inputs` construction), sort by bound, and only then run the pallet-size/other
per-candidate limit checks on candidates that would otherwise be solved (lazily, in bound order),
so a request with thousands of candidates that are globally doomed by the pallet-size check doesn't
pay that cost for every single one up front.

---

## Minor

### M1 — `raster.upper_bound`/`limits.check_problem_size`/`container_dims`/`upright_footprint` are not in `palletopt_solver`'s public `__init__.py` exports

`solver/src/palletopt_solver/__init__.py`'s `__all__` (lines 27-57) exports `solve`, the wire models,
units helpers, and the three `limits` constants — but not `check_problem_size`, `container_dims`,
`upright_footprint` (all in `limits.py`) or `upper_bound`/`raster_points` (`raster.py`), all of which
§4.4/§5.1 need `casedesign` to call. Direct submodule imports (`from palletopt_solver.limits import
check_problem_size`) work fine without touching `__init__.py`, so this isn't a blocker, but the
spec's blanket instruction "If a slice 1 function must become public, re-export it" (§5 intro) should
just name these specific functions so the implementer doesn't have to decide between re-exporting at
the package root vs. importing from the submodule directly — pick one convention up front (submodule
imports are simpler and don't touch slice-1 code at all, which better matches the "don't change"
spirit).

### M2 — `report.py` (553 lines) gains a second builder with no stated split

§9 adds a case-design PDF report (product-in-case drawing, inside/outside/blank dims, style/board/
dividers, weights/fill, board-per-unit, wrap "derived" note) on top of `report.py`'s existing 553
lines and 21 functions/classes (`build_report`, `_top_view_drawing`, `_side_elevation_drawing`, etc.
— confirmed via `grep -n "^def \|^class "`). The research doc (§1.5) already flagged this: "`report.py`
should gain a second builder function, not branch deeply inside `build_report`." The spec's §9 doesn't
repeat or reinforce that guidance, risking a single `report.py` file crossing into genuinely-too-large
territory (approaching 900-1,000+ lines) if the new drawing code is added inline rather than in a
sibling module (e.g. `report_casedesign.py` importing shared primitives like `_hatch_lines`/
`_vertical_dim`/`_horizontal_dim` from `report.py`). Worth a one-line addition to §9: "New drawing and
layout code for the case-design report lives in a new `report_casedesign.py`; `report.py`'s existing
primitives (`_hatch_lines`, `_vertical_dim`, `_horizontal_dim`, `Drawing`/`Line` helpers) are imported,
not duplicated."
