# TOPS Pro 6.50 — Feature Surface: Inner Cartons & Transit Vehicles
Lane 1 of 5. Source: TOPS-Version650-UserGuide.pdf (628pp). Clean-room: own words, page refs only, no copied layouts/constants beyond documenting that such constants exist (e.g. flute caliper tables — flagged, not reused as product defaults).
Gaps filled vs. existing digest (`docs/research/tops-pro-6.50-feature-digest.md`, which already covers Ch.2–3,5–7,9, App. D/I partially): full Appendix B dialog text for Intermediate Pack Parameters/Options, Bundle Parameters, Define Vehicle, Vehicle Parameters/Options, UnitLoad (Pallet-Vehicle variant), Dividers, Load Plan; Design Sequence/count-composition mechanics; Appendix D pattern catalog; confirmed absence of axle/door/load-sequence fields.

---

## 1. Intermediate Pack / Inner Carton Stage

TOPS models this as the **Intermediate Pack** stage, sitting between Primary Pack (product/carton) and Shipcase. One shared dialog (**Intermediate Pack Parameters**, p.B-138/139) serves four Control-Panel icons that differ only in their Style dropdown: **Packer, Tray, Carton (blue), Shrinkwrap**. A separate, simpler **Bundle Parameters** dialog (p.B-32/33, opened via a "Bundle" button from *any* primary-pack dialog) handles strap/shrink bundling of primary packs without a distinct stage icon. [CORE]

### 1.1 Styles
- Intermediate Pack style list (varies per icon): includes box-style constructions (reuses the ~15 box-drawing styles from Ch.12/App.E — RSC, Tray, Tray/HSC, Shroud, Strap Bundle, Display Tray, etc.) plus **Bundle (Invisible)** — used specifically for knockdown (KD/flat) bundles where no real case exists, just a logical grouping (p.3-19–23, B-139). [CORE]
- **Bundle Parameters** (separate from Intermediate Pack): Material (Corrugated/Other), Style, Flute/Caliper, Slack L/W/H, Dim Vert (PriPack or Bundle reference), and an explicit **Length × Width × Height arrangement grid** (how many primary packs stacked along each axis) plus "Along Length/Width" orientation flag. Bundle Size auto-displays resulting overall dims. [ADV]

