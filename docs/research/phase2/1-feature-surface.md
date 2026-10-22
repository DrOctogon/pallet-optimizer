# Phase 2 Research — Lane 1: Product-in-Case / Shipcase Design Feature Surface

Clean-room competitive digest (own words, no copied text/layouts). Source: competitor user guide text,
chapters on package design basics (Ch.2-3), pattern/divider editor (Ch.5), box style design (Ch.12),
divider style design (Ch.13), Appendix B (dialog field references), Appendix D (pallet pattern taxonomy),
Appendix E (box style catalog). Page refs like "p.3-15" point at guide page numbers, not our doc.
Anything not directly read is marked INFERRED.

---

## 1. Feature Inventory

### Primary package definition (product → shipcase input)
- [CORE] Distinct primary-package parameter forms per shape family: rectangular carton, round can/cylinder,
  bottle (body+neck+shoulder, round/oval/rectangular body), bucket/tub (round or rectangular, tapered
  top/bottom diameters), blister pack (card + blister bulge). p.3-4, B-24–B-39, B-18–B-20
- [CORE] Each shape has a "vertical dimension" selector (which axis stands upright on the pallet/shipcase
  floor) — not automatic; user explicitly flags it per package. p.B-25, B-39, B-193
- [ADV] "Bulge"/"Options" sub-dialog per shape: extra allowance added to nominal dims to represent
  rounded shoulders, lids, blister domes etc., so packing math doesn't assume a perfect box footprint.
  p.B-18, B-29, B-37
- [ADV] Round-body vs rectangular-body toggle changes which secondary dialogs/fields appear (e.g. bucket
  shows diameter fields only in round mode, length/width in rectangular mode). p.B-29–B-31
- [LEGACY] Oval-shaped bottles are explicitly packed as if rectangular — no special nesting math for
  ovals, only true round bodies get round-specific handling. p.B-26
- [CORE] "Bundle" sub-feature on any primary package: group N identical primary packs into a secondary
  corrugated/other-material wrap before they go into a shipcase (its own material/style/flute, slack
  allowance, and an explicit L×W×H pack-count grid). p.B-32–B-34
- [CORE] Round-container "pitch"/nesting model: define how far one round container's rim telescopes into
  the one below/above it (pitch=0 → no nesting); options to nest in both/one side or along height, pack
  tightly, or load in inverted rows. Applies to buckets/tubs, not flagged for cans or bottles. p.B-30–B-31,
  p.9886 (tub pitch), p.13543, p.16380
- [LEGACY] Cans/cylinders standing on end are NOT staggered by this tool version; the vendor's own note
  says on-side staggering may come later — i.e. the staggered algorithm is scoped to upright round
  containers. p.B-38
- [CORE] Blister packs can be nested "inverted" to interlock domes, shown as a visibly tighter arrangement
  vs. non-nested. p.B-20

### Intermediate pack / case-style sizing (case design proper)
- [CORE] Same parameter dialog (shared by packer/tray/carton/shrinkwrap "intermediate pack" stage) covers
  everything between the primary package and the final shipcase, differing only by which style list is
  shown. p.B-139
- [CORE] Case mode selector: Fixed (enter known outer dims), New (let the optimizer size the case to fit
  a target item count, searching a dimension/volume space), or Database (reuse an existing catalog
  entry, either scanning the whole catalog or a user-curated subset). p.3-5, B-139, B-191
- [CORE] Inside-vs-outside dimension toggle with explicit 1/16" rounding rule: whichever side (inside or
  outside) you choose to specify gets rounded up first, then the other side is derived from it using the
  case-style wall-thickness rule (see §3). p.B-140, B-192
- [CORE] Case Style selector ties a named construction style (see box-style catalog, §1 next section) to
  the wall-allowance math; style + flute/caliper together drive the inside↔outside conversion. p.3-4, B-192
- [ADV] Slack allowance per axis (Length/Width/Height) — explicit user-declared "extra wasted space"
  beyond the geometric fit, independent of the structural wall allowance, so the case can be deliberately
  oversized for ease of loading. p.B-140, B-193
