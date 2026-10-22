# Phase 2 — Public Engineering Knowledge: Corrugated Shipcase Design
Research date: 2026-10-22. Sources: public web only (web_search/web_extract). All figures cited;
items without a citable public source are marked **UNVERIFIED**. Some commercial/SEO sites returned
suspiciously specific or internally-inconsistent numbers (e.g. references to "2026 Revision" TAPPI
standards, future-dated regulations) — these are flagged **LOW-CONFIDENCE (SEO content, cross-check
only)** and are not used for the recommended defaults.

---

## 1. Box styles — FEFCO codes and US equivalents

FEFCO/ESBO "International Fibreboard Case Code" uses a 4-digit code: first 2 digits = family
(02 = slotted, 03 = telescope, 04 = folders/trays, 05 = slide, 06 = rigid/Bliss, 07 = ready-glued,
09 = interior fitments). Code says nothing about dimensions, board grade, or print — those are
separate specs. Source: IOPP/Fibre Box Association "Box Styles Basics" (2014) —
https://www.iopp.org/files/fibrebox_association_box-styles_basics.pdf

| FEFCO | US name | Construction | Notes |
|---|---|---|---|
| 0200 | HSC (Half Slotted Container) | RSC with only one set of flaps (bottom); open top | Used as tray, or with separate telescoping lid |
| 0201 | RSC (Regular Slotted Container) | All 4 flaps equal length = half container width; outer flaps meet at center, don't overlap | **The dominant style — "most common box style" per FBA; ~80%+ of corrugated boxes globally per secondary sources.** Minimal manufacturing waste. |
| 0202 | OSC (Overlap Slotted Container) | Outer flaps partially overlap | Between RSC and FOL in board use |
| 0203 | FOL (Full Overlap Slotted Container) | Outer flaps run full container width, fully overlap | Double-thickness top/bottom; +10–20% board cost vs RSC (secondary-source estimate, UNVERIFIED precise %); used for heavy/face-loaded/moisture-exposed goods |
| 0204 | CSSC (Center Special Slotted Container) | Inner AND outer flaps cut to different lengths so both pairs meet at center | Flat, well-supported inside bottom; board use between RSC and FOL |
| 0300/0301 | Telescope box (full / design-style lid) | Two separate scored/slotted blanks (trays) that telescope together | Industry carrier classifications: "Telescope Box" if cover extends ≥2/3 depth, else "Box with Cover" |
| 0406 | Wrap-around blank | Single blank folds tightly around a rigid product on automatic equipment; joint formed at final closure, not pre-glued | Essentially an RSC on its side with unbroken top/bottom — key style for CPG case-packing lines |
| 0410 | Five-Panel Folder (FPF) | One piece, 5th panel fully covers a side panel | For long, slender articles; strength/protection at the ends |
| 0427 | Roll End Tray with Locking Cover (die-cut mailer/tray) | Single die-cut piece, unbroken bottom, multi-layer end panels, locking cover, no manufacturer's joint | Standard "wrap-around case" / e-commerce mailer; dominant for automated bottle/can/multipack lines |
| 06xx | Bliss box | 3 pieces: 2 identical end panels + 1 body folded to form sides/bottom/top; 6+ joints sealed at user's plant | "Rigid-type" in FEFCO; "Conventional Slotted" or "Recessed End" in carrier classifications |
| 0711 | Pre-glued Auto-Bottom with RSC top flaps | Pre-glued base, pops up; top is usually RSC-style flaps | Common for high-speed case erectors |
| 09xx | Partitions/interior fitments | Slotted interlocking dividers, pads, liners | Primarily glassware/fragile items |

Source for the full table and derivative styles (0200–0206 etc.): IOPP/FBA PDF above; cross-checked
against FEFCO code family descriptions reported by https://corrugatednews.com/blog/fefco-box-codes-explained
and https://packrift.com/pages/corrugated-box-styles-rsc-hsc-fol (secondary/commercial sources — used
only for corroboration, not as primary citation since they are SEO content).

