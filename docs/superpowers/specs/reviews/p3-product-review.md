# Product / UX Review — Phase 3 Design Spec (Inner Cartons & Vehicles)

Reviewer: product (UX/product auditor + product-requirements lens)
Spec reviewed: `docs/superpowers/specs/2026-10-22-inner-cartons-vehicles-design.md`
Also read: `2026-10-21-pallet-optimizer-design.md`, `2026-10-22-case-designer-design.md`, `docs/research/inner-vehicles/1-feature-surface.md`, `5-competitors.md`.

**Scope of this review:** owner decisions (§0.1, §0.2) are fixed and not relitigated. Findings below are table-stakes gaps, missing user-facing states, self-inconsistent copy, and acceptance criteria that don't yet cover what a packaging engineer or logistics planner would actually hit, all within the decided scope.

## Verdict

**Approve, conditional on the Critical findings being folded into the spec text before the plan is written.** The domain model, math and solver design are solid and the worked examples are hand-checkable. The gap is specifically in §9 (web app) and §10 (PDF): Phase 2's spec had a thorough, explicit "empty and no-fit states" treatment (Phase 2 §8) and an explicit accessibility requirement (Phase 1 §8); Phase 3 does not carry either pattern forward for its two new, more failure-prone surfaces (the Designed-inner cap and the vehicle door/height/payload checks). None of this requires new owner decisions — it's filling in states the spec already implies but doesn't write down.

**Counts: 4 Critical, 9 Important, 5 Minor (18 total).**

---

## Critical

### C1. No UI state defined for the Designed-inner enumeration cap (422)
**Cites:** §4.6 (`MAX_JOINT_RAW = 30,000`, example "49,284 (rejected)"), §9 (web app bullets have no equivalent).

The spec shows this cap is easy to hit — the worked example in §4.6 itself is only a modest widening of the range (units 2–8 × inners 2–8, all orientations) before it's rejected. Phase 2 solved the identical problem for its own cap with explicit inline copy: *"This search would check over 20,000 case shapes; narrow the counts"* (Phase 2 §8, "Search too large"). Phase 3's §9 has no equivalent bullet for the inner cap, and none for the vehicle-side caps either (§6.5: `loads` ≤ 200, distinct footprints ≤ 50). Without it, a user doing exactly what criterion 11's e2e flow suggests (bumping up units-per-inner/inners-per-case ranges) will hit a raw API 422 with no inline explanation.

**Proposed addition to §9**, next to the existing Fixed/Designed bullet:
> "Designed too large (422 on `[\"inner\",\"sizing\"]`): shown inline on the units-per-inner / inners-per-case fields — 'This would check over 30,000 inner/case combinations; narrow the ranges.' Vehicle loads over the limit (422 on `[\"loads\"]`): shown on the vehicle picker — 'Too many different pallet shapes are selected; remove some rows.'"

### C2. No empty state for "On vehicle" before a vehicle is picked
**Cites:** §9 ("On vehicle view… Vehicle dropdown grouped Containers / US trailers / EU trailers / My vehicles").

The spec never says what the On vehicle panel looks like the instant a user clicks that toggle, before picking anything from the dropdown. Phase 2 wrote this out for every one of its states (§8 there); Phase 3's On vehicle view — arguably the more novel of the two new surfaces — has no first-click state at all. Left unspecified, an implementer will either show a blank 3D canvas (looks broken) or silently default to some vehicle (hides a real choice from the user).

**Proposed addition to §9:**
> "Empty state (no vehicle selected): the 3D pane shows a dashed-outline floor-plan placeholder with 'Pick a vehicle to see how many pallets fit,' and the summary line and Rank-by-vehicle switch stay hidden until a vehicle is chosen."

### C3. Accessibility requirement is dropped for every new Phase 3 component
**Cites:** Phase 1 spec §8 ("Accessibility: every input labelled, errors linked with `aria-describedby`, table semantics, visible focus"); Phase 3 §9's closing bullet only says "Design: the existing tokens and type scale; the visual pass covers every new view at 1440 and 1024 px."

