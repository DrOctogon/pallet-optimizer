# Lane 2: Public-Domain Engineering Data — Inner Cartons & Vehicle Loading

**Scope (per owner decision, 2026-10-22):** inner packs = **folding carton (paperboard) only**
(corrugated inners, shrink-film bundles, trays/sleeves dropped from scope). Vehicles hold
**identical pallet loads only** (no mixed-load optimization). Loading rules = **payload weight
limit + door-opening check only** (double-stacking, axle/bridge-formula detail, CTU Code
centre-of-gravity math, and McKee/BCT are out of scope for modeling — kept as one-line pointers
only, in case a later phase needs them).

Convention: every number has a URL, 2+ independent sources required for load-bearing facts.
Values from single-source SEO/marketing content with suspiciously over-precise figures (possible
AI-generated "slop") are flagged **[LOW-CONFIDENCE]**. Uncited values are flagged **UNVERIFIED**.

---

## 1. Folding Carton (Paperboard) — Deep Dive

### 1.1 Unit conversion (foundational, multi-source confirmed)

**1 caliper point (pt) = 0.001 in = 0.0254 mm = 25.4 µm.** This is the *packaging* point, distinct
from the *typographic* point (1/72 in = 0.3528 mm) — a common confusion source worth guarding
against in the data model/UI.
Sources (independent, convergent): https://hawkflexpackaging.com/unpacked/pt-to-mm-conversion-chart ,
https://lamitech.com/lamitech-news/what-is-paperboard-point-thickness ,
https://custompackaginglane.com/cardboard-sheet-thickness

### 1.2 Board grades and caliper ranges

| Grade | Typical caliper range | Typical grammage | Notes |
|---|---|---|---|
| **SBS** (Solid Bleached Sulfate, white through) | 10–24 pt (0.25–0.61 mm) | ~220–530 gsm | Premium folding-carton board; virgin bleached pulp; "GZ board" (Europe), "ivory/white cardboard" (Asia) |
| **FBB** (Folding Boxboard, multi-ply, GC1/GC2) | similar pt range, slightly higher bulk than SBS at same gsm | — | Multi-ply construction (mechanical core + bleached liners) |
| **CCNB / CRB / WLC** (clay-coated news-back / white-lined chipboard) | 16–30 pt (0.41–0.76 mm) | — | Recycled fiber, coated white face + grey back; lower stiffness than SBS at equal caliper; cheaper |
| **Chipboard/grayboard** (rigid-box core, not a folding carton per se) | 30–120 pt (0.76–3.05 mm) | ~495–1,980 gsm | Non-folding; wrapped in printed paper for rigid/setup boxes |

Two independent, broadly convergent caliper tables (same pt→mm→gsm figures appear across multiple
packaging-industry pages, a good sign the underlying numbers are real industry convention rather
than a single source's invention):
https://packwire.com/packaging-board-chart (detailed SBS/chipboard caliper table with named board
types SBS/C1S/C2S/CCNB and worked gsm/lb-cover conversions) and
https://tealpackaging.com/paper-weight-chart (independent site, same pt↔gsm correspondence to
within rounding, e.g. 16 pt ≈ 400 gsm, 18 pt ≈ 450 gsm — packwire shows 16 pt ≈ 350 gsm, 18 pt ≈
395 gsm; **the two sources disagree on the exact gsm-per-point conversion by ~10–15%**, which both
sites themselves note as mill-dependent — see §1.2.1 below).
Third convergent source (independent domain, same 10 pt ≈ 250 gsm, 18 pt ≈ 450 gsm anchor points):
https://primecustomboxes.com/paper-weight-chart

#### 1.2.1 Disagreement: caliper↔grammage conversion factor

packwire.com states "SBS points to grammage: gsm ≈ pt × 22" (±10% by mill) and gives 16 pt ≈
350 gsm. tealpackaging.com / primecustomboxes.com give 16 pt ≈ 400 gsm (implying a factor closer to
25, matching their own stated rule-of-thumb "divide GSM by 25 to estimate points"). **Both state
explicitly that the conversion is approximate and mill/bulk-dependent** — this is a real physical
fact (grammage = caliper × density, and board density/"bulk" varies by grade and mill, roughly
1.1–1.5 cm³/g) rather than a single clean constant. **Recommendation:** store caliper (mm/pt) as the
primary physical input in the optimizer (it drives the allowance math directly, §1.4), and treat
gsm as a secondary/display-only attribute with a mill-configurable conversion factor rather than a
hard constant.