**Most common for CPG shipcases:** RSC (0201) is the default/cheapest/highest-volume style (FBA).
FOL (0203) for heavy or moisture-exposed goods. Wrap-around (0406/0427-style) and die-cut trays
dominate high-speed automated beverage/food case-packing lines. Bliss boxes for very heavy/large
items needing column strength.

---

## 2. Board grades — flute types and caliper

Authoritative flute-height table (equipment-industry reference, UK), consistent with classic
packaging-engineering figures:

| Flute | Flutes per metre (approx.) | Flute height (mm) | Typical draw/take-up factor |
|---|---|---|---|
| A | 105–125 | 4.5–4.7 | 1.55 ± 5% |
| B | 150–185 | 2.1–2.9 | 1.33 ± 5% |
| C | 120–145 | 3.5–3.7 | 1.44 ± 5% |
| E | 290–320 | 1.1–1.2 | 1.27 ± 5% |

Source: pkgsolutions.co.uk corrugated flute reference —
http://pkgsolutions.co.uk/kb/Corrugated_Flutes.php (also gives the **design-allowance rounded
values** actually used by box engineers, which differ slightly from raw flute height because they
include liner/medium thickness):

| Flute (for design allowance) | mm | inch |
|---|---|---|
| A | 6 | 1/4 |
| B | 3 | 1/8 |
| C | 5 | 3/16 |
| E | 2 | 1/16 |
| F | 1 | 3/64 |
| EB | 5 | 3/16 |
| BC | 8 | 5/16 |
| CA | 11 | 7/16 |
| AB | 9 | 3/8 |

Single-wall board **caliper** (overall thickness incl. liners), convergent across multiple
commercial sources (president container group, flute-chart sites — treated as corroborating,
not primary):
- A flute: ~4.5–4.8 mm (thickest common single-wall)
- C flute: ~3.5–4.0 mm (**industry-default shipping flute**)
- B flute: ~2.5–3.0 mm (flat-crush resistant, used for die-cut/retail/cans)
- E flute: ~1.1–1.6 mm (fine, retail/printed cartons)
- F flute: ~0.75–1.0 mm (micro-flute, premium small cartons)
- Double-wall BC: ~6.5–7.5 mm; EB: ~4.0–5.0 mm
- Triple-wall (e.g. BC+A combos): ~10–15 mm

(Caliper ranges corroborated by: https://presidentcontainergroup.com/caliper,
https://packrift.com/pages/corrugated-flute-types-chart — commercial reference sites, consistent
with the pkgsolutions.co.uk industry figures above.)

**ECT (Edge Crush Test) — reference only, stacking strength is a later phase:**
US "ECT-nn" nominal single-wall grades per UPS's published Box Strength Guidelines (official carrier
document) map gross-weight and box-size limits to minimum ECT:

| Nominal ECT (lb/in) | Max box weight (lb) | Max L+W+D (in) | Min burst (psi) |
|---|---|---|---|
| 32 (single wall) | 65 | 95 | 200 |
| 40 (single wall) | 80 | 105 | 250 |
| 44 (double wall) | 80 | 95 | 275 |
| 48 (double wall) | 100 | 105 | 275 |
| 51 (double wall) | 120 | 110 | 350 |
| 61 (double wall) | 100 | 105 | 350 |
| 71 (double wall) | 120 | 110 | 400 |
| 82 (double wall) | 140 | 115 | 500 |

Source (official, primary): UPS Guidelines for Packaging and Shipping PDF —
https://www.organsupply.com/assets/Help-Center-Instructions/UPS-Shipping-Guidelines.pdf (UPS
Package Design and Test Lab tables; reproduced from ups.com). McKee formula for box compression
strength (BCT) from ECT — cited by TOPS Software itself:
BCT = (FC) × (ECT) × (BP)^0.4924 × (Caliper)^0.5076 — source:
https://topseng.com/Documents/Tech/TOPS/TOPS%20-%20Stacking%20Strength.pdf (TOPS Pro's own
documentation — directly relevant as a competitor reference). Simplified form seen elsewhere:
BCT ≈ 5.87 × ECT × √(caliper × perimeter) — this simplified constant and exact exponents vary by
source; **treat the TOPS PDF exponent form as the more authoritative since it is the competitor's
own documented method**, note for Phase 3+ (stacking strength), not needed for Phase 2.