Phase 1 stated accessibility as its own explicit requirement. Phase 2 and Phase 3 both drop it from their own text and rely on it being "inherited," but Phase 3 introduces several component types Phase 1 never had to cover: a grouped vehicle combobox, a style picker with "a small diagram per style," Fixed/Designed tabs, and a gap/rotation control cluster. A visual-at-1440px pass does not catch missing labels, keyboard traps in the new dropdown groups, or diagrams with no text equivalent. This is Critical, not Important, because the audit skill's own bar applies here: accessibility gaps don't cost some users convenience, they exclude them entirely.

**Proposed addition to §9:** restate Phase 1 §8's accessibility line verbatim and add: *"The style-picker diagrams carry a text label naming the closure (e.g. 'Reverse tuck end — tucks fold inward from both ends'), not only the image; the vehicle dropdown's three groups are reachable and announced via standard combobox semantics."*

### C4. "Empty and no-fit states" as a category is unwritten for the two new surfaces
**Cites:** Phase 2 §8 ("Empty and no-fit states" subsection, four named states with copy); Phase 3 §9 (no equivalent subsection).

Beyond C1/C2 specifically, Phase 3's §9 never collects the no-fit states a user will actually hit:
- **Fixed inner, `INNER_DOES_NOT_FIT`** (§4.5: basis-outside axis ≤ 0, or no orientation holds `units`) — Phase 2 has exact copy for the product-level analogue ("This product doesn't fit inside the case you entered," dims shown side by side, button to switch modes). Nothing analogous is written for the inner level.
- **Vehicle, `DOOR_TOO_NARROW` / `DOOR_TOO_LOW` / `TOO_TALL`** when shown in the *ranked table* context (not the single-pallet summary line) — §9 only says "Rows with count 0 sort last with the reason as a tooltip," with no tooltip copy given for any of the three reasons.
- **Designed inner, nothing survives filtering** (analogous to Phase 2's "Search or My cases, nothing ranked" state) — not mentioned for the inner/vehicle combination at all.

Per the product-requirements lens: the states nobody writes down are where the rework comes from, and this spec already demonstrated (in Phase 2) that it knows how to write them down. Recommend a dedicated "Empty and no-fit states" subsection under §9, mirroring Phase 2's structure, covering at minimum the three items above plus C1/C2.

---

## Important

### I1. Self-inconsistent copy for the "turned pallets" note
**Cites:** §6.6 ("The UI explains a count above the straight-loading count ('pallets turned to fit more')") vs. §9 ("When the count exceeds the straight-loaded grid count: 'Includes turned pallets'").

Two different literal strings for the same UI moment, written four pages apart in the same document. An implementer will pick one at random and the other becomes a stale instruction nobody follows.

**Proposed fix:** pick one; recommend keeping §6.6's "pallets turned to fit more" since it explains *why* the count is higher, and delete/replace the §9 occurrence to match: *"When the count exceeds the straight-loaded grid count, the summary line adds: '— pallets turned to fit more.'"*

### I2. No example copy for `DOOR_TOO_NARROW`
**Cites:** §9 ("the door/height reason when count is 0 ('This load is 2,450 mm tall; the door opening is 2,388 mm')"); §6.4 step 2 defines `DOOR_TOO_NARROW` as a separate, real reason.

The one worked example given is for height. Door-narrow is harder to explain in one sentence because it depends on *both* horizontal dimensions and both orientations failing — "too tall" is a single-number comparison, "too narrow" needs to say which side was tried and that rotation didn't help. Leaving this to an implementer risks copy like "Doesn't fit the door" with no numbers, which fails the "results explain themselves" bar the rest of the spec holds itself to.

**Proposed addition to §9:** *"'This load is 1,220 mm wide in both orientations; the door opening is 1,180 mm wide, so it won't pass through turned or straight.'"*

### I3. `limiting` ∈ {floor, payload, door, height} is never fully mapped to UI copy
**Cites:** §6.2 (schema), §6.4 (algorithm never explicitly assigns `limiting = "door"` or `"height"`), §9 (only describes "limited by floor" / "limited by payload" copy).

§6.4's steps 1–2 set `count = 0` with a `reason`, but never say what `limiting` is set to in that case, even though the schema lists `door`/`height` as valid values of that field. §9's summary-line copy only demonstrates the floor/payload cases. Either `limiting` is dead weight for the zero-count paths (in which case say so, and drop it from those rows) or it's meant to drive UI copy nobody has written. This is a correctness gap with a direct UI consequence: if `limiting` is left undefined/null in the zero-count case, a client that naively renders "limited by {limiting}" will show "limited by null."

**Proposed fix:** add one sentence to §6.4: *"When `reason` is non-null, `limiting` is set to `\"door\"` (for `DOOR_TOO_NARROW`) or `\"height\"` (for `DOOR_TOO_LOW`/`TOO_TALL`); the UI shows the reason sentence instead of the 'limited by' phrasing in that case."*

### I4. Candidate-table column semantics silently change under the same header
**Cites:** Phase 2 §8 ("board/unit" = case board only, i.e. corrugated); Phase 3 §9 ("'board/unit' becomes total board weight/unit"); §5.3 (separate `paperboard_*` and `corrugated_*` per-unit fields, plus the sum).

Reusing the same column label for a different quantity (corrugated-only → corrugated+paperboard total) means a candidate without an inner and one with an inner are not directly comparable on that column anymore, and a user who used Phase 2 will misread a jump in "board/unit" as the case itself using more board. The spec already computes both components separately (§5.3) — the table should show them.

**Proposed fix to §9:** *"Candidate table with inners: added columns units/inner, inner arrangement, inner size, paperboard/unit, case board/unit (renamed from 'board/unit', unchanged meaning), total board/unit. The sum column is new; the per-material columns keep their Phase 1/2 meaning."*

### I5. New warnings (`DERIVED_INNER_BLANK`, `DERIVED_PAPERBOARD`) have no badge
**Cites:** §5.3 (warnings list), §4.4 ("Derived styles add warning `DERIVED_INNER_BLANK`"), Phase 2 §8 (badges list: "best trade-off, proven, heavy" — i.e. every warning got a badge).

Phase 2 established the pattern that every warning in the result is visible as a row badge, not just mentioned in the board table (§4.2's "derived" note is scoped to the board *picker*, not the result row). §9's candidate-table bullet for Phase 3 lists new columns but doesn't add these two warnings to the badge set, so a user ranking candidates has no way to see, at a glance, which rows used a derived (uncited) blank formula or grammage without opening each one.

**Proposed fix to §9:** *"Badges: best trade-off, proven, heavy (as Phase 2), plus derived (either `DERIVED_INNER_BLANK` or `DERIVED_PAPERBOARD`), tooltip naming which."*

### I6. Payload shown as a bare percentage, not the absolute figures
**Cites:** §9 ("Summary line, e.g. … 'payload 86% · limited by floor' (every number comes from the result; 30 × 520.72 kg = 15,622 kg of 18,144 kg)").

The spec's own parenthetical shows the absolute kg figures exist and were used to *verify* the example, but the actual UI copy only surfaces the percentage. A logistics planner booking a vehicle needs the absolute weight to communicate with a carrier or compare against a quote; forcing them to back-calculate `0.86 × 18,144` from a rounded percentage is unnecessary friction the spec's own data already solves.

**Proposed fix to §9:** *"Summary line … 'payload 15,622 of 18,144 kg (86%) · limited by floor'."*

### I7. Imperial-mode unit coverage is incomplete for two new inputs
**Cites:** §9 ("Units: imperial shows caliper in pt (and in), grammage as lb/MSF, vehicle dims in ft-in, payload in lb.").

`gap_mm` (the pallet-to-pallet gap, a user-facing input per §9's own vehicle-picker bullet) and door dimensions (`door_mm`, distinct from "vehicle dims" and load-bearing for the door-check copy a US dry-van user will read constantly, since O5 flags US vans as the case where door < inside height) are not named in the imperial conversion list. A US logistics planner working in inches would otherwise see a gap field and a door-check sentence rendered in mm while everything else around them is in inches/feet.

**Proposed fix to §9:** *"…vehicle dims and door dims in ft-in, payload in lb, pallet gap in inches."*

### I8. No discoverability aid for the inner-carton step, despite the spec's own research recommending one
**Cites:** `docs/research/inner-vehicles/5-competitors.md` §"3 UX Patterns Worth Adopting" #1 ("the pipeline stepper (product → inner carton → case → pallet) always visible so the user never loses track of which level they're editing"); spec §9 ("Inner carton section … collapsed by default with a 'Use an inner carton' switch").

The research this spec cites as its own clean-room source explicitly flags a persistent stepper as the pattern worth adopting from three competitors independently. The spec's actual design is a collapsed switch with no stepper — less discoverable than what the research recommended, and a step easy to miss entirely for a first-time user who doesn't know it exists (there's nothing in the Case Designer layout today that implies a hidden step between Product and Case).

**Proposed fix to §9:** *"A compact stepper above the left panel reads 'Product · Inner carton (optional) · Case · Pallet,' always visible; clicking a segment scrolls to that section. This doesn't change layout, only adds a persistent map of the levels."*

### I9. Acceptance criteria don't test any of the above states
**Cites:** §1 criteria 1–11 (all test happy-path geometry, speed, determinism, and one end-to-end happy path); §11 (testing strategy, same gap).

Criterion 11's e2e path never deliberately exercises a 422, a door-too-narrow result, or an empty-vehicle state — the exact places most likely to confuse a real packaging engineer or logistics planner, per the research in §5-competitors.md's own "Differentiators" section (door-opening-check clarity is explicitly called out as a competitive wedge). An acceptance suite that only proves the happy path works gives false confidence that the feature is done.

**Proposed fix:** add a 12th criterion: *"12. Failure states are legible. A Designed-inner search over the cap shows the inline message on the range fields, not a raw error. A vehicle result with `DOOR_TOO_NARROW` shows the reason sentence with both the load's and the door's widths named. The On-vehicle view before a vehicle is picked shows the empty-state prompt, not a blank canvas."*

---

## Minor

### M1. No inline validation UX specified for the custom-vehicle dialog
**Cites:** §9 ("'New vehicle…' opens a dialog… like the custom pallet dialog"); §6.1 (`door_mm` must be ≤ inside width/height).

The dialog is defined only by reference to an existing one, which didn't itself need to validate a cross-field constraint like door ≤ inside. Worth one sentence confirming the door fields show an inline error ("Door width can't exceed inside width") rather than relying on the 422 round-trip.

### M2. Editing a built-in vehicle preset's values isn't scoped
**Cites:** §6.3 ("Every vehicle value is editable."); contrast with Phase 1 §4.4 ("height/weight are typical values the user can override **per project**").

Phase 1 was explicit that overriding a pallet preset is project-scoped, not a mutation of the shared preset or an implicit save. Phase 3's vehicle section doesn't restate this for door/payload edits, which are arguably higher-stakes (a payload typo could make a result silently wrong for a specific shipment). One sentence of parity would remove the ambiguity.

### M3. No "edited from default" indicator for vehicle fields
**Cites:** §4.2 ("`derived: true` rows show a 'derived — check with your mill' note"); §6.3 (no equivalent for an edited door/payload value).

Paperboard rows flag when a value is estimated rather than cited. Vehicle presets carry a `source` field but the spec doesn't say whether the UI shows anything once a user edits a value away from that cited source (e.g. a changed door height silently stops being "the majority published figure" from O5). Low severity since the value is still correct for the user's own equipment, but worth a quiet note for consistency with the paperboard convention.

### M4. Style-diagram accessibility detail is folded into C3 but worth calling out separately for implementers
**Cites:** §9 ("style picker with a small diagram per style").

Covered under C3's fix, repeated here only so it isn't lost if C3 is trimmed: the four closure styles (RTE/STE/seal end/auto-bottom) look visually similar in a small diagram; a text label per style is the cheap fix.

### M5. "Includes turned pallets" / pinwheel-only framing could mislead on magnitude
**Cites:** §9 (phrase flagged in I1); §6.6 (counts table shows the turned count can be meaningfully higher, e.g. 53' van: 30 vs. presumably a lower straight count).

Even with I1's wording fixed, a binary "some pallets are turned" note doesn't tell the user *how many* of the 30 are turned versus straight — potentially relevant to a warehouse crew executing the load by hand. Not required by any owner decision; flagging as a nice-to-have, not a blocker.

---

## Summary of required pre-plan edits (Critical only)
1. Add inline 422 copy for the Designed-inner cap and vehicle load/footprint caps (§9).
2. Add an explicit empty state for On vehicle with no vehicle selected (§9).
3. Restate and extend the accessibility requirement for Phase 3's new components (§9).
4. Add a dedicated "Empty and no-fit states" subsection to §9, mirroring Phase 2 §8, covering `INNER_DOES_NOT_FIT`, the three vehicle door/height reasons in table context, and "nothing survives filtering" for Designed inner + vehicle.
