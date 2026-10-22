# Product/UX Review — Phase 2 "Case Designer" Design Spec

Reviewer: Product Manager + UX lead (packaging-engineering software)
Spec reviewed: `docs/superpowers/specs/2026-10-22-case-designer-design.md`
Inputs: parent spec (`2026-10-21-pallet-optimizer-design.md`), `docs/research/phase2/5-competitors.md`, `docs/research/phase2/1-feature-surface.md`
Scope: product/UX only. §0.1 owner decisions are not relitigated; flagged only where they carry a demo/market risk worth the owner seeing again.

No findings block implementation outright, but Critical #1 and #2 should get spec wording added before web-lane work starts, since they touch the input panel and empty states that every other screen builds on.

---

## Critical

### C1 — No "nothing fits" / empty-result UX defined for any of the three modes
**Spec section:** §5.1 (step 2, `PRODUCT_DOES_NOT_FIT`), §4.4 (`excluded`, `meta.filtered`, 422 on `MAX_RAW_CANDIDATES`), §8 (web layout — silent on all of this).

**Problem:** The solver has well-designed failure/degradation paths — `PRODUCT_DOES_NOT_FIT` for Fixed, per-candidate `excluded` reasons, `meta.filtered` counts, the 422 "too many candidates" guard, `search_complete=false` — but §8 never says what the screen looks like when any of these fire. This is exactly the path a new user hits most often (wrong units, a product that's too big for the case they typed, a count range that blows the cap) and it's currently unspecified for all three modes:
- **Fixed:** product doesn't fit the entered inside dims → candidate table is empty. What does the user see?
- **Search:** every candidate gets excluded (pallet too small, aspect ratio cap, heavy-case limit) → empty table, with the reasons sitting unseen in `meta.filtered`. Also: a count range that exceeds `MAX_RAW_CANDIDATES` gets a 422 with a candidate-count number — is that shown verbatim, or translated?
- **My cases:** library is empty, or none of the saved cases fit the product.

Shipping this silent is the single most likely cause of "the tool is broken" in a first session — worse than a competitor's dated UI, because at least TOPS/Cape Pack give you *something* even if ugly.

**Fix (spec wording):** Add to §8, under "Behaviour":
> **Empty / no-fit states.**
> - **Fixed, `PRODUCT_DOES_NOT_FIT`:** replace the table with "This product doesn't fit inside the case you entered" plus the product's dims vs. the case's inside dims, and a button that switches to Search mode pre-filled with the same product.
> - **Search/My cases, zero ranked candidates:** if `meta.filtered` or `excluded` account for all candidates, show "N candidates were found but all were excluded" with the top 1–2 reasons by count (reuse `meta.filtered` keys, translated: `PALLET_PROBLEM_TOO_LARGE` → "too large for the selected pallet", `NO_ALLOWED_CASE_UPRIGHT` → "no allowed case orientation fits your upright rules") and a button that opens Limits/orientation inputs.
> - **Search, 422 `MAX_RAW_CANDIDATES`:** show "This search would check over 20,000 case shapes — narrow the count list or range" inline on the count field, not as a raw API error.
> - **My cases, empty library:** the Sizing tab's My cases pane shows "You haven't saved any cases yet" with a link to Search or Fixed, where any candidate can be saved via "Save this case."

---

### C2 — Board material units (caliper, grammage) have no imperial form; only board *area/weight* convert
**Spec section:** §4.3 (board table, all in mm/g·m⁻²), §8 ("Units: imperial display for board area is ft² and board weight is oz").

**Problem:** §8 converts the *computed outputs* (board area, board weight) to imperial, but the *board material itself* — caliper and grammage, which the user picks and edits directly in the left panel — stays metric-only (`caliper_mm`, `grammage_gsm`) with no imperial equivalent specified anywhere. A US packaging engineer (the primary persona this product is positioned against TOPS Pro/Cape Pack for) measures caliper in inches (e.g. "C-flute is about 0.158\"") and quotes board basis weight in **lb per 1,000 ft² (lb/MSF)** — not grams per m². Metric caliper is a bigger miss than it looks: it's the single most-edited field on the busiest screen (board picker, always visible, not behind "Advanced"). Shipping it metric-only to an imperial user reads as "built for a different country," which is a credibility hit exactly where the competitor scan says incumbents already win trust (familiar units, familiar terms) even while losing on everything else.

**Fix (spec wording):** Add to §8's Units bullet:
> Imperial mode also converts the board picker: caliper displays/accepts inches (3 decimal places, e.g. 0.158"), and grammage displays/accepts lb/MSF (pounds per 1,000 ft²), both stored back to the canonical `caliper_mm`/`grammage_gsm` on the wire. The five board-table presets (§4.3) get a parallel imperial column computed once and cached, not derived ad hoc per render, so the "typical; edit to match your board" defaults look native in either unit system.

---

## Important

### I1 — `SearchLimits` is a flat, always-visible panel; too much upfront for the small-shipper/3PL persona
**Spec section:** §8 ("Left panel" bullets list Limits as its own top-level section, same level as Product/Case/Sizing).

**Problem:** `SearchLimits` (§4.1) is five fields (`max_inside_mm` ×3, `max_case_gross_kg`, `warn_case_gross_kg`, `max_aspect_ratio`) aimed at an expert tuning a search space. The competitor gap analysis names "small-to-mid shippers" and "3PLs/warehouses… who don't have a dedicated packaging engineer" as a top-3 differentiator target, specifically because the tool should "prevent bad inputs… not just compute fast." Putting Limits at the same visual weight as Product/Case on first load works against that: it's one more wall of fields before a novice sees any result, for a panel whose sane defaults (`warn_case_gross_kg=23.0` etc.) already do the job for most users.

**Fix (spec wording):** In §8, change the Limits bullet to:
> Limits, collapsed by default behind an "Advanced limits" disclosure (same pattern as Case's allowances), pre-filled with the defaults from §4.1; opening it is optional for a first result.

### I2 — Rank order (units/pallet first) and the "best trade-off" badge can point at different rows, with no explanation
**Spec section:** §1 criterion 5 (sort key vs. badge definition), §5.5, §8 (candidate table columns/badges).

**Problem:** The sort key is units/pallet ↓ then case fill ↓ then board/unit ↑ (owner decision P3). The best-trade-off badge is the Pareto-non-dominated set over the same three metrics. These are legitimately different things — row 1 (top by units/pallet) is *not* guaranteed to carry the badge: a tie on units/pallet with another candidate that's strictly better on fill and board/unit means row 1 is dominated and badge-less, while the badge sits lower in the table. A user skimming top-to-bottom will reasonably assume "row 1 = the best one" and either miss the badge on a lower row or wonder why the top row isn't flagged.

**Fix (spec wording):** Add to §8's candidate-table bullet:
> When the top-ranked row does not carry the best-trade-off badge, show a one-line note above the table: "Sorted by units per pallet — the best overall trade-off is marked ★ below." The badge's tooltip explains the three metrics it balances.

### I3 — "Not proven" has no user-facing meaning defined
**Spec section:** §5.1 step 8 (top-10 exact phase), §5.5 (`PALLET_NOT_PROVEN` warning), §8 (badges: "best trade-off, proven, heavy").

**Problem:** Outside the top 10, a candidate's units/pallet comes from the heuristic (non-exact) solve, which can only be at or below the true optimum — so "not proven" means *the real number could be higher*, not that the result is untrustworthy. Without that framing, a user will likely read "not proven" as a warning/defect and discount or ignore those candidates, which is the opposite of the intended behaviour (they're told in §12 risk 5 that the mitigation is "open any candidate on the pallet, which runs the full solve" — but §8 never surfaces that as the next action).

**Fix (spec wording):** Add to §8's badges bullet:
> The "not proven" badge tooltip reads: "This yield is a safe estimate — the true pallet count may be higher. Open on pallet to run the full solve for this candidate." Opening any non-proven candidate's pallet view always triggers the exact `/api/solve` call (C3), not a cached heuristic result.

### I4 — Share-link length limit lands hardest in "My cases" mode, the mode built for repeat professional users
**Spec section:** §4.1 ("sent resolved" — library cases travel fully resolved inside the request), §8 (8,000-character guard).

**Problem:** `LibraryCase` entries are sent fully resolved (style, board, allowances, blank params, dividers) inside the request so share links are self-contained (§4.1's deliberate, good design choice). But that means the mode most likely to be used by a repeat professional user with a built-up case library is also the one most likely to exceed the 8,000-character fragment budget — exactly where the competitor scan calls "enterprise-grade analysis + consumer-grade shareability" the clean whitespace opportunity (research 5, gap #3). If "My cases" share links routinely fall back to "save a project instead," that differentiator quietly disappears for the heaviest users.

**Fix (spec wording):** Add to §12 risks (extending risk 4): "Measure fragment length against a realistic My-cases scenario (e.g. 10–20 saved cases selected) during integration; if it routinely exceeds budget, send only `case_ids` + a resolved-library hash in the fragment and let the client re-resolve from its local library on open, falling back to full resolution only when the referenced library entry is missing."

### I5 — Compression/stacking-strength is deferred, but the team's own research calls it the #1 trust signal; Phase 2 should say so, not stay silent
**Spec section:** §2 ("Not in Phase 2": "box compression or stacking strength (Phase 4)"); research 5 gap-analysis table-stakes #3.

**Problem:** Not relitigating the Phase 4 deferral — it's an owner decision and a reasonable scope cut. But research 5 names McKee-formula compression strength as a core trust signal packaging engineers use to avoid shipping-damage liability, present in both TOPS Pro and Cape Pack. A demo audience of packaging engineers will ask about it. Shipping Phase 2 with zero mention anywhere (UI or PDF) risks reading as "they didn't think of it" rather than "it's coming," which is a worse impression than an explicit placeholder.

**Fix (spec wording):** Add one line to §9 (PDF, page 1 bullets) and §8: "A fixed note, 'Compression/stacking-strength analysis: planned for a later phase,' appears on the case spec page and in the web UI near the gross-weight metric — not a feature, just an expectation-setting label."

### I6 — "My cases" empty-library state and "add a case" discoverability aren't specified
**Spec section:** §8 ("My cases dialog"), §1 criterion 8 (E2E: "add a case to My cases and run My cases mode").

**Problem:** Related to C1 but narrower: even once C1's empty-state copy exists, the spec doesn't say how a brand-new user discovers that "Save this case" (mentioned only as a sentence fragment under "My cases dialog") is the on-ramp into My cases mode. A user who opens the My cases tab cold, with zero saved cases and no candidates yet computed, has no path forward described.

**Fix (spec wording):** Fold into C1's fix: "My cases, empty library" state explicitly names "Save this case" on any Search/Fixed candidate row as the way in.

---

## Minor

### M1 — "Grammage" may read as unfamiliar even to metric-unit US-adjacent users; consider "basis weight" as a synonym label
**Spec section:** §4.3 board table.
**Problem:** Grammage (g/m²) is the correct international term, but many US-trained packaging engineers say "basis weight" regardless of which unit system they're otherwise using, and "grammage" alone may cost a half-second of "what's that."
**Fix:** In the board picker, label the field "Grammage (basis weight)" once, rather than renaming it throughout the spec.

### M2 — Unclear whether `BlankParams` (joint, flap gap) sit behind "Advanced" with allowances, or are always visible
**Spec section:** §8 ("allowances behind an 'Advanced' disclosure") vs. §4.1 (`BlankParams` is a separate entity with its own defaults).
**Problem:** §8 only names allowances as hidden; `joint_mm`/`flap_gap_mm` aren't mentioned, so it's ambiguous whether they're always-on fields (adding to input burden) or grouped with allowances.
**Fix:** State explicitly in §8: "Advanced" covers allowances and blank params (joint, flap gap) together; both default-hidden.

### M3 — Default candidate-table sort isn't restated in §8; implementers may re-derive it differently from §5.5
**Spec section:** §8 vs. §5.5.
**Fix:** One cross-reference line in §8: "Default sort is the §5.5 sort key; client-side re-sort on any column header is a view-only override, not persisted to the request."

### M4 — Box-only scope (owner decision, not relitigated) is a named table-stakes gap in the team's own competitor scan — make sure demo/marketing copy sets the expectation rather than a user discovering it by trial
**Spec section:** §0.1 P1 (box-only), §2 (cylinders "a later phase"); research 5 gap-analysis table-stakes #2.
**Problem:** No UI risk here — there's no shape picker to dead-end into, so a user can't "try" a cylinder and hit a wall; the gap only bites at the positioning/demo level (research 5 flags even the free tool PALCALC claims cylinder support).
**Fix:** Not a spec change; flagging for whoever writes the Phase 2 landing copy / demo script to say "boxes now, cylinders on the roadmap" rather than implying full parity with Cape Pack/TOPS Pro.

---

## Summary

- **Critical: 2** — missing empty/no-fit UX across all three modes (C1); no imperial form for the board material fields the user edits directly (C2).
- **Important: 6** — Limits panel should be progressive disclosure (I1); rank-vs-badge divergence needs on-screen explanation (I2); "not proven" needs user-facing copy and an action (I3); share-link budget risk concentrates in My-cases mode (I4); compression-strength deferral should be a visible placeholder, not silence (I5); My-cases empty-library onboarding path undefined (I6).
- **Minor: 4** — grammage/basis-weight synonym (M1); blank-params disclosure grouping ambiguous (M2); default sort not cross-referenced in §8 (M3); box-only scope needs demo-copy framing, not a spec change (M4).