**LOW-CONFIDENCE (SEO content, cross-check only):** tadapack.com pages citing a "TAPPI T810 2026
Revision" and "EU PPWR Regulation 2026/1991" — these reference numbers/dates look internally
inconsistent (citing a future-dated standard revision) and were not used for any figure above.

---

## 3. Inside vs outside vs manufacturing dimensions

**Core principle (converging across all primary sources):** Outside dimensions = Inside dimensions
+ 2 × board thickness (caliper), applied per axis, for the two axes defined by panel walls. The
third axis (RSC height/depth) gets a different, larger allowance because flaps and scores "eat into"
the inside space when folded.

### FCBM (Federation of Corrugated Box Manufacturers of India) formula — most explicit public formula found
Source: FCBM Technical Information Booklet 46:12, "Scoring Allowances and Blank Size" (2012) —
https://fcbm.org/wp-content/uploads/2025/06/186-FCBM-46-12.pdf

- When a board (thickness T) is scored/creased along two parallel lines: the facing-panel-to-facing-panel
  distance (after folding to 90°) is less than the score-to-score distance by an amount = T (board
  thickness). The cut-edge-to-center-panel-surface distance is less by T/2.
- **Outside dimension (OD) = Inside dimension (ID) + 2×T** for each axis (per their Fig. 2).
- **Manufacturer's joint overlap requirement:** single-wall (3-ply) ≥ 32 mm material overlap; double-wall
  (5-ply) ≥ 38 mm; triple-wall (7-ply) ≥ 51 mm. Joint blank-width = required overlap + ½×T.
- **Box style 0201 (RSC) recommended scoring allowances** (mm added to score-to-score board size, by
  flute, for the width-direction board: W/2 + H + W/2 + trim):

  | Flute | W/2 add | H add | W/2 add (2nd) | Trim | Total width allowance |
  |---|---|---|---|---|---|
  | B | 3 | 8 | 3 | 10 | 24 |
  | C | 4 | 10 | 4 | 10 | 28 |
  | A | 5 | 13 | 5 | 10 | 33 |
  | BB (double) | 5 | 16 | 5 | 15 | 41 |
  | BC (double) | 6 | 17 | 6 | 15 | 44 |
  | BA (double) | 8 | 19 | 8 | 15 | 50 |

  And for the length-direction board (L1+W1+L2+W2+trim, where L1/L2 are flap panels, W1/W2 are
  side-flap contributions):

  | Flute | SF/GF (joint) | L1+ | W1+ | L2+ | W2+ | Trim | Total length allowance |
  |---|---|---|---|---|---|---|---|
  | B | 34 | 3 | 3 | 4.5 | 1.5 | 10 | 56 |
  | C | 35 | 4 | 4 | 6 | 2 | 10 | 61 |
  | A | 36 | 5 | 5 | 7.5 | 2.5 | 10 | 66 |
  | BB | 41 | 6 | 6 | 9 | 3 | 16 | 81 |
  | BC | 42 | 7 | 7 | 10.5 | 3.5 | 16 | 86 |
  | BA | 44 | 8 | 8 | 12 | 4 | 16 | 92 |

  **Caveat stated explicitly by the source itself:** "Much effort has been taken to ensure that
  scoring allowances will provide proper inside dimensions... However due to higher paper GSM, board
  caliper variation, loss of caliper in converting the board, it may be necessary to adjust some
  allowances." I.e. these are starting points, not exact physics — **note this disagreement/caveat
  for the product model: allowances are empirical per-plant conventions, not a single universal formula.**