- [CORE] Sizing mode: "Values" (one or more explicit target item counts to search, e.g. several discrete
  counts in one run) or "Range" (search a min/max item-count band); both drive how many primary/
  intermediate units must fit per case. p.3-17, B-194
- [ADV] Sizing Options sub-dialog caps the search space: max items along each of length/width/height,
  max case dimension along each axis, and length:width / depth:width aspect-ratio ceilings — all used to
  keep the case-size sweep from returning absurd shapes. p.B-137–B-138, B-189–B-190
- [CORE] "Fixed Pack" shortcut: instead of entering real case dimensions, declare the known item
  arrangement (e.g. a count grid) and let the tool back-solve the case envelope to fit that arrangement;
  any resulting mismatch between declared and true item size shows up as a bulge statistic. p.B-193
- [ADV] Pattern-style restriction at the case level: when the case is Fixed/Database (not New), the
  arrangement search can be limited to specific named layout styles (see §3 taxonomy). p.B-189
- [CORE] Weight handling: either declare the case's own tare weight directly, or let the tool estimate
  case weight from style + dimensions + flute. p.B-193
- [ADV] Optional cost/turn-rate fields per case for simple per-pallet costing (not core to geometry). p.B-190

### Case-style (box style) authoring — Ch.12 / Appendix E
- [CORE] A catalog of named construction "drawing styles" (an RSC-type slotted case is one; others cover
  tray-style, tuck-style, wrap-around, shroud, die-cut, strapped-bundle, display-case/tray, and several
  more) — Appendix E lists on the order of 15+ named styles with a thumbnail per style. p.12-1, E-1ff
- [CORE] Every style shares three common inputs regardless of construction family: a text description,
  the drawing-style choice itself, and a "thickness count" per axis (how many board layers stack up along
  length/width/height) — this is the actual geometry-affecting input. p.12-4
- [CORE] Wall-allowance rule: outside-minus-inside difference per axis = (number of board thicknesses
  along that axis) × (material caliper for the chosen flute/material). A lookup table of standard flute
  calipers ships with the tool (board thickness families roughly 1/16"–3/16", with double-wall
  combinations being additive). This caliper table is standard board-industry data, not TOPS-proprietary.
  p.12-2
- [ADV] Non-RSC styles can be assigned a strength factor expressed as a percentage of an equivalent RSC
  case's compression strength, rather than being independently calculated — a shortcut, not a first-
  principles structural model. p.9-14
- [ADV] Per-style cosmetic/drawing-only parameters (flap percentages, tab widths, window cut-outs, angles)
  exist for every style but explicitly do NOT feed the physical fit/strength math — they only affect the
  rendered line drawing. Not worth reproducing faithfully for an optimizer; at most needed for a nice
  3D/2D preview. p.12-4–12-13
- [LEGACY] A worked example procedure for reverse-engineering thickness counts from measured inside/
  outside dimensions when mixing materials or using non-corrugated construction (divide the ID/OD gap by
  a reference flute thickness to get an equivalent thickness count) — a design-tool helper, not something
  an optimizer needs at runtime. p.12-3

### Dividers / partitions — Ch.5, Ch.13
- [ADV] Divider "drawing styles" catalog (roughly 8–9 named partition types: full two-way grid, air-cell
  cushioned grid, Z/U/zig-zag single-axis partitions, and a fully custom cell-by-cell style). p.13-1
- [ADV] Divider sizing is tied to a specific row×column arrangement of the shipcase contents; a saved
  custom divider is only valid for the arrangement it was designed against — applying it to a shipcase
  whose computed layout differs throws a hard error. This is a real constraint worth respecting: dividers
  are arrangement-specific, not parametrically independent of case contents. p.5-26, 13-2
- [ADV] Divider cell geometry is expressed as a percentage of the surrounding case's width/height (not
  absolute dims) plus an alignment flag (e.g., left/right-biased), with a graphical cell-by-cell editor
  for the fully custom style. p.5-25, 13-11–13-13
- [ADV] Dividers measurably increase a case's stacking strength — a concrete example in the strength
  chapter shows a same-material full divider adding roughly doubling the stacking strength of the case
  it's placed in. This matters for Phase 2 only as a reason to model dividers' structural contribution if
  stacking strength ever becomes in scope; for pure product-in-case fit it's secondary. p.9-6

