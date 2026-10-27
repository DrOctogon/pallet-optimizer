# Research Lane 5 — Competitors & Market: Inner Cartons (Folding Carton) + Pallets-into-Vehicles (Single-High, Identical Loads)

Date: 2026-10-22. Scope: public sources only. Every claim cited with URL; unknowns marked UNVERIFIED.

**Owner-narrowed scope for this pass:**
- **Inner packs** = folding-carton level only, two sizing modes: **fixed** (pick from a stock/standard carton) or **designed** (software sizes a new carton to the product). Focus on how each competitor presents this as a pack *level* and what the sizing-mode UI looks like.
- **Vehicles** = loading **identical pallet loads** only (not mixed-SKU), **single-high** (no double-stacking), with **payload** and **door-opening** checks as the core gates. Vehicle library + custom-vehicle builder + outputs + pricing are the focus.
- **Mixed loads, axle weights/CoG, and double-stacking are kept to brief notes only** — not expanded, even where vendors have rich documentation (CubeMaster, MaxLoad Pro, Goodloading all have deep axle/CoG/stacking docs; noted briefly, not detailed, per owner direction).

**Prior internal research already covers, and is NOT repeated here:**
- Mixed-SKU pallet building, heavy-bottom/crush rules → `pallet-optimizer-phase3/docs/research/mixed-sku/2-competitors.md`
- Product→case design, case-size sweep, non-box primary-pack shapes, CO2 metrics → `pallet-optimizer/docs/research/phase2/5-competitors.md`

---

## 1. Esko Cape Pack + Cape Truckfill

