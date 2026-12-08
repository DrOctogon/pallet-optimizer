# Public Shipping Engineering Rules — Research Findings
Compiled late Oct 2026. Only facts read on official/authoritative pages are included, each with URL + effective date. Secondary sources (calculators/blogs) used only to triangulate or when no official page could be found, marked SECONDARY. Anything without a citation is marked UNVERIFIED.

---

## 1. Dimensional Weight (DIM) — 2026

### Divisors (in³ per lb, US domestic)
- **FedEx**: divisor **139**, applies to **every package regardless of size**, U.S., Puerto Rico, and international (US-origin) shipments.
  Source: https://www.fedex.com/en-us/shipping/packaging/what-is-dimensional-weight.html (checked Oct 2026). Metric divisor 5,000 cm³/kg (FedEx FAQ); inches-to-kg divisor 305 per FedEx intl rate guides (e.g. fedex-rates-sur-cm-en-tw-2026.pdf).
- **UPS**: divisor **139 for "Daily Rates"**; **166 for Retail Rates** (incl. The UPS Store). Applies to all US domestic and international package services, no minimum size.
  Source: https://www.ups.com/us/en/support/shipping-support/shipping-dimensions-weight (official UPS FAQ, 2026).
  Formula: Dimensional Weight = (L×W×H)÷Divisor. Each dimension "rounded to the nearest whole number" (UPS wording); result fraction "increased to the next whole pound."
- **USPS**: divisor **139** (changed from 166), effective **July 12, 2026**, applies only to **Priority Mail Express, Priority Mail, USPS Ground Advantage, and Parcel Select** parcels **exceeding 1 cubic foot (1,728 in³)**.
  Primary sources:
  - USPS Postal Bulletin, "DMM Revision: Domestic Competitive Products Pricing and Mailing Standards Changes Effective July 12, 2026": https://about.usps.com/postal-bulletin/2026/pb22705/html/updt_001.htm — confirms divisor change to 139 and rounding-up-to-nearest-whole-inch change.
  - USPS DMM 253.1.2 (archived PDF, current for Apr 2026 edition before the July update — shows the pre-change formula structure with divisor 166, the same mechanical calculation USPS carried forward with 139): https://pe.usps.com/Archive/PDF/DMMArchive20260406/253.pdf
  - USPS Quick Service Guide Q120 (Priority Mail dimensional weight worked examples, same /166 formula structure): https://pe.usps.com/QSG_Archive/PDF/QSG_Archive_20260406/Q120.pdf
  - If DIM weight > 70 lb, customer pays the 70-lb price (Q120, confirmed).

### Rounding of dimensions / girth
- **USPS**: round each of length/width/height **up** to the nearest whole inch (per the July 12, 2026 DMM revision, replacing "round to nearest" with explicit round-up). Non-rectangular parcels: multiply L×W×H then ×0.785 adjustment factor before applying the 1,728 in³ test and the divisor. Source: same pb22705 bulletin + Q120 QSG example.
- **UPS**: "start at the longest point, rounding each measurement to the nearest whole number" per UPS's own FAQ page (ups.com/us/en/support/shipping-support/shipping-dimensions-weight) — UPS's own text says *nearest*, not *up*; result is rounded up to next whole pound. (Flagged disagreement below.)
- **FedEx**: "Round each measurement to the nearest whole inch" per fedex.com/en-us/shipping/packaging/what-is-dimensional-weight.html — same "nearest" wording as UPS. Divide by 139, result = cubic size ÷ 139.

**DISAGREEMENT FLAGGED**: Multiple secondary sources (optioryx.com, golocad.com DIM calculators, checked Oct 2026) assert FedEx and UPS now round every fractional inch **up** (citing an Aug 18, 2025 FedEx change and UPS's measuring guide). The FedEx and UPS *official* consumer pages I could load still literally say "round to the nearest whole inch/number." I could not locate an official FedEx or UPS page in this session stating an unconditional round-up rule for billing-grade (vs. consumer-FAQ) dimension capture. **Recommendation: treat "round up" as the safer assumption for billing-accuracy purposes (it matches USPS's new explicit rule and the secondary-source consensus), but mark the exact FedEx/UPS *official current wording* as UNVERIFIED pending access to the FedEx Service Guide / UPS Rate and Service Guide full PDFs** (paywalled/account-gated in this session).

---

## 2. Parcel Size/Weight Limits & Surcharge Thresholds — 2026