### 1.3 Carton closing styles (public, descriptive — not a numbered standard like FEFCO)

| Style | Construction | Typical application |
|---|---|---|
| **Straight Tuck End (STE)** | Both top/bottom tuck flaps hinge from the *same* panel; uninterrupted front-panel print | Light retail goods |
| **Reverse Tuck End (RTE)** | Top/bottom flaps hinge from *opposing* panels; nests tighter on the die sheet, less board waste | Default for pharma/cosmetics/supplements |
| **Seal End / Glue End** | Both ends glued shut at manufacture; opened via tear tape/perforation | Food, tamper-evident, heavier goods |
| **Auto-bottom / Crash-lock bottom** | Pre-glued base that snaps flat-to-set-up | Heavier products, faster hand-packing |
| **Roll End Tuck Top (RETT)** | Side walls roll over on themselves, doubling wall thickness at the rolled edge | E-commerce/subscription boxes that ship standalone (no outer case) |

Two independent sources, consistent on style names/behavior:
https://discountboxprinting.com/blog/folding-carton-dimensions and
https://4over4.com/guide/how-to-design-custom-folding-cartons
Caliper range associated with these styles (14–26 pt / 0.35–0.65 mm for RTE specifically) from a
third, independent source: https://dielinekit.com/box-types/reverse-tuck-end
**Modeling note:** the RETT "doubled wall thickness at the rolled edge" is the one style-specific
geometric detail worth encoding distinctly if the optimizer ever discriminates by style — a rolled
edge consumes roughly 2× caliper locally rather than 1×. No independent numeric multiplier beyond
"doubles" was found; treat the exact multiplier as **UNVERIFIED** pending a converter sample.
**[Caution]** Earlier research pulled numeric-heavy marketing pages (tadapack.com) with suspiciously
precise claims (specific N and kN·m values, an "EU PPWR 2026/1991" regulation number that does not
match the real EU Packaging & Packaging Waste Regulation numbering) — excluded from this table as
likely AI-generated filler; only the two corroborated qualitative/range sources above are used.

### 1.4 Inside ↔ outside dimension derivation (allowances)

This is the core engineering fact the optimizer needs, and it has **two levels of fidelity** found
in public sources:

**Level 1 — simple rule (2 independent sources agree):**
`outside dimension = inside dimension + 2 × board caliper` per axis, because a panel-to-panel fold
adds roughly one caliper of material on each side of the cavity.
Source A (general design guidance): https://4over4.com/guide/how-to-design-custom-folding-cartons
("Dimensions are inside dimensions... quote the space the product occupies, not the outside of the
finished box, or the fit comes out tight by two board thicknesses").
Source B (worked numeric example — spine/depth calculation): a 300 gsm SBS board at 0.42 mm
caliper adds 2 × 0.42 mm = 0.84 mm to get from product depth to carton spine width, **plus a
separate 1–3 mm internal clearance allowance** (for insertion/removal, confirmed with the filling
line if automated) that is *not* part of the caliper allowance:
`spine width = product depth + (2 × caliper) + clearance`.
https://www.paperprintservices.com/packaging/folding-cartons

**Level 2 — more rigorous, CAD-tool-grade treatment (converging on a materially different model):**
A crease does not fold like an ideal hinge — board thickness is carried through the fold radius, so
the inside-cavity loss and the outside-footprint gain at a given fold are **separately tracked
variables ("Inside Loss"/IL and "Outside Gain"/OG)**, not necessarily equal halves of one caliper.
Esko's ArtiosCAD packaging-CAD documentation (an industry-standard structural design tool) treats
caliper, inside-loss, and outside-gain as three distinct per-board properties, and **"identifies
values near half the caliper as a general starting convention for inside loss and outside gain" —
explicitly only a starting point, not a universal physical law**. The CIP4 JDF specification (the
formal print/packaging workflow data-model standard) likewise models IL and OG as independent
mechanical-design values whose sum is not guaranteed to equal the material caliper.
Source: https://arkiblog.net/folding-carton-panel-compensation/ (summarizes/cites Esko ArtiosCAD
docs and the CIP4 JDF spec; also correctly notes that **ISO 534** — "Paper and board — Determination
of thickness, density and apparent sheet density" — governs how caliper itself is *measured*, and
explicitly excludes corrugated fibreboard from its scope, i.e. caliper measurement convention
differs between folding-carton paperboard and corrugated board).
Independent corroboration of the half-caliper starting convention and its mechanics (slightly
different framing, "AutomatePrint" packaging-estimation tool docs): a 90° fold costs about half a
caliper of inside length on each side of the crease, so "crease-to-crease, a body panel is the
inside size plus one caliper," with named corrections for (a) the panel opposite the glue flap
(+1 more caliper, because the glue flap lies inside the adjoining panel), (b) a flap that closes
over another (hinged one caliper further out), and (c) dust-flap relief where a tuck flap slides
past. Source: https://automateprint.com/docs/estimating/board-and-allowances/

