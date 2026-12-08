# Phase 6 — Shipping estimates and live quotes (design)

**Status:** reviewed draft (2026-10-29): three independent reviews are triaged in §11; it awaits Tyler's written-spec review. Tyler approved the design in chat on 2026-10-29: "Approve: write the spec and plan as designed". He chose Loadsmart for truckload and allowed a live check with his EasyPost test key. This phase builds on the merged Phases 1–4.1 (`main` at `150ebd5`). Everything in the earlier specs holds unless this file changes it. **Shipped: merged to `main` on 2026-12-08 (Phase 6, released as `v0.6.0`). Estimates, the EasyPost, USPS and FedEx parcel adapters, lanes, history and CSV are built as specified. The live checks (G-LIVE, G-FP) were deferred, so no adapter has been run against a live carrier API yet. FedEx Freight LTL and Loadsmart FTL stay gated (§3.1a).**

Research: `docs/research/shipping-quotes/` (0 decisions and controller verification, 1 parcel APIs, 2 freight APIs, 3 shipping rules, 4 codebase seams, 5 market, 6–7 wire contracts).

**Clean room:** no competitor product name appears in code, UI, tests, docs or commit messages.

---

## 0. Decisions

### 0.1 Owner decisions (Tyler, 2026-10-29)

| # | Decision |
|---|---|
| D1 | **Quotes only.** Nothing is bought: no labels, no freight booking, no bills of lading. |
| D2 | **Each user connects their own carrier accounts** and sees their own negotiated rates. This is also the SaaS model, so nothing assumes one global key. |
| D3 | **Freight scope is domestic US**: less-than-truckload (LTL) pallets and full truckload (FTL, 53'/48' dry van). No ocean or air. |
| D4 | **Providers:** EasyPost (Tyler has an account), USPS (direct), FedEx (direct; the same developer project covers parcel rates and FedEx Freight LTL), and **Loadsmart ShipperGuide** for truckload. Research found that the FedEx Freight LTL and Loadsmart quote contracts aren't public, so those two adapters are gated (§3.1a). |
| D5 | **Build in the local app now.** Keep it SaaS-ready: credentials sit behind a store keyed by organisation, and the local app uses one organisation, `local`. |
| D6 | **Live check:** the controller may run one live EasyPost check with Tyler's **test** key, which is stored only on the API side. |

### 0.2 Controller defaults (reasoned; Tyler may override)

| # | Default | Why |
|---|---|---|
| C1 | **Every rule is US units on the wire to carriers; the app's wire stays mm/kg.** The API converts. Dimensions are rounded **up** to the whole inch for every carrier. Weights are converted exactly and then rounded up: to 0.1 oz for EasyPost, to 0.1 lb for the others. | USPS's 2026 rule is "round up" (Federal Register 2026-09785). FedEx and UPS consumer pages say "nearest" while secondary sources report round-up. Round-up never under-quotes. The research flags this disagreement. |
| C2 | **The shipping rules are dated data, not logic.** One Python module holds a `RuleSet` with `effective_from`, a source URL per value, and the 2026 values (§2.4). | Carriers change divisors and thresholds every year. USPS went from 166 to 139 on 2026-07-12. |
| C3 | **Estimates run without any account** (§2): DIM weight, billable weight, surcharge and limit flags, NMFC density class, linear feet, and trucks needed. | They're useful before anyone connects a carrier, and they're the inputs a quote needs anyway. |
| C4 | **Quotes run only when the user asks**, never automatically. Each request is capped (§5.3), and results carry a "quoted at" time. | Carrier calls are slow (100–1,000+ ms), metered and rate-limited, while the geometry solves take 2–800 ms (research 4, measured). |
| C5 | **Quotes are kept out of share links, projects and PDFs** in this phase. Saved lanes and quote history are local data (§6). | Prices expire. Lanes are private addresses. It also avoids a new share/project schema version. A PDF quote section is listed as a next step. |
| C6 | **Credentials live in a local file the API owns** (`PALLETOPT_CREDENTIALS`, default `api/data/credentials.json`, file mode 0600, written atomically). They are never stored in the SQLite DB, never returned by any endpoint, and never logged. | It keeps the DB free of secrets and needs no new dependency. The SaaS phase swaps in an encrypted per-org store behind the same interface (§3.2). |
| C7 | **`httpx` moves from the dev group to the API's runtime dependencies.** It's already in `uv.lock` at 0.28.1, so no new package is added. Each quote request gets its **own** `ThreadPoolExecutor`, sized to its call count (≤ 17), and shuts it down with `wait=False`, so requests can't starve each other's calls. A process-wide semaphore allows **4 concurrent quote requests**; a fifth gets 429 `{"error": "quotes_busy"}`. A per-call httpx timeout of 3 s connect and 10 s read, plus at most one token fetch, bounds an abandoned thread's life to under 30 s. The geometry `case_executor` is never used for quotes. | Research 4 §3 and §7; review A-C5. |
| C8 | **Money is integer cents plus an ISO currency** on our wire (`amount_cents`, `currency`). Every adapter decodes the carrier response with `json.loads(response.text, parse_float=Decimal)`, never `response.json()`. Amounts become `Decimal` from the literal text, whether the carrier sends a string (EasyPost) or a number (FedEx, USPS), and are rounded half-up to cents. Cost per unit is always ⌈cents / units⌉. | No floats for money: `Decimal(445.54)` taken from a float is already wrong (A-C1). |
| C9 | **Outbound hosts are allow-listed per provider and environment** (§3.4). No URL ever comes from user input. | Prevents SSRF. Test and production keys can't be mixed up. |
| C10 | **A deterministic `fake` provider** exists only when `PALLETOPT_QUOTES_FAKE=1`. It is used by e2e and the visual checks. It is never listed or callable otherwise, and its rates are labelled `test`. | The e2e suite needs quotes without the network. |

### 0.3 Not in this phase

Buying labels, freight booking, BOLs, pickups and tracking (D1). Declared value, insurance and signature options (stated in the quote footer). Hazmat quoting (requests are refused with a clear message). International shipments, ocean and air (D3). PDF quote sections. Quotes in share links or projects. UPS direct (EasyPost covers UPS when a user connects a UPS account there). uShip, which is invite-only (research 0). Uber Freight, which needs staff approval. Market-rate overlays (DAT, Greenscreens). Fuel-surcharge tables (carriers include fuel in their quoted totals). CO2 estimates. Multi-user and multi-org (Phase 5).

---

## 1. User-visible behaviour

### 1.1 Carriers dialog (top bar → **Carriers**)

- **One row per provider** (EasyPost, USPS, FedEx, Loadsmart), each with a status: *Not connected* / *Connected · Test* / *Connected · Production* / *Error: …*.
- **Connect / Edit** opens a form with that provider's fields (§3.1) and an environment choice (Test / Production). Secret fields are write-only: after saving, they show `••••1234` (the last 4 characters) and can't be read back.
- **Test connection** makes the cheapest authenticated call for that provider (§3.3) and shows *OK* or the error.
- **Disconnect** deletes the stored credentials.
- **Help link:** each row links to the vendor's sign-up page, with one line saying what to request (e.g. "Loadsmart: create a ShipperGuide shipper account, then ask your Account Manager for API access").