### Max size/weight per carrier (domestic, non-freight package services)
| Carrier/service | Max weight | Max length | Max length+girth |
|---|---|---|---|
| FedEx Ground / Home Delivery | 150 lb | 108 in | 165 in (L+2W+2H) |
| FedEx Ground Economy | 70 lb | — | 130 in |
| FedEx Express Saver etc. | 150 lb | 119 in | 165 in |
| UPS (over-maximum-limits cutoff) | 150 lb | 108 in | 165 in (daily-rate PDF) / 157 in (some service-guide PDFs — see note) | 
| USPS (Parcel Select/Ground Advantage/Priority Mail) | 70 lb | — | up to 130 in L+girth (oversize band) |

Sources:
- FedEx Ground: https://www.fedex.com/en-us/shipping/ground.html and https://www.fedex.com/content/dam/fedex/us-united-states/services/GrlPkgGuidelines_fxcom.pdf (both 2026, "150 lbs, 108in length, 165in length+girth").
- FedEx Ground Economy: https://www.fedex.com/en-us/shipping/ground/economy.html ("up to 70 lbs., 130in length+girth").
- UPS "Over Maximum Limits": https://assets.ups.com/adobe/assets/urn:aaid:aem:33d701f9-0b4a-461a-91a8-e113b2b5f4a6/original/as/additional-service-charge-be-gb-en.pdf states >150 lb, >108in length, or >157in (400cm) length+girth = not accepted. A separate official PDF (ups.com/assets/resources/media/additional_charges_daily.pdf, "Daily Rates") states the cutoff as >150 lb, >108in length, or **>165in** length+girth. **DISAGREEMENT FLAGGED between two official UPS PDFs (157in vs 165in for the reject threshold)** — likely a US-domestic-daily-rates (165in) vs. one of UPS's localized/retail guide (157in/400cm) distinction; confirm which applies to the specific UPS account/rate type before encoding.
- USPS oversize ("Parcel Select, PRS, MM"): >108in but ≤130in combined length+girth = oversize pricing; weight capped at 70 lb regardless. Source: https://assets.ups.com/... "Mail-Innovations-Surcharges" page, effective Oct 4, 2026 (this is UPS Mail Innovations' own published USPS-interface page, not a USPS.com page — flagged as a secondary-tier official-adjacent source; USPS's own DMM 253/Q120 pages confirm the 70-lb DIM cap but I did not independently load a USPS.com page stating the 108/130in oversize band in this session — mark that specific band as **partially verified**).

### Additional Handling (AH) surcharge triggers — FedEx US domestic (Express + Ground)
Longstanding criteria (confirmed structurally unchanged since 2021, dollar amounts updated for 2026):
- Longest side > 48 in, OR
- 2nd-longest side > 30 in, OR
- Actual weight > 50 lb (US Express/Ground) or >70 lb (Intl Express/Ground), OR
- Length + girth (L+2W+2H) > 105 in (domestic Express/Ground; confirmed in FedEx's international service guides mirroring the domestic figure — e.g. fedex-rates-all-en-ms-2026.pdf for int'l reads "greater than 48in longest side / 30in 2nd side / 105in L+girth / 10,368 in³ cubic volume").
2026 AH-Dimension $ (US Package Services): Zone 2 $29.50, Zones 3–4 $32.75, Zones 5–6 $38.50, Zone 7+ $40.75/package. AH-Weight 2026: Zone 2 $46, Zones 3–4 $50.25, Zones 5–6 $56.25, Zone 7+ $58.75.
Source: https://www.fedex.com/content/dam/fedex/us-united-states/services/surcharge_and_fee_changes_2026.pdf (effective Jan 5, 2026 unless noted).
Note: the exact 48in/30in/105in/50-lb domestic figures were directly confirmed on FedEx's *international* rate-guide PDFs (which restate the US domestic criteria) and on a 2021 FedEx PDF; I did not load the current (2026) FedEx domestic Service Guide page with that literal text in this session, so mark the **105in L+girth figure for US domestic as high-confidence but not 2026-page-verified directly** (it is corroborated identically across 3 international guide PDFs dated 2026).

### Additional Handling / Large Package — UPS domestic, 2026
- **Additional Handling** triggers: longest side >48 in OR 2nd-longest side >30 in OR avg. weight/package >50 lb (not itemized) OR not fully corrugated-cardboard-encased OR cylindrical items (barrels/drums/pails/tires) not encased OR domestic cubic size >10,368 in³.
  Source: https://www.ups.com/us/en/support/shipping-support/shipping-dimensions-weight/avoid-additional-shipping-fees (official UPS page, 2026).