**Recommendation for the optimizer's Case Designer-style carton model:**
- Use the **Level 1 rule** (`outside = inside + 2×caliper`, plus a separate configurable insertion
  clearance in mm) as the default/fast-path model — it is simple, has 2+ independent corroborating
  sources, and matches how the existing Case Designer already treats inside↔outside for corrugated
  cases.
- Record the **Level 2 nuance** (IL/OG as separate, board/style-specific values, nominally ≈0.5×
  caliper each but not guaranteed to sum to exactly 1×caliper, and glue-flap/tuck-flap/dust-flap
  corrections add further local caliper multiples) as a **documented future-refinement note**, not
  something to implement now — it requires per-board, per-style empirical calibration (physical
  sample + measurement) that no public source quantifies generically.
- Grain direction matters for which crease direction folds cleanly (grain should run parallel to the
  primary crease line) but has **no numeric dimensional effect** — it's a quality/reliability factor,
  not an allowance. Source: https://www.paperprintservices.com/packaging/folding-cartons

---

## 2. Vehicles — Deep Dive (Inside Dims, Door Openings, Payload)

### 2.1 ISO freight containers — 20' / 40' / 40' HC / 45' HC (+ reefer)

ISO 668 (classification/external dims) and ISO 1496-1 (authoritative minimum internal dims) are the
governing standards; abstract: https://www.iso.org/standard/76912.html (full text paywalled — figures
below are as republished by two independent carriers, both of whom cite ISO 668/1496-1 explicitly).

**Carrier source 1 — Maersk** (dry equipment spec sheet):

| Container | Internal L×W×H | Door opening W×H | Max gross | Tare | Max payload |
|---|---|---|---|---|---|
| 20' standard | 5,896×2,350×2,393 mm | 2,350×2,274 mm | 30,480 kg | 2,280 kg | 28,200 kg |
| 40' standard | 12,032×2,350×2,393 mm | 2,340×2,274 mm | 32,500 kg | 3,700 kg | 28,800 kg |
| 40' high cube | 12,032×2,350×2,697 mm | 2,340×2,577 mm | 32,500 kg | 3,880 kg | 28,620 kg |

Source: https://www.maersk.com/~/media_sc9/maersk/local-information/files/africa/south-africa/important-information/container-type-and-sizes/dry-equipment-specifications-updated.pdf
45' HC payload (separate Maersk FAQ page, no full dim breakdown given there): 27,650 kg.
Source: https://www.maersk.com/support/faqs/cargo-weight-limit

**Carrier source 2 — Hapag-Lloyd** (Container Specification PDF, explicitly cites ISO 668):

| Container | Internal L×W×H | Door opening W×H | Max gross | Tare | Max payload |
|---|---|---|---|---|---|
| 20' GP | 5,895×2,350×2,392 mm | 2,340×2,292 mm | 30,480 kg | 2,250 kg | 28,230 kg |
| 20' GP (heavier unit series) | 5,900×2,352×2,395 mm | 2,340×2,292 mm | 32,500 kg | 2,370 kg | 30,130 kg |
| 40' GP | 12,029×2,350×2,392 mm | 2,340×2,292 mm | 30,480 kg | 3,780 kg | 26,700 kg |
| 40' GP (heavier unit series) | 12,032×2,352×2,395 mm | 2,340×2,292 mm | 32,500 kg | 4,030 kg | 28,470 kg |
| 40' HC | 12,024–12,032×2,350–2,352×2,697–2,700 mm | 2,340×2,597 mm | 30,480–32,500 kg | 4,000–4,460 kg | 26,460–28,490 kg |
| 45' HC | 13,532–13,557×2,352–2,414×2,694–2,700 mm | 2,340–2,374×2,585–2,597 mm | 30,420–34,000 kg | 4,820–5,050 kg | 25,660–29,050 kg |

