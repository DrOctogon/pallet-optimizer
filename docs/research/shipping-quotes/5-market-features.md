# Market & Feature Research — Shipping/Freight Quotes for a Pallet/Packaging Optimizer
Date: 2026-10-29. Lane: competitors, market jobs, ranked feature ideas. Unknowns marked `?`.
Note: per task instructions, the major legacy desktop palletization competitor is referred to only as "the incumbent palletization tool" — never by name.

## 1. Competitor landscape: who already touches shipping cost/freight quotes

**Cape Pack (Esko)** — https://www.esko.com/en/products/cape-pack , https://site.esko.com/en/shop/software-overview/cape-pack , https://www.esko.com/en/company/news/esko-launches-new-cape-pack-prime-to-help-customers-drive-down-costs-and-meet-sustainability-kpis
- Does NOT quote live carrier/freight rates. Instead optimizes case/pallet/truck fill and reports modeled "transportation cost reduction" (claims ~10% avg reduction) and CO2 via **CarbonQuota** integration (paid external LCA subscription required for CO2e).
- Dec-2025 "Cape Pack Prime" tier adds CAD-based product models, compression/economic evaluation, "accurate transportation estimates" for KDF/flat product — still cube/weight-based estimates, not live carrier rate APIs.
- Pricing (site.esko.com/en/shop): tiered subscriptions, Essentials $8,000/mo, Advanced $24,667/mo, Prime $35,917/mo (per published price grid — very high ACV, enterprise-only; likely negotiated in practice, `?` on real street pricing).
- Gap: no parcel/LTL/FTL live rate shopping, no carrier API, no DIM-weight checks, no BOL/labels.

**The incumbent palletization tool (legacy desktop, ~10,000+ seat install base per vendor PDF)**
- Core: case sizing, pallet layer patterns, truck/container loading, mixed-SKU/order-based pallet optimization, compression/stacking strength (McKee formula), "Eco Savings Report" (CO2, corrugate waste) comparing up to 5 solutions.
- Markets itself on reducing "packaging and freight costs" 5–20% / 8–15%, but this is a modeled space/weight efficiency claim, not a live rate or carrier quote. No evidence of carrier API, freight class, or BOL features.
- A companion product for mixed-cargo/order-fulfillment load optimization claims to "calculate accurate freight metrics at time of order processing" and "optimize LTL orders with efficient mixed pallets" — closest among incumbents to a freight-cost-aware feature, but appears to be internal weight/cube-based freight metrics, not live carrier/LTL rate API integration (`?` — no public evidence of a bookable rate API).
- Pricing: subscription or perpetual license, amount not published (`?`).

**EasyCargo** — https://www.easycargo3d.com , comparison: https://containermath.com/blog/best-container-loading-software
- Web-based load planner (trucks/containers/pallets), axle-weight distribution, 3D visualization, API/Excel import, shareable links. No freight-rate/carrier-quote feature found.
- Pricing: ~$9.70/user/day pay-as-you-go, ~$79/mo/user (or ~$67/mo billed annually); per a second source, $395/mo for a 5-person team.

**Cargo-Planner** — https://sourceforge.net/software/compare/Cargo-Planner-vs-EasyCargo/ , https://teuvia.com/solutions/freight-forwarders
- Enterprise load planner for forwarders/airlines: custom container builder, flat racks/open tops/MAFIs/air ULDs, center-of-gravity optimization, API + embeddable 3D SDK. No carrier rate/pricing feature confirmed — it answers "how many containers/legal to load" not "what will it cost."
- Pricing: Standard tier ~$99–139/mo for 5 users/1 branch (teuvia.com).

