# Freight Quote APIs & Marketplaces — Research for Pallet Optimizer "Freight Marketplace Quotes"

Researched late Oct 2026. Official vendor pages only, URLs cited. "?" = couldn't verify from public docs.

---

## 1. FedEx Freight LTL Rate Quote API
- URL: https://developer.fedexfreight.com/ltl-rate-docs , https://developer.fedex.com/api/en-us/catalog/ltl-freight/docs.html
- Modes: LTL only (also MPS/multi-piece). Not FTL/ocean/air.
- Bookable vs indicative: **Bookable** — same rate engine used to generate BOLs/pickups; returns carrier rate + transit, feeds into shipment creation.
- Access model: Self-serve developer portal signup (create org/integration, get Client ID/Secret) — **but** a FedEx Freight account (enabled for LTL) must be linked to the org before calls succeed, and a FedEx account is required to move to production (free to open, no fee). So: self-serve sandbox exploration, but production needs a real FedEx Freight account.
- Auth: OAuth 2.0 (client credentials), Client ID/Secret from the integration.
- Min inputs: Freight Account Number + "Freight Requested Shipment" — origin/dest address, handling units (dims, weight), freight class/density, service options, carrier code (optional).
- Response fields: list of possible rates + location code for pickup scheduling; errors/descriptions on failure.
- Sandbox: **Yes**, dedicated sandbox credentials auto-assigned per project location at signup; browse full catalog/docs with no account.
- Cost: Rate API itself not separately priced in docs found (bundled with FedEx Freight account usage); no public per-call fee disclosed. ("?" on fees beyond carrier/account billing.)
- SaaS terms: Each end-customer would need their own FedEx Freight account linked for production quotes (quotes tied to the account's negotiated rates) — not naturally white-label/multi-tenant without per-tenant FedEx account linkage. ("?" on an explicit multi-tenant/reseller program.)

## 2. Freightquote by C.H. Robinson (API / "Volume API")
- URL: https://www.freightquote.com/technology/b-2-b/ , https://b2b.freightquote.com/ , https://www.freightquote.com/blog/finding-the-best-ltl-rates-with-freightquotes-volume-api-technology/
- Modes: LTL + Volume/partial LTL + truckload ("full suite of freight services").
- Bookable vs indicative: Appears bookable for quote→ship flow (blog cites 40,000+ volume quotes auto-retrieved, converted to booked shipments), but the ecommerce-cart framing suggests consumer-facing calculator quotes feeding checkout, then handoff to Freightquote to execute.
- Access model: **Not self-serve** — "Our API is fast, reliable..." but integration is arranged via Freightquote consultants / custom-solutions team, or via a third-party plugin vendor (Eniture Technology) using a token obtained by submitting a token-request form. No public developer portal/docs found.
- Auth: Customer code + token (per Eniture setup instructions). ?
- Min inputs: ? (not publicly documented — form-request based).
- Response fields: ?
- Sandbox: ? (no public sandbox found).
- Cost: ? (sales-mediated; Eniture plugin has its own subscription tiers, separate from API cost).
- SaaS terms: ? — built for single-shipper ecommerce carts, not documented as multi-tenant.

## 3. uShip — LTL Direct API v2 / LTL Connect
- URL: https://developer.uship.com/about-our-apis , https://developer.uship.com/ltl-direct-api , https://developer.uship.com/shipper-api-guides/ltl-connect-guide , https://developer.uship.com/about-our-apis/faq
- Modes: LTL (LTL Direct / LTL Connect). uShip's broader marketplace also covers truckload/specialty/moving via its general marketplace APIs (not deeply explored here).
- Bookable vs indicative: **Bookable** — "LTL Connect provides access to bookable LTL rates as well as tracking, Bill of Lading and cost retrieval over API"; rate requests → accept a rate → ship.
- Access model: **Self-serve sandbox** — create a free sandbox/testing account at ushipsandbox.com, generate a bearer token immediately (no email verification needed to use API). Production access presumably requires a real account/relationship (not fully detailed on these pages).
- Auth: Bearer token (API key generated in sandbox UI).
- Min inputs: Rate request → listing management → Bill of Lading → tracking (handling units, dims/weight implied by "rate request" object; exact schema in Postman collection, not fully read here).
- Response fields: Rate objects ("Rates represent pricing quotes from carriers for your shipment"); accept-rate endpoint for booking.
- Sandbox: **Yes, explicitly self-serve** — strongest sandbox story of all candidates checked.
- Cost: ? (not disclosed on these pages; likely rev-share/commission typical of uShip marketplace model).
- SaaS terms: Built as a partner/integrator API ("partnerships that make dollars and sense") — explicitly supports integrators providing pricing data to their own customers, suggesting a reseller-friendly model. Still needs per-shipper account linkage for actual booking/contracted rates. ?

## 4. Freightos / WebCargo by Freightos
- URL: https://ship.freightos.com/api/shippingCalculator , https://developers.freightos.com/docs/freightos---freight-estimator/1/overview , https://www.freightos.com/
- Modes: Air, Ocean (FCL/LCL), and trucking — ranges and estimates, not lane-specific booking in the public tier.
- Bookable vs indicative: **Indicative only** for the public APIs — Shipping Calculator API returns **price ranges (min/max)** and transit-time ranges, not single bookable quotes. The **Freight Rate Estimator API** similarly returns "instant freight estimates" (ranges) drawn from marketplace + historical data. Actual **bookable eBooking** (WebCargo Booking API) is partner-gated for forwarders/carriers/TMS under commercial agreements — not open self-service, and not documented in full publicly.
- Access model: Shipping Calculator API — public, **no key required** for public marketplace rates (subject to attribution terms); private "Custom Site" rates need an API key. Freight Rate Estimator / Duties / CO2 APIs are on the developer portal, documented as **beta**, access "provisioned per developer/partner" (not fully open self-serve).
- Auth: None for public Shipping Calculator; API key for Custom Site; partner credentials for others.
- Min inputs: Origin, destination, weight, load type (GET with URL params, or POST XML/JSON for richer requests).
- Response fields: price range (min/max), transit-time range, mode (air/LCL/FCL/trucking).
- Sandbox: Public endpoint itself functions like a sandbox (no key, immediately callable); no separate sandbox called out for the Estimator API.
- Cost: Public Shipping Calculator free (attribution required); Estimator/other APIs pricing not disclosed publicly.
- SaaS terms: Public marketplace rates come with attribution requirements — a SaaS embedding these numbers likely needs to credit Freightos. True bookable multi-tenant booking requires becoming a commercial partner (forwarder/TMS/ERP/RTTV agreement), not simple dev signup.

## 5. project44 — LTL / vLTL Rating & Dispatch APIs
- URL: https://developers.project44.com/api-reference , https://developers.project44.com/api-reference/api-docs/ltl:-quotes/queryltlratequotes , https://developers.project44.com/guides/shippers/initiate/ltl/overview , https://developers.project44.com/guides/shippers/initiate/vltl/overview
- Modes: LTL and Volume LTL (vLTL) rate quoting + dispatch/tendering. project44 also offers truckload/ocean/air **visibility** (not rating) elsewhere in its platform — rating API coverage here is LTL/vLTL specifically.
- Bookable vs indicative: **Bookable** — quote query returns `rateQuotes` from requested Capacity Providers; separate dispatch endpoints create/dispatch the shipment against a chosen quote (vLTL: "Create a Volume LTL Shipment" using the Capacity Provider's quote number).
- Access model: **Not self-serve** — "available to project44 customers and integration partners and all organizations must acquire valid credentials prior to using the web services." Requires a commercial relationship.
- Auth: OAuth2.
- Min inputs: LTL — origin/destination postal codes + (lineItems: totalWeight, packageDimensions L/W/H, freightClass) OR enhancedHandlingUnits (gated, requires account-manager contact). vLTL — same + totalLinearFeet.
- Response fields: `rateQuotes` array (one per capacity provider) with rate + transit time.
- Sandbox: **Yes** — dedicated sandbox API host (`na12.api.sandbox.p-44.com`) plus a downloadable Postman collection with a "Production" and sandbox environment.
- Cost: ? (enterprise-priced, not public).
- SaaS terms: ? — platform is built for shipper/TMS integration; multi-tenant/white-label terms not public; likely needs a partner agreement to resell quotes to a SaaS's own end users.

## 6. ShipEngine (ShipStation API) — LTL add-on
- URL: https://www.shipengine.com/docs/ltl/quote/ , https://www.shipengine.com/docs/ltl/connect-carrier/ , https://www.shipengine.com/docs/ltl/supported-carriers/ , https://help.shipengine.com/hc/en-us/articles/19326502173851
- Modes: LTL (quote + spot-quote), on top of ShipEngine's core parcel multi-carrier API.
- Bookable vs indicative: Quote returns a `quote_id` that must be supplied at pickup scheduling — so it's a **locked, bookable-style quote** tied to your own connected LTL carrier account's contracted rates (not a marketplace of unrelated carriers).
- Access model: Requires you to **already have/connect your own LTL carrier account(s)** via `POST /v-beta/ltl/connections/{carrier}` with your carrier-issued credentials — ShipEngine doesn't supply its own LTL carrier network/rates by default; it's a pass-through to carriers you're contracted with. Still, API-key signup for ShipEngine itself is self-serve.
- Auth: ShipEngine API-Key header.
- Min inputs: `carrier_id` (your connected LTL carrier), `shipment` object, `shipment_measurements` (dims/weight as loaded).
- Response fields: quote with `quote_id`; some carriers also support "Freight Spot Quote."
- Sandbox: ? (not explicitly called out on these pages, but ShipEngine broadly offers test API keys for its core parcel API).
- Cost: LTL billed as **usage add-on** on top of plan: e.g. Freight Quote $0.085–$0.10/call, Freight Spot Quote $0.85–$1.00/call, Freight Track $0.0085–$0.01/call, Freight Documents $0.85–$1.00/call (tiered by monthly volume).
- SaaS terms: Since each end-customer must connect their own LTL carrier account(s), this is naturally multi-tenant/white-label-friendly for a SaaS (each tenant brings their own carrier creds) — good fit if the optimizer's users already have LTL carrier accounts, poor fit if they want "marketplace" rates with no accounts.

## 7. Loadsmart — ShipperGuide API
- URL: https://developer.loadsmart.com/docs/shipperguide/overview/getting-started , https://developer.loadsmart.com/docs/ , https://loadsmart.com/about/ , https://blog.loadsmart.com/2016/10/25/loadsmart-launches-quote-book-api-for-full-truckload-ftl
- Modes: **Full truckload (FTL)** primary (quote & book instant pricing since 2016); ShipperGuide TMS is described as "multimodal" — LTL/intermodal coverage not confirmed in detail here.
- Bookable vs indicative: **Bookable** — "instant pricing/booking," quote→book flow; webhook-driven marketplace also lets Rate Providers bid on shipper quote requests in near-real-time.
- Access model: Public developer portal (developer.loadsmart.com) with production (`api.loadsmart.com`) and **sandbox** (`api.sandbox.loadsmart.com`) hosts and a Postman collection. Loadsmart's own marketing states: **"ShipperGuide has a free plan, and ShipperGuide Instant Rates are free to use with no contract and no sales call"** — the most explicit self-serve, no-sales-call claim found among FTL options. Carrier/rate-provider side historically onboarded via api@loadsmart.com.
- Auth: JWT (RS256, RSA 4096) — Application-JWT or User-JWT, short-lived tokens (~1 min) via Authorization header.
- Min inputs: ? exact schema not read in depth, but truckload quoting typically needs origin/dest, equipment type, weight, pickup date.
- Response fields: ? (quote amount, carrier/load offer objects per ShipperGuide docs — not read in full).
- Sandbox: **Yes**, dedicated sandbox base URL.
- Cost: "Free to use with no contract" for ShipperGuide Instant Rates (per Loadsmart's own about page); managed transportation/Loadsmart AI priced on volume.
- SaaS terms: ? not explicit, but public "no sales call" framing is favorable for an agent-built integration.

## 8. Uber Freight — Brokerage Quote API (`/v2/freight/loads/quotes`)
- URL: https://freightapis.dev/guides/uber-freight-api (third-party but detailed) , https://learn.microsoft.com/en-us/connectors/uberfreight/ , https://developer.uber.com/
- Modes: **FTL, LTL, and Intermodal (IMDL)** in v2 quote endpoint (`shipping_modes`); legacy v1 is FTL-only (deprecating).
- Bookable vs indicative: Returns `uber_quote_id`/`uber_quote_uuid`, `expiration_time_utc`, and `rate_details.all_in_rate` — a locked, **bookable spot quote** that converts to a tender.
- Access model: **Not self-serve** — register an "Other Applications" (hybrid) app type on developer.uber.com, then email Uber Freight support with your client ID/company name requesting the `freight.loads` scope; Uber replies in ~1–2 business days with a test `customer_id`. Gated but lightweight (email-approval, not a sales process requiring a contract per se).
- Auth: OAuth 2.0 client credentials (bearer token), scope `freight.loads`.
- Min inputs: `customer_id`, `shipping_modes`, `requirements.vehicle_type`/weight, `stops[]` (pickup/dropoff addresses, appointment windows), `stops[].items[]` (package_count, weight, freight_class, dimensions for LTL).
- Response fields: `uber_quote_id`, carrier_name, shipping_mode, service_level, `expiration_time_utc`, transit_estimate, `rate_details.all_in_rate` + line items.
- Sandbox: **Yes** — `sandbox-api.uber.com` for brokerage APIs.
- Cost: ? not publicly priced (brokerage-style, presumably margin-in-rate rather than API fee).
- SaaS terms: ? not public; approval is per-organization (one `customer_id`), so multi-tenant resale would need clarification from Uber Freight support.

## 9. Flock Freight — FlockDirect Spot Rate API
- URL: https://www.flockfreight.com/company/press-releases/flock-freight-announces-new-api-integration-for-instant-flockdirect-spot-rates , https://apis.io/providers/flock-freight/
- Modes: **Shared Truckload (STL)** — pooled partial-truckload shipments priced/sold as truckload-equivalent service (not classic LTL/FTL/ocean/air).
- Bookable vs indicative: Press release describes "instant FlockDirect spot rates" integrated into Oracle OTM — implies bookable/tenderable quotes, not just estimates.
- Access model: No public self-serve developer portal/docs found; current public integration is via **Oracle Transportation Management (OTM)** native connector, suggesting partner/TMS-mediated access rather than a standalone public API signup.
- Auth / inputs / response fields / sandbox / cost: **?** — not publicly documented outside the OTM integration announcement.
- SaaS terms: ? — no evidence of open self-serve API for third-party SaaS integration as of this research.

## 10. Echo Global Logistics — EchoSync API Suite
- URL: https://www.echo.com/technology/integrations/echosync/documentation/
- Modes: LTL, Truckload (TL), and Partial Load. Customer API = TL/partial quoting; Partner-Connect API = LTL rating + load creation (LTL/TL/Partial); Carrier API = load-board/bidding (not quoting for shippers).
- Bookable vs indicative: Describes "rapid access to competitive truckload quotes and rates 24/7/365" — appears bookable (ties into load creation/tracking).
- Access model: **Not self-serve** — "Existing partners can request an API key through your sales rep or by emailing info@echo.com." Requires existing partner relationship.
- Auth: OAuth 2.0 bearer tokens via an Authorizer API.
- Min inputs / response fields: ? (OpenAPI specs referenced via SwaggerHub org, not read in full here).
- Sandbox: ? not mentioned on the documentation landing page.
- Cost: ? (enterprise/partner-negotiated).
- SaaS terms: ? — access is explicitly partner-gated, no indication of multi-tenant/white-label program.

## 11. Priority1 (P1) — LTL/TL/Parcel (Cabotage) Rate Quote API
- URL: https://api.priority1.com/about , https://dev-api.priority1.com/openapi/v2.json , https://www.cargoson.com/en/integrations/priority-1/api-documentation
- Modes: LTL (primary, confirmed via OpenAPI: `/v2/ltl/quotes` "Create a Quote"), also Truckload and a Parcel/"Cabotage" parcel-rate feature for select customers.
- Bookable vs indicative: Multi-carrier **rate quotes with transit times** returned per request; "suggested class" endpoint also computes freight class from weight/dims. Looks like a genuine rating step preceding booking/dispatch (full LTL lifecycle per "About" page: rate, dispatch, track, documents).
- Access model: **Not self-serve** — "To obtain access or for more information, please contact your Priority1 sales representative." (Direct account also reachable third-party via Cargoson's unified TMS API, which itself is a paid multi-carrier aggregator — not a P1 workaround for self-serve.)
- Auth: Header-based API key (`X-API-KEY`).
- Min inputs: `originZipCode`/city/state, `destinationZipCode`, `items` (handling units), optional accessorial codes (e.g., `"APPT"`).
- Response fields: `id`, `rateQuotes[]` with `carrierName`, `carrierCode`, `serviceLevel`, `effectiveDate`/`expirationDate`, `rateQuoteDetail.total`, charge line items.
- Sandbox: dev-api subdomain (`dev-api.priority1.com`) exists publicly (OpenAPI spec reachable without auth), suggesting a sandbox tier, though account/credential issuance is sales-mediated.
- Cost: ? (sales-negotiated).
- SaaS terms: ? not public.

## 12. FreightCenter — API Development Kit
- URL: https://www.freightcenter.com/help/api-developer-kit/
- Modes: LTL, truckload, rail, ocean, air (per FreightCenter's own description of its quote calculator — broad multimodal coverage), via pass-through to 50+ carrier web APIs under the hood.
- Bookable vs indicative: ? — site positions it as rate integration for shopping carts; FreightCenter's own FAQ is contradictory/thin.
- Access model: **Confusing/weak** — FreightCenter's own page states "Does FreightCenter Provide API Services? No, however, our developers can work with your API Development team to complete the integration process," while also describing an "open-source Freight Rating API" reachable by emailing sales. Effectively **not self-serve**, requires direct contact with FreightCenter's software/sales team.
- Auth / inputs / response / sandbox / cost / SaaS terms: **?** — no public technical docs found.

## 13. SMC3 CzarLite / RateWare XL — LTL base rates (benchmark, not bookable)
- URL: https://www.smc3.com/czarlite.htm , https://www.smc3.com/czarlitexl-shippers.htm , https://www.smc3.com/knowledge-hub/brochures/COR22_Product_Catalog.pdf
- Modes: LTL only.
- Bookable vs indicative: **Indicative / benchmark only** — CzarLite is explicitly a carrier-neutral *base rate* used as a negotiation benchmark ("gets the conversation started"), not a live bookable carrier quote. RateWare XL is the rating engine that applies individual carriers' discounts/FAK/minimums on top of CzarLite to produce an actual priced quote; "SMC3 LTL APIs" (separate product) layer on PRO# assignment, pickup/delivery scheduling, tracking, and invoicing for those who have carrier-specific rate agreements loaded.
- Access model: Enterprise license (RateWare XL library of 3,000+ carrier data modules) — **not self-serve**, sold/implemented via SMC3 sales.
- Auth / inputs / response / sandbox / cost: ? not public — described only in brochures, no public API reference found.
- SaaS terms: Positioned for shippers/carriers/3PLs/LSPs embedding SMC3 data into their *own* platform ("SMC3's API solutions allow... customers to integrate directly to freight transportation carriers") — so multi-tenant embedding is plausible but licensing terms are not public, and class-vs-density base rates now both supported post-2025 NMFC change (explicitly: "both class and density pricing").

## 14. DAT RateView / DAT iQ — market-rate benchmarking (NOT bookable quotes)
- URL: https://www.dat.com/rateview , https://www.dat.com/solutions/truck-load-rates , https://www.dat.com/solutions/freight-bidding
- Modes: Truckload (van/reefer/flatbed/heavy-haul) and some LTL rate benchmarking; also powers DAT load-board bid guidance.
- Bookable vs indicative: **Market rate data only, not a bookable quote** — built from $1T of real transaction invoices to show "what brokers/shippers are actually paying," used for bid pricing and benchmarking, not to produce a carrier-specific bookable rate.
- Access model: Subscription product (DAT iQ / RateView), "Analytics Services" page mentions "API integrations" as an enterprise add-on — not self-serve; sales-mediated.
- Auth / inputs / response / sandbox / cost: ? — no public developer docs found; API access appears bundled into enterprise DAT iQ contracts.
- SaaS terms: Useful as a *second-opinion market-rate overlay* next to a bookable FTL quote, not a replacement — ? on multi-tenant resale terms.

## 15. Greenscreens.ai (now Triumph Intelligence) — truckload rate prediction API
- URL: https://apis.io/providers/green-screens-ai/ , https://www.saaskart.co/software/greenscreens-ai , https://marketplace.truckstop.com/partners/greenscreens-ai-llc
- Modes: Truckload (spot/network/long-term rate **predictions**, not carrier-sourced bookable quotes).
- Bookable vs indicative: **Indicative/predictive only** — AI-predicted buy/sell rates and market intelligence, explicitly for bid/pricing guidance, not a bookable carrier quote; includes a quotes/pricing-rules module for the broker's *own* quoting workflow, not a marketplace of carrier offers.
- Access model: OAuth2 client-credentials gateway; 12 OpenAPI docs published openly at connect.greenscreens.ai (documentation is public/readable), but production API access (`api.greenscreens.ai`) requires a commercial subscription — not free self-serve signup.
- Auth: OAuth2 client credentials.
- Min inputs: Lane (origin/dest), equipment type, implied by "lane rate prediction" — exact schema not read in full.
- Response fields: predicted rate (buy/sell), confidence, market intelligence fields.
- Sandbox: ? not explicit, though public OpenAPI specs suggest a dev-friendly posture.
- Cost: Subscription, enterprise-priced (freight-broker tool); ? exact numbers not public.
- SaaS terms: ? — built for brokers pricing their own freight, not obviously licensable as a quote feed for an unrelated SaaS's end users.

## 16. EasyPost — no true LTL marketplace product
- URL: https://www.easypost.com/shipping-api/ , https://docs.easypost.com/ , https://www.easypost.com/partners/kuehne-nagel
- Modes: Primarily **parcel** (100+ carriers: USPS/UPS/FedEx/DHL etc.). An "LTL+" product exists via a **Kuehne+Nagel partnership** for "live freight rates at checkout," not EasyPost's own LTL rate engine.
- Bookable vs indicative: Parcel side is bookable (rate→buy→track). LTL+ is a bolted-on partner integration, not core EasyPost API — insufficient public detail to call bookable/indicative confidently.
- Access model: EasyPost core API is the most self-serve of everything reviewed — free account, immediate test + production API keys, no sales call, documented end-to-end in minutes. LTL+ specifically requires the Kuehne+Nagel partnership path — unclear if separately self-serve.
- Sandbox: **Yes** — explicit test API key. 
- Cost: Free account/sandbox; production pricing per EasyPost's standard plans (not quoted on these pages).
- SaaS terms: EasyPost is itself a reseller-friendly platform (built for other platforms to embed), suggesting good multi-tenant fit — but **not useful for pallet-level LTL quoting** since its core strength is parcel, and LTL+ is a narrow bolt-on, not a general LTL marketplace API.

---

## NMFC 2025 Density-Based Classification Change — confirmed
- URL: https://help.nmfta.org/hc/en-us/articles/32790591446427-NMFC-Classification-FAQs , https://nmfta.org/wp-content/media/2025/01/FCDC-Procedures-2025.pdf , https://www.fedex.com/content/dam/fedex/us-united-states/freight/upload/NMFC_changes_5_2.pdf , https://arcb.com/blog/freight-class-and-nmfc-code-basics
- Confirmed: On **July 19, 2025** (Docket 2025-1), NMFC classification moved from a mostly commodity-based system to a **density-based 13-subprovision scale** (expanded from 11), adding new low classes **50 and 55** for very dense freight. Density = weight(lbs) ÷ [L×W×H(in) ÷ 1728].
  - Sub 1: <1 pcf → Class 400 ... Sub 13: ≥50 pcf → Class 50 (full 13-row table captured above under FedEx/ARCB sources).
- **Do APIs now accept density instead of class?** Mixed, confirmed from live docs:
  - **Priority1 API** has a dedicated `/v2/ltl/quotes/suggestedclass` endpoint that computes the suggested class *from weight and dimensions* — i.e., you can send dims/weight and it derives class, rather than requiring you to pre-know the class.
  - **SMC3 CzarLite** explicitly states it "support[s] both class and density pricing" — i.e., its base-rate engine now accepts density-based inputs directly.
  - **project44** LTL/vLTL quote APIs still require `freightClass` as a required field per handling unit (dimensions are also sent, but the documented schema did not show a "density" input replacing class as of this check) — class-centric as published.
  - **FedEx Freight** still centers on freight class/NMFC item in its public Freight Classification Tool, with density used as a *calculator aid* to arrive at the class you then enter — not a direct density input to the Rate API itself (per public docs reviewed).
  - General industry guidance (ExFreight, Cartage.ai, ARCB, Freightquote) converges on: compute density from measured per-handling-unit dimensions + weight, map to the new 13-tier scale to get class, and most LTL rate APIs still key off **class** as the rating input, with density calculators as a pre-processing step rather than the API itself accepting raw density. A pallet optimizer should therefore plan to **compute class from its own known cube+weight using the public 13-tier table**, then pass `freightClass` into most carrier/API calls — treating "density" as an internal derived field, not assuming every API will accept it directly.

---

## Comparison Table

| Provider | Modes | Bookable? | Access model | Min inputs | Sandbox | Cost | SaaS/multi-tenant terms |
|---|---|---|---|---|---|---|---|
| FedEx Freight LTL API | LTL | Yes | Self-serve dev portal; FedEx Freight account needed for production | Account #, origin/dest, handling units, class | Yes (auto-issued) | Not public (bundled w/ account) | Needs per-tenant FedEx account; not natively white-label |
| Freightquote (C.H. Robinson) | LTL, volume LTL, TL | Likely (quote→ship) | Sales/consultant or Eniture plugin; no public dev portal | ? | ? None found | ? (plugin has tiers) | ? Not documented for multi-tenant |
| uShip LTL Direct/Connect | LTL | Yes | **Self-serve sandbox** (ushipsandbox.com), production needs account | Rate request object (dims/weight implied) | **Yes, explicit** | ? | Partner/integrator-friendly framing |
| Freightos Shipping Calculator / Estimator | Air, Ocean FCL/LCL, trucking | **No** (ranges only); booking is partner-gated (WebCargo) | Public, no-key endpoint for calculator; portal APIs "provisioned per partner," beta | Origin, dest, weight, load type | De facto (public, no key) | Free (public); others undisclosed | Attribution required; real booking = commercial partner deal |
| project44 LTL/vLTL Quotes | LTL, vLTL | Yes | **Not self-serve** — customers/partners only, credentials required | Origin/dest ZIP, lineItems (weight, dims, freightClass) | **Yes**, dedicated sandbox host + Postman | Enterprise, not public | ? Not public |
| ShipEngine LTL | LTL | Quote tied to your own connected carrier accounts | Self-serve ShipEngine signup; must connect your own LTL carrier creds | carrier_id, shipment, shipment_measurements | ? (core API has test keys) | Per-call: $0.085–$0.10 (quote), $0.85–$1.00 (spot) | Good multi-tenant fit if each tenant brings own carrier account |
| Loadsmart ShipperGuide | FTL (primary) | Yes | **Public portal, "free... no contract, no sales call"** | ? (lane, equipment, weight typical) | **Yes**, dedicated sandbox host | Free for Instant Rates | ? not explicit, favorable framing |
| Uber Freight Brokerage API | FTL, LTL, Intermodal | Yes | Email-approval (`freight.loads` scope), ~1-2 day turnaround, no sales call needed | customer_id, shipping_modes, stops[], items[] | **Yes** (sandbox-api.uber.com) | ? not public | ? per-org approval; multi-tenant resale unclear |
| Flock Freight FlockDirect | Shared/pooled truckload (STL) | Likely yes | No public self-serve API; OTM-partner integration only | ? | ? | ? | ? |
| Echo Global Logistics EchoSync | LTL, TL, Partial | Likely yes | **Not self-serve** — email/sales-rep only | ? | ? | ? | ? Partner-gated |
| Priority1 API | LTL (+TL, Cabotage parcel) | Yes | **Not self-serve** — sales rep contact | originZip, destZip, items, accessorial codes | Public dev-api subdomain exists | ? | ? |
| FreightCenter | LTL/TL/rail/ocean/air (pass-through) | ? | **Not self-serve** / contradictory own docs | ? | ? | ? | ? |
| SMC3 CzarLite/RateWare XL | LTL | **No** (base-rate benchmark, not carrier quote) | Enterprise license, sales-mediated | ? | ? | ? | Embeddable by shippers/3PLs per marketing; terms not public |
| DAT RateView/iQ | TL (+ some LTL) | **No** (market-rate data, not bookable) | Subscription + enterprise API add-on | ? | ? | ? | ? |
| Greenscreens.ai | TL | **No** (rate prediction/intelligence) | OAuth2, public OpenAPI docs, paid subscription | Lane, equipment | ? | Subscription, not public | ? Built for brokers' own pricing, not obviously resellable |
| EasyPost (+LTL+ via Kuehne+Nagel) | Parcel (core); LTL via partner bolt-on | Parcel: yes | **Most self-serve overall** for parcel; LTL+ via partner path | to/from address, parcel dims/weight | **Yes**, explicit test keys | Free sandbox; paid production | Reseller-friendly for parcel; not a general LTL/TL marketplace |

---

## Ranked Recommendation

**(a) Domestic US LTL pallets — integrate first: uShip LTL Direct/Connect, then FedEx Freight LTL API as a second source.**
- uShip wins on build-ability for an agent without sales calls: a genuinely self-serve sandbox (create account, generate bearer token immediately, no email verification gate) with bookable rates, BOL, and tracking — the only LTL candidate with that combination publicly confirmed.
- FedEx Freight is the strongest *production-grade* second/fallback source: fully documented, OAuth2, auto-issued sandbox credentials, no-account-needed doc browsing — but production quotes require linking a real FedEx Freight account, so it's better layered in once the optimizer's users (or the SaaS itself) have an account, rather than as the very first integration.
- Avoid for v1: project44, Priority1, Echo, FreightCenter — all explicitly sales/partner-gated with no public self-serve path; ShipEngine LTL is viable *only* if end users already hold their own LTL carrier accounts (good later as a "bring your own carrier" option, not a good zero-setup first source).

**(b) Full truckload (FTL) — integrate first: Loadsmart ShipperGuide, then Uber Freight brokerage API as a second source.**
- Loadsmart is the standout: a public developer portal, dedicated sandbox host, JWT-based auth usable programmatically, and Loadsmart's own marketing claim that "Instant Rates are free to use with no contract and no sales call" — exactly the low-friction profile this build needs.
- Uber Freight is a strong second: real sandbox (`sandbox-api.uber.com`), modern OAuth2/scopes, and a lightweight (email-based, ~1-2 business day) approval rather than a full sales cycle — more friction than Loadsmart but still agent-tractable, and it also covers LTL/intermodal as a bonus.
- Use DAT RateView / Greenscreens.ai only as a *market-rate sanity-check overlay* later (e.g., "is this quote in line with the market"), never as the primary bookable-quote source — both are explicitly non-bookable rate intelligence products behind enterprise subscriptions.

**(c) International containers (ocean FCL/LCL, air) — integrate first: Freightos Shipping Calculator API (public, keyless) for indicative ranges; defer bookable ocean/air to a commercial Freightos/WebCargo partner agreement.**
- Freightos's public Shipping Calculator is the only ocean/air option in this survey that is callable with **zero credentials** today — a perfect fit for an agent-built MVP that just wants to show users a realistic price/transit-time *range* for a 20'/40'/40'HC/45'HC container or air shipment alongside the optimizer's load plan.
- True bookable international quotes (WebCargo eBooking, 55+ carriers) require becoming a forwarder/carrier/TMS partner under a commercial agreement — explicitly not self-serve — so plan international container "quotes" as **indicative-range display only** in phase 1, with a clear "estimate, not a bookable rate" label, and revisit a partner agreement once there's a committed international-shipping user base to justify the sales process.

**Cross-cutting note on NMFC 2025:** build freight class internally from the public 13-tier density table (density = weight ÷ cube) rather than assuming any given API accepts raw density — most LTL rate APIs reviewed (project44, FedEx) still key off `freightClass` as the primary rating field, with density as a pre-processing/derivation step; only SMC3's CzarLite explicitly rates on density directly, and Priority1 offers a "suggested class" helper endpoint that derives class from dims/weight for you.
