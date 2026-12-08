# Phase 6 — Product/UX review of the shipping-quotes design

Reviewer: Product (read-only review of `docs/superpowers/specs/2026-10-29-shipping-quotes-design.md`,
`docs/research/shipping-quotes/5-market-features.md`, `0-decisions.md`, and `README.md`).
Scope: §1 (user-visible behaviour), §7 (web), §8 (acceptance). Severity tags: `P-C` critical,
`P-I` important, `P-M` minor.

---

## Critical

### P-C1 — "Compare top 5 by cost per unit" doesn't select by cost per unit (§1.2, §4.3)

The button is labelled **"Compare top 5 by cost per unit"**, but the behaviour is: *"quotes the
first five candidates **in the current table order**"* — i.e. whatever sort is currently active
in the candidate table (board efficiency, units/pallet, etc.), not a ranking by shipping cost.
Cost per unit is only known *after* quoting, so the name promises something the mechanism cannot
do (you can't pre-select the 5 cheapest-to-ship before you've quoted anything). A packaging
engineer reading "top 5 by cost per unit" will reasonably assume the tool already scanned the
candidate pool for the 5 that ship cheapest — it didn't; it quoted whichever 5 happened to be on
screen.

This is the spec's own stated differentiator ("case designs ranked by real shipping cost per
unit", §1.2) and market research's #1 ranked feature idea (research 5 §5.1), so a misleading
label here undercuts the core value proposition.

**Replacement wording:**
- Button: **"Quote shipping for top 5"** (drop "by cost per unit" from the button).
- Add one line above the button naming the active sort, e.g. *"Quotes the 5 rows currently at
  the top (sorted by {active sort}). Re-sort the table, then quote again, to check other
  candidates."*