Source: https://www.hapag-lloyd.com/content/dam/website/downloads/press_and_media/publications/15211_Container_Specification_engl_Gesamt_web.pdf
(mirror with identical ISO-668 external/min-internal table used for cross-check:
https://sosglobal.eu/files/inhalte/Container_Specificatio-1.pdf)

**ISO 668 ceiling figures (ISO-standardized minimum internal/door dims, both carriers republish the
same numbers — good agreement):**

| Size | Min. internal L | Min. internal W×H | Min. door opening W×H |
|---|---|---|---|
| 20' | 5,867–5,898 mm | 2,330–2,350 × 2,350 mm | 2,286 × — mm |
| 40' | 11,998–12,029 mm | 2,350 × 2,350 mm | 2,261 × — mm |
| 45' | 13,532–13,556 mm | 2,350 × 2,655–2,667 mm | 2,565–2,566 mm |

**Reefer (3rd carrier source, Safmarine/Maersk-family, cross-check only — not independently
re-verified against a second reefer source):**

| Container | Internal L×W×H | Door opening W×H | Max gross | Tare | Max payload |
|---|---|---|---|---|---|
| 20' reefer | 5,451×2,290×2,212 mm | 2,290×2,167 mm | 30,480 kg | 2,990 kg | 27,490 kg |
| 40' HC reefer | 11,580×2,276×2,471 mm | 2,275×2,415 mm | 34,000 kg | 4,520 kg | 29,480 kg |

Source: https://www.marslogistics.com/content/images/web/pdf/container_dimensions.pdf

**Disagreements to encode as ranges, not constants:**
- 40' GP and 45' HC payload vary by **unit series** (as-built tare differs ±200–600 kg across
  production runs) even within one carrier's own fleet — Hapag-Lloyd's own sheet shows two to three
  different tare/payload combinations per nominal size.
- 45' HC payload specifically: Maersk FAQ gives a single 27,650 kg figure; Hapag-Lloyd's own range is
  25,660–29,050 kg. **Recommendation:** model container payload as `[min, max]` per nominal
  size/type sourced from the carrier/unit actually booked, defaulting to the Hapag-Lloyd range
  (more granular, multi-series) when no specific carrier is chosen.
- Floor height off the ground is consistently cited as **170 mm (−5 mm tolerance)** by Hapag-Lloyd
  across GP container sizes — not pallet-fit-relevant but relevant if ramp/dock clearance is ever
  modeled.

### 2.2 US road trailers — 53' and 48' dry van

No single DOT-published interior-dimension standard exists (interior dims are a manufacturer spec);
4 independent trailer/freight-planning sources converge on ranges, with an explicit disagreement on
door height:

| Trailer | Interior L | Interior W | Interior H | Door opening W×H | Typical legal payload |
|---|---|---|---|---|---|
| 53' dry van | 630–636 in (52.5–53 ft) | 98–101 in | 108–110 in | ~94–100 × 94–110 in (disputed, see below) | ~39,993–45,000 lb |
| 48' dry van | 570–576 in (47.5–48 ft) | 98–101 in | 108–110 in | similar to 53' | ~39,993–49,000 lb |

Source 1 (migway.com, gives door = 98 in W × 108–110 in H, i.e. door ≈ interior height):
https://migway.com/blog/53-foot-dry-van-dimensions
Source 2 (repackify.com, gives door = ~94 in W × ~105 in H — narrower AND shorter than interior):
https://repackify.com/resources/freight/dimensions
Source 3 (otrucking.com, explicit on the discrepancy: door opening height 94–96 in vs. interior
ceiling 108–110 in — a **12–16 in gap**, i.e. "you have about 9 feet of interior height but only
about 8 feet of door clearance... tall freight (like stacked pallets over 94 inches) must be tilted
or restacked to get through the doors"):
https://otrucking.com/resources/guides/dry-van-dimensions-and-specs
Source 4 (cargo-planner.com, a load-planning SaaS competitor — gives 53' interior as 52.5×8.4×9.2 ft
≈ 630×101×110 in, door not broken out separately, payload ~39,993 lb for both 48' and 53'):
https://cargo-planner.com/guides/53-foot-trailer-dimensions

**Disagreement flagged explicitly (matters directly for a door-opening check):** whether the rear
door clears the full interior ceiling height (migway.com) or is **12–16 inches shorter** than it
(otrucking.com, repackify.com — 2 of 3 sources agree the door is shorter). **Recommendation: model
door-opening height as its own parameter, default to the more conservative ~94–96 in figure (the
majority view, and the one that produces a binding constraint worth checking), and let it be
overridden per specific trailer spec sheet.**
Payload figures also vary ~39,993–49,000 lb across sources depending on tractor/trailer tare
assumptions (lighter day-cab tractors leave more legal payload than heavy sleeper-cab rigs at the
same 80,000 lb federal GVW cap) — model as a `[min, max]` range, default to the lower/conservative
end (~40,000–42,000 lb) unless a specific tractor-trailer combination's actual tare is known.

### 2.3 EU 13.6 m curtainsider / mega trailer

| Trailer type | Interior L×W | Interior H | Door opening | Max payload |
|---|---|---|---|---|
| Standard 13.6 m curtainsider | 13,600–13,620 × 2,400–2,480 mm | 2.6–2.7 m | side-curtain access both sides; rear door ~2,440×2,680 mm | up to 24,000 kg |
| Mega / Jumbo (lowered floor) | 13,600–13,620 × 2,480 mm | 3.0–3.05 m | same footprint, taller | 22,000–24,000 kg |

Source 1: https://loadoptima.com/en/blog/how-many-pallets-fit-in-a-truck (cites Krone product-page
dims: 13,620×2,480 mm interior, up to 3,000 mm high for Mega)
Source 2: https://calcargo.eu/en/blog/trailer-dimensions-what-fits-inside (independent, cites
Schmitz Cargobull S.CS MEGA and Kögel Mega manufacturer specs: 13.62 m × 2.48 m × up to 3.0 m)
Source 3 (rear door opening figure specifically, single source — **[LOW-CONFIDENCE]**, not
corroborated elsewhere for a side-curtain trailer where rear doors are secondary to curtain access):
https://loadplan.eu/blog/truck-trailer-types ("Door opening: ~2,440 × 2,680mm (rear)")
**Modeling note:** for a curtainsider, the *side curtain* is the primary load-access opening (full
length × full height, not a constrained door frame), so a "door-opening check" for this vehicle type
should default to **no binding width/height constraint beyond the interior envelope itself** unless
the user specifies rear-door-only loading — a materially different situation from the ISO
container/dry-van case where the rear door is the sole access and is narrower/shorter than the
interior.
Payload range (24 t down to 22 t for Mega, due to the lowered-floor chassis adding tare) corroborated
across both Source 1 and Source 2 above, consistent with EU Directive 96/53/EC's 40,000 kg (up to
44,000 kg in several member states) max GVW for a tractor+semi-trailer combination minus tractor +
trailer tare. (Directive provisions summarized, not independently pulled from the EUR-Lex text this
session — **flag for follow-up if an exact Article/Annex citation is needed**.)