### 1.2 Inputs & sizing basis (New vs Fixed vs Database)
- **Case** field (top of Intermediate Pack Parameters): **Fixed** (enter known dims) / **New** (solver designs dims from Min/Max/Increment ranges) / **Database** (pull existing packer records, optionally filtered). This 3-way choice is broader than the product's current binary Fixed/New — Database is effectively "pick from a saved-presets catalog," analogous to our "My cases" mode. [CORE]
- Material (Corrugated/Other) → Flute dropdown (if corrugated) or manual Caliper (if Other) — same flute-caliper lookup pattern as Case Designer, reused here for the inner-pack wall. [CORE]
- Dimensions basis: Inside vs Outside (rounds to nearest 1/16", same convention as shipcase). [CORE]
- Slack Length/Width/Height — deliberate extra air space for ease of insertion (distinct from Bulge). [CORE]
- Vert flag: pick which of Length/Width/Height is vertical. [CORE]
- "Round to nearest 1/16"" toggle. [ADV]

### 1.3 Count composition across stages (product → inner → case)
- **Sizing mode**: Range (Min Count/Max Count — solver sweeps a count window) vs **Values** (up to a few explicit fixed counts, e.g. "10 and 15 count," p.B-141). This is the direct analog of "how many go in" controls needed for our inner-carton stage. [CORE]
- Explicit documented rule for composition (p.B-192, found on the *Shipcase* dialog but stated generally): **"Specify the number of units from the previous stage in the analysis to place within this [container]."** Worked example: if the sequence is cartons → bundled into intermediate packers → shipcase, the Shipcase's count field counts **bundles/packers**, not raw cartons. I.e., each stage's count input always refers to the immediately preceding stage's output unit, not the original product. This is the core multi-stage composition rule we need to replicate for product→inner→case. [CORE]
- Corollary UI pattern: when putting items into a *fixed*-size container, the guide recommends leaving Range wide open (1–1000) and using Slack to constrain real capacity, rather than hand-tuning counts — a UX nuance worth noting for defaults. [ADV]
- **Intermediate Pack Options** (p.B-137/138) is the hard constraint layer limiting the New/solver search space (separate from the simple Min/Max Count above):
  - Max Cartons along Length/Width/Depth — **both** a count cap *and* a dimension cap (two different fields sharing the label, confusing in source: one is "(Cartons)" i.e. item count, the other "(in/mm)" i.e. physical size cap). [CORE]
  - Length-to-Width Ratio, Depth-to-Width Ratio — proportion caps to avoid absurd elongated solutions. [ADV]
  - Bulge Length/Width/Height — allowance for product bulging the pack. [ADV]
  - Pattern Style checkboxes — restrict which internal arrangement families the solver tries; **only available for Fixed-size intermediate packs**, greyed out for New. [ADV]

### 1.4 Dividers (shared with Shipcase)
Single **Dividers** dialog (p.B-115/116) reachable from both Intermediate Pack and Shipcase parameter dialogs: Material, Style (cell-count-specific, e.g. "U-Part w/ Tabs" only fits 3×1), Board, Flute/Caliper, Pads Between Layers / On Bottom / On Top, and a "Divider Height as Tray Height" link flag. [ADV]

### 1.5 Knockdown (KD) special case
Already covered in existing digest (p.3-19–26); confirmed here it's purely a configuration of **Bundle (Invisible)** style at the Shipcase stage plus a **Knockdown** button/dialog (p.B-142/143) on the Carton side with Fluff Factor %, Type (RSC w/wo Glue Flap, Folded Carton w/wo Glue Flap, or custom Formula), Rotate Nested, Frequency of Nesting. Not a true "inner carton" — it's flat-carton bundling logic, worth distinguishing from real inner-carton/tray use cases. [ADV]

### 1.6 Outputs / columns
- Stat-field families prefixed `IP_`/`IPIN_`/`IPOUT_` (Intermediate Pack) exist in parallel with `PR_`(Product), `SC_`(Shipcase), `UL_`(Unitload), `TV_`(Vehicle) — covering AREAEFF, CASESPERLAYER, COUNT, CUBICEFF, DIMVERT, GROSS/NET weight, LAYERSPERLOAD, PATTERN, L/W/H in & out (App.G). Confirms each stage gets its own full stat block, usable in Excel/Word exports. [CORE]
- Views specific to Intermediate Pack: 3D, Plan, Pop Top, Single/Double Stack, Assembly, Exploded, Front, Side, Statistics (same view set as other stages — App.G bookmark list; p.9197, 9398 give concrete image-bookmark names like `IMAGE_IP_SINGLE_STACK_3D`). [CORE]
- **Load Plan** dialog (p.B-149/150): given a target product quantity to ship, reports how many bundles / inter-packs / shipcases / pallets are needed — a simple downstream "how many containers do I need" calculator, independent of the main solver output. Worth a lightweight equivalent in our UI (e.g., "ship 50,000 units → X inner cartons, Y cases, Z pallets"). [CORE]

---

## 2. Transit Vehicle Stage

Vehicle icons: **Truck, Sea Van, Rail Car** (p.B-223) — three icon skins over one **Vehicle Parameters** dialog; no ISO-container-specific fields beyond generic inside-dims/weight (confirmed no door/axle fields anywhere in the manual — see Open Questions). [CORE]

### 2.1 Vehicle definition & fields
- **Vehicle Parameters** (p.B-223/224, reached via Truck/Sea Van/Rail Car icon):
  - **Single** vs **Multiple** vehicle selection — Multiple opens a Select-Items picker and the solver returns **separate solution tabs per vehicle type** so several truck/container sizes can be compared in one run. [CORE]
  - Inside Length/Width/Height — the loadable envelope. [CORE]
  - Slack Length/Width/Height — wasted clearance (e.g. 12" top slack for ease of loading). [ADV]
  - Maximum Net Weight — hard payload cap; **no separate axle-weight or per-axle distribution model found anywhere in the manual.** [CORE]
  - **Loose Load Items**: On Top / Side / End checkboxes — lets the solver fill *void space around/above the palletized load* with individually floor-loaded (non-palletized) shipcases, reported as e.g. "460 (T=88, S=0, E=20)" = 460 total shipcases, 88 loose on top, 0 on the side, 20 on the end. Requires turning off CASY display to see these in 3D view/reports. This is the closest TOPS analog to our "loose cases floor-loaded" scoping item. [CORE]
  - New Vehicle button → **Define Vehicle** dialog (p.B-114): Description/name, Inside L/W/H, Max Net Weight, **Locked** flag (supervisor-only edit) — this is the saved-vehicle-catalog entity. [CORE]
  - Options button → Vehicle Options (below).
- **Define Vehicle** supports a pre-defined catalog lookup by typing partial name, auto-filling dims — same "type-ahead preset" UX as other stages. [CORE]

### 2.2 Vehicle Options (solver behavior, p.B-222/223)
- **Pattern Styles** checkboxes — same mechanism as every other stage: restrict which layout families (block/pinwheel/etc., see §2.3) the solver searches for vehicle loading. [ADV]
- **Optimize to vehicle** — overrides the default priority (best pallet pattern first, then best-fitting vehicle) to instead sort final solutions by **best vehicle packing**; useful when a slightly less efficient pallet pattern reduces overhang enough to fit better in the vehicle. [ADV] — notable ranking-strategy toggle worth replicating.
- **Optimize pallet hgt for vehicle** — trims pallet *layer count* to fit more unit loads per truck when unit load height is more than half the vehicle height (worked example: 5 layers/UL → 4 layers/UL but more unit loads total). [ADV]
- **Allow different size pallet heights** — lets partial-height pallets stack on top of full-height pallets if they fit (e.g., 3-layer UL → 2 layers of 3-layer UL + 1 layer of 1-layer UL on top) — effectively a double-stack-with-mixed-heights mode. [ADV]
- **Allow Partial Layers** — lets the solver keep loading until stopped by the vehicle's **weight** limit rather than requiring full layers only. [ADV]
- **Justify in Vehicle** Along Length (Front/Back/Center), Along Width (Left/Right/Center), Along Height (Top/Bottom/Center) — placement/anchoring of the load block inside the vehicle; **no "load sequence" (e.g., LIFO/FIFO door-accessibility ordering) field exists** — justify only controls static placement, not loading order. [ADV]

### 2.3 Vehicle-specific patterns
Appendix D's generic pallet-pattern catalog (1/2/3/4/5-Block, 5-Block Plus, Diagonal, Multi-Layer, Multi-Dimension, Multi-Surface, Soldiered, Staggered) applies at both Shipcase-on-Pallet and Pallet-on-Vehicle levels — **except Repeat (Pinwheel) Pattern (code R)**, which the manual explicitly states is **"available only if you're loading pallets onto a vehicle"** (p.D-3): fill the vehicle first with a pinwheel pattern, then backfill remaining space with other patterns. This is the one vehicle-exclusive pattern family. [ADV]

### 2.4 Double stacking
No dedicated "double stack" dialog; it emerges from **Allow different size pallet heights** + **Unit Load Height** sizing (glossary, p.I-12: typical vehicle vertical clearance ~108-110", so unit loads are typically capped around 54" to permit stacking two high) + a dedicated **Double Stack** *view* (3D diagram showing where the second pallet's bottom deck boards bear on the first pallet's top surface, used to validate top-load placement, p.I-4) and a **Double Stack Unitload** print-option toggle for reports (p.11-4, B-... multiple refs). It is a reporting/visualization feature plus a height-budgeting convention, not a solver mode with its own parameters. [CORE for the concept, ADV for the mixed-height variant]

### 2.5 Loading pallets vs. loose cases
Two distinct load unit types the Vehicle stage accepts:
1. **Unit loads (palletized)** — the normal pattern-fill case, via the UnitLoad→Vehicle chain.
2. **Loose shipcases** — filling void space (On Top/Side/End, §2.1) OR an entirely separate **Unit Load Loading** concept per the glossary (p.I-13): "the algorithm will find the best patterns available for loading a pallet/unit load into a rectangular space (the transit vehicle, sea container, etc.)" — i.e., cases can be floor-loaded directly without going through a pallet stage at all, by starting the Design Sequence at Shipcase→Vehicle (skipping Pallet). [CORE]

### 2.6 UnitLoad (Pallet-Vehicle Analysis variant)
When a Design Sequence starts directly at the Pallet stage for vehicle loading, the **UnitLoad Parameters** dialog simplifies to (p.B-211): Pallet Style, **Mix Pallet** dropdown (plug in a MixPro-built mixed pallet — greys out dims/offset since they're inherited from the mix), Length/Width/Height, Weight (incl. Pallet), Load Offset (overhang only — underhang is left as-is, not independently settable here). [ADV]

### 2.7 Vehicle-level layer controls
**Vehicle Layer Parameters** (p.B-220/221) mirrors the Unitload Layer Parameters editor structure, but operates on **vehicle layers of unit loads** rather than pallet layers of cases: per-layer Rotate checkbox, Rotate All/Top-2/Clear buttons, Advanced tab Rotation-Layer mode (None/Alternate/Basic Setup/Custom-with-comma-list-or-repeat-every-N), and an Options sub-dialog for Rotation (Length/Width/Length&Width flip) and Spread (Pack Tightly / Spread to Layer Edge / Spread to Pallet Edge). This is the vehicle-equivalent of the Pallet Pattern Editor's layer-accessory system, confirmed also usable via the general-purpose **Vehicle (Pallet) Pattern Editor** in Ch.5 (p.5-14/15) for manual drag-and-drop rearrangement of pallets inside the vehicle (rubber-band select, Add-a-Box, Flush/Snap). [ADV]

### 2.8 Related accessory dialog
**Select Pallet Accessories** (p.B-182) includes a **"Truck Loads"** toggle: apply "pallet on top" treatment either to all unit loads in the vehicle, or only to bottom-layer unit loads — a cross-cutting accessory-scoping control touching both Pallet and Vehicle stages. [ADV]

### 2.9 Outputs / reports / columns
- Stat-field family `TV_`/`TVIN_`/`TVOUT_` (App.G) parallels other stages: covers same AREAEFF/CUBICEFF/weight/dims/pattern fields at the vehicle level.
- Glossary defines several vehicle-adjacent report terms precisely (App.I): **Truck Width** (inside clearance width, in/m), **Unit Load Loading**, **Unit Load Statistics** (finished L/W/H incl. pallet + weight), **Unit Load Weight** (hard filter — solutions exceeding max weight are dropped), **Unit Load Height/Length/Width** (pallet dims + allowable overhang). [CORE]
- "5-solution environmental/cost comparison" (Ch.17 Eco Savings) explicitly compares across Intermediate Pack, Shipcase, Unitload, **and Transit Vehicle** stages side by side — confirms Vehicle is a first-class comparison dimension in reporting, not an afterthought. [ADV]

---

## 3. Workflows (numbered, with page refs)

1. **Build a multi-stage Design Sequence** (p.2-6–2-10): from the Control Panel, click stage icons in order (e.g. Bulk→Bag→Carton→Shipper→Pallet→Truck) via six Button-Style Menus (one per stage family) or the right-click menu; each click toggles that stage's icon in/out of the **Package Design Sequence Area**. Note documented icon ambiguities: two Carton icons (green Primary Pack vs blue Intermediate Pack — both open different dialogs), two Tray icons (blue Intermediate Pack Tray vs yellow Shipper Tray), two Bag/Bottle icons (design-a-new-item green vs put-on-pallet yellow). This "same icon shape, different stage" overlap is a real usability wrinkle TOPS has; we should avoid replicating the ambiguity.
2. **Save a sequence as a reusable template** (p.2-11): File → Save As Template → name it → added to Template Toolbar for one-click reuse — direct analog of our "My cases" / saved-config concept, but at the whole-sequence level, not just one stage.
3. **Define Intermediate Pack (Packer/Tray/Carton/Shrinkwrap)** (p.B-138–142): click a blue inner-pack icon → choose Fixed/New/Database → set Material/Flute or Caliper → Dimensions basis (Inside/Outside) → Slack L/W/H → Vert flag → Sizing (Range with Min/Max Count, or Values with up to a few explicit counts) → Options button for Bulge/Max-Cartons-along-axis/Ratio caps/Pattern-Style restriction (fixed-size only) → optional Dividers button → optional Graphic button → OK.
4. **Compose counts across stages** (p.B-192, generalized): at each downstream stage's Sizing field, always enter the count of the **immediately preceding stage's output units**, not raw product count (e.g., Shipcase counts intermediate-pack bundles, not cartons, if an intermediate stage exists in the sequence).
5. **Bundle primary packs (strap/shrink) without a dedicated stage icon** (p.B-32/33): from any primary-pack parameters dialog, click "Bundle" → set Material/Style/Flute → Slack L/W/H → Dim Vert → explicit Length×Width×Height arrangement grid + Along-Length/Width orientation → Bundle Size auto-computes → Graphic → OK.
6. **Define a Transit Vehicle** (p.B-223/224): click Truck/Sea Van/Rail Car icon → Single or Multiple vehicle selection → (if New) click New Vehicle → Define Vehicle dialog: name, Inside L/W/H, Max Net Weight, Locked → back in Vehicle Parameters, set Slack L/W/H, Maximum Net Weight, Loose Load Items (On Top/Side/End) → Options button for solver behavior → OK.
7. **Tune vehicle solver behavior** (p.B-222/223): Options button on Vehicle Parameters → check desired Pattern Styles → optionally enable Optimize to vehicle (re-rank by vehicle fit) and/or Optimize pallet hgt for vehicle (trade layers for more unit loads) and/or Allow different size pallet heights (mixed-height double stack) and/or Allow Partial Layers (weight-limited loading) → set Justify in Vehicle Along L/W/H → OK.
8. **Load pallets/cases into a vehicle and manually re-pattern** (p.5-14/15): open Vehicle View pane → Modify → choose Layer scope → select pallets via rubber-band or shift-click → drag out to remove, or use Add-a-Box (optionally Flush/Snap) to drag pallets back in → repeat → OK — mirrors the Pallet Pattern Editor exactly, just scoped to vehicle layers.
9. **Run a Load Plan check** (p.B-149/150): with a completed analysis open, click the Interface tool button → enter target Product Count in Load → Show Load Details → read off required bundle/inter-pack/shipcase/pallet counts for that shipment quantity.
10. **Run the Eco Savings cross-stage comparison** (p.17-1, referenced): select up to 5 solutions spanning Intermediate Pack/Shipcase/Unitload/Transit Vehicle stages to compare environmental/cost impact side by side.

---

## 4. Data Model Sketch (own words)

```
Product/PrimaryPack
  dims (L/W/H), weight, shape-style (carton/bottle/bag/blister/tub/...)
  -> optional Bundle (Material, Style, Flute/Caliper, Slack LWH, DimVert,
       arrangement grid [count along L x count along W x count along H],
       orientation flag)

IntermediatePack ("inner carton" — Packer | Tray | Carton | Shrinkwrap)
  basis: Fixed | New | Database
  material: Corrugated(flute) | Other(caliper)
  dims basis: Inside | Outside; dims (L/W/H), slack LWH, vert-axis flag
  sizing: Range(min,max) | Values(explicit count list)      <- count of PREVIOUS stage units
  options: bulge LWH, max-items-along-axis, max-dim-along-axis,
           L:W ratio cap, D:W ratio cap, pattern-style filter(fixed-only)
  dividers: material/style/board/flute, pad placement flags
  -> feeds into: Shipcase (as the countable "previous stage unit")

Shipcase / Case
  [already modeled in our Case Designer — RSC/FOL/wrap, flute table]
  sizing: Range|Values, counts items from whichever stage precedes it
          (raw product OR intermediate-pack units, per sequence)
  dividers: shared dialog w/ IntermediatePack

UnitLoad / Pallet
  pallet style (Single|Slave|Multi), overhang/offset, max weight/height
  pattern family (Block1-5, Diagonal, Multi-Layer/Dim/Surface, Soldiered,
                  Staggered) + layer accessories (pad/slip/tray/cap/2ndPattern)
  -> Mix Pallet variant: pulls dims from a MixPro-built mixed load instead

TransitVehicle (Truck | SeaVan | RailCar)
  catalog entity: name, inside L/W/H, max net weight, locked(supervisor)
  per-analysis: Single|Multiple selection, slack LWH, max net weight,
                loose-load-items flags (Top/Side/End)
  pattern family: same catalog as pallet PLUS vehicle-exclusive
                  Repeat/Pinwheel (R)
  solver toggles: optimize-to-vehicle (rank by vehicle fit),
                  optimize-pallet-height-for-vehicle (trade layers),
                  allow-different-pallet-heights (mixed double-stack),
                  allow-partial-layers (weight-limited fill)
  placement: justify Along-Length/Width/Height (front/back/center etc.)
  layer controls: VehicleLayerParameters (rotate/spread per unit-load layer,
                  basic 28-layer table + advanced custom/repeat-N rules)
  NOTE: no axle, no door, no explicit load-sequence/order field found.

Analysis / DesignSequence
  ordered list of stage icons chosen from 6 families; each stage's
  Parameters dialog consumes the previous stage's solved output as its
  countable unit; Calc produces N solutions; solutions can be compared
  (Eco Savings: up to 5, across IP/Shipcase/Unitload/Vehicle).
```

---

## 5. Open Questions

1. **No axle/weight-distribution model.** Grep across the full manual for "axle," "door," "ISO container," "trailer," "sea van," "rail car," "pup trailer" found: vehicle *type* icons (Truck/Sea Van/Rail Car) and one generic Maximum Net Weight field — no axle-load distribution, no door-clearance/opening-size field, no distinction between dry van / reefer / flatbed beyond the 3 icon types. If our product wants axle-weight compliance (a real differentiator vs. TOPS), it's genuinely new ground, not something to "match."
2. **No load-sequence / loading-order feature.** "Justify in Vehicle" only controls static anchor position (front/back/left/right/top/bottom/center) of the whole load block — there's no FIFO/LIFO, multi-stop, or door-accessibility sequencing concept anywhere in the manual. Confirms this would be a genuine gap-filling differentiator, not a TOPS parity item.
3. **Two different "Max Cartons along axis" fields share near-identical labels** in Intermediate Pack Options (one is item-count cap, one is physical-dimension cap) — worth double-checking against actual screenshots/other guide editions before assuming this isn't a pdftotext extraction artifact merging two rows.
4. **Does Values-sizing (explicit count list) exist at the Vehicle or Pallet stage, or only Intermediate Pack/Shipcase/Bag?** Not confirmed in this pass — Pallet pattern selection seemed to be purely pattern-family-driven, not count-list-driven; worth a follow-up grep if it matters for our "Fixed count" UX parity decision.
5. **"Loose Load Items" display requires CASY off** — a UI quirk (not a data-model fact) suggesting their render pipeline couldn't composite loose + CASY-styled graphics together; irrelevant to our architecture but explains a weird caveat if we ever see it cited elsewhere.
6. **Double stacking is not a first-class vehicle-stage toggle** — it falls out of Unit Load Height budgeting + "Allow different size pallet heights." Open question for product scoping: do we want a dedicated, explicit "double-stack this vehicle: yes/no, max stack height" control (clearer UX) rather than inferring it the way TOPS does?