**PackVol, SpaceCalc, Load Xpert, Goodloading, Cube-IQ** (via Slashdot alternatives pages, https://slashdot.org/software/p/Cube-IQ/alternatives etc.)
- All are cube/weight load-optimization tools (trucks, containers, railcars, pallets). Marketing language ties optimization to "reduced transportation expenses," but none show an integrated live carrier-rate or freight-quote API. Goodloading priced at €2/7 days (very low-end/SMB). `?` on PackVol/SpaceCalc specifics — limited public detail found in this pass.

**Paccurate** (adjacent/complementary cartonization API) — https://paccurate.io/pricing , https://paccurate.io/where-it-fits , https://paccurate.io/pacapi
- The clearest "shipping-cost-aware" adjacent product: patented 3D + **cost-aware cartonization**. Factors in carrier negotiated rate cards, freight class incentives, material/labor cost, dunnage rules, to pick the cheapest pack/box, and supports **rate shopping across carriers** at pack time.
- Pricing: Startup $249/mo incl. 5,000 shipments/mo, 5¢ each after; Enterprise (20k+/mo) custom.
- This is parcel/carton-level (post-case, pre-ship), not pallet/LTL-level — a different layer than our pallet optimizer, but it is the sharpest "shipping cost in the packing decision" precedent to emulate conceptually.

**EasyPost** — https://www.easypost.com/shipping-api/ , https://www.easypost.com/multi-carrier-shipping-software/ , https://docs.easypost.com/docs/shipments/rates
- Multi-carrier parcel rate-shopping API (100+ carriers incl. USPS/UPS/FedEx/DHL), label buying, tracking, "Luma AI" rate/carrier selection by cost+transit+reliability, wallet carrier rates up to 88% below retail, landed-cost (duties/taxes) on intl rates. Free to start, pay-per-label + volume tiers (exact tiers `?`, not retrieved).

**Freightos / WebCargo** — https://ship.freightos.com/api/shippingCalculator , https://github.com/api-evangelist/freightos
- Freight marketplace: public Shipping Calculator API (no key, attribution required) returns min/max price + transit range for air/LCL/FCL/LTL/FTL/express by origin/destination/weight. Private Custom Site API for live/bookable rates (partner-gated). Also has beta Duties/HS-code API and a **CO2 Calculation API** (EU-standard emissions across air/ocean/trucking). Freemium/open-access developer portal; live booking/rates are partner-commercial (`?` exact pricing).

**Review signal (G2/Capterra)**: targeted searches for named-competitor reviews mostly surfaced generic Capterra-platform reviews rather than product-specific review threads — direct review quotes for Cape Pack / incumbent tool / Cargo-Planner were not retrievable in this pass (`?`). Indirect evidence from vendor comparison copy and pricing pages suggests the recurring friction points are: (a) enterprise-only pricing with opaque quotes (Cape Pack's own published tiers run $8K–$36K/mo), (b) optimization output is theoretical cost savings, not an actual bookable rate, and (c) desktop/legacy tools lack API-first, cloud-collaboration workflows that EasyCargo/Cargo-Planner/Paccurate already offer.

## 2. Jobs users actually have around shipping cost (grounded in vendor/calculator content)

- **DIM-weight exposure**: carriers bill the greater of actual vs. dimensional weight; US domestic divisor is 139 (FedEx/UPS), USPS 166, intl often 139/127. A 24x18x18in box bills as 56 lb DIM even if actual weight is 40 lb. Source: FedEx (fedex.com/en-us/shipping/packaging/what-is-dimensional-weight.html), Warp DIM calculator (wearewarp.com/tools/dim-weight-calculator), Calcurates (calcurates.com/features/volumetric-dimensional-weight).
- **Freight class / density (NMFC) for LTL**: class driven primarily by density (lb/ft³) on a 13-tier scale (2025 NMFC update), classes 50 (dense/cheap) to 400 (light/expensive); mixed-class pallets default to the highest class present. Sources: Schneider (schneider.com/.../freight-class-calculator), FedEx Freight (fedexfreight.com/.../class-calculator), ODFL density calculator, Estes density calculator, Emerge (emergemarket.com/freight-class-calculator).
- **Parcel vs. LTL break-even**: convergence typically ~150 lb; above that LTL is usually 30–65% cheaper per lb on commercial/dock lanes; residential delivery and low density push the break-even point around. Multiple independent calculators converge on the same ~150 lb threshold and the "quote before deciding" caveat. Sources: 3PLGuys (3plguys.com/articles/freight-shipping-ecommerce), ShipPayLess (shippayless.com/.../ltl-freight-vs-parcel-2026), CargoTools breakeven calculator (cargotools.online/parcel-vs-ltl), Warp (wearewarp.com/warp-blogs/ltl-vs-parcel-shipping-guide), and a real customer case (Herschel Parts via Descartes Pacejet, menafn.com) finding an $85 LTL option vs. ~$200 parcel for the same shipment.
- **Mode/carrier selection logic**: users want a weight/count/transit decision tree (parcel <150lb; 150–500lb compare; 500–15,000lb LTL; >15,000lb FTL) rather than manual spreadsheet math — this is currently a blog-level heuristic, not built into any pallet-optimizer reviewed.
- **Carrier/rate comparison & negotiated-rate capture**: EasyPost's own messaging ("rate shopping... not just the cheapest rate, but best value") and Paccurate's "rate shopping... compare optimal packing from one carrier to the next" confirm this is a named, demanded capability, currently living in parcel-API land, not in pallet/case design tools.
- **Sustainability/CO2 per shipment**: increasingly expected as a line item — Cape Pack/the incumbent tool both already show CO2/eco reports (though Cape Pack's CO2 calc requires a paid external LCA add-on); Freightos has a dedicated CO2 Calculation API (ISO/GLEC-aligned); Dashdoc and others align to ISO 14083:2023. CBAM-type EU carbon reporting is becoming a compliance driver, not just marketing (wave-formula.onrender.com; dashdoc.com/en-us/features/product-co2-calculation).
- **Documentation/paperwork jobs**: BOL drafting and freight tender/RFQ building are common standalone free-tool asks (Logistivo: logistivo.com/en/tools; Trulos BOL generator: trulos.com/tools/print/bol) — suggests users doing LTL regularly want BOL generation adjacent to their load plan, not in a separate system.
- **Cost-per-unit / landed cost thinking**: EasyPost's Rate object explicitly returns a `landed_cost` (duties+taxes+fees) for international shipments (docs.easypost.com/docs/shipments/rates) — evidence the "true all-in cost per unit shipped" framing is already a carrier-API-native concept, just not yet surfaced inside a case/pallet design tool.

## 3. Table stakes (expected before you can compete)
- Case/pallet/truck optimization accuracy and 3D visualization (all competitors have this).
- PDF/Excel export of load plans and reports.
- Mixed-SKU/order-based pallet building with load balance (incumbents already claim this).
- Basic compression/stacking strength check.
- Cloud access / sharable links (EasyCargo, Cargo-Planner, Cape Pack cloud already do this — the old desktop-only incumbent is the laggard here).

## 4. Differentiators (what nobody in this category does well yet)
- Live, bookable carrier/freight rate quotes (parcel + LTL + FTL) surfaced *inside* the case/pallet design workflow, not a separate tool.
- Cost-per-unit-shipped ranking across case/pallet design alternatives — nobody reviewed does this; Paccurate does cost-aware carton selection but at the single-parcel level, not pallet/case redesign level.
- DIM-weight and NMFC density/class warnings generated automatically from the same dimensions already modeled for palletization (the data already exists in-tool; nobody surfaces the carrier billing consequence).
- Automated parcel-vs-LTL-vs-FTL mode recommendation per order, using the break-even heuristics above, driven off the actual order data already in a mixed-SKU pallet build.
- ISO 14083/GLEC-aligned CO2 estimate without a paid third-party LCA add-on (Cape Pack requires one; we could ship CO2 as a built-in using carrier/Freightos-style factors).

## 5. Ranked "other useful features" list

1. **Cost-per-unit-shipped ranking of case/pallet design alternatives** — Problem: users pick case size by cube efficiency alone, not true landed shipping cost. Who: packaging engineers, brand owners. Effort: M. External API: yes (carrier/freight rates). Differentiator: yes — no competitor reviewed does this at the design-comparison level.
2. **DIM-weight warning in the case designer** — Problem: a "cube-efficient" case can still get DIM-weight-penalized by carriers. Who: packaging engineers, ecommerce ops. Effort: S (pure math, carrier divisors are public). External API: no (can ship without one; richer with live rates). Differentiator: yes, nobody surfaces this inside a case designer today.
3. **Parcel vs. LTL vs. FTL mode recommendation per order** — Problem: "should this ship as boxes or a pallet?" is currently spreadsheet/gut-feel. Who: fulfillment/ops managers building mixed-SKU pallets. Effort: M. External API: yes for real quotes (optional heuristic-only MVP with no API). Differentiator: yes.
4. **NMFC density/freight-class calculator per pallet** — Problem: LTL quotes require a class users often guess wrong, causing reclass fees. Who: shippers booking LTL. Effort: S (formula is public domain; class-to-density table is public). External API: no. Table-stakes-adjacent but currently missing industry-wide inside design tools — borderline differentiator.
5. **Live multi-carrier/freight quote panel (EasyPost + USPS/FedEx + freight marketplace)** — Problem: owner's explicit ask; turns a design tool into a buying tool. Who: all users, biggest revenue lever. Effort: L. External API: yes (EasyPost, FedEx, freight marketplace). Differentiator vs. incumbents: yes; table stakes vs. EasyPost/Freightos themselves (we're integrating, not out-innovating the rate engines).
6. **Saved ship-from/ship-to addresses + quote history** — Problem: repetitive quoting for recurring lanes. Who: all users. Effort: S. External API: no (storage only, feeds off #5). Table stakes once live quoting exists.
7. **CSV/Excel export of quotes and cost-per-unit tables** — Problem: users need to hand numbers to finance/sales. Who: all. Effort: S. External API: no. Table stakes (every adjacent competitor has export).
8. **Accessorial toggles (liftgate, residential, limited access, inside delivery)** — Problem: LTL quotes are wildly wrong without accessorials; a known reviewer pain point industry-wide (per freight-class/LTL vendor content). Who: LTL shippers. Effort: S/M (depends on rate API's accessorial model). External API: partially (freight marketplace must support it). Table stakes for a credible freight quote feature — not a differentiator by itself, but a prerequisite for #5 to be trusted.
9. **CO2/sustainability estimate per shipment (built-in, no paid LCA add-on)** — Problem: Cape Pack already gates CO2 behind paid LCA; the incumbent's Eco Report is cube/material-based, not carrier-emissions-based. Who: sustainability-driven brand owners, EU-exposed shippers (CBAM pressure). Effort: M. External API: optional (Freightos CO2 API, or ISO 14083/GLEC factors computed in-house). Differentiator: yes if shipped without the paid-addon friction competitors have.
10. **Bill of lading draft generator** — Problem: users doing LTL regularly need a BOL immediately after planning the load; currently a separate free-tool hop (Logistivo/Trulos). Who: LTL shippers, especially SMB without a TMS. Effort: M. External API: no (template + data already in the load plan). Differentiator: moderate — closes a real workflow gap competitors leave to adjacent free tools.
11. **Quote/report sharing as a client-facing PDF** — Problem: packaging suppliers and brokers need to send a polished "here's your cost and load plan" doc to a customer. Who: packaging suppliers, brokers, 3PLs (Cape Pack's own case studies position this user). Effort: S. External API: no. Table stakes-leaning — competitors already do PDF load-plan reports; adding live cost makes it novel but the mechanism itself isn't new.
12. **Carrier-compliant pallet placards/labels** — Problem: physical compliance step after a load plan is finalized (BOL/labels are often the forgotten last mile). Who: warehouse/shipping dock staff. Effort: S/M. External API: no. Lowest priority here — nice-to-have, not a differentiator, and not explicitly validated by any review/complaint found in this pass (`?` on real demand signal).

## Sources (all cited inline above)
- esko.com/en/products/cape-pack · esko.com/en/company/news/esko-launches-new-cape-pack-prime... · site.esko.com/en/shop/software-overview/cape-pack · site.esko.com/pt/solutions/palletization/eco-packaging · site.esko.com/en/company/press-releases/2022/cape-pack-first-to-deliver-cloud-based-workflow...
- Incumbent palletization tool: vendor flyer PDF, Capterra product listing, vendor site and a ThomasNet PDF (URLs omitted under the clean-room naming rule)
- paccurate.io/pricing · paccurate.io/shopping-cart · paccurate.io/where-it-fits · paccurate.io · paccurate.io/pacapi
- containermath.com/blog/best-container-loading-software · teuvia.com/solutions/freight-forwarders · sourceforge.net load-planning/government and Cargo-Planner-vs-EasyCargo · easycargo3d.com/en/transportation-logistics-software
- slashdot.org/software/p/{SkyCube-iQ,Goodloading,Cube-IQ,SkyLoad-iQ,Cargo-Optimizer-Enterprise}/alternatives
- ship.freightos.com/api/shippingCalculator · github.com/api-evangelist/freightos (README + apis.yml) · freightos.com/seller-tos
- fedex.com/en-us/shipping/packaging/what-is-dimensional-weight.html · fedex.com/en-us/shipping/how-to-estimate-shipping-cost.html · commoninja.com shipping-cost-calculator · calcurates.com/features/volumetric-dimensional-weight · wearewarp.com/tools/dim-weight-calculator
- schneider.com/resources/tools-calculators/freight-class-calculator · fedexfreight.com/en-us/rate-ship/quote/class-calculator · odfl.com density-calculator · emergemarket.com/freight-class-calculator · estes-express.com/ship/density-calculator
- 3plguys.com/articles/freight-shipping-ecommerce · shippayless.com/en/ltl-freight-vs-parcel-2026... · cargotools.online/parcel-vs-ltl · menafn.com Herschel Parts/Descartes Pacejet · wearewarp.com/warp-blogs/ltl-vs-parcel-shipping-guide
- easypost.com/shipping-api · easypost.com/multi-carrier-shipping-software · docs.easypost.com/docs/shipments/rates · easypost.com/fedex-platform-account-rate-chart
- modaltrans.com/solutions/carbon-tracking · logistivo.com/en/tools · trulos.com/tools/print/bol · wave-formula.onrender.com · dashdoc.com/en-us/features/product-co2-calculation
- g2.com/products/capterra/reviews (generic platform reviews only — product-specific review threads for named competitors not retrieved in this pass; marked `?`)