- Badge on the winner: see P-M1 below (don't call it "Cheapest to ship" unqualified).

### P-C2 — "Compare modes" strip doesn't carry the parcel estimate caveat (§1.3, §4.3)

§1.3 says Parcel mode quotes an order "as identical parcels ... multiplied by its quantity,
labelled **'N × single-parcel rate (estimate)'**" — but that label only lives on the parcel rate
table. The **Compare modes strip** ("the cheapest parcel / LTL / truckload option, each with
total and cost per unit, and the cheapest highlighted", §1.3) has no spec'd mechanism to carry
that qualifier forward. §4.3's `compare` array entry has no `notes`/`is_estimate` field — it's
`{mode, total_cents, cost_per_unit_cents, provider, service_name}`.

The practical risk: LTL and truckload entries in that strip are real carrier quotes with a
`quote_id` and expiry; the parcel entry is an extrapolated sum of one case's rate × count. If
"Parcel" wins the cheapest badge, the user sees it presented with the same visual confidence as
a firm LTL/FTL number, when it is structurally a different, softer kind of estimate (no
combined-shipment or multi-piece discount accounted for, and it was itself built from a single
quoted case).

**Replacement wording / fix:**
- Add `is_estimate: bool` (or `basis: "quoted" | "scaled_estimate"`) to each `compare` entry.
- Compare strip: when the cheapest entry is Parcel and scaled, render the chip as
  **"Parcel — $X.XX/unit (estimate, N × single-case rate)"** instead of a bare price, so the
  qualifier survives into the headline comparison, not just the table underneath.

### P-C3 — Gated-provider state is underspecified and untested (§3.1a vs §1.1/§1.3/§4.4/§8)

§3.1a defines placeholder copy for FedEx Freight LTL and Loadsmart FTL while their adapters are
gated (G-FX, G-LS): *"FedEx Freight: available after connection setup"* and *"Live truckload
quotes: available after Loadsmart API access."* But three things a commercial user will hit are
not specified anywhere:

1. **Carriers dialog row state** (§1.1 lists only *Not connected / Connected · Test /
   Connected · Production / Error: …*) — there is no status for "this provider's adapter isn't
   built yet, your credentials won't help." An SMB shipper who dutifully signs up with
   Loadsmart's Account Manager (owner step 4, §9) and enters credentials will see... what? The
   spec doesn't say whether `PUT /api/carriers/loadsmart` even succeeds pre-gate, or whether
   "Test connection" can pass while quotes still can't run.
2. **Error-code mapping** (§4.4) has no code for "feature not built yet" — only `not_connected`,
   which implies the fix is "go connect an account," which is false here; the user may already
   be connected.
3. **No §8 acceptance criterion** exercises this path at all (§8.10's web bullets cover
   connect/test/disconnect of the *fake* provider only, which never encounters a gate).

Because this state can persist for days per the spec's own risk register (§10, risk 2), and
touches the money-adjacent Carriers and freight-quote UI, a real user could reasonably conclude
the product is broken or that they mis-entered credentials.

**Replacement wording / fix:**
- Add a fifth Carriers-row status: **"Coming soon"** with help text *"We're still finishing this
  carrier's integration — your account details are saved for when it's ready."* (shown even when
  credentials are stored, since Test connection may still work against the carrier's auth
  endpoint while the quote adapter doesn't exist).
- Add a distinct §4.4 code, e.g. `provider_not_built`, separate from `not_connected`.
- Add one §8 acceptance bullet: "With FedEx LTL / Loadsmart FTL gated, the Carriers row shows
  'Coming soon' (not an auth error) and the freight panel shows the §3.1a placeholder text
  instead of a `not_connected` error."

---

## Important

### P-I1 — No declared value / insurance anywhere on the wire (§2.2, §4.3)

Neither the parcel package shape nor the freight handling-unit shape carries a declared/insured
value, yet all four target carriers price insurance as an add-on that moves the total. For an
ops/fulfilment manager comparing "cheapest" across modes, an uninsured $40 quote and an insured
$55 quote for the same box are not the same offer. This is routine table stakes for a
shipping-quote feature, not a nice-to-have.
**Fix:** add optional `declared_value_cents` to packages/handling units; surface any resulting
insurance charge in `notes` (the pattern §4.2 already uses for EasyPost list/retail).

### P-I2 — No hazmat flag (§2.2, §2.3, §4.3)

Nothing in the package or handling-unit wire lets a user flag hazardous contents. A quote
computed for an undeclared-hazmat shipment is not a quote the carrier will honor once hazmat is
disclosed at tender — this is a bigger problem for LTL/FTL (§1.3) than parcel. D1 ("quotes
only, nothing is bought") reduces legal exposure but doesn't fix the misleading price.
**Fix (minimum for this phase):** add a `hazmat: bool` checkbox to the lane/package forms that,
when checked, disables quoting with the message **"Hazmat shipments aren't supported yet — get
a quote directly from the carrier."** rather than silently quoting a non-hazmat price.

### P-I3 — Residential/accessorial surcharges aren't required to be itemized (§1.2, §1.3, §4.2)

The lane form has a residential toggle and freight accessorials, but §4.2's `RateLine` only
mandates surfacing EasyPost's list/retail split in `notes` — there's no requirement that a
residential, additional-handling, or other accessorial surcharge actually be itemized the same
way across providers. A user flipping "residential destination" on and off and seeing the price
jump has no way to tell whether that jump *is* the residential fee or a different service tier
being selected.
**Fix:** require every adapter to put any carrier-reported surcharge line (name + amount) into
`notes`, not just EasyPost's list/retail case.

### P-I4 — Multi-package shipment modeling needs a consistent, exported caveat (§1.3, §4.3, §6)

`/api/quotes/parcel` rates each of up to 5 packages independently, and the mixed-pallet "Parcel
mode" explicitly multiplies one case's rate by count (§1.3: "N × single-parcel rate
(estimate)"). That's a defensible approximation, but the caveat needs to survive everywhere the
number resurfaces — not just the live table (tie to P-C2), but **Quote history** and the
**CSV export** (§6), where a saved row with just `amount, provider, service_name` will read like
a firm bulk quote months later with no context that it was `count × single-package`.
**Fix:** add a `basis` column to the history/CSV schema (§6) alongside `rate_kind`.

### P-I5 — Signature required isn't offered (§1.2, §4.3)

FedEx/UPS/USPS all price signature-on-delivery as a line-item surcharge, and it's a routine ask
for higher-value SMB shipments. It's absent from the parcel lane form entirely (only
residential/ship-date are listed, §1.2).
**Fix:** add an optional `signature_required` toggle next to "residential destination" in the
parcel lane form; Saturday delivery can be deferred as Minor (P-M, below) since fewer shippers
need it and it's more carrier/service-specific.

### P-I6 — Truckload-threshold suggestion and "Also quote truckload" toggle have no acceptance criterion (§1.3, §8)

§2.3/§1.3 specify the ≥6-pallet/≥10,000 lb threshold, the "Truckload may be cheaper" message,
and the "Also quote truckload" checkbox override — but §8 never tests that the UI actually shows
or hides the FTL request, or renders the suggestion text, under or over threshold.
**Fix:** add to §8.10: "Below FTL thresholds, truckload is not requested and the suggestion
text is hidden; above thresholds (or with the override checked), the FTL table and suggestion
render."

### P-I7 — Carriers dialog help-copy has no acceptance criterion (§1.1, §8, §9)

§1.1 promises a help line per provider ("Loadsmart: create a ShipperGuide shipper account, then
ask your Account Manager for API access"). §8.10's only Carriers-dialog bullet exercises the
*fake* provider (connect/test/disconnect), which has no real sign-up copy to check. Nothing in
§8 verifies the four live providers' help text matches §3.1/§9's actual owner steps — easy to
let drift once written.
**Fix:** add an §8 bullet asserting each of the four provider rows renders the exact help text
from §9's owner steps (a static snapshot/content test, not a live-network one).

---

## Minor

### P-M1 — "Cheapest to ship" badge overstates its sample (§1.2)

The badge in "Compare top 5" is only cheapest **among the 5 quoted**, not among all candidates
in the table. Paired with P-C1, a user could easily read the badge as a global claim.
**Replacement wording:** **"Cheapest of these 5"**.

### P-M2 — "Partial" and "Not connected" table states, and the footer disclaimer, have no explicit web/visual acceptance criterion (§1.4, §8.6, §8.10)

§8.6 proves the *engine* handles partial failure correctly (backend-only: good lines + one
timeout + one error). §8.10's web bullet list never asserts that the **UI** renders the
per-provider spinner, the partial-failure row, the plain "Not connected" message with its link
to Carriers, or the footer disclaimer text verbatim. Worth one line in §8.10's checklist so the
visual check (ego lite, §7) actually looks at these strings, not just the stale/TEST states that
are already called out.

### P-M3 — "Stackable" per-line toggle has no described effect (§1.3)

The freight accessorial section lists a per-line "stackable" toggle (default off) but §1.3/§4.3
never say what it changes — whether it's sent to FedEx Freight/Loadsmart as a stackability flag
affecting price/class, or is purely informational. Implementers will have to guess the tooltip
wording; worth a one-line clarification in §2.3 or §4.3 (e.g. "sent to LTL/FTL adapters as a
stackability flag; affects linear-feet and may affect carrier pricing").

### P-M4 — Saved-lane picker and CSV/Clear-history controls aren't itemized in §8.10's web checklist (§1.5, §8.10)

§8.10 only says "history lists and exports," which covers the table and CSV button generically
but doesn't call out the saved-lane picker (save/select) or "Clear history" as things the visual
check should specifically exercise. Low risk since §8.8 covers the backend CRUD, but worth
naming explicitly so the ego-lite visual pass (§7) doesn't skip them.

---

## Summary

| Severity | Count | IDs |
|---|---|---|
| Critical | 3 | P-C1, P-C2, P-C3 |
| Important | 7 | P-I1–P-I7 |
| Minor | 4 | P-M1–P-M4 |