### Fibre Box Association / PMMI official terminology (US primary source)
Source: PMMI/FBA Technical Report B155-TR2.1-2018, "Tolerances for Regular Slotted Containers (RSCs)" —
https://www.fibrebox.org/assets/2025/07/B155_TR2-1_RSC_Containers_2018_Edition.pdf
- **Length** = larger dimension of the open face as erected for loading; **Width** = smaller
  dimension of open face; **Depth** = perpendicular to length & width.
- **Panel dimensions** on the flat blank are measured score-to-score (or score-to-edge for flaps);
  these panel dimensions are *larger* than the inside dimensions of the set-up container "because
  the thickness of the board requires score lines whose dimensions are lost in the corners of the
  container when it is erected" — this lost dimension is the **scoring allowance**.
- Score-allowance width is flute/basis-weight/scoring-pattern dependent, "ranging from about
  one-tenth to several tenths of an inch" (i.e. roughly 2.5–10+ mm) — FBA does not give one universal
  number; it is design/plant specific.
- Official **tolerances** (not the base allowance, but acceptable variance): manufacturer's-joint
  gap must be 1/8"–1/2" (3–12.7 mm); flap gap (where outer flaps meet) should not exceed 1/4"
  (6.4 mm) and flaps should not overlap; panel dimension variance ±1/16" (1.5 mm); overall flat-sheet
  dimension variance ±1/8" (3 mm).

### Clonick.com RSC blank-sizing calculator (secondary/commercial, corroborates the general shape of the formula)
Source: https://www.clonick.com/calculators/corrugated-box-sizing/
- Blank length = 2×(L+W) + manufacturer's joint (~1.5 in / ~38 mm)
- Blank width = W + D (i.e. side panel height = depth, plus the two flaps meeting at center add to
  blank width, consistent with FCBM's flap-eating-space logic)
- Board-thickness allowance added to interior dims to get true "inside clearance": single-wall ≈
  3/16 in (4.8 mm), double-wall ≈ 5/16 in (7.9 mm), triple-wall ≈ 1/2 in (12.7 mm) — **this is in the
  same range as 2×T from the FCBM principle (T ≈ 2.4–6 mm single-wall), consistent but not identical
  in magnitude; flagged as approximate/secondary.**

### ASTM D2658 (official test-method standard, confirms terminology only — full formula is paywalled)
https://www.astm.org/d2658-18r23.html — "Standard Test Method for Determining Dimensions of
Fiberboard Boxes": formally defines "exterior dimensions" as outermost surfaces, "depth" as
innermost-surface-to-innermost-surface distance perpendicular to L&W; confirms interior dimensions
are "the size values most often cited in box design" (per TAPPI T827) while exterior dims matter for
pallet/trailer optimization. Full numeric content is in the paywalled ASTM standard — **not accessed,
flagged UNVERIFIED for exact numeric allowances** beyond what FCBM/FBA/clonick give above.

### Where sources disagree / open items for the product model
1. **Exact per-axis allowance differs by source:** FCBM gives explicit per-flute, per-style (0201)
   mm tables (preferred — most rigorous public formula found) with built-in caveat about GSM/caliper
   variance. Clonick gives simpler flat per-wall-count inch allowances (~3/16–1/2 in), which are
   rougher. **Recommend implementing the FCBM-style per-flute, per-style allowance table as the
   default engine, with a user-overridable per-plant calibration factor**, since FCBM itself says
   plants adjust it.
2. Neither FCBM nor FBA state a single universal "outside = inside + 2×caliper" for the depth/height
   axis of an RSC — the FCBM table shows the H allowance is **larger than just 2×T** (e.g. C flute:
   H-add = 10mm vs the W/2 adds of 4mm each) because flap length is built into the panel dimension.
   This matches the task brief's note that "height adds more because of flaps/scores" — confirmed.
3. No FEFCO-published numeric scoring-allowance table was found directly from fefco.org in this
   session (time-boxed); the FCBM and FBA documents above substitute as the best available public
   formulas. **Mark "official FEFCO numeric allowance table" as UNVERIFIED / not found.**

---

## 4. Primary packages — arrangement in cases

### Rectangular primary packages (cartons/boxes)
Aligned grid arrangement is standard; cube utilization target commonly cited as 85–95%
(secondary/commercial source, packcalc.com — UNVERIFIED precision, but directionally reasonable and
consistent with general packaging-engineering practice). Carton orientation testing (3 axes × 2
rotations = up to 6 orientations per item) to find max count per case is a standard packing-algorithm
approach (same source).

### Cylindrical primary packages (bottles/cans/jars)
**Square/grid packing** vs **staggered/hexagonal packing**:
- Square (grid) packing density = π/4 ≈ 78.5%.
- Hexagonal (staggered) packing density = π/√12 ≈ 90.7% (proven by Lagrange, 1773) — this is the
  theoretical maximum density for circles in an infinite plane.
  Source: https://www.dphe.de/en/densest-packing-of-cylindrical-containers-on-flat-surfaces/ (DOHM,
  pharma-industry technical page) and corroborated by
  http://datagenetics.com/blog/june32014/index.html.