### 2.4 Identical-pallet-load counts (single tier), cross-checked

| Vehicle | EUR 1200×800 mm | UK/ISO 1200×1000 mm | US GMA 48×40 in |
|---|---|---|---|
| 13.6 m EU curtainsider/mega | 33 | 26 | n/a (not the relevant pallet) |
| US 53' dry van | n/a | n/a | 26 straight / up to 30 turned |
| US 48' dry van | n/a | n/a | 22 straight / 24–28 turned |

EU figures (33 / 26) cross-checked across 3 independent sources, all showing the same derivation
(2.40 m-wide floor band holds 2.5 pallets per metre of trailer length): loadoptima.com, calcargo.eu,
and loadplan.eu (all cited above in §2.3).
US GMA figures cross-checked across 2 independent sources: https://migway.com/blog/53-foot-dry-van-dimensions
(26 for 53', 24 for 48', straight) and https://otrucking.com/resources/guides/dry-van-dimensions-and-specs
plus https://freightleadspro.com/academy/dry-van-freight-guide (both giving 30/28 turned-orientation
upper bounds, consistent with each other).

---

## 3. One-line pointers (out of scope for this phase's modeling — kept for later reference)

- **Corrugated inners (E/F/N micro-flute):** flute height ranges E≈1.1–1.6 mm, micro(F/G/N)≈0.5–0.9 mm
  per ABB L&W Corrugated Board Guide; see prior draft of this doc / revisit if inner-pack scope
  reopens corrugated inners. Source: https://library.e.abb.com/public/44c38f0b37a64b1aa53c5e73e894b6f4/9AKK108472A8059_en_B_ABB%20L%26W%20Corrugated%20Board%20Guide_%20Properties%20%26%20testing%20instruments.pdf