### 1.2 Case designer: parcel estimates and quotes

- **New columns in the candidate table:** **Billable wt** (the FedEx/UPS value, per C1) and **Parcel flags**. The flags are compact badges, each with a tooltip naming the rule (§2.2): `AH` (additional handling), `Large`, `Over max`, `USPS nonstd`, `USPS oversize`, `USPS over max`. They're computed for every candidate from `outside_mm` and `gross_weight_kg` by one `/api/shipping/estimate` call per result set. A result has ≤ 200 candidates (casedesign limits), and the call is cheap.
- **Shipping panel** for the selected candidate:
  - **Parcel check:** dimensions in inches, actual and billable weight per carrier, USPS DIM shown as "not applied" when the case is ≤ 1 ft³, and each flag explained in a sentence.
  - **Quote this case:** a lane form (ship-from ZIP, ship-to ZIP, residential destination, ship date, "Hazmat contents"; a saved lane can be picked). Pressing **Get parcel quotes** quotes **1 case**. The rate table shows carrier, service, price, transit days, rate kind, any itemised surcharges, and **cost per unit** (⌈price ÷ `units_per_case`⌉).
  - **Quote shipping for top 5** (P-C1): the line above the button reads "Quotes the 5 rows at the top of the table (sorted by {active sort}). Re-sort, then quote again, to check others." It quotes those five candidates in one request. The result lists the five, **sorted by cost per unit**, each with its cheapest service, and badges the lowest "**Cheapest of these 5**" (P-M1). This is the differentiator: case designs ranked by real shipping cost per unit.

### 1.3 Pallet tool and Mixed pallet: freight estimates and quotes

- **Freight panel** under the results:
  - **Handling units.** Pallet tool: one line for the selected solution, with the pallet count set by the user (default 1). Mixed pallet: one line per build × copies. Each line shows the handling-unit dimensions (§2.3), weight, density (lb/ft³) and NMFC class.
  - **Shipment summary:** total pallets, total weight, **linear feet** of trailer floor (§2.3), and **trucks needed** for a 53' dry van (§2.3, via the existing vehicle solver).
  - **Get freight quotes:** a lane form (ZIPs, pickup date, the accessorials liftgate pickup / liftgate delivery / residential delivery / limited-access pickup / limited-access delivery / inside delivery / appointment, and "stackable" per line, default off). It returns:
    - an **LTL** table (FedEx Freight services: price, transit days, quote number, expiry);
    - a **Truckload** table (Loadsmart: equipment, price, quote id, expiry). Truckload is requested only when the shipment is ≥ 6 pallets or ≥ 10,000 lb, or when the user ticks "Also quote truckload". Below those thresholds a truckload quote is rarely sensible; the thresholds are controller defaults stored in the RuleSet;
    - a **Compare modes** strip with the cheapest parcel / LTL / truckload option, each with total and cost per unit, and the cheapest highlighted.
  - **Parcel mode** is available when the order has ≤ 200 cases and every case passes the parcel limits (§2.2). The order is quoted as identical parcels (each distinct case quoted once and multiplied by its quantity), labelled "N × single-parcel rate (estimate)".
- **Units:** the panel follows the app's unit toggle for dimensions and weight. Money is always USD with two decimals.

### 1.4 Result states (all quote tables)

- *Not connected:* no provider is connected for this mode. The table says so and links to Carriers.
- *Loading:* per provider, so a fast provider's rows can arrive while a slower one is still running (the response is one JSON document; the UI shows a spinner per provider row until the response arrives).
- *Partial:* each provider succeeds or fails on its own. A failed provider shows one row with its error code and message (§4.4). The others still show.
- *Test rates:* rows from a test-environment key carry a **TEST** badge, and the panel header says "Test rates are not real prices".
- *Stale:* once the inputs that fed a quote change, the quote table is dimmed with "Inputs changed — quote again". Quotes are never refreshed automatically.
- **Footer on every quote table:** "Quotes are estimates from your carrier accounts at {time}. They exclude insurance, signature and other options not shown. Final charges are set by the carrier." (Declared value, insurance and signature are not modelled in this phase: P-I1 and P-I5 are deferred, §0.3.)

### 1.5 Quote history and saved lanes

- **History** (top bar → Carriers dialog → **History** tab): the last 500 quotes (time, tool, lane, cheapest price, providers). Each can be expanded to its full lines. **Export CSV** (one row per rate line) and **Clear history** are available.
- **Saved lanes:** the lane form has **Save lane** (name, from, to, residential, accessorials) and a picker.

---

## 2. Shipping estimates (no account needed)

**Where:** a new pure package `solver/src/palletopt_solver/shipping/` (no I/O, like the rest of `solver/`):
- `rules.py` holds the RuleSet data;
- `parcel.py` holds `parcel_estimate`;
- `freight.py` holds `nmfc_class`, `handling_unit_estimate` and `shipment_estimate`;
- `models.py` holds the wire models, `_Wire`-style: frozen, `extra="forbid"`.

### 2.1 Units

- `inch_up(mm) = ceil(mm / 25.4 − 1e-9)`. The epsilon keeps exact inch values (e.g. 1219.2 mm = 48 in) from rounding to 49.
- `lb(kg) = kg / 0.45359237`.
- `girth(L, W, H)`: sort the three dimensions so L is the longest; girth = 2·(W + H); "length + girth" = L + 2·(W + H).

### 2.2 Parcel estimate (per package)

Input: `length_mm`, `width_mm`, `height_mm`, `weight_kg`. Output, per carrier family (`fedex`, `ups`, `usps`):

- `dims_in` (sorted, rounded up), `cube_in3`, `actual_lb` (display only: 3 dp half-up), `actual_lb_up` (= ceil of the **exact** pound value − 1e-9; every weight threshold also compares the exact value, R10), `dim_lb` (null when not applied), and `billable_lb`, which is carrier-specific (M-C1):
  - FedEx: `max(actual_lb_up, dim_lb)`.
  - UPS: `max(actual_lb_up, dim_lb)`, and then, when `Large` applies, `max(that, 90)`.
  - USPS: `max(actual_lb_up, min(dim_lb, 70))` when DIM applies, otherwise `actual_lb_up`. DIM above 70 adds the flag `usps_dim_capped`.
  - UPS DIM uses the daily/account divisor of 139. Retail UPS accounts use 166, which gives a lower DIM, so the estimate is conservative. Every UPS result carries the note "UPS DIM assumes daily/account rates (÷139)" (M-I2).
- **DIM:**
  - FedEx and UPS: always `ceil(cube / 139)`, divisor from the RuleSet;
  - USPS: `ceil(cube / 139)` only when `cube > 1728`, otherwise null; DIM above 70 lb is billed at 70 (a flag notes it).