- **Row offset formula:** offset between rows = radius × √3 (derived from the equilateral triangle
  formed by 3 mutually-touching circle centers). Source: DOHM page above, geometric derivation shown.
- **Staggered-pack pitch formula (industry reference, pkgsolutions.co.uk):** for N columns of
  diameter D cylinders touching along one direction: pitch P = D × cos(30°) = D × 0.866025;
  pack length L = D + (N−1) × P. For staggering in both directions, a parallel formula computes
  reduced width via Q = √(D² − P1²). Source: http://www.pkgsolutions.co.uk/boxcomp/stagger.html.
- **Edge effects matter in practice:** hexagonal packing loses some of its theoretical advantage at
  small N because each alternating row must "miss" part of a circle at the box edge — for small case
  counts the two methods can come out nearly equal in bounding-box area. Source: datagenetics.com
  (above) and had2know.org hex-packing-in-rectangle calculator —
  https://www.had2know.org/academics/hexagonal-circle-packing-calculator.html (gives explicit
  perimeter/area formulas for k rows of n circles, alternating or equal-length rows).
- **Commercial palletization-software precedent (directly relevant competitor behavior):**
  PalletManager-type systems distinguish "grid" vs "nested" (labeled X/Y/Z codes) cylinder packing;
  when nested, inter-primary gaps are forced to zero (any real clearance/sleeve is handled by
  inflating the modeled cylinder diameter instead); nested patterns are only reported if they match
  or beat the grid-pattern count; layer-count constraints only cleanly apply when the cylinder axis
  is vertical. Source: http://www.packyourcontainer.com/manuals/pallet/sect10.htm (official manual
  for a pallet/case-packing optimizer — close functional analog to this project).

### Partitions / dividers
- Cell dividers are slotted interlocking strips (corrugated board, typically 3-ply B or E flute, or
  400–600 gsm chipboard) forming a grid; standard cell counts of 6/12/24 (also 4/8/15/20) match common
  carton footprints. Source (secondary/commercial, cross-checked against the generic engineering
  logic and internally consistent — moderate confidence): balajiinternationals.in packaging glossary
  entry on partitions.
- **Thickness added to internal box dimensions:** each interlocking divider strip's board thickness
  must be added across the grid — e.g. "a 4-column grid on 3 mm B-flute adds 9 mm to the length" (3
  internal strips × 3 mm). This is the generalizable rule: for an n×m cell grid, add (n−1)×t to one
  internal axis and (m−1)×t to the other, where t = divider board thickness.
- **Cell clearance rule of thumb:** product footprint + 2–4 mm clearance per side, so "a 65 mm
  diameter bottle gets a ~70 mm cell." **UNVERIFIED precise universal number** — same
  secondary-commercial source; directionally consistent with general packaging practice but not an
  industry standard body citation.
- **Divider height rule of thumb:** divider strip height = product height − 5–10 mm, so the case lid
  closes onto the product, not the divider. Same source, same confidence caveat.