**Inner pack — folding carton, fixed or designed (this is a named, direct match to the owner's scope):**
- Cape Pack's workflow list names this exact capability: **"Pack Folding Cartons"** — packs bundles of folded cartons into a case, with **two explicit sizing modes**:
  - **New Case** = *designed*: place the bundle in a **custom-designed secondary pack** (software sizes the case to the folding-carton bundle).
  - **Stock Case** = *fixed*: place the bundle into a **predefined secondary pack pulled from a database**, subject to fill restrictions.
  [esko.com/en/products/cape-pack](https://esko.com/en/products/cape-pack); [Cape Pack Cloud User Guide PDF](https://docs.esko.com/docs/en-us/cape/2505/userguide/pdf/cape_pack_cloud_user_guide.pdf)
- **UI/data entry for this level**: user selects Workflow Type (New Case / Stock Case), Carton Type, and Board; enters **Folded Carton Dimensions**; **Thickness** and **Fluff Factor** (carton's flat-to-folded expansion ratio) auto-populate from the carton/board choice and are editable; a **Dimension Vertical** flag sets which folded-carton axis stands upright in the shipper; **Bundle Count Type** + **Cartons per Case** set the quantity math. [same guide]
- This is the clearest "levels + fixed-vs-designed" presentation found in the whole scan — Esko explicitly names the two sizing modes as separate **workflow types** selected up front, not a toggle buried in settings.

**Vehicle loading — single-high, identical pallet loads, payload + door checks (via Cape Truckfill, a separate licensed product):**
- Cape Truckfill is **not part of Cape Pack** — it's a standalone Windows desktop product (3-week free trial) that **imports pallet loads from Cape Pack** to then load them into trucks/containers. [esko.com/en/products/cape-truckfill](https://esko.com/en/products/cape-truckfill); [trial page](https://site.esko.com/en/downloads/trials/cape-truckfill)
- UNVERIFIED in this pass whether Truckfill names door-opening or payload checks explicitly — scraped docs confirmed a **Loading Sequence** field and stacking-matrix-driven diagrams but not a named door/payload-check feature specifically. Would need a deeper Truckfill user-guide read to confirm.
- **Pricing**: Cape Pack itself has public tiers ($80–359/mo, from phase2 scan); Cape Truckfill pricing UNVERIFIED (trial-gated only).
- **Brief note — mixed/sequence**: Truckfill supports a **Loading Sequence code** (1=first group/last-out, etc.) and a **Sequential Load Wizard** for multi-stop unloading — relevant to future mixed-load phases, not needed for identical-pallet/single-high scope. [Cape Truckfill 2.13 User Guide PDF](https://docs.esko.com/docs/en-us/cape-truckfill/2.13/userguide/tf213retail-master.pdf)
- **Takeaway**: Esko splits inner-pack (Cape Pack) and vehicle-loading (Cape Truckfill) across two separately licensed products — a two-SKU, two-UI experience, unlike a single unified flow.

---

## 2. TOPS Pro + MaxLoad Pro (TOPS Software)

**Inner pack — folding carton / intermediate pack:**
- TOPS Pro's documented pipeline names an explicit, color-coded **Intermediate Pack (blue)** stage between Primary Pack (green) and Shipper (yellow) — confirming intermediate/folding-carton-level packing is a first-class pipeline stage, not a side option. [TOPS Pro 6.8X Tutorial PDF](https://topseng.com/Documents/Software/TOPS%20Pro%206.8X%20Tutorial.pdf)
- UNVERIFIED (new gap in this pass): whether the Intermediate Pack stage specifically offers a **fixed vs. designed** choice the way Cape Pack's New Case/Stock Case split does — not confirmed verbatim in scraped docs. The phase2 scan found "new, fixed & database" sizing language for Logen's **CubeDesigner** (a different vendor), not confirmed for TOPS's Intermediate Pack step itself.

**Vehicle loading — library, custom vehicle, payload/door checks (via MaxLoad Pro):**
- **Vehicle definition**: user-defined vehicles via an **Axles Tab** — up to 3 axles, tare weight, king-pin/front-axle weight; special vehicle presets (Truck, Wheel Well) with separate axle weight-limit fields. [MaxLoad Pro 3.6 User's Guide PDF](https://topseng.com/Documents/Software/MaxLoad%20Pro%203.6%20User%20Guide.pdf)
- **Payload/weight limit**: "Support Weight Limit — With Weight Limit defined, MaxLoad loads the order within these limits." [same guide]
- **Door-opening check**: not explicitly named in scraped docs — vehicles are bounded by internal loadable dimensions only; no distinct "door clearance" feature found. UNVERIFIED/likely absent as a named feature.
- **Output**: 3D load diagrams with load statistics (TareWgt, TotalWgt, Cube % filled, End Gap) displayed per truck manifest. [same guide]
- **Pricing**: UNVERIFIED — quote-based (consistent with prior scans).
- **Brief note — mixed/axle/double-stack**: MaxLoad Pro has deep documented capability here (Stack Matrix, Stop-Off stacking toggle, king-pin/axle weight balancing, CoG display) — already captured in the mixed-SKU scan; not re-expanded here per narrowed scope.
- **Reviews**: Capterra 4.0/5 (9 reviews); *"It's a bit clunky and you really need to massage your numbers to make sure you're getting real world results."* [capterra.com/p/178165/TOPS-Pro/reviews](https://www.capterra.com/p/178165/TOPS-Pro/reviews)

---

## 3. CubeMaster Online (Logen Solutions)

**Inner pack — folding carton:**
- CubeMaster itself has **no folding-carton design workflow** — that lives in sister product **CubeDesigner** (phase2 scan: "case (carton, box & tray) size & arrangement," "new, fixed & database" sizing options — the clearest *named* fixed-vs-designed split found outside Cape Pack). CubeMaster's own **Cartons & Outer Boxes** master database stores outer dims/tare/strength rating for a *finished* carton, not a sizing workflow. [cubemaster.net/subscription/features.html](https://cubemaster.net/subscription/features.html)

**Vehicle loading — library, custom vehicle, payload/door checks (this is CubeMaster's core strength):**
- **Vehicle/container library**: pre-loaded standard **ISO sea containers** (20ft, 40ft, 45ft, High Cube, Open Top, Flat Rack) and **Trucks & Trailers** (Dry Vans, Reefers, Step Decks, Drop Decks, Flatbeds, City Vans). [cubemaster.net/subscription/features.html]
- **Custom vehicle**: "Container & Fleet Management" interface supports **custom drop-deck, flatbed, and air ULD profile creation**; Database Administration lets users add custom equipment specs or modify default templates. [same]
- **Door-opening check**: the **Sea Containers Database** explicitly stores **door opening dimensions** alongside internal dims — confirmed, named feature directly matching the owner's scope. [same]
- **Payload check**: **Max Weight Limit (Payload)** is a named container property ("Stops loading when statutory payload weight limit is reached"); Trucks & Trailers Database stores **maximum gross weight**. [same]
- **Pallet-load fit**: "Pallet Load & Unitload" is a distinct load type calculating single-product (identical) and mixed-item pallet patterns — the identical/single-SKU case is explicitly supported, not just the mixed case. [same]
- **Outputs**: Step-by-Step Loading Manifest (3D web + 3D PDF, layer-by-layer, placement sequence, box coordinates); Container Utilization Summary (volume %, weight %); public/private secure cloud share-link generation. [same]
- **Pricing (confirmed, public, tiered)**: **Standard $49/mo**, **Premium $59/mo**, **Collaboration $89/mo** (per-account); bundled team packages $99/$169/$290/mo. [cubemaster.net/subscription/pricing.asp](https://cubemaster.net/subscription/pricing.asp); corroborated by [umatechnology.org](https://umatechnology.org/platforms/cubemaster-online/)
- **Brief note — mixed/axle/double-stack**: CubeMaster has deep axle/CoG documentation (dedicated "Axle & Weight Distribution" and "Center of Gravity" calc modules, "Axle Weight Compliance" report) and treats **"Palletizing in Vehicle"** (i.e., stacked/double-high pallets) as its own separately licensed feature line — noted briefly, not expanded, per narrowed scope. [same]
- **Reviews**: no genuine G2/Capterra reviews found — search results were polluted by an unrelated mobile puzzle game and an unrelated scam-warning site sharing the "CubeMaster" name. UNVERIFIED gap.

---

## 4. EasyCargo (EasyCargo3D)

**Inner pack:** No folding-carton/inner-pack design workflow — EasyCargo loads already-defined cargo items into vehicles; not relevant to this feature. Confirms phase2 scan finding.

**Vehicle loading — library, custom vehicle, payload/door checks:**
- **Vehicle library (named)**: Containers; Day Cabs (2/3 axle); Flatbed trailers (1/2/3 axle); Pallets; Sleeper Cabs (3 axle); Trucks and trailers (2/3 axle); Trucks with semitrailers (1/2/3 axle); Tractor units (2/3 axle). Users can also **define a custom cargo space**. [easycargo3d.com/en](https://easycargo3d.com/en); [help.easycargo3d.com/article/34](https://help.easycargo3d.com/article/34/1-which-cargo-spaces-are-available)
- **Payload check**: "Maximum payload and volume of your selected truck or container" shown instantly on entry; **"Safe-load weight"** calculated (how much more cargo can be loaded without exceeding limits); overweight conditions shown in red. [easycargo3d.com/en/load-weight-calculator](https://easycargo3d.com/en/load-weight-calculator)
- **Door-opening check**: not explicitly named as a distinct feature in scraped docs — bounded implicitly by cargo-space internal dimensions. UNVERIFIED/likely absent as a named, separate check.
- **Identical-pallet loading (single-high, matches owner's scope directly)**: for pallets specifically, EasyCargo uses a **bottom-up layer algorithm** (not front-to-back) that loads **one item type (identical dims/weight/restrictions) at a time**, replicating each layer — this is exactly the "identical pallet loads" case the owner specified. Mixed-type loading falls back to a different, less-optimized front-to-back algorithm (relevant to a *different*, not-in-scope case). [help.easycargo3d.com/article/59/loading-pallets](https://help.easycargo3d.com/article/59/loading-pallets)
- **Output**: interactive 3D view, printable report, shareable link, Excel export.
- **Pricing**: conflicting figures found — Capterra lists **$5.90 one-time 24-hour ticket** [capterra.com/p/198288/EasyCargo](https://www.capterra.com/p/198288/EasyCargo/); a third-party aggregator (containermath.com, lower-confidence secondary source) cites **~$79/mo per user** or **~$67/mo annually**, plus a separate **Pro Plus tier at $129**. [containermath.com/blog/best-container-loading-software](https://containermath.com/blog/best-container-loading-software) — UNVERIFIED which is current/accurate; may reflect coexisting ticket + subscription models.
- **Brief note — double-stacking**: EasyCargo's own blog gives *editorial* guidance to **"avoid double-stacking pallets whenever possible"** and prefers column stacking — this is advice, not an enforced solver rule. [easycargo3d.com/en/blog/container-loads](https://easycargo3d.com/en/blog/container-loads)

---

## 5. Cargo-Planner (Tornblom Software)

**Inner pack:** No folding-carton/inner-pack design tool — pure load-planning product, confirmed again.

**Vehicle loading — library, custom vehicle, payload/door checks (strongest documented vehicle library in the scan):**
- **Vehicle library (precisely quantified)**: **"99 loading units and 23 multi-position compositions, included in every licence"** — containers, trailers, ULDs, pallets, aircraft, vessels — each with **real internal dimensions, door openings, payloads, tare weights, contours, and axle positions**, viewable in 3D. [cargo-planner.com/equipment-library](https://cargo-planner.com/equipment-library)
- **Door-opening check**: explicitly named and stored as a per-unit attribute feeding the load calculation directly — "door openings" is listed alongside payload as a core library field, not an afterthought. [same]
- **Payload check**: payload is a core stored/configurable attribute of every library unit and every custom-built unit; API examples show overriding payload per container type. [cargo-planner.com/docs/developer/examples](https://cargo-planner.com/docs/developer/examples)
- **Custom vehicle builder**: interactive **Container Builder** — add/remove roofs, end/side walls, **add doors**, set front/rear axle sets, add custom contours, decks, extra floor. [cargo-planner.com/features](https://cargo-planner.com/features)
- **Identical pallet loading, single-high**: not called out as a distinct simplified mode in scraped docs, but the general load calculation (import packing list → pick cheapest viable combination of library units → 3D plan) applies to identical-pallet cargo the same as any other cargo; no special single-high restriction toggle found. UNVERIFIED whether there's a dedicated "single-high only" setting vs. simply not adding stacking rules.
- **Outputs**: interactive 3D plan, shareable URL with permission control, customizable/branded PDFs.
- **Pricing (confirmed, public)**: **Starting at $59/month, flat rate.** [capterra.com/p/183189/Cargo-Planner](https://www.capterra.com/p/183189/Cargo-Planner/)
- **Reviews (Capterra, 12 reviews, 4.8/5)**: Praise: *"Web-based solution, very user-friendly and easy to navigate."* **Named complaints relevant to any loading UI**: *"3D view is a little bit difficult to move the cargo item to the right place"*; *"re-arranging single items in a loadplan is difficult"*; *"the response time to add a requested new trailer type was quite long"* (custom-vehicle turnaround complaint, directly relevant to the custom-vehicle-builder feature). [capterra.com/p/183189/Cargo-Planner/reviews](https://www.capterra.com/p/183189/Cargo-Planner/reviews/)
- **Brief note — mixed/axle**: dedicated axle-weight/legal-limits documentation exists (axle sets configurable per custom vehicle) and a **Set Builder** supports road-train/multi-vehicle compositions — noted briefly, not expanded per narrowed scope. [cargo-planner.com/docs/equipment/axles-and-legal-limits](https://cargo-planner.com/docs/equipment/axles-and-legal-limits); [cargo-planner.com/docs/equipment/set-builder](https://cargo-planner.com/docs/equipment/set-builder)

---

## 6. Quick Pallet Maker (Koona Software)

**Inner pack — folding carton, fixed or designed:**
- QPM's "Start from Primary Package" window has a named **Construction menu** with folding-carton-relevant types: **RSC (Regular Slotted Container), Tray, Stretch-Wrap, Rectangular, Packout (Shoebox), Display Tray, Display Tray 2**, plus a corrugated-carton selection submenu. [koona.com/en/qpm/help/windows/docwindow0.html](https://koona.com/en/qpm/help/windows/docwindow0.html)
- **Sizing modes — both present, matching owner's fixed/designed split**: **"Design boxes from PP dimensions"** (= *designed*: box/tray sized to exactly fit a predetermined quantity of primary packages) vs. fitting primary packages into an **already-fixed case/tray size from QPM's reusable stock list** (= *fixed*). [koona.com/en/qpm/features](https://koona.com/en/qpm/features)
- UNVERIFIED: whether QPM frames this as a distinct "inner carton" *level* separate from the outer-case step, the way TOPS names "Intermediate Pack" as its own pipeline stage — QPM's construction types (Tray, Display Tray) read more like box-*style* choices within a single step than a separate pipeline level.

**Vehicle loading:** QPM's "Container Fill Window" fills a container directly with mixed objects without pre-calculating pallets, but **no payload or door-opening check, and no vehicle library/custom-vehicle builder**, was found documented for QPM. This appears to be a volume-fit-only tool with no vehicle-dynamics features — UNVERIFIED but likely a real gap, consistent with QPM's overall lighter-weight/desktop positioning.

---

## 7. Goodloading

**Inner pack:** No folding-carton/inner-pack design workflow found on goodloading.com — pure load-planning app (pallets/boxes/crates into vehicles). Not relevant to this feature.

**Vehicle loading — library, custom vehicle, payload/door checks (confirmed directly on vendor site):**
- **Vehicle library & custom vehicle**: "Add a Vehicle" — pick from pre-added vehicles, or **"Create your own"**: name, length, width, height, quantity, loading direction. [goodloading.com/en/manual/adding-a-vehicle](https://www.goodloading.com/en/manual/adding-a-vehicle/adding-a-vehicle/)
- **Payload check**: capacity is a field set when creating a vehicle; the app **"suggests changing the type of vehicle to a larger one when the selected load parameters exceed e.g. load capacity standards."** [goodloading.com/en/maritime-transport](https://www.goodloading.com/en/maritime-transport/)
- **Door-opening check**: named as a vehicle attribute, but explicitly **gated to the PRO tier** — Freemium users cannot "add advanced elements to containers (such as center of gravity, cooling unit, **or door size**)." [goodloading.com/en/faq](https://www.goodloading.com/en/faq/)
- **Identical/single-high loading**: supported as the default simple case; stacking (when enabled) can be capped at a **layer count**, which for a pure single-high use case would simply be set to 1. [goodloading.com/en/faq]
- **Outputs**: share as a link or **PDF with visible loading animation and sequence**; printed plan can be handed directly to warehouse staff. [goodloading.com/en/](https://www.goodloading.com/en/)
- **Pricing**: Freemium tier exists; PRO tier price UNVERIFIED (no public number found).
- **Brief note — mixed/axle/double-stack**: Goodloading has fairly deep, named axle-load and stacking-limit features (dedicated "Axle loads" config screen, 2–3 axle support, double-trailer mode) — noted briefly per narrowed scope, already detailed if needed in a future pass.

---

## 8. packVol

**Inner pack:** No folding-carton/inner-pack design feature found — confirmed again, consistent with prior scans.

**Vehicle loading:** Editions (STANDARD, LITE, DYNLOAD, black-box DLL) differ by container count and rule depth; **DYNLOAD** is the multi-step palletized-load edition (boxes→pallets→containers) — closest match to "pallets into vehicles," but **no payload or door-opening check documentation found** on packvol.com in this pass. UNVERIFIED gap; packVol remains the weakest-documented vendor in this scan for both features.

---

## 9. SpaceWise — not a competitor (confirmed, not relevant)

The only live "SpaceWise" found is a UK **refrigerated-container rental company** (spacewise.co.uk) — not load-planning software. No SpaceWise loading SaaS product exists under this name. Flagging so this name isn't chased further.

## 10. Pacdora — reconfirmed not relevant
Already ruled out (box/dieline structural design tool, not a pallet/vehicle optimizer). No new info needed.

---

## Table-Stakes vs. Differentiators

### (A) Inner Packs — Folding Carton, Fixed or Designed

**Table stakes:**
1. **Both sizing modes present and separately selectable up front**: a *fixed* mode (pick a stock/standard folding carton) and a *designed* mode (software sizes a new carton to the product/bundle). Esko Cape Pack (New Case/Stock Case), Logen CubeDesigner ("new, fixed & database"), and Quick Pallet Maker ("design boxes from PP dims" vs. fixed stock list) all independently converge on this exact two-mode pattern — a tool offering only one mode would be behind three incumbents at once.
2. **The inner pack is a visually distinct pipeline stage**, not a buried setting — TOPS Pro's explicit color-coded "Intermediate Pack" stage is the clearest precedent; Cape Pack frames it as a selectable Workflow Type at the start of the analysis. Users should always know whether they're editing the inner-pack level or the outer-case level.
3. **Named carton/construction style choices** (at minimum: a standard RSC-style carton, a tray, and a wrap-style option) rather than one generic "box" — QPM names 6+ distinct types at this level; fewer than ~3 reads as under-built.

**Differentiators (real gaps across the scanned field):**
1. **Nobody shows a joint-ranked sweep across inner-carton AND outer-case sizes together.** Every vendor treats these as two sequential, separately-run steps (set the inner carton, then separately size the case around it) — a single pass that varies both and ranks combined results (by cube efficiency or cost) would be new relative to every incumbent found.
2. **Transparent, line-item pricing for the inner-pack step.** No vendor prices "folding carton design" as its own visible feature/tier the way CubeMaster prices "Palletizing in Vehicle" as a distinct tier line — an opportunity to make the fixed-vs-designed choice itself a clear, named (and if useful, separately gateable) capability rather than hidden inside a bundle.

### (B) Pallets into Vehicles — Single-High, Identical Loads

**Table stakes:**
1. **A real vehicle library with internal dims AND door-opening dims AND payload, each explicitly stored** — CubeMaster (Sea Containers Database stores door-opening dims), Cargo-Planner (99 units, each with real door openings + payloads), EasyCargo (named vehicle catalog with payload/safe-load checks), and Goodloading (vehicle picker + payload-exceeded warning) all clear this bar for payload; door-opening is the rarer, more differentiating field — only CubeMaster and Cargo-Planner confirm it as an explicit, named stored attribute; EasyCargo and TOPS/MaxLoad do not name it separately (bounded only implicitly via internal dimensions); Goodloading names it but paywalls it to PRO.
2. **A genuine custom-vehicle builder** (not just three text fields for L/W/H) — Cargo-Planner's wall/door/axle/contour builder and Goodloading's "create your own" + axle-position slider are the credible bar; a tool offering only a flat dimension-entry form for custom vehicles would read as less capable.
3. **Payload-exceeded warning shown instantly, inline** — EasyCargo's red-highlighted overweight state and Goodloading's "suggests a larger vehicle" prompt are the pattern; a payload check that only shows up in a final report (not during entry) is behind this bar.
4. **Shareable/printable output** (PDF or link) that a warehouse worker can act on without opening the software — universal across every vendor in this scan (CubeMaster, Cargo-Planner, EasyCargo, Goodloading all have this).

**Differentiators (clear gaps, one directly evidenced by real complaints):**
1. **Door-opening check as a default, visible, non-gated feature** — Goodloading is the only vendor found to explicitly paywall door-size checking behind a PRO tier; making this free/default for a first-class "does this pallet clear the door" check (not bundled with axle/CoG complexity most identical-pallet, single-high customers don't need) is a clean, evidenced wedge — it directly targets exactly the segment the owner has scoped (payload + door check, nothing more).
2. **A smooth manual drag/rearrange for pallet placement inside the vehicle outline.** This is the single most concretely evidenced complaint in the whole scan: three separate Cargo-Planner reviewers (on an otherwise 4.8/5-rated product) independently called out difficulty moving/rearranging items in the 3D view. For a single-high, identical-pallet use case — the simplest possible loading scenario — a competitor that makes dragging pallets into a vehicle outline genuinely frictionless (snap-to-slot, instant payload-remaining feedback) would beat the best-reviewed vendor in the space on its own weakest point.
3. **Fast, self-serve custom-vehicle creation with instant payload/door validation**, not a slow vendor-mediated request. Cargo-Planner's own reviewer complained about **slow turnaround requesting a new trailer type** from the vendor — even though Cargo-Planner has a self-serve builder, the complaint suggests users don't always trust or find it. A guided "add your trailer" flow that validates door-opening and payload live as you type (vs. submitting a request and waiting) is a believable, narrowly-scoped differentiator matching exactly what this feature needs.

---

## 3 UX Patterns Worth Adopting (in our own words)

1. **Present the inner-pack step as an explicit "fixed or designed?" fork, right where the user enters the pipeline stage** — not a dropdown setting buried later. Esko's New Case/Stock Case split and QPM's "design from PP dims" vs. "fit into a stock case" both make this the very first decision at that stage. We should do the same: ask "pick an existing folding carton" or "size a new one to this product" as the first question when the user reaches the inner-pack step, with the pipeline stepper (product → inner carton → case → pallet) always visible so the user never loses track of which level they're editing.
2. **Make payload and door-opening checks feel instant and visible, not a final-report surprise.** EasyCargo's red-highlighted overweight state and Goodloading's "this won't fit, try a bigger vehicle" prompt both show the check firing the moment data is entered, inline in the view — not buried in a PDF generated after the fact. For the owner's exact scope (single-high identical pallets, payload + door checks only), this is the single highest-leverage, lowest-complexity UX win: show "X pallets fit, Y remaining payload, door clearance OK/not OK" live as pallet count or vehicle choice changes.
3. **Give the custom-vehicle builder the same instant feedback loop as the main load view, and don't gate door/payload fields behind a paid tier.** Cargo-Planner's reviewer complaint about slow vendor-mediated trailer requests, and Goodloading's explicit paywalling of door-size behind PRO, both point to the same lesson: self-serve custom-vehicle creation needs to be fast, confidence-inspiring, and free for the basics (payload, door opening) that this scoped feature actually needs — reserve paid gating (if any) for genuinely advanced attributes (axle configs, CoG, multi-vehicle compositions), not for the core payload/door checks that are the whole point of this feature.

---

## Research Gaps / Not Verified in This Pass
- Cape Truckfill: no door-opening or payload-check feature name confirmed directly on esko.com — only load-sequence/stacking-matrix evidence found; needs a deeper Truckfill user-guide read.
- TOPS Pro: whether the Intermediate Pack stage offers an explicit fixed-vs-designed choice (vs. CubeDesigner, a different vendor, which does) — UNVERIFIED.
- TOPS/MaxLoad Pro: no named "door-opening check" feature found (bounded only implicitly via internal vehicle dimensions).
- EasyCargo3D: no named door-opening check found; pricing conflicting between two sources ($5.90 one-time ticket vs. ~$79/mo subscription) — not reconciled.
- Cargo-Planner: whether there's a dedicated "single-high only" toggle for identical-pallet loads, vs. simply omitting stacking rules — UNVERIFIED.
- Quick Pallet Maker: no payload or door-opening check, and no vehicle library/custom-vehicle builder, found documented at all — likely a real gap but not exhaustively confirmed (full QPM manual not read in this pass).
- packVol: no payload or door-opening check documentation found on packvol.com — weakest-documented vendor in this scan for vehicle loading.
- CubeMaster Online: no genuine third-party review (G2/Capterra) found — search results polluted by unrelated same-named products (a mobile game, a scam-warning site).
- Goodloading PRO pricing: tier structure confirmed, no public price number found.
- SpaceWise: confirmed NOT a load-planning competitor (UK reefer-container rental company) — do not chase this name further.