- **Flags** (each a code plus the rule text and source):
  - **FedEx `AH`:** longest > 48 in, or second-longest > 30 in, or `actual_lb` > 50, or L+girth > 105 in.
  - **UPS `AH`:** longest > 48, or second-longest > 30, or `actual_lb` > 50, or cube > 10,368 in³.
  - **UPS `Large`:** L+girth > 130, or longest > 96, or cube > 17,280, or `actual_lb` > 110. When `Large` applies, UPS `AH` is suppressed (UPS rule) and billable becomes max(billable, 90).
  - **FedEx and UPS `Over max`:** `actual_lb` > 150, or longest > 108, or L+girth > 165. FedEx Ground's limits; UPS daily rates. The 157 vs 165 in UPS disagreement in research 3 resolves to 165 for daily-rate accounts.
  - **USPS `USPS over max`:** `actual_lb` > 70, or L+girth > 130.
  - **USPS `USPS oversize`:** 108 < L+girth ≤ 130.
  - **USPS `USPS nonstd`**, with sub-codes:
    - `length_22_30`: 22 < longest ≤ 30;
    - `length_over_30`: longest > 30;
    - `volume_over_2ft3`: cube > 3,456 in³.
- **Worked examples** (computed with the shipping math by `p6-research/spec_numbers.py`; they become tests):

| # | Case (mm, kg) | dims_in | cube | actual→up | DIM FX/UPS | USPS DIM | Billable FX/UPS / USPS | Flags |
|---|---|---|---|---|---|---|---|---|
| E1 | 400×300×250, 12 | 16,12,10 | 1,920 | 26.455→27 | 14 | 14 | 27 / 27 | none |
| E2 | 600×500×400, 5 | 24,20,16 | 7,680 | 11.023→12 | 56 | 56 | 56 / 56 | USPS nonstd length_22_30, volume_over_2ft3 |
| E3 | 1250×400×300, 20 | 50,16,12 | 9,600 | 44.092→45 | 70 | 70 | 70 / 70 | FedEx AH (longest 50 > 48; L+girth 106 > 105); UPS AH (longest > 48); USPS nonstd length_over_30, volume_over_2ft3 |
| E4 | 300×200×150, 2 | 12,8,6 | 576 | 4.409→5 | 5 | null (≤ 1 ft³) | 5 / 5 | none |
| E5 | 762×762×355.6, 2 (30×30×14 in) | 30,30,14 | 12,600 | 4.409→5 | 91 | 91 → billed 70 | FedEx 91, UPS 91 / USPS **70** | FedEx AH (2nd side 30 is not > 30, but L+girth 118 > 105); UPS AH (cube > 10,368); USPS nonstd length_22_30, volume_over_2ft3, `usps_dim_capped`; USPS oversize (108 < 118 ≤ 130) |
| E6 | 2540×254×203.2, 2 (100×10×8 in) | 100,10,8 | 8,000 | 4.409→5 | 58 | 58 | FedEx 58, UPS **90** / USPS 58 | FedEx AH (longest > 48; L+girth 136 > 105); FedEx Over max? no (100 ≤ 108, 136 ≤ 165); UPS `Large` (longest 100 > 96; L+girth 136 > 130), so UPS AH is suppressed; USPS over max (L+girth 136 > 130), nonstd length_over_30, volume_over_2ft3 |

E5 and E6 are new examples added from the maths review (M-C1). Every cell was recomputed by script (`p6-research/e56.py`) before this table was written.

### 2.3 Freight estimate (per handling unit and per shipment)

- **Handling unit** = one pallet as tendered. Its dimensions are the maximum of the pallet deck and the load's bounding box, by the load height *including the deck*:
  - Pallet tool: `max(pallet.length_mm, load_length_mm)` × `max(pallet.width_mm, load_width_mm)` × `load_height_mm`.
  - Mixed pallet: the deck, or the bounding box of every placement in the build if larger, × `load_height_mm`.
  - The web sends these numbers; the server doesn't re-solve, because an estimate is about the stated dimensions. Weight is `gross_weight_kg` (load plus pallet).
- **Density** = `lb(weight) / (L_in × W_in × H_in / 1728)`, with dimensions from `inch_up`, matching the NMFTA rule: the greatest dimensions including projections and the pallet, weight including the pallet.
- **NMFC class** from the 13-band scale (NMFTA FCDC Procedures 2026, effective 2025-07-19). Each band is lower ≤ d < upper:

  | Density (lb/ft³) | <1 | 1–<2 | 2–<4 | 4–<6 | 6–<8 | 8–<10 | 10–<12 | 12–<15 | 15–<22.5 | 22.5–<30 | 30–<35 | 35–<50 | ≥50 |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|---|
  | Class | 400 | 300 | 250 | 175 | 125 | 100 | 92.5 | 85 | 70 | 65 | 60 | 55 | 50 |

  The result is labelled "density-based class (estimate); commodities with handling, stowability or liability factors may classify differently" (NMFTA).
- **Worked examples:**
  - F1: the v4 contract example build B1 (`docs/contract/mixed-pallet-request.v4.example.json`). Handling unit 1219.2 × 1016 × 550 mm → 48 × 40 × 22 in = 24.4444 ft³. 218.258 lb gives density 8.9287 → **class 100**.
  - F2: 48 × 40 × 48 in at 500 lb gives 9.3750 → **class 100** (NMFTA-consistent example).
  - F3, a band edge: density exactly 10.0 → class 92.5; density 9.999 → 100.