- Divider material and nominal thicknesses in practice (from a divider-configurator tool, moderate
  confidence as a vendor spec sheet rather than a standards body): 0.5 mm, 0.76 mm, 1.0 mm, 1.5 mm,
  2.3 mm, 3.2 mm, 4.8 mm (4 mm flute), 5.6 mm, 6.4 mm (6 mm flute), 8 mm flute, 10 mm flute options.
  Source: https://www.kivacontainer.com/divider-builder/ (vendor configurator — real commercial
  product thicknesses, useful as realistic input range for the model, not a standards citation).

### General clearance / nesting tolerance
No standards-body (FBA/FEFCO/TAPPI/ASTM) numeric "product clearance tolerance" table was located in
this session. The 2–4 mm per-side clearance figure above is the best public figure found but is
**UNVERIFIED against a primary standards source** — recommend treating as a configurable default
(e.g. 2–3 mm) rather than a hard-coded standard.

---

## 5. CPG case-count conventions, arrangement, constraints, weight limits

### Pack-count / arrangement conventions
- Beverage industry case-format notation: **[packs per case] × [units per pack]**, e.g. 6×4 = six
  4-packs = 24 total units; 4×6 = four 6-packs = 24 total; 2×12 = two 12-packs = 24 total. Same total
  count, different retail/shelf breakdown. Common CPG/beverage formats: 6×4, 4×6, 2×12, 2×9 (emerging
  lighter format), 4×4, 4×3, 6×6 (=36), 12×1, 24×1 (singles). Source (secondary/commercial but
  directionally well-established industry convention — moderate confidence):
  https://alculator.io/learn/case-formats
- Typical primary-arrangement footprints repeatedly cited: **3×2×1** (6-pack, 1 layer), **3×2×2**
  (12-pack, 2 layers) or **4×3×1** (12-pack, 1 layer), **4×3×2** (24-pack, 2 layers). These exact
  layer/row numbers are **UNVERIFIED against a standards body** — they come from illustrative
  worked examples in packaging-calculator blog content (packcalc.com), but match the task brief's
  own expectation of "4×3×1, 6×4×1" style conventions, so are retained as reasonable defaults to
  encode, clearly marked as convention/heuristic rather than regulation.
- "Case pack" / "inner pack" / "master carton" terminology: each saleable unit = "each"; a sealed
  bundle inside the outer carton = "inner pack"; the outer corrugated box = "master carton"; total
  units in the master carton = "case pack" (e.g. "case pack 24, inner pack 6" on a PO, meaning
  wholesale ordering increments). Source (secondary/commercial, standard trade terminology, moderate
  confidence): https://atomixlogistics.com/blog/case-pack-inner-pack-master-carton-3pl

### Orientation / loading constraints (general packaging-engineering knowledge, not a single cited standard)
- "Position items/bottles containing liquids upright" is explicit **official carrier guidance**
  (not just a convention) — FedEx General Packaging Guidelines: "Position bottles that contain
  liquids upright. Use an inner seal and perforated breakaway cap." Source (official, primary):
  https://www.fedex.com/content/dam/fedex/us-united-states/services/GrlPkgGuidelines_fxcom.pdf
- "Labels facing out" / fixed-orientation packing and other CPG merchandising constraints (shelf-ready
  packaging, retail-ready packaging norms) were not found backed by a standards-body citation in this
  session — **UNVERIFIED**, should be modeled as a user/brand-specified constraint rather than a
  hard-coded physical rule.