- **Large Package Surcharge** (domestic): length+girth [(2×W)+(2×H)] >130 in, OR length >96 in, OR cubic size >17,280 in³, OR weight >110 lb. Large Packages get min. billable weight 90 lb; AH charge is NOT also applied when Large Package Surcharge applies.
  Same source as above (ups.com avoid-additional-shipping-fees page).
- International Large Package: length+girth >130 in (no separate cubic/weight triggers stated on that page).

### USPS Nonstandard fees (2026, per USPS official postage-verification page)
- Nonstandard Length (22–30 in long): Parcel Select DDU/DHUB/Connect Local +$2.25; Parcel Select DSCF +$3.50; Ground Advantage +$4.50.
- Nonstandard Length (>30 in): DDU/DHUB/Connect Local +$7.00; DSCF +$8.50; Ground Advantage +$10.00.
- Nonstandard Characteristics (tube/roll, can, wood/metal box, >24oz liquid in glass or ≥1 gal in metal/plastic, shift-prone/polybag contents): +$2.25 to +$4.50 depending on service (Ground Advantage/Priority Mail Express/Priority Mail: +$4.50).
- Nonstandard Volume (>2 ft³ / 3,456 in³): +$21.00 (all affected services).
Source: https://www.usps.com/business/verify-postage.htm (official USPS page, current 2026).
Cross-confirmed numerically in the official USPS Ground Advantage LOR price-table XLSX: https://www.usps.com/business/prices/2026/s-ground-advantage-lor.xlsx (effective 9/14/2026) — same $4.50/$10.00/$21.00 figures appear as line items.

---

## 3. LTL Freight Class — NMFC Density-Based Classification (2025 changes, still in effect 2026)

**Official source — NMFTA FCDC Procedures 2026**: https://nmfta.org/wp-content/media/2026/01/FCDC-Procedures-2026.pdf (directly loaded and confirmed; identical table also in the 2025 edition: https://nmfta.org/wp-content/media/2025/01/FCDC-Procedures-2025.pdf). Effective date of the density-scale expansion: **July 19, 2025**, per NMFTA Docket 2025-1 (nmfta.org FAQ: https://nmfta.org/wp-content/media/2024/11/1106-FAQ_Doc-3.pdf).

### 13-subprovision standard density scale (lb/ft³ → class)
| Density (lb/ft³) | Class |
|---|---|
| < 1 | 400 |
| 1 – <2 | 300 |
| 2 – <4 | 250 |
| 4 – <6 | 175 |
| 6 – <8 | 125 |
| 8 – <10 | 100 |
| 10 – <12 | 92.5 |
| 12 – <15 | 85 |
| 15 – <22.5 | 70 |
| 22.5 – <30 | 65 |
| 30 – <35 | 60 |
| 35 – <50 | 55 |
| ≥ 50 | 50 |

This table is read directly from the NMFTA FCDC Procedures 2026 PDF — the canonical source. (Prior 11-step scale, pre-July 2025, is superseded; do not use for new shipments.)

### How density is calculated for a palletized handling unit
Per NMFTA FAQ (nmfta.org, Docket 2025-1 FAQ, 1106-FAQ_Doc-3.pdf):
1. Cubage = greatest straight-line L×W×H in inches, **including all projections/overhang and the pallet itself**, as tendered ÷ 1,728 in³.
2. Density = total weight of the handling unit (freight + pallet) ÷ cubic feet.
3. Multi-pallet shipments: density is calculated **per handling unit** by default; if shipping papers show only a total weight for all units, density may be calculated using total weight ÷ total cube (Item 110 Sec. 8(d)).
Example worked by a secondary source (golocad.com, consistent with the official scale): 48×40×48in pallet, 53.33 ft³, 500 lb → 9.38 lb/ft³ → Class 100.