- **Linear feet:**
  - Floor-loaded, single-high. Pallets per row across a 98 in van (the `us-53-van` preset inside width) = max(⌊98 / W_in⌋, ⌊98 / L_in⌋), using whichever orientation fits more across; the row depth is the other side. On a tie in pallets across, the orientation with the shorter row depth wins (48 × 40 GMA: 2 across either way → 40 in rows, the "turned" loading that gives 30 per 53' van).
  - Linear ft = ⌈pallets / per_row⌉ × row_depth_in / 12, rounded to 1 dp half-up (M-M1). Where lines differ, each line's pallets are placed in their own rows and the line totals summed.
  - "Stackable" (per line, default off) is informational in the estimate (single-high), and is passed to the LTL adapter as the carrier's stackability flag when its schema has one (P-M3).
  - This is an estimate. Carriers apply their own volume rules: the RuleSet holds a `volume_ltl_linear_ft` = 12 advisory, and the shipment shows "May be rated as volume LTL" above it.
- **Trucks needed (53' dry van):**
  - Run the existing `load_vehicle` with the `us-53-van` preset. Each distinct line is a `UnitLoad` (handling-unit dims, weight, `units` = its count).
  - Trucks = ⌈pallets / `units_per_vehicle`⌉ when there is a single line, which is exact for single-high floor loading. With several lines, trucks ≈ ⌈Σ (line pallets / units_per_vehicle)⌉. That is a **heuristic, not a bound**: it can under-count when dissimilar footprints don't share floor space as well as the sum assumes, and over-count when lines are limited by different resources (M-I1). Multi-line results are labelled "approximate".
  - It is labelled an estimate and is never shown as a load plan.
  - Measured: GMA 1219.2 × 1016 × 1500 mm pallets fit **30 per van** at 600 kg (floor-limited) and **20 per van** at 900 kg (payload-limited at 40,000 lb), via the real solver.
- **Truckload suggestion:** "Truckload may be cheaper" when total pallets ≥ `ftl_suggest_pallets` (6) or total lb ≥ `ftl_suggest_lb` (10,000). Both are RuleSet values.

### 2.4 RuleSet (C2)

A frozen dataclass, `RULES_2026`, with `effective_from = 2026-07-12` (the latest source change), holding:
- the DIM divisors (fedex 139, ups 139, usps 139) and the USPS DIM threshold of 1,728 in³;
- every §2.2 threshold;
- the NMFC bands;
- the van width of 98 in (from the preset);
- `volume_ltl_linear_ft` 12, `ftl_suggest_pallets` 6, `ftl_suggest_lb` 10,000;
- a `sources` dict mapping each field name to its URL and date, copied from research 3's constants table.

`current_rules(today)` returns the newest RuleSet with `effective_from ≤ today`. Only one exists in this phase. A test pins that every field has a source.

### 2.5 Endpoint

`POST /api/shipping/estimate`, with no credentials needed:

```json
{"schema_version": 1,
 "packages": [{"ref": "c1", "length_mm": 400, "width_mm": 300, "height_mm": 250, "weight_kg": 12}],
 "handling_units": [{"ref": "B1", "length_mm": 1219.2, "width_mm": 1016, "height_mm": 550, "weight_kg": 99.0, "count": 1}]}
```

- **Response:** `{schema_version: 1, rules_effective_from, packages: [{ref, by_carrier: {fedex|ups|usps: {dims_in, cube_in3, actual_lb, actual_lb_up, dim_lb, billable_lb, flags: [{code, sub?, text}]}}}], handling_units: [{ref, dims_in, cube_ft3, weight_lb, density_lb_ft3, nmfc_class}], shipment: {pallets, weight_lb, linear_ft, volume_ltl_advisory, trucks_53ft, ftl_suggested}}`.
  - `shipment` is null when there are no handling units.
  - `nmfc_class` is a string ("92.5", "100") so the half-class can't be floated.
- **Limits** (422 when exceeded, pydantic-style `loc`): packages ≤ 200, handling units ≤ 60, `count` 1..2,000 (the Phase 4 `MAX_PALLETS`), all dimensions 1..20,000 mm, weights 0 < w ≤ 50,000 kg.
- **Trucks for many footprints (M-C2):** the vehicle solver accepts at most `vehicle.limits.MAX_FOOTPRINTS` (50) distinct footprints, and it measured 4.2 s serial / 1.6 s pooled at 50. So `trucks_53ft` uses `load_vehicle` only when the shipment has ≤ 8 distinct footprints. Above that, or for any line whose footprint is outside `UnitLoad`'s range (300..5,000 mm sides, ≤ 4,500 mm tall), it uses the closed-form floor-and-payload bound: per line, floor cap = ⌊van_len / row_depth⌋ × per_row (the §2.3 row rule), payload cap = ⌊payload_kg / weight⌋, and `units_per_vehicle` = min of the two. That line is labelled "rough".
- Either list may be empty, but not both.

---

## 3. Carrier connections and credentials

### 3.1 Providers and fields

| Provider | Modes | Fields (secret ones marked *) | Environments → base hosts (allow-list, C9) |
|---|---|---|---|
| `easypost` | parcel | `api_key`* | Test and production share `api.easypost.com`; the key decides the mode, so the stored `environment` must match what EasyPost reports in `mode` or a `env_mismatch` error is raised |
| `usps` | parcel | `client_id`, `client_secret`* | test `apis-tem.usps.com`, prod `apis.usps.com` |
| `fedex` | parcel, ltl | `client_id`, `client_secret`*, `account_number`, `freight_account_number` (optional; required for LTL) | test `apis-sandbox.fedex.com`, prod `apis.fedex.com` |
| `loadsmart` | ftl | `client_id`, `client_secret`* | test `api.sandbox.loadsmart.com`, prod `api.loadsmart.com` |

Exact paths and payloads: `docs/research/shipping-quotes/6-parcel-contracts.md` and `7-freight-contracts.md`. Any field marked `?` there must be confirmed against the vendor docs by the implementer before coding. If it can't be confirmed, they return NEEDS_CONTEXT.

### 3.1a Provider readiness (verified 2026-10-29; research 6/7)

Every adapter is built from a **confirmed** wire contract. A field the docs don't show is never guessed: that provider waits at a gate, and the rest of the phase ships without it.

| Provider | Contract status | Build in this phase |
|---|---|---|
| EasyPost | `POST /beta/rates`, `GET /v2/carrier_accounts` and the Rate object are public and confirmed. Open: the minimal ZIP-only address and the per-carrier `messages[]` shape. | **Yes.** The open points are settled by the live test-key check (D6) *before* the adapter task, and recorded as fixtures. |
| USPS | OAuth client-credentials and Prices v3 are public, and the OpenAPI is published. Open: the vendor docs disagree on hosts (`apis.usps.com`/`apis-tem.usps.com` in the onboarding docs vs `api.private.usps.com`/`api-tem.private.usps.com` in the OpenAPI `servers:`), and the error schema (A-I5). | **Yes.** The allow-list holds the onboarding-doc pair, which is what the developer portal issues credentials for. The first Test connection (after owner step 2) confirms it. If it fails with a DNS or 404 error, the alternative pair is tried once and the result reported. The adapter's paths come from the OpenAPI file, which the task downloads and commits as an excerpt. |
| FedEx parcel | OAuth and `POST /rate/v1/rates/quotes` are public. The hosts `apis-sandbox.fedex.com` and `apis.fedex.com` are confirmed (research 7). Open: transit and error field names, and **whether ZIP + country alone is accepted**, since every doc example also has city and state (A-C3). | **Yes, gated on sandbox confirmation (G-FP):** the adapter is built from the public JSON examples, with unconfirmed response fields optional in the parser and covered by fixtures marked "doc-derived". The first sandbox call (after owner step 3) confirms ZIP-only. If FedEx needs a state, the lane form gains optional **City** and **State** fields (2-letter state; validated; used only by FedEx), and FedEx returns `invalid_request` "FedEx needs city and state for this lane" until they're filled. No ZIP database is added. |
| FedEx Freight LTL | The endpoint `/rate/v1/freight/rates/quotes` and OAuth are confirmed. The request and response schema are visible **only to a logged-in FedEx developer**. | **Gate G-FX:** the adapter is built once the schema is available, via owner step 3b (export the Freight LTL "JSON API Collection" from the logged-in portal into the repo, or sign in in the controller's ego lite browser so it can read it). Until then LTL shows "FedEx Freight: available after connection setup" and the estimates still work. |
| Loadsmart (FTL) | The public portal documents only `POST /shipments/` and carrier EDI. **No quote endpoint is public**; the only quote path found (`/api/v2/quotes-request`) comes from an unofficial catalogue. API access and docs come from the Account Manager. | **Gate G-LS:** the adapter is built once Loadsmart provides quote API docs and credentials (owner step 4). Until then truckload shows the estimate (trucks needed, linear feet) with "Live truckload quotes: available after Loadsmart API access". The adapter interface, the UI table and the fake provider ship now. **Failure path, decided now (A-C4):** if Loadsmart confirms there is no quote endpoint, or that quoting needs creating a shipment, we do **not** create shipments to get prices (that violates D1). FTL stays estimate-only, and the truckload provider choice goes back to Tyler with the alternatives (Uber Freight; a DAT market-rate overlay labelled "market estimate"). |

**While a gate is closed** (P-C3): the Carriers row still saves credentials, and Test connection checks auth. The row shows **"Saved — quotes coming soon"** with the gate's one-line reason, and quote requests return `provider_not_available` (never `not_connected`) for that provider and mode.

Gates G-FP, G-FX and G-LS are **follow-up tasks inside this phase's plan**. They run when their inputs arrive and don't block the merge of everything else; the merge question lists them as open.

### 3.2 Credential store

- **Interface** (`api/src/palletopt_api/quotes/credentials.py`), with `org_id` everywhere:

```python
class CredentialStore(Protocol):
    def get(self, org_id: str, provider: str) -> StoredCredential | None: ...
    def put(self, org_id: str, provider: str, cred: StoredCredential) -> None: ...
    def delete(self, org_id: str, provider: str) -> None: ...
    def list(self, org_id: str) -> list[CredentialStatus]: ...  # never secrets
```

- **`FileCredentialStore(path)`:**
  - The JSON is keyed `{org_id: {provider: {...}}}`.
  - Writes go to a temp file in the same directory, then `os.replace`. The file is created with `0o600`, and the directory with `0o700` if it is new.
  - A world- or group-readable file at start-up is fixed to `0o600` with a logged warning.
- **Org id (A-I2):** resolved once per request by a single FastAPI dependency, `get_org_id(request) -> str`, which returns `"local"` in this phase. Every carriers, quotes, lanes and history route takes `org_id: str = Depends(get_org_id)`. No route writes the literal.
- **SaaS note (A-I6):** an encrypted, network-backed store must cache decrypted credentials in-process per (org, provider, environment), with the same invalidation as the token cache (§3.4).
- **Redaction:** `StoredCredential.__repr__` masks secrets. A logging filter on the `palletopt_api.quotes` loggers masks `Authorization` and `api_key`/`client_secret`/`access_token` values. The `carrier_error` wrap (§4.1) logs only `type(exc).__name__` and a fixed message, never `str(exc)`, `repr(exc)` or a traceback, for anything raised inside an adapter (A-I7). A test asserts that no secret value appears in captured logs, error bodies, or any GET response, **including a case that forces a real `httpx` exception inside an adapter** (EasyPost's key travels as the Basic-auth username, which no field-name filter would catch).

### 3.3 Endpoints

- `GET /api/carriers` returns `[{provider, modes, connected, environment, hint, fields_set: [...], last_test: {ok, at, message} | null}]`. `hint` is the last 4 characters of the main secret.
- `PUT /api/carriers/{provider}` takes `{environment, fields: {...}}`. A `fields` key that is omitted keeps the stored value, so a secret can be left untouched while editing the account number. Unknown provider or field → 422. Returns the GET row.
- `DELETE /api/carriers/{provider}` returns 204.
- `POST /api/carriers/{provider}/test` returns `{ok, message, mode_reported?}`. The cheapest call per provider:
  - EasyPost: `GET /v2/carrier_accounts` (it also lists the carriers on the account);
  - USPS, FedEx and Loadsmart: obtain an OAuth token;
  - FedEx with `freight_account_number`: after Gate G-FX ships, also one minimal LTL rate call in the test environment only. Before it ships, the response says "parcel OK; LTL check after FedEx Freight setup" (A-I4).
- **Origin check (A-I1):** the carriers routes and both quote routes reject (403) any request whose `Origin` header is **missing, `null`, or not exactly the app's own origin**. The single exception (ruling R5) is `GET /api/carriers`: it accepts a *missing* Origin, because browsers omit Origin on same-origin GETs, the response holds no secrets, and without CORS a cross-origin page can't read it. A present `null` or foreign Origin is still a 403. Default-deny matters most for the simple `POST .../test` and the quote POSTs, which a browser sends cross-origin without a preflight. `PUT`/`DELETE` are already blocked by the preflight (no CORS middleware), so the check there is defence in depth. The allowed origins come from config: the dev server and e2e origins, and the same-origin production host later. Every POST also requires `Content-Type: application/json`.

### 3.4 HTTP client

- **One `httpx.Client` per provider call**, with timeouts of 3 s connect and 10 s read (C7), and `follow_redirects=False`.
- **Allow-list:** a `transport` wrapper rejects any host outside that provider and environment's allow-list (a `blocked_host` error).
- **OAuth tokens** are cached in memory per (org, provider, environment) until 60 s before expiry. The cache is cleared by PUT and DELETE on that provider.
- **No retries**, except one retry on a 401 after refreshing the token.
- **Rate limiting is surfaced, not hidden:** a carrier 429 becomes a `rate_limited` error with `Retry-After` when given.

---

## 4. Quote engine

### 4.1 Adapters

`api/src/palletopt_api/quotes/providers/{easypost,usps,fedex,loadsmart,fake}.py`, each implementing:

```python
class ParcelProvider(Protocol):
    name: str
    def parcel_rates(self, client: httpx.Client, cred: StoredCredential, req: ParcelQuoteRequest) -> list[RateLine]: ...

class FreightProvider(Protocol):
    name: str
    def ltl_rates(self, client, cred, req: FreightQuoteRequest) -> list[RateLine]: ...   # fedex
    def ftl_rates(self, client, cred, req: FreightQuoteRequest) -> list[RateLine]: ...   # loadsmart
```

Adapters raise `ProviderError(code, message, http_status?)`. They never raise bare exceptions to the engine; anything unexpected is wrapped as `carrier_error`.

### 4.2 Normalised rate line (our wire)

```json
{"provider": "easypost", "carrier": "USPS", "service_code": "GroundAdvantage", "service_name": "USPS Ground Advantage",
 "amount_cents": 820, "currency": "USD", "transit_days": 3, "delivery_date": null,
 "rate_kind": "account", "environment": "test", "billable_weight_lb": null,
 "quote_id": null, "expires_at": null, "package_ref": "c1", "notes": []}
```

- `rate_kind` is one of `account` | `list` | `retail`. `environment` is `test` | `production`, and the UI's TEST badge reads `environment`.
- **Freight lines** (FedEx Freight LTL, Loadsmart FTL) are always `rate_kind: "account"`, because both need the user's account to quote at all (A-C2). Whether a quote can be booked isn't modelled, since nothing is booked (D1).
- **`basis`** is `"quoted"` on every adapter line. It is `"scaled_estimate"` on the parcel-mode compare entry built from N × a single-case rate (P-C2, P-I4).
- **Surcharges:** when a carrier reports itemised surcharges (residential, additional handling, fuel, accessorials), the adapter copies each as `"<name> $x.xx"` into `notes`, so a price jump is explainable (P-I3).
- **NMFC classes:** our `nmfc_class` string (e.g. `"92.5"`) is mapped to FedEx's `CLASS_092_5`-style constant **inside the FedEx Freight adapter**. `shipping/freight.py` stays carrier-agnostic (A-M5).
- **EasyPost** returns `rate`, `list_rate` and `retail_rate`. The line uses `rate` (the user's own account or Wallet price) as `account`. `list` and `retail`, when different, go into `notes` as "List $x / Retail $y".
- **FedEx** parcel requests `rateRequestType: ["ACCOUNT", "LIST"]` and keeps ACCOUNT as the line, with LIST in `notes`.
- **USPS** prices are commercial when the account has them, otherwise retail. The kind is reported as given.
- `package_ref` ties a line to the request package (parcel) or is null (freight).

### 4.3 Endpoints

- `POST /api/quotes/parcel` takes `{schema_version: 1, lane: {from_zip, to_zip, residential, ship_date?}, packages: [{ref, length_mm, width_mm, height_mm, weight_kg, units_per_case}], providers?: [...], hazmat: bool = false}`. It requires 1..5 packages and returns:

  `{schema_version: 1, quoted_at, lane, packages: [{ref, units_per_case, estimate (§2.2 by_carrier), lines: [RateLine], cheapest: {line_index, cost_per_unit_cents} | null}], errors: [{provider, code, message, retry_after_s?}], meta: {timings_ms: {provider: ms}}}`. `cost_per_unit_cents` = ⌈amount_cents / units_per_case⌉.

- `POST /api/quotes/freight` takes `{schema_version: 1, hazmat: bool = false, lane: {from_zip, to_zip, pickup_date, accessorials: [...]}, handling_units: [{ref, length_mm, width_mm, height_mm, weight_kg, count, stackable}], modes: ["ltl", "ftl"], total_units?: int, parcel_packages?: [... as parcel, with "count"]}`. It returns:

  `{schema_version: 1, quoted_at, lane, estimate (§2.3 shipment + handling units), ltl: [RateLine], ftl: [RateLine], parcel: {lines, total_cents, count_note} | null, compare: [{mode, total_cents, cost_per_unit_cents | null, provider, service_name}], errors, meta}`.

  - `ftl` is attempted only when `"ftl"` is in `modes`. The web adds it per §1.3.
  - `parcel` appears only when `parcel_packages` is given and passes §1.3's limits.
  - `compare` has one entry per mode with at least one line: `{mode, total_cents, cost_per_unit_cents | null, provider, service_name, basis}`, holding the cheapest line in that mode. `cost_per_unit_cents` = ⌈total / total_units⌉ when `total_units` is given. The parcel entry's `basis` is `"scaled_estimate"`, and the UI renders it as "Parcel — $X.XX/unit (estimate, N × single-case rate)" (P-C2).
- **Validation (422):**
  - ZIP `^\d{5}(-\d{4})?$` (US only, D3);
  - `ship_date`/`pickup_date` from today to today + 30 days (server-local date);
  - accessorials from the enum `liftgate_pickup, liftgate_delivery, residential_delivery, limited_access_pickup, limited_access_delivery, inside_delivery, appointment`;
  - handling units ≤ 20 lines and Σ count ≤ 2,000;
  - packages and handling units obey §2.5's ranges.
- **Hazmat (P-I2):** `hazmat: true` makes no carrier call. The response has the estimate and one error `{provider: null, code: "hazmat_unsupported", message: "Hazmat shipments aren't supported yet — get a quote directly from the carrier."}`.
- **Provider selection:** connected providers that support the mode; `providers` narrows it.
  - No connected provider for a requested mode adds one `{provider: null, code: "not_connected"}` error per mode.
  - A request where no mode can run at all still returns 200, with an empty `lines`/`ltl`/`ftl` and the errors. The estimate is still useful.
- **Execution:**
  - All (provider × package) and (provider × mode) calls are submitted at once to the request's own pool (C7), so none of them queue.
  - The engine waits at most **15 s** from submission. Anything still running is reported as `timeout` and abandoned. Its thread ends within the httpx timeouts (C7) and holds no shared resource.
  - Results are sorted by `amount_cents`, then provider, then service_code.

### 4.4 Error codes

`not_connected`, `provider_not_available` (the provider's quote adapter is gated, §3.1a; the user may already be connected, P-C3), `hazmat_unsupported`, `quotes_busy` (HTTP 429 from our API, C7), `auth_failed` (401/403 after the refresh), `env_mismatch`, `invalid_request` (the carrier rejected our payload; its message is passed through, trimmed to 300 characters), `no_rates` (the call succeeded with zero services), `rate_limited`, `timeout`, `blocked_host`, `carrier_unavailable` (5xx or a connection error), `carrier_error` (anything else).

The HTTP status of our endpoint is 200 whenever validation passes; provider failures live in `errors`.

---

## 5. Limits and performance

1. `/api/shipping/estimate`: ≤ 20 ms for 200 packages plus 60 handling units, excluding `load_vehicle`. Above 8 distinct footprints the closed-form path (§2.5) keeps the whole call ≤ 20 ms (measured 0.1 ms at 60 lines). **Revised by ruling R7 after measurement (2026-10-29):** the `load_vehicle` path's cost is per footprint, not per count. It spikes on small odd footprints: a single 903 × 680 mm unit took 507 ms, 2 awkward footprints 624 ms worst case, and 8 awkward footprints 0.87 s. Lowering the 8-footprint cut-off to 4 would not meet the original 500 ms (698 ms worst at 4), so the cut-off stays at 8 and the budget is restated, with bench tests for both:
   - 8 **standard** pallet footprints (GMA, EUR, ISO and US squares) take **≤ 100 ms** (measured 23 ms);
   - the worst case at 8 **awkward** footprints takes **≤ 1.0 s** (measured 0.87 s).

   The estimate runs only from the freight panel, never on every keystroke of the case designer (which sends packages only), so a rare 1 s estimate is acceptable.
2. Quote endpoints: ≤ 15 s wall-clock by construction (§4.3). Each adapter's own overhead (parsing and normalising) is ≤ 5 ms for a 30-service response, measured against the fixtures.
3. Calls per request: parcel ≤ 5 packages × 3 providers = 15 carrier calls; freight ≤ 2 (LTL plus FTL) plus parcel ≤ 5 × 3.
4. No automatic quoting (C4). The web never fires a quote request without a button press.

---

## 6. Persistence

New tables in `db.py`'s `_SCHEMA_SQL` (the `CREATE TABLE IF NOT EXISTS` convention):

- `saved_lanes(id TEXT PRIMARY KEY, org_id TEXT NOT NULL DEFAULT 'local', name TEXT NOT NULL, lane_json TEXT NOT NULL, created_at TEXT NOT NULL)`, with name unique per org.
- `quote_history(id TEXT PRIMARY KEY, org_id TEXT NOT NULL DEFAULT 'local', created_at TEXT NOT NULL, tool TEXT NOT NULL, kind TEXT NOT NULL, request_json TEXT NOT NULL, response_json TEXT NOT NULL)`, keeping the newest 500 per org (pruned on insert). Neither JSON contains credentials, which a test asserts.

**Endpoints:**
- `GET /api/lanes`, `POST /api/lanes`, `DELETE /api/lanes/{id}`.
- `GET /api/quotes/history?limit=50&offset=0` (summaries) and `GET /api/quotes/history/{id}` (full).
- `DELETE /api/quotes/history`.
- `GET /api/quotes/history.csv`, with columns `quoted_at, tool, kind, from_zip, to_zip, provider, carrier, service_name, amount_usd, currency, transit_days, rate_kind, basis, environment, package_ref, quote_id`. `amount_usd` is dollars to 2 dp (e.g. `8.20`), for direct spreadsheet use; it is the only place money isn't integer cents (A-M3). CSV cells starting with `= + - @` are prefixed with `'` (formula-injection guard).

Quote endpoints write history automatically. `tool` comes from a required `tool` field in both quote requests: `case` | `pallet` | `mixed`. It is stored as free `TEXT`, so adding a tool later is a validator change, not a migration (A-M4).

---

## 7. Web

- **New:**
  - `web/src/lib/shippingSchema.ts` (zod for every new wire shape);
  - `web/src/lib/shippingApi.ts` (fetch wrappers; quote calls are TanStack `useMutation`, never `useQuery`, so they don't auto-refetch);
  - `web/src/state/shippingStore.ts` (zustand: the last lane per tool, the last quote result per tool plus a fingerprint of its inputs for the stale state, and the Carriers dialog state);
  - `web/src/components/shipping/`: `CarriersDialog`, `LaneForm`, `RateTable`, `CompareModes`, `ParcelCheck`, `ParcelFlags`, `FreightPanel`, `ShippingPanel` (the case designer panel), `QuoteHistory`.
- **Touch points** (one owner task each): `TopBar.tsx` (Carriers button), `CandidateTable.tsx` (two columns), the case designer result area that mounts `ShippingPanel`, the pallet tool result area that mounts `FreightPanel`, and `MixedTool.tsx` (mounts `FreightPanel`).
- **No change** to the share-link or project schemas, `SCHEMA_VERSION_MODE`, or any PDF.
- **Never** let a credential value enter web state: the Carriers form posts and clears its secret inputs, and GET returns hints only.
- **Accessibility:** tables have header cells, and badges have text equivalents (a "TEST rate" sr-only label). Errors are announced through the existing live region.
- **Visual checks** run in ego lite at 1024/1440/1920 with the `fake` provider.

---

## 8. Acceptance criteria

1. **Parcel estimates:** E1–E6 (§2.2) exactly, every flag code included; a property test over 2,000 random packages checks billable ≥ actual_lb_up, DIM null iff (USPS and cube ≤ 1,728), and the flags agree with an independent oracle written from this spec only.
2. **Freight estimates:** F1–F3 exactly. All 13 band edges, both sides.
   - Trucks: 40 GMA 1219.2 × 1016 × 1500 mm pallets → `trucks_53ft` = 2 at 600 kg (30 per van, floor-limited) and also 2 at 900 kg (20 per van, payload-limited).
   - Linear feet: 12 such pallets (48 × 40 in) → 2 across either way (⌊98/40⌋ = ⌊98/48⌋ = 2). The tie takes the 40 in row depth, so 6 rows × 40 in = **20.0 ft**.
   - 13 pallets → 7 rows → 23.3 ft.
3. **Credentials never leak:** for every provider, after PUT, no secret appears in any GET body, error body, log line, history row, CSV or web state (the App test inspects the store). The file mode is 0600. A world-readable file is fixed at start-up.
4. **Allow-list:** each adapter's requests go only to its host for the environment. A redirect or foreign host gives `blocked_host`.
5. **Adapters against fixtures:**
   - each provider's request JSON equals its fixture (field names from research 6/7);
   - its response fixture normalises to the expected `RateLine`s, cents included. FedEx and USPS fixtures include a sub-cent amount whose float conversion rounds wrong, proving `parse_float=Decimal` (A-C1). The values are measured: `2.675` → 268 cents (via `Decimal(float)`, 267) and `1.005` → 101 (via float, 100);
   - an error fixture maps to the right §4.4 code;
   - a 401 triggers exactly one token refresh and one retry;
   - a 429 maps to `rate_limited` with `retry_after_s`.
6. **Engine:** with 3 fake providers, one slow (sleeps past 15 s, simulated with an injected clock or a short test timeout) and one failing, the response has the good lines, one `timeout` and one error, and returns within the budget. Ordering is deterministic.
7. **Endpoints:** every §4.3 and §2.5 validation rule gives a 422 with the right `loc`. A request with no connected providers returns 200 with `not_connected` errors and estimates.
8. **Persistence:** lanes CRUD; history pruning at 500; CSV columns and the formula-injection guard.
9. **Live check (controller, D6):** with Tyler's EasyPost test key stored through `PUT /api/carriers/easypost`, quoting E1 from 93101 to 10001 returns ≥ 1 USPS line with `environment: "test"`. The run is recorded in the progress log. The key is then left stored, or deleted, as Tyler prefers.
10. **Web:**
    - candidate columns and flags render for a real case-design result;
    - the case designer panel quotes 1 and compares 5 with the fake provider and shows cost per unit;
    - the freight panel shows class, linear feet and trucks for a mixed result and quotes LTL, FTL and parcel with the fake provider, and the compare strip highlights the cheapest;
    - the stale state appears after editing the inputs;
    - the TEST badge shows;
    - the Carriers dialog connects, tests and disconnects the fake provider;
    - history lists and exports.
    - Checked in ego lite at 1024/1440/1920, with the numbers in the screenshots read against the fixtures.
10a. **Web, more states (P-C3, P-I6, P-I7, P-M2, P-M4):**
    - with FedEx Freight and Loadsmart gated, their Carriers rows show "Saved — quotes coming soon" and the freight panel shows the §3.1a placeholder text, not a `not_connected` error;
    - below the FTL thresholds truckload isn't requested and the suggestion is hidden; above them, or with "Also quote truckload" ticked, the FTL table and suggestion render;
    - each live provider row renders its help text from §9 (a static content test);
    - the per-provider loading state, the partial-failure row, "Not connected" with its link, and the footer text verbatim;
    - the saved-lane save and pick, and Clear history;
    - hazmat ticked gives the refusal message and no rate table.
11. **e2e (Playwright, `PALLETOPT_QUOTES_FAKE=1`):** case design → compare top 5 → the cheapest badge shows; mixed order-8 → freight quotes → compare modes. The existing 6 e2e tests are unchanged and pass.
12. **No regressions:** v1–v4 contracts, share/project schemas, PDFs and all existing tests unchanged; `gen_contract.py --check` passes, with new example files for `shipping-estimate.v1` and `parcel-quote.v1`/`freight-quote.v1` (generated with the fake provider).

---

## 9. Owner steps (they don't block the build)

1. **EasyPost:** paste the **test** API key into Carriers → EasyPost (for criterion 9).
2. **USPS:** register a free developer app at the USPS developer portal and request the Domestic Prices API. Production prices need a USPS business account linked to it.
3. **FedEx:** create a free developer project (Rate API and Freight LTL API), which issues sandbox keys. Production needs a FedEx account number, and for LTL a FedEx Freight account.
   - **3b (Gate G-FX):** export the Freight LTL "JSON API Collection" from the logged-in developer portal into `docs/research/shipping-quotes/fedex-freight-collection.json`, or sign in once in the controller's ego lite browser so it can read the schema (A-I3).
4. **Loadsmart:** create a ShipperGuide shipper account and ask the Account Manager for API access (they issue a Client ID and Secret).

---

## 10. Risks

1. **Carrier payloads drift, differ from the docs, or aren't public** (FedEx Freight schema is behind a login; Loadsmart has no public quote endpoint). Mitigation: §3.1a gates. Adapters are built from fixtures copied from the docs, plus the live EasyPost check; each other provider's first live call is an owner step with a "Test connection" button.
2. **Loadsmart and FedEx Freight access may take days.** Mitigation: the estimates and the parcel quotes stand alone, and freight shows `not_connected` cleanly.
3. **Rules change yearly.** Mitigation: the RuleSet (C2), source URLs, and a test that fails when `today` passes `effective_from` plus 400 days, telling the developer to review the rules.
4. **The density class isn't the legal class for every commodity.** Mitigation: the label text (§2.3) and the user-visible "estimate" wording.
5. **Secrets in a local file.** This is acceptable for the single-user local app (the same trust boundary as the SQLite DB). The SaaS replaces it with encrypted per-org storage (Phase 5).

---

## 11. Review triage (2026-10-29)

Reviews: `docs/superpowers/specs/reviews/p6-{architect,product,math}-review.md`. The maths reviewer independently recomputed E1–E4, F1–F3, all 13 band edges, the linear-feet tie rule and both truck examples with the real solver; all matched.

| Finding | Decision | Where |
|---|---|---|
| M-C1 billable ignores the USPS 70 lb cap and the UPS Large 90 lb minimum | Accepted. Per-carrier billable; E5 and E6 added | §2.2 |
| M-C2 60 footprints vs `MAX_FOOTPRINTS` 50; 4.2 s measured | Accepted. `load_vehicle` only at ≤ 8 footprints, closed-form otherwise; budget re-stated and measured in the first task | §2.5, §5 |
| M-I1 the multi-line trucks formula isn't a bound | Accepted. Reworded "heuristic" and labelled "approximate" | §2.3 |
| M-I2 the UPS ÷139 assumption is undisclosed | Accepted. A note on every UPS result | §2.2 |
| M-M1 linear-ft rounding | Accepted. Half-up | §2.3 |
| M-M2 60 vs 20 lines | Accepted as intended: the estimate (60) is cheaper than the quote (20), stated here | §2.5, §4.3 |
| A-C1 floats from FedEx and USPS JSON | Accepted. `parse_float=Decimal`, plus a fixture test | C8, §8.5 |
| A-C2 `rate_kind` for freight | Accepted. Always `account`; "bookable" not modelled | §4.2 |
| A-C3 FedEx ZIP-only unconfirmed | Accepted. Gate G-FP; optional City/State if needed; no ZIP database | §3.1a |
| A-C4 Loadsmart may have no quote API | Accepted. Failure path decided: never create shipments; FTL estimate-only and the decision goes back to Tyler | §3.1a |
| A-C5 pool size vs fan-out, abandoned threads | Accepted. Per-request pool, 4 concurrent requests, tighter timeouts | C7, §3.4, §4.3 |
| A-I1 Origin missing or null | Accepted. Default-deny on all secret and quote POSTs; JSON content type required | §3.3 |
| A-I2 `org_id` seam | Accepted. `get_org_id` dependency | §3.2 |
| A-I3 G-FX unblock step missing | Accepted. Owner step 3b | §9 |
| A-I4 Test connection's LTL call before the gate | Accepted | §3.3 |
| A-I5 USPS host ambiguity | Accepted. Onboarding pair, confirmed by the first test, one fallback try | §3.1a |
| A-I6 SaaS store latency | Accepted as a SaaS note (cache decrypted credentials) | §3.2 |
| A-I7 exception reprs in logs | Accepted. Log the type name only; forced-exception test | §3.2 |
| A-M1 `units_per_package` vs `units_per_case` | Accepted. `units_per_case` everywhere | §4.3 |
| A-M2 parcel cost-per-unit rounding | Accepted. Ceiling | C8, §4.3 |
| A-M3 CSV `amount` | Accepted. `amount_usd` | §6 |
| A-M4 `tool` enum extension | Accepted. Noted | §6 |
| A-M5 our class vs FedEx's `CLASS_xxx` | Accepted. Mapped in the adapter | §4.2 |
| P-C1 "top 5 by cost per unit" mislabels | Accepted. "Quote shipping for top 5", with the active-sort line | §1.2 |
| P-C2 the parcel compare loses its caveat | Accepted. `basis: scaled_estimate`, plus label | §4.2, §4.3 |
| P-C3 gated-provider state | Accepted. "Saved — quotes coming soon", `provider_not_available`, criterion 10a | §3.1a, §4.4, §8 |
| P-I1 declared value and insurance | Deferred. The footer states it's excluded | §1.4, §0.3 |
| P-I2 hazmat | Accepted (minimum). The flag refuses quoting with a message | §4.3 |
| P-I3 surcharges itemised | Accepted. Copied into `notes` when the carrier reports them | §4.2 |
| P-I4 basis in history and CSV | Accepted. `basis` column | §6 |
| P-I5 signature | Deferred. The footer states it's excluded | §1.4, §0.3 |
| P-I6, P-I7, P-M2, P-M4 untested UI | Accepted. Criterion 10a | §8 |
| P-M1 "Cheapest to ship" overclaims | Accepted. "Cheapest of these 5" | §1.2 |
| P-M3 "stackable" effect | Accepted. Informational, passed to LTL when supported | §2.3 |
| R10 (build) `actual_lb_up` taken from the 3-dp display value under-quoted (1,299.0003 lb billed 1,299) | Accepted. Billing and every weight threshold use the exact pound value; display is 3 dp half-up | §2.2 |
| R12 (build) a unit heavier than the van payload was clamped to 1 per van silently | Accepted. 1 truck per such unit, basis "rough" | §2.3 |
| R14–R18 (build, security review) store race, short-secret hint, port allow-list, directory chmod, duplicate Origin, unknown providers | Accepted. Store built once at start-up; hint only for secrets ≥ 12 chars and PUT rejects secrets < 8; port must be 443; only directories we create are chmod'd; duplicate Origin → 403; unknown `providers` → 422 | §3.2–3.4 |
| R20 (build) a test reached EasyPost's live API | Accepted. API tests run with real-network transport disabled | §8 |
| R21 (build) EasyPost carrier-accounts call needs a production key | Accepted. Test keys are checked with one minimal `/beta/rates` call | §3.3 |
| R22 (build) USPS prices only up to 7 days ahead | Accepted. The mailing date is clamped, with a note on the line | §3.1a |
| R23 (build, web review) secrets kept in the TanStack mutation cache | Accepted. The carrier save mutation is not cached (gcTime 0), with a test | §7 |
| R5 (build) `GET /api/carriers` with no Origin | Accepted. Missing Origin allowed on that GET only | §3.3 |
| R7 (build) `load_vehicle` bench missed 500 ms | Measured. The count gate can't bound per-footprint cost, so the cut-off stays 8; budget restated (standard ≤ 100 ms, awkward worst ≤ 1.0 s) | §5.1 |