### Case-size sweep / ranking surface (how "best case for this product" gets decided)
- [CORE] The "New" case mode explicitly runs a search across a size space, not a single deterministic
  size — it is this search, filtered by sizing values/ranges and the Options caps, that produces the
  ranked solution list used to pick a winning case size. p.3-9–3-14, B-139
- [CORE] Resulting solutions are ranked chiefly by units-per-load-stage metrics (e.g., primary packs per
  case, cases per pallet) and by case/pallet cube-utilization percentages; a worked comparison in the
  guide shows loosening the primary-package dimension tolerance (while holding its internal volume fixed)
  measurably raised the units-per-pallet by double-digit percent versus a single fixed size — i.e., the
  case-size sweep's payoff is explicitly tied back to downstream pallet efficiency, matching our roadmap
  framing. p.3-9–3-14
- [ADV] Two distinct efficiency metrics are tracked at different stages: a "cubic efficiency" at the
  case level (how full the case's own inside volume is) and separate area/cubic efficiency numbers at the
  pallet level (how much of the pallet's footprint/volume the stacked cases actually use). No exact
  formula is given in the guide text read so far — only the plain description of each ratio. p.2-23
- [INFERRED] The case-size sweep most plausibly evaluates each candidate case size by first solving the
  best-fit arrangement of primary packages inside it (count + orientation), then feeding that case onward
  into the pallet-pattern search and reading back the pallet-level efficiency — i.e., a two-stage
  nested optimization (case-fit inner loop, pallet-fit outer ranking), consistent with how the shipcase
  and pallet stages are described as sequential/dependent elsewhere in the guide, but the exact loop
  order/pruning strategy was not stated explicitly in the sections read.

### Pattern taxonomy relevant to round containers
- [CORE] A named taxonomy of case/container arrangement patterns exists, each with a single-letter
  code used in result lists: simple single-block column stacking, two/three/four/five-block
  (pinwheel-style) configurations, a diagonal layout, layer-varying ("multi-layer"/"multi-dimension")
  patterns, a "multi-surface" pattern that rotates the whole load to pack from a different face, a
  "soldiered" pattern that leaves gaps for side-loaded items, and — the one most relevant here — a
  dedicated **Staggered** pattern explicitly described as the arrangement used specifically for round
  containers on a pallet, since round footprints naturally interlock in a honeycomb/offset layout rather
  than a straight grid. p.Appendix D (D-1–D-4)
- [CORE] Staggered/row-column pattern options for cans appear as togglable defaults at multiple
  configuration points (intermediate-pack sizing defaults, shipcase pattern defaults), implying the
  optimizer treats "staggered" and "row-column" as mutually selectable candidate layouts specifically
  for can-shaped contents, evaluated alongside the generic block patterns. p.B-69–B-70, B-77
- [ADV] A rotation/interlock control at the shipcase layer level ("pinwheel" layer rotation, rotate-
  all/rotate-top-2/clear) is explicitly called out as the mechanism for building interlocked/pinwheel
  patterns inside a single shipcase's internal layer stack — i.e., staggering isn't only a pallet-level
  concept, the same rotate-by-layer idea applies one level down to packing round/pinwheel-prone items
  inside a case. p.B-187

## 2. Data Model

### Primary Package entity (shape-specific)
- Common fields across all shapes: net weight, gross weight, a "vertical dimension" flag (which axis is
  upright), optional bulge/options sub-record, optional Bundle sub-record (see below).
- Cuboid/carton: Length, Width, Height; fixed or ranged (min/max/increment) sizing.
- Cylinder/can: Diameter, Height only (single uniform diameter assumed — if top/bottom diameters differ,
  the guide says to model it as a tub/bucket instead). Vert flag picks Diameter-vertical (lying on side)
  or Height-vertical (standing upright); on-side staggering is unsupported (see Feature Inventory).
- Bottle: Body Diameter/Length/Width (shape-dependent), overall Height, Neck Height, Shoulder Height, body
  Shape enum {Round, Oval, Rectangular}; oval bodies packed as rectangular for layout purposes.
- Bucket/Tub: Top Diameter, Bottom Diameter (round) or Top/Bottom Length+Width (rectangular, with bottom
  length auto-derived from a top:bottom proportion), Height, Pitch (nesting depth), Inverted-Nest flag,
  Pack-Tightly-When-Nested flag, Nest Direction enum {Both Sides, Single Side, Height}.
- Blister pack: Length/Width/Height of the backing card, Top/Bottom/Side Indent (position of the blister
  dome, absolute or % of package), bulge Height (negative value = nested/inverted shells), Nest-Packs flag.

### Bundle entity (secondary wrap around N primary packages, pre-shipcase)
- Material {Corrugated, Other}, Style, Flute/Caliper.
- Slack Length/Width/Height (extra clearance).
- Dim-Vert selection with a PriPack-vs-Bundle qualifier (which object's axis is vertical).
- Arrangement: explicit count of primary packs along Length / Width / Height, plus an
  Along-Length-or-Width orientation flag; resulting bundle envelope size is computed, not entered.

### Shipcase / Intermediate Pack entity
- Case mode enum {Fixed, New, Database}; Database sub-mode {All, Multiple-curated-subset}.
- Material {Corrugated, Other}; Style (named case-style reference, see Box Style entity); Flute (when
  Corrugated) or Caliper (when Other).
- Dimensions mode {Inside, Outside} — determines which side is entered/rounded first.
- Length, Width, Height (active only in Fixed mode; New mode derives these from the sizing search).
- Slack Length/Width/Height (extra, intentional clearance beyond geometric fit).
- Vert flag (which axis is the case's standing height).
- Fixed-Pack arrangement shortcut (declare item grid, back-solve case envelope; delta surfaces as Bulge).
- Max Weight; tare-weight-known flag (else estimated from style+dims+flute).
- Round-to-1/16" flag (rounding granularity for slack/dimension math).
- Sizing mode {Values (list of target item counts), Range (Min Count, Max Count)} — counts are of
  whatever stage feeds into this one (bundles, cartons, or primary packages directly).
- Options sub-record: per-axis max item count, per-axis max case dimension, Length:Width ratio cap,
  Depth:Width ratio cap, allowed Pattern Styles (only meaningful outside New mode), per-axis bulge
  allowance.
- Optional costing fields (turn rate, cost, cases-per-pallet) — non-geometric.
- Optional Divider sub-record (see below).

### Box/Case Style entity (construction definition, reusable across shipcases)
- Description (name), Drawing Style (one of the named style family — RSC-type/tuck/wrap-around/tray/
  die-cut/shroud/strapped-bundle/etc.), Thickness counts per axis (Length/Width/Height — the actual
  structural input), optional Export Name, Strength Factor (% of RSC-equivalent, for non-RSC styles).
- Per-style cosmetic drawing parameters (flap %, tab sizes, window cut-outs, angles) — visual only, not
  used in the physical fit/strength calculation.

### Flute/Material entity (shared lookup, drives wall allowance)
- Flute code (several single/double-wall codes); Caliper (board thickness, inches) — standard
  industry-wide flute-thickness values (not TOPS-proprietary), configurable per deployment.
- Wall allowance per axis = thickness-count(that axis) × caliper(selected flute).

### Divider entity
- Description, Support factor (structural contribution), Cost/Turn-rate (non-geometric), target
  Arrangement (rows × items — divider is invalid for any other arrangement), per-axis thickness
  (auto-computed if left at 0), Drawing Style (one of ~8-9 partition families, or Custom).
- Custom-style cell: existence flag, Width % of case width, Height % of case height, Alignment enum.

### Pallet Pattern (relevant subset for product-in-case ranking)
- Pattern code/letter: 1–5-Block (incl. pinwheel variants), Diagonal, Multi-Layer, Multi-Dimension,
  Multi-Surface, Repeat/Pinwheel (vehicle-only), Soldiered, **Staggered** (round-container specific).
- Each pattern (except Staggered/Multi-Surface/Repeat) takes a single "vertical dimension" that applies
  uniformly across the whole arrangement.

## 3. Algorithms & Rules (paraphrased, not quoted)

- **Inside↔outside conversion**: the gap between a case's inside and outside dimension on a given axis is
  the number of board thicknesses on that axis multiplied by the caliper of the chosen flute/material.
  Whichever of inside/outside you choose to author gets rounded to the configured granularity (default
  1/16") first; the other side is derived from the rounded value plus/minus the wall allowance. p.12-2,
  B-140, B-192
- **Case-size sweep mechanism**: "New" case mode is a genuine search, not a formula — it explores case
  sizes constrained by the Sizing mode (explicit value list or min/max range) and the Options caps
  (max items per axis, max case dimension per axis, aspect-ratio ceilings), returning multiple ranked
  candidate solutions rather than one deterministic best case. p.3-9–3-17, B-137–B-138
- **Item-count-driven sizing**: Sizing counts in the shipcase dialog refer to whatever feeds that stage —
  if bundles are upstream, the count is bundles-per-case, not raw primary-package count; this stage
  chaining matters for how a "case-size sweep ranked by pallet efficiency" should be wired end to end.
  p.B-194
- **Staggered pattern rule**: round containers are explicitly called out as needing an offset/honeycomb
  ("staggered") layout rather than a straight row-column grid, because round footprints don't tile a
  rectangle as efficiently in a simple grid — this is presented as a distinct, named pattern a solver
  can choose, evaluated alongside row-column and the generic N-block patterns specifically for can-shaped
  contents. On-the-side cylinders are explicitly excluded from staggering in this tool version. p.Appendix
  D, p.B-38
- **Nesting/pitch rule for round containers (bucket/tub family)**: nesting depth is a user-declared
  "pitch" value (how far one container's rim sinks into the one below); pitch 0 means no nesting at all.
  Nest direction can be restricted to one side, both sides, or the height axis, and a "pack tightly" flag
  removes any remaining slack between nested items. This genuinely changes the effective stacked height/
  footprint versus naive stacking and is a real quantity a product-in-case sizer needs to model for round
  bodies (buckets/tubs at least; cans/bottles were not shown with an equivalent pitch field in the
  sections read — [INFERRED] bottles/cans may rely on bulge allowance instead of pitch for any nesting
  effect, but this wasn't confirmed).
- **Fixed-Pack back-solve**: when the user declares a known item arrangement instead of real dimensions,
  the tool derives the case envelope from that arrangement and reports any resulting size mismatch as a
  bulge statistic rather than as an error — i.e., arrangement can be the primary input and dimensions the
  derived output, not just the reverse. p.B-193
- **Divider–arrangement coupling**: dividers are saved against one specific row×column arrangement and
  are not reusable if the computed case layout changes — a hard validation dependency the data model
  must capture (store the arrangement a divider was built for, and re-validate on any resize/re-layout).
  p.5-26, 13-2
- **Efficiency ranking metrics** (plain-language only, no formula read yet): a case-level "cubic
  efficiency" (how full the case's inside volume is) and pallet-level area/cubic efficiency (how much of
  the pallet's footprint/volume the stacked cases occupy) are the stated ranking criteria tying case
  design back to pallet-level payoff — exact denominators (gross footprint vs. usable footprint; full
  cube to max height vs. actual stack height) were not given in the text read. [Open question — see §6]

## 4. User Workflows (paraphrased)

1. **Design a new case size for a known product** (fixed/ranged carton → New shipcase → pallet): declare
   the primary package (fixed dims, or a dimension range plus a fixed internal volume to broaden the
   search), set the shipcase to New with a target item-count list, restrict pallet pattern styles to the
   ones your palletizing equipment supports, run the sweep, and compare the ranked list by units-per-
   pallet / cube efficiency before picking a case size. p.3-9–3-14
2. **Check an existing case catalog for the best fit** (Database case mode): instead of designing a new
   case, set the shipcase to search either the whole catalog or a curated subset, with the count sizing
   intentionally wide open, so the optimizer surfaces the best-fitting existing case for a fixed primary
   package. p.3-15–3-18
3. **Design the case construction itself** (Box Style authoring, independent of any one product): start
   from the closest existing named style, work out the board-thickness count per axis (direct count for
   single-material styles; measured ID/OD-gap ÷ flute-thickness for mixed-material or non-corrugated
   construction), set any cosmetic per-style parameters, and save under a new name so it survives catalog
   resets. p.12-2–12-4
4. **Fit round containers with nesting/staggering**: for stackable round bodies (buckets/tubs), set pitch
   and nest-direction/pack-tightly flags before sizing the case, then at the pallet stage ensure the
   Staggered (and/or Row-Column) pattern option is enabled so the solver can consider the offset layout
   that suits round footprints, instead of only generic block patterns. p.B-30–B-31, Appendix D, B-69–B-70
5. **Add dividers to a sized case**: only after the case's item arrangement is finalized, build or assign
   a divider matching that exact row×column arrangement; resizing the case or changing its contents later
   invalidates a previously built divider and requires rebuilding it against the new arrangement. p.5-22–
   5-26, 13-2–13-13
6. **Bundle primary packages before casing** (optional intermediate step): wrap N primary packages into a
   secondary bundle (own material/style/slack, explicit L×W×H pack-count), then treat the bundle — not
   the raw primary package — as the unit the shipcase sizing counts against. p.B-32–B-34

## 5. Outputs / Metrics Shown

- Ranked solution list per stage (case, then pallet) with sortable columns; case-level "cubic efficiency,"
  pallet-level area efficiency and cubic efficiency as the headline ranking metrics tying case choice to
  pallet payoff. p.2-22–2-23
- Per-axis "slack"/unused-space stats at the case level, and a "bulge" stat whenever declared vs.
  back-solved dimensions differ (e.g., Fixed-Pack mode, or any shape with bulge allowance). p.2-22, B-193
- Units-per-stage counts (items per case, cases per pallet layer, layers per pallet, cases per pallet) as
  the throughput side of the ranking, alongside the efficiency percentages. p.2-22, 3-7–3-13
- Named pattern-style tag per solution (single-letter code), including the Staggered code for round-
  container layouts, so a user can see which arrangement family produced a given ranked result.
  p.Appendix D

## 6. Open Questions / Ambiguities

- No explicit formula was found (in the sections read) for case-level cubic efficiency or pallet area/
  cubic efficiency — only the plain-language ratio description. We'll need to define our own exact
  denominators (e.g., inside case volume vs. sum of item volumes; pallet footprint vs. actual case
  footprint at max stack height) rather than reverse-engineer theirs.
- The exact geometric rule for how the Staggered pattern computes offsets for a given round-container
  diameter (row offset distance, how it trades off against case/pallet overhang) was not found in the
  sections read — Appendix D only names and conceptually describes the pattern, no formula. Likely needs
  to be derived independently (standard hexagonal/offset-row packing geometry is public domain math, not
  competitor-proprietary, so this is safe to design from first principles).
  [INFERRED: standard circle-packing / offset-row math, e.g., row offset = radius, row spacing = radius*
  sqrt(3), is the generic approach — not confirmed from the source text, needs independent derivation.]
- Whether cans/bottles (as opposed to buckets/tubs) support any nesting/pitch concept at all is unclear;
  only buckets/tubs showed an explicit Pitch field in the sections read. If cans never nest, our model
  should probably support pitch only on taper-bodied round containers (buckets/tubs/cups), not plain cans.
- The precise search/pruning strategy behind the "New" case-size sweep (how candidate sizes are generated
  and discarded before ranking) is not disclosed — only the constraint fields (max per axis, ratio caps,
  sizing values/range) are documented as user-facing inputs. Internal search algorithm is INFERRED to be
  a bounded combinatorial/grid search over the constrained space, not confirmed.
- How item-count sizing composes across a multi-stage sequence (primary package → bundle → shipcase, or
  primary package straight into shipcase) in terms of exactly which count is being searched at the
  shipcase stage needs a concrete worked example beyond what was read to fully pin down; the guide states
  the rule (count the immediately-upstream unit) but we didn't trace a bundle+shipcase worked example.
- Divider cell sizing as % of case width/height, combined with Alignment, doesn't have a disclosed rule
  for resolving overlapping/conflicting partition claims (e.g., two adjacent cells both claiming large
  width %) — flagged as a gap if we ever implement divider geometry.