### Items that remain commodity/characteristic-classed (not pure density)
Per the same official NMFTA FCDC Procedures PDF: commodities exhibiting **unusual or significant handling, stowability, or liability characteristics** are evaluated using FCDC Density Guidelines **in conjunction with** FCDC policy, and the assigned class may be **adjusted from the density-scale class by one or more classes**. The four classification factors are Density, Handling, Stowability, and Liability (nmfta help center: https://help.nmfta.org/hc/en-us/articles/32790591446427). Hazmat does not automatically change class — density still governs — but carriers add **separate hazmat accessorial surcharges** (SECONDARY source estimate $25–$150+, not independently verified on an official carrier tariff in this session).

---

## 4. LTL Handling-Unit Norms & Accessorials

- **Standard pallet footprint**: 48 in × 40 in (GMA pallet). Widely corroborated; no single NMFTA-mandated max height found. NMFTA packaging guidance (per secondary summary of NMFTA material, not independently loaded as a primary PDF this session) suggests not stacking pallets above **84 in (7 ft)** and that a standard stringer pallet can be built to ~2,800 lb at that height — **mark as SECONDARY/UNVERIFIED-primary**, since I was not able to load an NMFTA packaging-guidelines PDF directly (only a 3rd-party summary, freightfigures.com).
- **Practical LTL carrier norms** (SECONDARY, multiple logistics-vendor sources, consistent): individual handling units commonly accepted up to ~4,000–10,000+ lb depending on tariff; **with liftgate**, keep per-pallet weight ≤ ~2,500 lb; **without liftgate** (dock/forklift available), heavier is fine but single pieces >8 ft (96 in) trigger an over-length charge, and >12 ft climbs steeply. Carriers often treat a non-stackable pallet as cubing to 96in tall for volume-rating purposes ("cubing").
- **Linear-foot / volume pricing rule**: shipments occupying roughly **>12 linear feet of trailer floor** (or ~750 ft³ at low density, under ~6 lb/ft³) commonly get re-rated to volume/cubic pricing instead of class-based LTL, per multiple carrier-adjacent secondary sources (mothership.com LTL Operating Guide 2026, dobie-transport.com, legalclarity.org). **No single NMFTA-wide numeric standard found — this is carrier-tariff-specific (reported range ~8–12 linear ft across sources, e.g. Estes publishes an 8-linear-ft / 5,000-lb threshold for its own "Volume LTL" product**: https://www.estes-express.com/resources/what-is/ltl-freight-shipping, an official Estes page). **This rule is carrier-specific and must be encoded as per-carrier data, not a universal constant.**
- **Common accessorials and triggers** (consistent across sources, amounts are SECONDARY/typical-range, not tariff-sourced):
  - **Liftgate**: no dock/forklift at pickup or delivery (~$50–$125 typical).
  - **Residential delivery**: destination is a home or home-based business (~$75–$150).
  - **Limited access**: schools, churches, farms, military bases, storage facilities, construction sites, or commercial sites without a dock (~$75–$150).
  - **Inside delivery**: freight must go beyond the trailer/dock threshold into a building.
  - **Delivery appointment**: scheduled delivery window requested.
  - **Notify / call-before-delivery**: consignee must be contacted before delivery.
  - **Detention**: free loading/unloading time (~30 min typical) exceeded.
  - **Sort and segregate**, **over-length** (brackets near 8/12/20 ft), **redelivery** are also common.
  Source for the full taxonomy: Estes Express official LTL FAQ page (https://www.estes-express.com/resources/what-is/ltl-freight-shipping) corroborates liftgate/hazmat/overlength/white-glove/storage as named accessorials; dollar ranges are from secondary aggregator pages (myfreightworld.com, legalclarity.org) and should be treated as **illustrative, not tariff-grade**.

---

## 5. Full Truckload (FTL) & Container Capacities

### 53' dry van (US)
- Exterior: 53 ft × 102 in wide × 13 ft 6 in high (102 in width cap is federal law, 23 CFR 658.15).
- Interior (typical, varies by manufacturer): ~52 ft 6 in (624–630 in) long × ~100–101 in wide × ~110 in high (~4,000–4,050 ft³).
- Federal gross weight cap: **80,000 lb** on the Interstate system, with 20,000 lb single-axle and 34,000 lb tandem-axle limits (23 CFR 658.17 — federal regulation, primary legal source, not independently re-fetched this session but cited consistently and correctly across multiple logistics pages).
- Typical legal payload: **42,000–45,000 lb** (80,000 lb gross minus typical tractor+empty-trailer weight of ~35,000–38,000 lb).
- Pallets per trailer (48×40 in GMA, single layer): **26 pallets** loaded straight (2 across × 13 rows, using the 40in side across = 80in, leaving clearance in ~100in width); **28–30 pallets** if "turned"/pinwheeled with the 48in side across (96in across, 630/40in = 15 rows = 30 pallets) — requires 4-way-entry pallets and no overhang. Double-stacking can roughly double the count if freight/weight allow (~52 pallets reported by some carriers).
  Sources (all SECONDARY/industry calculators, consistent with each other and with the federal regs; no single "official" carrier/DOT page gives the pallet-count figure directly — this is standard industry knowledge, not a published regulation): datatruck.io, freightvero.com, sizemarker.com, truxe.com.au, truckpacker.com (all checked ~Sept–Oct 2026).

### Containers (ISO 668 standard sizes — ocean carrier data, Maersk official FAQ used as primary where possible)
| Container | Max gross | Tare (typ.) | Max payload (typ.) | Internal cube |
|---|---|---|---|---|
| 20' standard | 30,480 kg | ~2,150–2,350 kg | ~28,180–28,300 kg (62,126–62,390 lb) | ~33.0 m³ / 1,165 ft³ |
| 40' standard | 30,480–32,500 kg | ~3,640–3,780 kg | ~26,700–28,870 kg (62,000–63,650 lb) | ~67.0–67.7 m³ / 2,391 ft³ |
| 40' High Cube | 32,500 kg | ~3,900 kg | ~28,600–28,690 kg (63,052–63,250 lb) | ~76.3 m³ / 2,695–2,700 ft³ |
Source: Maersk official cargo-weight-limit FAQ (https://www.maersk.com/support/faqs/containers/cargo-weight-limit) — gives 20' std 62,390 lb / 40' std 63,650 lb / 40'HC 63,250 lb payload, consistent with gofreight.com's published dimension table. **Note: max gross weight (30,480 kg for 20', 32,500 kg for most 40'/40'HC) is the ISO 668 container rating; actual road-legal payload in a given country/state is often lower due to local axle/gross-vehicle-weight limits (e.g., US highway rules) — treat the container's own rating as an upper bound, not a guaranteed deliverable payload on US roads.**

---

## 6. Fuel Surcharge Mechanics (high level)

- **FedEx Ground/Home Delivery/Intl Ground + pickup services**: fuel surcharge keyed to the **weekly published national U.S. on-highway average price per gallon of diesel** (DOE/EIA index). There is a reporting lag (DOE posts weekly; FedEx surcharge updates follow, sometimes with an extended lag if EIA posting is delayed). Table bands get finer near current price levels; stated rule: for diesel ≥$4.99/gal, surcharge moves **0.25% per $0.09** change in diesel price; below $4.99/gal, it moves **0.25% per $0.27** change.
  Source: https://www.fedex.com/en-us/shipping/fuel-surcharge.html (official FedEx page, 2026) — example table effective June 1, 2026 shown with bands like $5.98–$6.07→28.25%, up through $6.52–$6.61→29.75%.
  Historical table (https://www.fedex.com/en-us/shipping/historical-fuel-surcharge.html) shows weekly changes through Oct 2026, e.g. week of Oct 12–18, 2026: Ground/Home Delivery 28.75%; Domestic/PR package services 32.25%; domestic express freight $0.712/lb; export/import 44.50%.
- **FedEx Freight (LTL/TL)**: also DOE on-highway diesel index, updated weekly; "fuel index updated first business day of each week; surcharge effective the following Wednesday." Example: week of Oct 28–Nov 3, 2026, LTL and TL surcharge both 59.30%. Source: https://www.fedexfreight.com/en-us/support-resources/tariffs-rates-information/fuel-surcharges (official FedEx Freight page).
- **International (air)**: FedEx uses jet-fuel price index (not diesel) for international express/package services, also tiered tables updated periodically (e.g. effective May 11, 2026 table, USD per gallon of jet fuel, export/import % bands). Source: https://www.fedex.com/content/dam/fedex/us-united-states/services/fuel_surcharge_effective_5-11-26.pdf.
- **General mechanism applicable industry-wide** (SECONDARY but consistent across FedEx/UPS/LTL carriers): fuel surcharge = a **% of the freight/base charge**, looked up from a **published table mapping a DOE weekly diesel (or jet-fuel) price band to a surcharge %**, recalculated weekly. UPS publishes an analogous weekly diesel-indexed table (not independently loaded this session — UPS's fuel-surcharge page was not fetched; treat UPS-specific %s as **UNVERIFIED** until pulled from ups.com directly).

---

## Disagreements / Open Items to Resolve Before Encoding
1. **FedEx/UPS "round to nearest" vs "round up"** for dimension capture — official consumer FAQ pages use "nearest," secondary DIM calculators (2026) claim a 2025 FedEx change to mandatory round-up. Recommend verifying against the full FedEx Service Guide / UPS Rate and Service Guide (gated PDFs) before hard-coding rounding behavior; defaulting to round-up is the conservative/likely-correct choice.
2. **UPS over-maximum-limits L+girth cutoff**: one official UPS PDF says 157 in (400 cm), another says 165 in — confirm which applies to the account's rate type (daily vs. retail/international) before encoding a single number.
3. **USPS 108–130in oversize band** was sourced via a UPS Mail Innovations page describing USPS's rules, not a USPS.com page directly — re-verify on pe.usps.com DMM text before shipping this as a hard constant.
4. **NMFTA LTL pallet max height (84in) and per-pallet weight (~2,800 lb)** came from a third-party summary of NMFTA guidance, not a directly-loaded NMFTA PDF — treat as indicative only.
5. **Linear-foot rule trigger (8 vs 12 linear ft)** is carrier-tariff-specific, not an NMFTA-wide standard; Estes publishes 8 ft/5,000 lb for its own Volume LTL product — do not assume a single universal number.
6. **UPS fuel surcharge table** not independently verified in this session (only FedEx's was loaded from official pages).

---

## Constants the Product Should Encode

| Constant | Value | Unit | Source URL | Effective date | Confidence |
|---|---|---|---|---|---|
| USPS DIM divisor | 139 | in³/lb | about.usps.com/postal-bulletin/2026/pb22705/html/updt_001.htm | 2026-07-12 | High (official) |
| USPS DIM threshold | 1,728 (1 ft³) | in³ | pe.usps.com/Archive/PDF/DMMArchive20260406/253.pdf | current 2026 | High (official) |
| USPS DIM cap behavior | DIM wt >70lb bills at 70-lb price | — | pe.usps.com/QSG_Archive/PDF/QSG_Archive_20260406/Q120.pdf | current 2026 | High (official) |
| USPS non-rectangular adjustment factor | 0.785 | multiplier | pe.usps.com Q120 QSG | current 2026 | High (official) |
| USPS Nonstandard Length fee (22–30in), Ground Advantage | $4.50 | USD | usps.com/business/verify-postage.htm | 2026 | High (official) |
| USPS Nonstandard Length fee (>30in), Ground Advantage | $10.00 | USD | usps.com/business/verify-postage.htm | 2026 | High (official) |
| USPS Nonstandard Volume fee (>2ft³) | $21.00 | USD | usps.com/business/verify-postage.htm | 2026 | High (official) |
| FedEx/UPS DIM divisor (daily/account rates) | 139 | in³/lb | fedex.com what-is-dimensional-weight.html; ups.com shipping-dimensions-weight | 2026 | High (official) |
| UPS DIM divisor (retail/UPS Store) | 166 | in³/lb | ups.com shipping-dimensions-weight | 2026 | High (official) |
| FedEx Ground max weight | 150 | lb | fedex.com/en-us/shipping/ground.html | 2026 | High (official) |
| FedEx Ground max length | 108 | in | fedex.com/en-us/shipping/ground.html | 2026 | High (official) |
| FedEx Ground max length+girth | 165 | in | fedex.com/en-us/shipping/ground.html | 2026 | High (official) |
| FedEx AH surcharge trigger: longest side | 48 | in | fedex-rates-all-en-ms-2026.pdf (int'l guide restating domestic rule) | 2026 | Medium-High |
| FedEx AH surcharge trigger: 2nd side | 30 | in | same | 2026 | Medium-High |
| FedEx AH surcharge trigger: L+girth | 105 | in | same | 2026 | Medium-High |
| FedEx AH surcharge trigger: weight (US) | 50 | lb | 2021 FedEx surcharge PDF, structurally unchanged | pre-2026, carried fwd | Medium |
| UPS AH trigger: longest side | 48 | in | ups.com avoid-additional-shipping-fees | 2026 | High (official) |
| UPS AH trigger: 2nd side | 30 | in | ups.com avoid-additional-shipping-fees | 2026 | High (official) |
| UPS AH trigger: domestic cubic size | 10,368 | in³ | ups.com avoid-additional-shipping-fees | 2026 | High (official) |
| UPS Large Package trigger: L+girth | 130 | in | ups.com avoid-additional-shipping-fees | 2026 | High (official) |
| UPS Large Package trigger: length | 96 | in | ups.com avoid-additional-shipping-fees | 2026 | High (official) |
| UPS Large Package trigger: cubic size | 17,280 | in³ | ups.com avoid-additional-shipping-fees | 2026 | High (official) |
| UPS Large Package min billable weight | 90 | lb | ups.com avoid-additional-shipping-fees | 2026 | High (official) |
| UPS Over-Maximum Limits weight | 150 | lb | ups.com additional_charges_daily.pdf | 2026 | High (official) |
| NMFC density scale (13 bands) | see table §3 | lb/ft³ → class | nmfta.org FCDC-Procedures-2026.pdf | 2025-07-19 | High (primary, official) |
| NMFC cubic-feet conversion | 1,728 | in³/ft³ | nmfta.org FAQ Doc 3 | n/a (constant) | High (official) |
| Federal max gross vehicle weight (Interstate) | 80,000 | lb | 23 CFR 658.17 | standing federal reg | High (regulatory, not re-fetched this session) |
| Federal tandem-axle max | 34,000 | lb | 23 CFR 658.17 | standing federal reg | High (regulatory) |
| Federal single-axle max | 20,000 | lb | 23 CFR 658.17 | standing federal reg | High (regulatory) |
| Federal max trailer width | 102 | in | 23 CFR 658.15 | standing federal reg | High (regulatory) |
| 53' trailer typical payload | 42,000–45,000 | lb | multiple industry sources (secondary) | 2026 | Medium (industry norm, not regulatory) |
| 53' trailer pallets, straight/turned | 26 / 30 | pallets (48×40 GMA) | multiple industry sources (secondary) | 2026 | Medium (industry norm) |
| 20' container max gross | 30,480 | kg | ISO 668 / maersk.com cargo-weight-limit FAQ | standing standard | High (official ISO + carrier) |
| 40' / 40'HC container max gross | 32,500 | kg | ISO 668 / maersk.com | standing standard | High (official ISO + carrier) |
| 20' container typical payload | ~28,180–28,300 kg (62,126–62,390 lb) | kg/lb | maersk.com cargo-weight-limit FAQ | 2026 | High (official carrier) |
| 40' container typical payload | ~26,700–28,870 kg | kg | maersk.com / gofreight.com | 2026 | High (official carrier) |
| 40'HC container typical payload | ~28,600–28,690 kg | kg | maersk.com | 2026 | High (official carrier) |
| FedEx Ground fuel surcharge formula | 0.25% per $0.09 diesel move (≥$4.99/gal); 0.25% per $0.27 (<$4.99/gal) | % | fedex.com/en-us/shipping/fuel-surcharge.html | 2026 | High (official) |

---

## Rules That Change Yearly/Periodically — Must Be Data, Not Code
1. **All DIM divisors** (USPS just changed 166→139 mid-2026; UPS/FedEx divisors have changed historically too).
2. **USPS Nonstandard/cubic/oversize fee dollar amounts** (and even the cubic-tier count — USPS cut Ground Advantage Cubic Soft Pack tiers from 10 to 5 in the 2026 cycle, per Federal Register doc 2026-09785).
3. **FedEx/UPS Additional Handling, Large Package, Oversize surcharge dollar amounts** — revised annually (Jan effective date) plus mid-year/peak "Demand" surcharges layered on top (FedEx had 3 separate Demand-surcharge windows in Q4 2026 alone).
4. **Fuel surcharge tables** — recalculated **weekly** off DOE diesel/jet-fuel indices; must be fetched live or updated via a scheduled job, never hardcoded.
5. **Peak/holiday temporary surcharges** (USPS 2026 holiday temporary price change, FedEx Demand surcharges) — have their own effective-date windows within the year.
6. **NMFC item-level classifications and the density scale itself** — NMFTA issues periodic dockets (2025-1 was the last major density-scale change); the 13-band table could be revised again.
7. **Carrier-specific LTL accessorial trigger thresholds and $ amounts** (liftgate, residential, limited access, linear-foot rule cutoff) — these are **per-carrier tariff items**, never a single industry constant.
8. **Container tare/payload weights** — vary by container age/manufacturer/carrier fleet; ISO 668 max-gross is stable but actual tare (hence payload) drifts.