### Ergonomic case-weight limits (NIOSH)
Source (official, primary): CDC/NIOSH "Applications Manual for the Revised NIOSH Lifting Equation" —
https://www.cdc.gov/niosh/media/pdfs/2026/06/94-110_2021-revision.pdf (and mirrored at
https://stacks.cdc.gov/view/cdc/110725/cdc_110725_DS1.pdf); also CDC "Ergonomic Guidelines for Manual
Material Handling" (2007-131) — https://cdc.gov/niosh/docs/2007-131/pdfs/2007-131.pdf; and CCOHS
summary — https://www.ccohs.ca/oshanswers/ergonomics/niosh/assessing.html
- **Load Constant (LC) = 23 kg (≈51 lb)** — "a load that, under ideal conditions, is safe for 75% of
  females and 90% of males" to lift — this is the single fixed starting constant in the Revised NIOSH
  Lifting Equation, from which the actual Recommended Weight Limit (RWL) is derived by multiplying
  by six reduction factors (Horizontal, Vertical, Distance, Frequency, Asymmetric, Coupling
  multipliers), each ≤ 1.0. RWL = LC × HM × VM × DM × FM × AM × CM.
- Practically-cited rule of thumb in the companion CDC ergonomics guide: "Does the load handled
  exceed 50 lb.?" is used as a screening trigger question for needing further ergonomic evaluation —
  i.e. **~50 lb / ~23 kg is the commonly used "ideal conditions, two-handed lift" ceiling** rather
  than a hard legal OSHA limit. Explicitly **not a Cal/OSHA regulatory requirement** (per the CDC
  document itself) — treat as a design guideline/warning threshold, not a hard constraint, in the
  model (should be configurable and should default to flagging, not rejecting, case designs over
  ~23 kg gross weight).

### Maximum case / shipping dimensions (carrier limits — official, primary sources)
These are parcel-carrier limits, relevant as a default upper bound the optimizer should warn against
(or treat as a configurable export-lane constraint) even though they describe the shipped unit, not
the case itself in all contexts:

| Carrier/service | Max weight | Max single dimension | Max length+girth (or L+W+D) |
|---|---|---|---|
| UPS (ground/small package) | 150 lb | 108 in | 165 in combined length+girth |
| FedEx Ground / Home Delivery | 150 lb (70 lb Home Delivery) | 108 in | 165 in length+girth |
| FedEx Express US | 150 lb | 119 in | 165 in length+girth |
| FedEx Express International | 150 lb | 108 in | 130 in length+girth |
| USPS Priority Domestic | 70 lb | — | 108 in combined L+girth |
| USPS Ground Advantage | 70 lb | — | 130 in combined L+girth |

Sources (official, primary): UPS — https://www.ups.com/us/en/support/shipping-support/shipping-dimensions-weight ;
FedEx — https://www.fedex.com/content/dam/fedex/us-united-states/services/HowToPack_fxcom.pdf and
https://www.fedex.com/content/dam/fedex/us-united-states/services/GrlPkgGuidelines_fxcom.pdf ;
aggregated comparison (secondary, cross-check only) — https://docs.xpsship.com/en/general/general/shipment-size-and-weight-restrictions~7422042807641113263

UPS's own **box-strength-vs-weight guideline table** (official, see Section 2 above) is the more
directly relevant "max case weight for a given board grade" constraint for this product's domain —
it ties gross box weight directly to minimum ECT/flute combination and L+W+D sum, which is exactly
the kind of rule the optimizer should encode as a validation check for case-style sweeps.

---

## Summary of what remains UNVERIFIED / needs more digging if time allows
1. Official FEFCO-published numeric scoring-allowance table (only found India/FCBM and US/FBA
   terminology + the FCBM numeric table as substitutes).
2. A standards-body (not vendor-blog) numeric value for bottle/cylinder cell clearance (2–4 mm figure
   is vendor/blog-sourced only).
3. "Labels facing out" and similar CPG merchandising orientation rules — not found tied to any
   published standard; likely brand/retailer-specific (e.g. GS1/retail-ready-packaging guidelines)
   and worth a follow-up search specifically on GS1 Retail-Ready Packaging standards if pursued further.
4. Precise universal RSC blank formula reconciling FCBM's per-flute table vs. the simpler
   "ID + 2×T" rule — FCBM's own caveat confirms real-world allowances are plant-calibrated, not a
   single closed-form equation; the product should expose this as a tunable parameter table, not a
   hardcoded formula.