- **Shrink-film bundles:** commercial gauge range ~35–75 µm; treat as near-zero added dimension vs.
  carton/case walls if ever reintroduced. [LOW-CONFIDENCE single-domain source — see prior draft.]
- **FEFCO corrugated box style codes** (0201 = standard RSC, 0427 = self-locking folder/mailer, etc.):
  official numbering system at https://www.fefco.org/sites/default/files/files/FEFCO%20Code_WEB(7).pdf
  — relevant if/when corrugated shipping-case styles beyond RSC/FOL/wrap are modeled.
- **Double-stacking criteria:** no universal public numeric threshold; HSE PM15 gives a qualitative
  6×-narrowest-dimension ceiling and notes stretch-wrap enables over-base-dimension height; Costco's
  vendor spec is the most concrete numeric proxy found (1,500 lb/680 kg static test for loads
  <750 lb, 2,500 lb/1,134 kg for ≥750 lb). Source: https://www.hse.gov.uk/pubns/pm15.pdf ,
  https://www.clubstorepackaging.com/_files/ugd/710ece_e743a530f3624755bd5a8b3618cbacda.pdf
- **US federal axle/bridge-formula limits:** GVW 80,000 lb, single axle 20,000 lb, tandem axle
  34,000 lb, Bridge Formula B `W = 500×[(L×N/(N−1))+12N+36]` (23 U.S.C. §127). Official source:
  https://ops.fhwa.dot.gov/freight/publications/brdg_frm_wghts — relevant only if axle-load
  distribution (not just total GVW payload) is reintroduced to scope.
- **CTU Code centre-of-gravity rule:** ±5% eccentricity general limit (±10% under particular
  circumstances), "60% of mass in 50% of length" rule of thumb, official formula in Annex 7 §3.
  Official source: https://unece.org/fileadmin/DAM/trans/doc/2014/wp24/CTU_Code_January_2014.pdf —
  relevant only if per-pallet (non-identical-load) placement/CoG checking is reintroduced to scope.
- **McKee BCT formula** (box compression strength from ECT): `BCT = 5.874 × ECT × CAL^0.508 ×
  PER^0.492` (imperial units only — constant is unit-bound, do not mix with SI without using the
  separate metric-constant form). Original citation: McKee, Gander & Wachuta, *Paperboard
  Packaging*, Aug. 1963; republished at
  https://docs.esko.com/docs/en-us/cape/18/userguide/en-us/common/cape/concept/co_cape_18_CorrugatedCompressionStrength.html
  — relevant only if double-stacking is reintroduced to scope and needs a compression-strength input.

---

## Summary of residual UNVERIFIED items (within current in-scope topics)

1. RETT (roll-end-tuck-top) rolled-edge wall-thickness multiplier — described qualitatively as
   "doubles" the wall, no independent numeric figure found.
2. Exact caliper↔grammage conversion factor for SBS/FBB/CCNB — sources disagree ±10–15% and both
   explicitly call it mill-dependent; no single authoritative constant exists publicly.
3. Esko ArtiosCAD's precise inside-loss/outside-gain default values beyond "near half the caliper as
   a starting convention" — exact numbers are proprietary to the CAD tool's board library, not
   published generically.
4. EU curtainsider rear-door opening dimensions (2,440×2,680 mm) — single source, not corroborated;
   likely low-relevance anyway since side-curtain access is primary for this vehicle type.
5. EU Directive 96/53/EC exact Article/Annex text for the 40,000/44,000 kg GVW figures — summarized
   via secondary sources this session, not pulled directly from EUR-Lex.
