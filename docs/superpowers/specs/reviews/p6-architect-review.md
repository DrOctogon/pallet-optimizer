# Phase 6 architect review — shipping estimates and live quotes

Reviewed: `docs/superpowers/specs/2026-10-29-shipping-quotes-design.md` (417 lines) against
`docs/research/shipping-quotes/{0-decisions,4-codebase-seams,6-parcel-contracts,7-freight-contracts}.md`
and the current codebase on `feat/phase-6-shipping-quotes` (`git log` head `71d1c38`).

Scope: module boundaries, `CredentialStore` fitness for multi-tenant SaaS, secrets handling,
SSRF allow-list, threading model, token cache, quote wire shapes, persistence, the
share/project/PDF exclusion, provider-readiness gates (§3.1a), and later-phase traps.

Verified against the repo (all exist as cited, no drift found):
- `Candidate` — `solver/src/palletopt_solver/casedesign/models.py:281-302` (`outside_mm:289`, `gross_weight_kg:293`).
- `us-53-van` preset, inside width `98 * _IN` — `solver/src/palletopt_solver/vehicle/presets.py:54`.
- `load_vehicle` — `solver/src/palletopt_solver/vehicle/load.py:179`.
- `_SCHEMA_SQL` — `api/src/palletopt_api/db.py:18-70` (no `saved_lanes`/`quote_history` yet — expected pre-build).
- `httpx` is dev-group only — root `pyproject.toml:5` (`dev = [...,"httpx>=0.28"]`); `api/pyproject.toml:5` has no `httpx` — confirms C7's claim.
- No `CORSMiddleware` anywhere under `api/` (`search_files` for `CORSMiddleware|allow_origins` → 0 hits) and no `httpx` client in `main.py` — confirms research 4 §3/§7 and the spec's own "today" baseline.
- `SCHEMA_VERSION_MODE` — `web/src/App.tsx:219-224` — confirms the "no new mode" claim in §7 is accurate against the real map.

No instance of the word this skill must never use.

---

## Critical (A-C)

### A-C1 — Money parsing: `Decimal(x)` on an already-lossy JSON float silently breaks C8
**Spec:** §0.2 C8 — "Carrier decimal strings are parsed with `Decimal` and rounded half-up to cents. No floats for money."

C8 assumes every carrier amount arrives as a *string*. It doesn't. Research 6 (verbatim vendor
examples) shows FedEx's `ratedShipmentDetails[].totalNetCharge` as a bare JSON number
(`"totalNetCharge": 445.54`, line 472 of `6-parcel-contracts.md`), and USPS's `rates[].price`
the same way (`price: 4.65`, line 260). EasyPost's `rate`/`list_rate`/`retail_rate` are the only
provider fields confirmed as strings (`"rate": "11.01"`).

If an adapter calls the ordinary `httpx.Response.json()` (stdlib `json.loads`, default
`parse_float=float`) and then does `Decimal(value)` on the resulting Python `float`, the
`float`'s binary rounding error is already baked in — e.g. `Decimal(445.54)` is
`Decimal('445.5399999999999636...')` — before C8's "round half-up to cents" step ever runs.
This is exactly the float-for-money bug C8 is written to forbid, reintroduced through the back
door for two of the four providers.

**Fix:** state explicitly that every adapter must decode its own response with
`json.loads(response.text, parse_float=Decimal)` (or equivalent) — never the default
`Response.json()` — so numeric amounts become `Decimal` from the literal source text, not from
an intermediate `float`. Add this as a one-line rule in §0.2 (a C8a) and as an explicit adapter
fixture assertion in §8 criterion 5 ("each provider's ... response fixture normalises to the
expected `RateLine`s, cents included" should also assert the *exact* cents value a naive
`Decimal(float(...))` path would get wrong, so the test actually catches a regression here).

### A-C2 — `rate_kind` enum has no defined value for either freight provider
**Spec:** §4.2 — `rate_kind` is one of `account` | `list` | `retail`. §4.3's `RateLine` carries `rate_kind` for every line including `ltl`/`ftl`.

§4.2 only works out `rate_kind` for EasyPost, FedEx parcel, and USPS. Nothing in §4 assigns a
`rate_kind` for FedEx Freight LTL or Loadsmart FTL lines. Research 7's own normalisation tables
for both freight providers independently reach for a **fourth** value, `"bookable"` (lines 128
and 207 of `7-freight-contracts.md`), which isn't in the declared enum at all — and conflates a
different axis (same rate engine feeds booking vs. a separate indicative quote) with the
declared axis (discount tier: account/list/retail).

**Fix:** add an explicit row to §4.2: "FedEx Freight and Loadsmart lines are always `rate_kind:
"account"` (both require an account/freight-account number to quote at all; there is no
list/retail tier for freight)." Either drop `"bookable"` from consideration or, if the
distinction matters to the UI (a freight quote could in principle be booked on the same rate,
unlike a parcel estimate), add it as a separate boolean (`bookable: bool`) rather than growing
`rate_kind`'s meaning to carry two unrelated facts.

### A-C3 — ZIP-only lanes are promised for every provider; only EasyPost's minimum is gated
**Spec:** §1.2/§1.3/§4.3 — the lane form and wire carry only `from_zip`/`to_zip` (validated `^\d{5}(-\d{4})?$`). §3.1a gates EasyPost specifically on "the minimal ZIP-only address" being unconfirmed, to be settled by the D6 live check "before the adapter task."

Research 6's own FedEx parcel example (lines 378-405, `requestedShipment.shipper.address` /
`.recipient.address`) always carries `streetLines`, `city`, `stateOrProvinceCode`, `postalCode`,
`countryCode` — every confirmed FedEx sample includes street/city/state, and research 6 never
states that FedEx's Rate API accepts ZIP+country alone (it only raises this question for
EasyPost). USPS is the one provider that *is* confirmed ZIP-only (`originZIPCode`/
`destinationZIPCode` are the only location fields in `BaseRatesQuery`, line 213). So the spec's
"ZIP only" design decision is verified for USPS, gated-then-verified for EasyPost (§3.1a), and
simply **unaddressed** for FedEx — the provider with the least support for it in the evidence
gathered.

**Fix:** add FedEx parcel's minimal-address-field question to the same pre-adapter verification
step §3.1a already runs for EasyPost (live sandbox call with placeholder/empty `city`/
`stateOrProvinceCode` and see whether FedEx accepts ZIP+country alone, or requires a resolved
city/state — which the implementer would then need to look up from the ZIP, e.g. via a small
static ZIP→city/state table or a geocoding call, both of which are new scope not currently
budgeted anywhere in §2–§7). Otherwise this surfaces for the first time as a production
`invalid_request` from FedEx, silently breaking the one differentiator feature (§1.2's "ranked
by real shipping cost per unit") for a third of parcel quotes.

### A-C4 — Loadsmart's quote capability may not exist at all via API; D4/Gate-G-LS risk is understated
**Spec:** §0.1 D4 (chooses Loadsmart for FTL), §3.1a Gate G-LS ("built once Loadsmart provides the quote API docs and credentials"), §10 risk 2 ("Loadsmart and FedEx Freight access may take days").

Research 7's Loadsmart section is unambiguous that this isn't a timing problem: the **officially
published, fully-rendered v3 API Reference documents exactly one creation endpoint,
`POST /shipments/`, and no Quotes/Instant-Rates endpoint at all** (line 146). The only quote path
ever found (`/api/v2/quotes-request`) comes from an unofficial third-party catalog and is
explicitly flagged as possibly stale/deprecated (line 148, and again in the "Open items" list,
line 216: "needs direct confirmation from Loadsmart ... not assumption"). §10 risk 2 frames this
as "access may take days" (a scheduling risk); the real risk per research is "a self-serve,
documented instant-quote API for ShipperGuide may not exist at all," which is a scope risk, not
a timing one — and it directly undermines D4's choice of Loadsmart as *the* truckload provider.

**Fix:** split risk 2 into two: (a) the timing risk as currently written, and (b) "Loadsmart's
Account Manager process may confirm there is no self-serve instant-quote endpoint, only
`POST /shipments/` with `auto_create_quotes`, which is a booking-adjacent flow, not a pure quote.
If so, Gate G-LS's exit condition can never be met as written." Decide now, not at gate time,
what happens in that case: e.g. "fall back to `POST /shipments/` with `auto_create_quotes: true`
and immediately cancel/never-confirm the shipment" (if that's even possible without creating a
real shipment record), or "drop Loadsmart and re-open the FTL-provider decision," or "ship FTL as
estimate-only indefinitely." Pick one and write it into §3.1a so Gate G-LS has a defined failure
path, not just a success path.

### A-C5 — I/O pool size (8) is smaller than one request's own worst-case fan-out, and abandoned threads keep occupying workers past the 15 s budget
**Spec:** §0.2 C7 (8-worker dedicated I/O pool), §4.3 (up to 5×3=15 parcel calls, or 2+15=17 for freight-with-parcel, submitted "at once"; 15 s global budget; "anything still running is reported as `timeout` and abandoned; the thread finishes on its own"), §3.4 (5 s connect + 10 s read per `httpx.Client` call = up to 15 s per single call).

Three numbers don't reconcile:
1. A single freight-with-parcel request submits up to 17 calls (§4.3) to an 8-worker pool
   (C7) — 9 of those calls can't even start until a first batch finishes, so the global 15 s
   clock is already running while calls are still queued, not executing. A perfectly healthy but
   merely 9th-in-queue call can get reported as `timeout` purely from queueing, not carrier
   slowness, which contradicts §4.4's framing of `timeout` as a carrier-side signal.
2. §3.4's own per-call timeout (5 s connect + 10 s read) can legitimately take up to 15 s to
   *resolve from the OS's point of view*, even though the engine stopped waiting on it. A thread
   running a slow-but-live call is still occupying one of the 8 pool workers for up to that full
   15 s — i.e. the "abandoned" thread from request A can starve request B's calls out of the same
   shared pool for as long as request A's slowest call takes to actually finish or error.
3. Nothing in §4/§5 states a worst-case *concurrent-requests* assumption, only a worst-case
   *calls-per-request* one (§5.3's "15 carrier calls" / "17"). With an 8-worker pool shared across
   the whole process (not per-request), two users' freight requests arriving within the same
   15 s window can starve each other even though each one individually is within its own budget.

**Fix:** either (a) size the pool to the single-request worst case (≥ 17, not 8) and separately
rate-limit per-provider concurrency if that's the real constraint (not pool size), or (b) keep 8
workers but explicitly submit in provider-batches and shrink §4.3's per-request budget math to
match (e.g. "up to 2 batches of 8" with the global 15 s applying per batch or overall, stated
explicitly), and (c) regardless of (a)/(b), add an explicit statement for the abandoned-thread
case: either wrap each submitted call so the *engine's own* timeout cancels/ignores the result
(already implied) **and** separately bound the carrier-side timeout tightly enough
(§3.4's 5 s+10 s already can't be shortened further without risking false carrier timeouts) that
one slow call can't hold a worker past, say, 2× the global budget. State the chosen number instead
of leaving it implicit in "the thread finishes on its own."

---

## Important (A-I)

### A-I1 — "Reject any request whose Origin doesn't match" doesn't say what happens with no/`null` Origin, and misidentifies which routes are actually at risk
**Spec:** §3.3 — "These routes reject any request whose `Origin` header doesn't match the app's origin (same-origin only), because they handle secrets."

`PUT /api/carriers/{provider}` and `DELETE /api/carriers/{provider}` — the two routes that
actually write/delete secrets — use non-"simple" HTTP methods. With **no `CORSMiddleware`
configured anywhere** (confirmed: zero hits for `CORSMiddleware|allow_origins` under `api/`), a
browser already refuses to send a cross-origin `PUT`/`DELETE` at all (the mandatory preflight
`OPTIONS` gets no `Access-Control-Allow-*` headers back, so the browser blocks the real request
before it's sent) — the Origin check here is pure defense-in-depth, which is fine, but the spec
presents it as *the* mitigation for exactly the wrong pair of routes. The route that's actually
reachable by a same-origin-policy-respecting browser without any preflight is
`POST /api/carriers/{provider}/test` (`POST` is a "simple" method; if its request body is
small/absent or uses a simple content-type, no preflight fires) — a page the user merely has
open in another tab can trigger a real outbound carrier call on their behalf. This is the route
the Origin check needs to be airtight for, and the spec doesn't say what "doesn't match" means
when the header is **absent** (some same-site top-level navigations, and some sandboxed-iframe
cross-site requests, send no `Origin` or send the literal string `null`) — if the check defaults
to "allow when missing," it's a no-op for exactly this case.

**Fix:** reword §3.3's last bullet: "...reject when the `Origin` header is missing, `null`, or
does not exactly equal the app's own origin — default-deny, not default-allow, on a missing
header. This matters most for `POST .../test` (a 'simple' request a browser will send
cross-origin without a CORS preflight); `PUT`/`DELETE` are already blocked pre-flight by the
absence of any `CORSMiddleware`, so the Origin check on those two is defense-in-depth, not the
primary control."

### A-I2 — No named seam for `org_id`; "local" risks being a literal string scattered across every route
**Spec:** §0.1 D5 ("credentials sit behind a store keyed by organisation, and the local app uses one organisation, `local`"), §3.2 ("Local org id: `"local"`").

The `CredentialStore` Protocol (§3.2) correctly takes `org_id` on every method — good SaaS-ready
shape. But nothing says *where* the literal `"local"` is produced. If every route handler in
`routes_quotes.py`/the carriers routes independently writes `org_id = "local"`, Phase 5's actual
multi-tenant swap becomes a grep-and-replace across N call sites instead of a one-line change.

**Fix:** add one line to §3.2: "`org_id` is resolved once per request via a single
`get_org_id(request) -> str` FastAPI dependency, returning `"local"` unconditionally in this
phase. Every quotes/carriers route takes `org_id: str = Depends(get_org_id)` rather than writing
the literal `"local"` itself." This is the one-function seam Phase 5 needs.

### A-I3 — Gate G-FX's stated unblock condition doesn't appear anywhere in the owner steps it points to
**Spec:** §3.1a ("Gate G-FX: ... once the schema is read from the logged-in portal (owner step 3 gives the controller access to the JSON collection, or Tyler exports it)"), §9 owner step 3 ("create a free developer project (Rate API and Freight LTL API), which issues sandbox keys").

§9 step 3 is about creating a developer project and getting sandbox keys — it says nothing about
granting portal access to view the gated "JSON API Collection" widget research 7 identifies as
the only place the real freight schema lives (`7-freight-contracts.md` line 5). As written, G-FX
can never actually resolve from step 3 alone; the text assumes an action ("gives the controller
access") that step 3 doesn't describe anyone taking.

**Fix:** add an explicit step 3b to §9: "share FedEx developer-portal login access with the
controller (or export the Freight LTL 'JSON API Collection' from the logged-in portal and attach
it to the Gate G-FX task) — without this, Gate G-FX has no path to resolve." Cross-reference it
by name from §3.1a's G-FX row instead of the vaguer "owner step 3."

### A-I4 — "Test connection" promises an LTL call the gated adapter doesn't exist to make
**Spec:** §3.3 ("FedEx with `freight_account_number`: also one minimal LTL rate call in the test environment only"), §3.1a Gate G-FX ("the adapter is built once the schema is read...Until then LTL shows 'FedEx Freight: available after connection setup'").

Before Gate G-FX resolves there is no LTL adapter to make "one minimal LTL rate call" with.
§3.3's test-connection behaviour for FedEx is written as if the LTL leg is always available once
a `freight_account_number` is on file, contradicting §3.1a's own gating.

**Fix:** add to §3.3: "Until Gate G-FX ships, `POST /api/carriers/fedex/test` with a
`freight_account_number` set performs only the OAuth-token check (no LTL call) and the `test`
response should distinguish this (`{ok, message: "parcel OK; LTL check pending Gate G-FX"}` or
similar) rather than silently skipping the documented behaviour."

### A-I5 — Allow-list table doesn't separate OAuth host from API host, and doesn't carry forward research's own host ambiguity
**Spec:** §3.1 (one "base hosts" column per provider/environment), §0.2 C9 ("Outbound hosts are allow-listed per provider and environment").

Research 6 flags, for USPS specifically, that the externally-reachable host is ambiguous between
`apis.usps.com`/`apis-tem.usps.com` (onboarding PDF) and `api.private.usps.com`/
`api-tem.private.usps.com` (the OpenAPI `servers:` block) — "treat with same caveat ... confirm
against your actual onboarding credentials before hardcoding" (lines 163-164, 200-203). §3.1's
table picks one pair (`apis-tem.usps.com` / `apis.usps.com`) without flagging that the OAuth host
and the Prices-API host could in principle differ, or that this exact pairing is one of two the
vendor's own docs disagree on.

**Fix:** either fold USPS's host question into the same "confirmed before the adapter task"
treatment §3.1a already gives EasyPost's address-field question (cheapest fix — one more line in
§3.1a's EasyPost row, or a new USPS row), or add a footnote to §3.1's table: "USPS host pair is
unconfirmed between two vendor-published alternatives (research 6); verify against the actual
developer-portal app's issued host before coding the allow-list, not from this table alone."
Leaving it as a flat, confident-looking table row understates the real uncertainty research
already surfaced.

### A-I6 — `CredentialStore` is a sync `Protocol`; an encrypted SaaS store is realistically network-bound, and nothing caches it
**Spec:** §3.2 (`Protocol` with plain `def get/put/delete/list`), §0.1 D5 ("the SaaS phase swaps in an encrypted per-org store behind the same interface").

The interface itself is fine for a swap (same method signatures either way). But "encrypted
per-org store" in a real SaaS deployment usually means a KMS/Vault-backed decrypt call per fetch
— i.e. a new blocking network round-trip per credential lookup, on top of an already-tight
per-request fan-out (A-C5). §3.4 caches OAuth *tokens* (60 s before expiry) but says nothing
about caching the *credential fetch itself*, so the SaaS swap would add one more sequential I/O
hop in front of every one of the up to 17 calls a single request already makes, with no stated
budget for it.

**Fix:** add a line to §3.2: "A future encrypted store implementation should cache decrypted
credentials in-process with the same per-(org, provider, environment) key and invalidation rule
already used for OAuth tokens (§3.4), so a KMS/Vault round-trip happens at most once per
credential per cache window, not once per quote request." This keeps D5's "SaaS-ready" claim
honest under the latency budget the rest of §4–§5 already cares about.

### A-I7 — Redaction rule doesn't account for exception reprs reaching the logger
**Spec:** §3.2 ("A logging filter on the `palletopt_api.quotes` loggers masks `Authorization` and `api_key`/`client_secret`/`access_token` values. A test asserts that no secret value appears in captured logs, error bodies, or any GET response."), §4.1 ("Adapters ... never raise bare exceptions to the engine; anything unexpected is wrapped as `carrier_error`.").

The masking filter matches on *field names*. `logger.exception(...)` (the pattern every other
route in this codebase uses, e.g. `routes_mixed.py:61`) logs `str(exc)` plus a full traceback by
default — if an underlying `httpx` exception's string form or a locals-dump ever includes the
raw request (EasyPost's Basic-auth credential is the HTTP username, not a named JSON field, so a
field-name-based filter has nothing to match against if a request/response repr leaks into a log
line), the named-field filter in §3.2 wouldn't catch it. §8 criterion 3's test ("no secret value
appears in captured logs...") is the right check, but it needs to specifically include a test
case that forces a real adapter-level exception (not just a manually-logged dict) through the
logger, since that's the path a field-name filter is most likely to miss.

**Fix:** add to §3.2: "the catch-all `carrier_error` wrap (§4.1) logs only `type(exc).__name__`
and a fixed message, never `str(exc)` or the exception object itself, for any exception raised
from inside a provider adapter — so there is no exception-repr path for a credential to reach a
log line regardless of what the field-name filter catches." Add the forcing-a-real-exception case
explicitly to criterion 3's test list in §8.

---

## Minor (A-M)

### A-M1 — `units_per_case` (UI, §1.2) vs `units_per_package` (wire, §4.3) name the same thing
**Spec:** §1.2 ("cost per unit (price ÷ `units_per_case`)"), §4.3 (`packages: [{ref, length_mm, width_mm, height_mm, weight_kg, units_per_package}]`).

**Fix:** pick one name. Since the wire field is what ships, change §1.2's prose to say
`units_per_package` (or rename the wire field to `units_per_case` if "case" is the intended
domain term everywhere else in this codebase — `Candidate.units_per_case` already exists in the
solver, per `casedesign/models.py:287`, so `units_per_package` on the quotes wire is the odd one
out).

### A-M2 — Parcel's `cheapest.cost_per_unit_cents` rounding rule is unstated; freight's is
**Spec:** §4.3 freight: "`cost_per_unit_cents` = ⌈total / total_units⌉ when `total_units` is given." §4.3 parcel: `cheapest: {line_index, cost_per_unit_cents} | null` — no formula given.

**Fix:** add one clause to the parcel bullet: "`cost_per_unit_cents` = ⌈`amount_cents` /
`units_per_package`⌉ for that package's cheapest line," mirroring freight's ceiling convention so
the two compare-by-cost-per-unit features (§1.2 and §1.3) don't silently round differently.

### A-M3 — CSV column `amount` doesn't say cents or dollars
**Spec:** §6 ("`GET /api/quotes/history.csv`, with columns `..., amount, currency, ...`"), §0.2 C8 (wire uses `amount_cents`).

**Fix:** either rename the column `amount_cents` to match the wire exactly, or state explicitly
"`amount` is dollars formatted to 2 decimal places (e.g. `8.20`), for direct spreadsheet use —
the only place on any surface in this phase where money is not integer cents." Leaving it
unstated invites an implementer to export the raw `amount_cents` integer into a column literally
named `amount`, which reads as $8,200.00 of USPS Ground Advantage.

### A-M4 — `tool` enum (`case|pallet|mixed`) has no stated extension path
**Spec:** §6 ("`tool` comes from a required `tool` field in both quote requests: `case` | `pallet` | `mixed`.").

Confirmed there's no migration framework (`db.py`'s `_SCHEMA_SQL` is a bare idempotent
`CREATE TABLE IF NOT EXISTS` script, no Alembic/versioned migrations) — widening this enum later
(e.g. a `vehicle` tool quoting handling units straight from `vehicle/models.py`'s `UnitLoad`) is
just a validator change, not a schema migration, since `tool` is stored as plain `TEXT`.

**Fix:** no code change needed now; add a one-line note so a future implementer doesn't assume a
migration is required: "`tool` is stored as free `TEXT`; widening the enum to add a tool is a
validator-only change, not a schema migration."

### A-M5 — Our `nmfc_class` string and FedEx's own `freightClass` enum are two different shapes that must be mapped, not passed through
**Spec:** §2.3 ("`nmfc_class` is a string (`"92.5"`, `"100"`) so the half-class can't be floated."), §4 (FedEx Freight LTL adapter consumes the same estimate).

Research 7 confirms FedEx's own freight-class field uses a `CLASS_xxx` string constant
convention (`CLASS_070`, `CLASS_092_5`, ..., only `CLASS_500` independently confirmed on an
official FedEx page — line 54-55 of `7-freight-contracts.md`), not the bare `"92.5"`/`"100"`
strings §2.3 defines for our own wire.

**Fix:** add one line to §4.1 or §4.3: "the FedEx Freight LTL adapter maps our `nmfc_class`
string (e.g. `"92.5"`) to FedEx's `CLASS_092_5`-style constant before sending; this mapping table
belongs in the adapter, not in `shipping/freight.py` (which must stay carrier-agnostic per the
pure-package rule in §2's preamble)." Otherwise an implementer may be tempted to just forward our
own string, which FedEx's API will reject.

---

## Summary

| Severity | Count |
|---|---|
| Critical | 5 |
| Important | 7 |
| Minor | 5 |
