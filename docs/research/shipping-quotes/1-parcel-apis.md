# Parcel Carrier Rate APIs — Findings (EasyPost, USPS, FedEx, UPS)

Researched late Oct 2026. Only facts read on official vendor doc pages are included; URLs cited inline. Unknowns marked `?`.

---

## 1. EasyPost

**Auth / account**: API key via HTTP Basic Auth (`-u "EASYPOST_API_KEY":`). Separate **Test** and **Production** API keys issued on signup. Negotiated/discounted carrier rates only available in Production mode.
Source: https://docs.easypost.com/guides/getting-started

**Registration**: Sign up for a free EasyPost account (https://app.easypost.com/signup). On signup you get immediate access to **Wallet Carrier Accounts** (EasyPost's own discounted carrier accounts, enabled from the Dashboard) OR you can **Bring Your Own Account (BYOA)** by registering directly with the carrier and linking it.
Source: https://docs.easypost.com/guides/getting-started

**Rate endpoint**: Rates are generated automatically when you `POST /shipments` with `to_address`, `from_address`, and `parcel`. Dedicated retrieval endpoints also exist: `POST /beta/rates` (rate-only, no Shipment object, "ideal when wanting to display or compare rates without creating Shipment objects" — rates returned here have no IDs) and `POST /shipments/:id/rerate` (refresh rates on an existing Shipment).
Source: https://docs.easypost.com/docs/shipments/rates

**Minimum request fields**: `to_address` (street1/city/state/zip/country, or just zip+country for a rate estimate), `from_address` (same), `parcel` (`length`, `width`, `height` in inches, `weight` **in ounces**). `carrier_accounts` param can restrict which CarrierAccounts are used for rating.
Source: https://docs.easypost.com/docs/shipments, https://docs.easypost.com/guides/getting-started

**Response fields** (Rate object): `service`, `carrier`, `rate`+`currency` (the purchasable rate), `list_rate`+`list_currency` (carrier's published non-discounted rate), `retail_rate`+`retail_currency` (in-store/no-account rate), `delivery_days`, `delivery_date`, `delivery_date_guaranteed`, `billing_type`, `carrier_account_id`, `mode` (test/production). International-eligible rates may include a `landed_cost` object (duties/taxes/fees).
Source: https://docs.easypost.com/docs/shipments/rates

**Residential flag**: `Address.residential` (true/false/null) — significantly affects which service levels/rates carriers return (e.g. FedEx returns `GROUND_HOME_DELIVERY` only for residential=true, `FEDEX_GROUND` otherwise). Can be set manually or via EasyPost's own Address Verification (AVS); the carrier may still override with its own residential determination.
Source: https://docs.easypost.com/docs/addresses, https://support.easypost.com/hc/en-us/articles/360049662552

**Multi-piece shipments**: Not found as a single-call "N identical cartons" parameter in the Shipment/Rate docs reviewed — EasyPost's `Shipment` object models one `Parcel` per Shipment. `?` whether a batch/multi-piece-shipment rate call exists; EasyPost does offer a separate `Batch` object for many shipments, but that creates N separate shipments, not one multi-piece rate quote. (Not independently confirmed from an official MPS-specific page in this session — mark `?`.)

**Sandbox/Test mode**: Built in — just use the Test API key; rates returned are clearly marked `"mode": "test"` and reflect the real published/retail service names and plausible dollar values, but negotiated discount rates require Production mode.
Source: https://docs.easypost.com/guides/getting-started, https://docs.easypost.com/docs/shipments/rates

**Rate limits**: EasyPost publishes a support article "Rate Limiting and API Reliability" (title confirmed via official Help Center index) — exact numeric limit not read in this session; mark `?`.
Source: https://support.easypost.com/hc/en-us/categories/33484638304909-API-Help (index page only)

**Pricing**: Per the official EasyPost pricing page:
- **Suite (labels, rate shopping, address verification, tracking, insurance)**: Free for up to 3,000 labels/year using Wallet carrier accounts (postage not included; per-label fee beyond that). **BYOCA (Bring Your Own Carrier Accounts)**: $20/month plus a per-label fee. **Enterprise**: custom volume pricing.
- Tracking API: $0.01–$0.03/shipment (separate product). Insurance: 1% of shipment value, $1.00 minimum.
- Rate-only calls (no label purchase) are not separately priced on this page — pricing shown is per-label; rating itself was not shown as a distinct line item, so whether EasyPost charges purely for rate lookups without a label purchase is `?` from this page alone.
Source: https://www.easypost.com/pricing

**SaaS / terms-of-use notes**: EasyPost's Master Customer Agreement prohibits the Customer from "transfer[ring], sell[ing], resell[ing], rent[ing], lease[ing], licens[ing], sublicens[ing], distribut[ing], or otherwise permit[ting] third parties to access or use the EasyPost Products and Services" — i.e. you (the SaaS owner) are the "Customer" and may use EasyPost inside your own product to serve your own end users, but you may not hand out direct EasyPost API/account access to third parties or resell EasyPost itself as a product. Each sub-Account the Customer creates remains the Customer's responsibility for fees/compliance.
Source: https://easypost.pactsafe.io/versions/68d5c7548fd255ccdf5588a1.pdf (Master Customer Agreement)

**LTL/freight**: Not covered by the Rate/Shipment pages reviewed — the EasyPost pricing page lists a separate "Cartonization" product (load/pack planning, via MagicLogic) but no explicit LTL/freight *rate quoting* product was found in official docs read this session. Mark `?` — EasyPost's parcel carrier list (100+ carriers) is parcel-focused; no LTL carrier rate API was confirmed.
Source: https://www.easypost.com/pricing (Cartonization only), https://docs.easypost.com/docs/shipments/rates (carrier list is all parcel/last-mile carriers)

**Official SDKs**: Python, C#/.NET, Go, Java, Node.js, PHP, Ruby — all official, linked from docs.
Source: https://docs.easypost.com/libraries (official `easypost-python` at https://github.com/EasyPost/easypost-python)

**Plain HTTPS/JSON sufficient?** Yes — REST API over HTTPS with JSON (cURL examples throughout docs); client libraries are convenience wrappers only, not required.

---

## 2. USPS (new USPS APIs — apis.usps.com / developers.usps.com)

**Legacy status — CONFIRMED RETIRED**: USPS Web Tools (legacy XML APIs) **was retired effective January 25, 2026**. USPS states platform support is sunsetting and availability "may be degraded or interrupted at any time." All users are directed to migrate to the new REST API platform at developers.usps.com.
Source: https://www.usps.com/business/web-tools-apis/ , https://www.usps.com/business/web-tools-apis/usps-api-migration-powerpoint.pdf

**Auth**: OAuth2, version 3 (`/v3`) client-credentials grant. Register an app in the USPS Developer Portal ("Add App") to get a **Consumer Key** (= OAuth `client_id`) and **Consumer Secret** (= `client_secret`). POST these to the OAuth token endpoint; resulting access token is sent as `Authorization: Bearer <token>` on all V3 API calls. A 401 is returned if the app hasn't been granted access to that resource.
Source: https://devs.usps.com/domesticpricesv3, https://devs.usps.com/Oauth, https://developers.usps.com/faq

**Registration/account required**: Yes — must go through USPS's Customer Onboarding Platform; a Customer Registration user grants the client application access to protected business information (needed for contract/negotiated rates via payment account or permit ID).
Source: https://devs.usps.com/domesticpricesv3

**Environments**: Two base URLs confirmed from the official OpenAPI spec download:
- Production: `https://api.private.usps.com/prices/v3/...` (per-endpoint doc) and `https://apis.usps.com` (general API catalog base)
- Testing Environment for Mailers (TEM): `https://api-tem.private.usps.com/prices/v3/...` and `https://apis-tem.usps.com`
Per the official FAQ: TEM is accessed by appending "-tem" to the base URL and uses your **existing production credentials/accounts**; labels generated in TEM are watermarked and not billed.
Source: https://devs.usps.com/sites/default/files/apidoc_specs/domestic-prices_p_18.yaml, https://developers.usps.com/faq

**Domestic Prices API (Domestic Prices 3.0)**: Returns USPS postage pricing for Parcel Select, Parcel Select Lightweight, Priority Mail, Priority Mail Express, USPS Ground Advantage, Library Mail, Media Mail, Bound Printed Matter. Endpoints: `POST /base-rates/search` (base price for given rate ingredients), `/extra-service-rates/search`, `/total-rates/search` (base + all eligible products/extra services for a mail class — "if all mail classes are needed, use `/total-rates/search`"), plus a letter-rates endpoint.
Required request fields for base-rates/search: `originZIPCode`, `destinationZIPCode`, `weight` (lbs), `length`, `width`, `height` (inches), `mailClass` (enum e.g. `PRIORITY_MAIL`, `USPS_GROUND_ADVANTAGE`), `processingCategory` (`MACHINABLE`/`NONSTANDARD`/etc.).
Response includes `rates[]` with `SKU`, `price`, `weight`, `mailClass`, optional `fees[]`/`extraServices[]`, `priceType` (RETAIL vs contract), `startDate`/`endDate`, `warnings[]`.
Source: https://developers.usps.com/apis, https://devs.usps.com/domesticpricesv3

**International Prices API (International Prices 3.0)**: Covers Global Express Guaranteed, Priority Mail Express International, Priority Mail International, First-Class Package International — same style of request (origin/destination ZIP, weight/dims, processing category, destination rate indicator, mail class, extra services) returning postage + extra-service prices.
Source: https://developers.usps.com/apis (catalog description); endpoint URLs not individually extracted this session — mark endpoint-path detail `?` beyond the catalog description.

**Rate limits**: Confirmed from official FAQ: a **429 "exceeded quota limit" error** exists, enforced per API Product (each API product "limits APIs access by time, scope, and quota"); some products auto-approve, others require admin approval. The **exact numeric quota (requests/hour) was not stated on the official USPS pages read in this session** — mark exact number `?` (third-party migration-guide blogs report "60 requests/hour per app," but that is not an official USPS source and is not independently verified here).
Source: https://developers.usps.com/faq

**Default API Product**: New apps get a default bundle including OAuth, Addresses, Domestic Pricing, International Pricing, Locations, Service Standards, Shipping Options, UserInfo, and Tracking — i.e. Domestic/International Prices are available without extra approval for a standard app.
Source: https://developers.usps.com/faq

**Official SDK**: `?` — no official Python/JS SDK page was found/extracted in this session; USPS's GitHub (`USPS/api-examples`) hosts example code and migration/error-mapping resources per the FAQ, but whether a first-party installable SDK (vs. example snippets) exists is unconfirmed here.
Source: https://developers.usps.com/faq (references github.com/USPS/api-examples for examples/ICD/error inventory, not an SDK per se)

**Plain HTTPS/JSON sufficient?** Yes — REST/JSON (and XML is also offered, per the OpenAPI `application/xml` content type seen in the spec) over HTTPS with OAuth2 bearer tokens; no SDK required.

---

## 3. FedEx (developer.fedex.com)

**Auth**: OAuth 2.0 client-credentials bearer token. `POST /oauth/token` with `grant_type=client_credentials&client_id=<Project API Key>&client_secret=<Project API Secret Key>`. Response: `access_token`, `token_type: bearer`, `expires_in` (standard = 3600 seconds / 1 hour). Token must be regenerated every 60 minutes and sent as `Authorization: Bearer <token>` on every API call.
Source: https://developer.fedex.com/api/en-us/catalog/authorization/docs.html

**Rate and Transit Times API**: Provides rate quotes + transit times for a specific service/origin/destination. Documented features: "Get Quick Rate Quote" (no detailed package description needed), "Transit time," "Detailed Rate Quote" (dims, declared value, duty/tax estimates for domestic + international; duty/tax estimates only for commodities, not documents). Explicitly states: **"the Rate API does not provide rate quotes for FedEx freight services."**
Source: https://developer.fedex.com/api/en-us/catalog/rate/docs.html

**Required input fields**: Official docs state the required inputs for a rate/transit request are **Account Number** + shipment details (origin address, destination address, package dimensions, weight, ship date). So **a FedEx account number is required** to get rates via this API — confirmed on the official page.
Source: https://developer.fedex.com/api/en-us/catalog/rate/docs.html

**LIST vs account rates**: `RateRequestTypes` field controls this — set to `LIST` to receive **both** account-specific and published list rates in one call; omit/other values return account-specific only. `CarrierCode`/`ServiceType` can filter the services/carriers returned.
Source: https://developer.fedex.com/api/en-us/catalog/rate/docs.html

**Response fields**: service code/type, packaging type, commitment/transit details (days, specific-day delivery like Saturday), and rate types returned: **LIST** rates (published), **PREFERRED** (in requested currency), **INCENTIVE** (promotional), **ACCOUNT** (your negotiated rate), plus itemized **Surcharges**, **Discounts**, **Fees and Taxes**. Note on the page: "A rate request does not return route. All rate quotes are estimates only and may differ from the actual invoiced amount."
Source: https://developer.fedex.com/api/en-us/catalog/rate/docs.html

**Multi-piece shipments**: Explicitly supported — "Multiple-Piece Shipment Rates (MPS)" option available for FedEx Domestic/International MPS, Ground MPS, and Express international C.O.D. MPS. Also documents **FedEx Express Multiweight** — multi-piece shipments ≥100 lbs (≥200 lbs for Express Saver) can be rated on total-shipment-weight basis (lowest of per-pound-rate-×-weight or sum of individual package prices is applied). Note: MPS shipments are **not eligible for FedEx One Rate**.
Source: https://developer.fedex.com/api/en-us/catalog/rate/docs.html

**Sandbox vs Production / certification**: FedEx provides a **test environment with test credentials** (test account(s), test API Key, test Secret Key shown on the Project Overview page) for development. To go live you must move the project to **Production** on the Developer Portal (reveals production API Key/Secret), then — for **shipping label** use specifically — complete a formal **certification/validation** process: fill out a "Label Cover Sheet" with account number + production key, generate test labels in the test environment, submit them to FedEx's **Bar Code / Label Analysis Group** for approval, then FedEx enables production credentials for that transaction type and notifies you by email.
For **basic certification** (non-label APIs, e.g. rating): contact your FedEx support rep with your production API Key and the API names needing certification; you get a confirmation once the production key is enabled — a lighter process than label certification.
Source: https://developer.fedex.com/api/en-us/project/certification.html, https://developer.fedex.com/api/en-us/certification/shipper.html

**Address requirements**: Full origin + destination address required (not ZIP-only) — the Rate docs describe "detailed origin address, destination address" as required input; residential-specific handling: note on the page that "packages picked up from a residence may have one additional transit day."
Source: https://developer.fedex.com/api/en-us/catalog/rate/docs.html

**Official SDK**: `?` — not confirmed in this session (FedEx advertises REST/JSON APIs and a Postman/JSON API collection on the Rate docs page; no official Python SDK page was extracted). Plain HTTPS/JSON appears sufficient per the documented JSON API Collection.
Source: https://developer.fedex.com/api/en-us/catalog/rate/docs.html (JSON API Collection mentioned, no SDK language list seen)

---

## 4. UPS (developer.ups.com) — brief, as optional 4th carrier

**Auth**: OAuth 2.0, client-credentials flow. Create an "Application" in the UPS Developer Portal (tied to your UPS Profile/UPS.com ID and one or more Shipper/Account Numbers) to get a **Client ID** and **Client Secret**. POST these to the OAuth token endpoint to receive a bearer `access_token`, sent as `Authorization: Bearer <token>` on subsequent calls (Ship, Track, Rating, etc.).
Source: https://developer.ups.com/get-started

**Credentials needed**: UPS Profile (UPS.com ID) + at least one **UPS Account/Shipper Number** linked to that profile (used by Rating to evaluate shipper-level negotiated-rate incentives) + OAuth Client ID/Secret from the created Application.
Source: https://developer.ups.com/get-started; UPS account number requirement for rate requests also corroborated by UPS's own FAQ PDF ("UPS account number must be included in the rate request").
Source: https://www.ups.com/assets/resources/media/Developer_APIs_Knowledge_Base.pdf

**Rate endpoint**: `POST {base}/api/rating/{version}/{requestoption}` where `requestoption` = `Rate` (single requested service) or `Shop` (all available UPS services for the O/D pair); `Rate` is the only valid option for Ground Freight Pricing requests. Minimum request body: `RateRequest.Shipment.Shipper` (Name, ShipperNumber, Address incl. PostalCode/CountryCode), `ShipTo` address, `ShipFrom` address, `PaymentDetails.ShipmentCharge.BillShipper.AccountNumber`, `Service.Code` (e.g. "03" = Ground), `Package.PackagingType`, `Package.Dimensions` (L/W/H + unit), `Package.PackageWeight` (weight + unit).
Source: UPS's own Postman collection content surfaced via web search of developer.ups.com-hosted API spec (not independently re-extracted via web_extract this session) — treat endpoint path/fields as high-confidence but not re-verified against a live devloper.ups.com HTML page in this pass; mark confidence accordingly.

**Response fields**: `RatedShipment.BaseServiceCharge` (currency+amount), `BillingWeight` (weight+unit — this is UPS's DIM/billable weight), `ItemizedCharges[]` (surcharges by code), `TotalCharges` (currency+amount), `Service` (code/description), `RatedShipmentAlert[]` (e.g. "Your invoice may vary from the displayed reference rates", "No user level discount applied"). No explicit delivery-date field seen for Ground in the Rate response — UPS's own docs note the Time-in-Transit API is needed separately for Ground delivery dates (per the official User Guide PDF).
Source: https://www.ups.com/assets/resources/webcontent/en_GB/ups-dev-kit-user-guide.pdf

**Sandbox / test environment**: UPS provides a **Customer Integration Environment (CIE)** test endpoint (base `wwwcie.ups.com`), explicitly stated to be for **basic UPS request/response validation only — "not meant for any sort of load testing."** Production endpoint is `onlinetools.ups.com`. A Postman Collection is also offered that can test with shipper accounts not linked to your UPS Profile.
Source: https://developer.ups.com/get-started

**LTL/freight**: UPS's own Developer Kit User Guide states the Rating API "provides rates ... for available UPS small package and UPS® Freight LTL service levels," but "Rating for Air Freight requires use of the Gemini APIs" (separate request/approval process). So UPS Rating does cover LTL to some extent per UPS's own guide, unlike FedEx's Rate API which explicitly excludes freight.
Source: https://www.ups.com/assets/resources/webcontent/en_GB/ups-dev-kit-user-guide.pdf

**Official SDK**: `?` — UPS's GitHub org (github.com/UPS-API) hosts OpenAPI specs usable to generate client models, per the official Getting Started guide, but no first-party Python SDK confirmed.
Source: https://developer.ups.com/get-started

---

## Comparison Table

| Vendor | Auth | Creds needed | Rate endpoint | Sandbox | Cost (dev) | SaaS / terms notes | Official SDK |
|---|---|---|---|---|---|---|---|
| **EasyPost** | API key, HTTP Basic | EasyPost account + Test/Prod API key; Wallet carrier accounts auto-enabled or BYOA for others | `POST /shipments` (auto-rates), `POST /beta/rates` (rate-only), `POST /shipments/:id/rerate` | Yes — Test API key, `mode:"test"` on responses, realistic service/price shapes; negotiated rates only in Production | Free up to 3,000 labels/yr (Wallet); BYOCA $20/mo + per-label fee; Enterprise custom. Rate-only (no label purchase) cost not itemized separately on pricing page — `?` | Customer (you) may use it inside your own SaaS for your own end users; may **not** resell/sublicense/redistribute EasyPost access itself to third parties (per Master Customer Agreement) | Python, C#, Go, Java, Node.js, PHP, Ruby (all official) |
| **USPS (new APIs)** | OAuth2 v3, client-credentials bearer token | Consumer Key/Secret from USPS Developer Portal app registration (Customer Onboarding Platform) | `POST /prices/v3/base-rates/search` (+ `/extra-service-rates/search`, `/total-rates/search`) on `apis.usps.com` (prod) / `apis-tem.usps.com` (TEM test) | Yes — TEM env, uses your real prod credentials/account, labels watermarked/unbilled | Pricing not published on dev docs (postage itself billed per use/contract) — `?` | Legacy Web Tools **retired Jan 25, 2026**; must register directly; default API product bundle includes Domestic+International Pricing without extra approval | Not confirmed (`?`); GitHub has examples, not a confirmed first-party SDK |
| **FedEx** | OAuth2 client-credentials bearer token (`/oauth/token`), 1-hr token | Project API Key/Secret from developer.fedex.com + a **FedEx account number** (required for every rate request) | FedEx "Rate and Transit Times API" (exact path not independently re-extracted this session — docs page confirms required fields/behavior, not literal URL) | Yes — test API Key/Secret + test account(s); production requires moving project to Production + (for labels) formal Bar-Code/Label certification; rating-only "basic certification" is lighter (contact support rep) | Not published on dev docs; billed via carrier contract — `?` | Explicitly **excludes freight rate quotes** from this API; LIST vs ACCOUNT rate toggle built in | Not confirmed (`?`); JSON API collection / Postman available |
| **UPS** (optional 4th) | OAuth2 client-credentials bearer token | UPS Profile + Shipper/Account Number + Client ID/Secret from an Application | `POST /api/rating/{version}/{Rate|Shop}` | Yes — CIE (`wwwcie.ups.com`), explicitly **not for load testing**, basic validation only | Not published on dev docs — `?` (tiered "API subscription" app setup mentions "Premium API products" with a pricing summary, but amounts not surfaced) | Rating API covers small package **and** UPS Freight LTL per official User Guide; Air Freight needs separate Gemini API approval | Not confirmed (`?`); OpenAPI specs on UPS's GitHub org |

## Recommended integration approach

For a single app that needs to show live parcel rates for one case at a time, **lead with EasyPost as the aggregator** rather than integrating USPS/FedEx/UPS directly: one OAuth-free API-key integration, one JSON shape (`Rate` object) gives USPS, FedEx, and UPS (and 100+ other carriers) rates simultaneously, a free tier (3,000 labels/yr on Wallet accounts) covers early development and even modest production volume without needing to go through USPS's OAuth onboarding, FedEx's certification process, or UPS's CIE setup, and EasyPost explicitly supports exactly this "display rates without creating a Shipment" pattern via `POST /beta/rates`. The main constraint to respect is EasyPost's anti-resale clause: it's fine for the app to call EasyPost under the app owner's own account and show the resulting price to the app's end users (normal SaaS usage), but the app cannot hand its own EasyPost credentials/account to end users or resell EasyPost access itself — if the product later needs each *end customer* to ship under their *own* negotiated carrier contracts rather than the app owner's blended/Wallet rates, that's when BYOCA (customer brings their own FedEx/UPS/USPS account into EasyPost) or a direct integration becomes necessary.

Going **direct to a single carrier is worth it** mainly when: (a) negotiated/contract rates matter more than convenience and the customer already has a FedEx or UPS account with real discounts they want reflected precisely (EasyPost BYOCA covers this too, but adds EasyPost's own layer/fee); (b) volume is high enough that EasyPost's per-label/BYOCA fee stacking becomes material; or (c) a feature EasyPost doesn't expose is needed — e.g. FedEx's detailed duty/tax estimates or UPS's LTL-inclusive Rating API (EasyPost's LTL/freight support is unconfirmed/likely absent per its carrier list, so **LTL freight-specific quoting should go direct to UPS** rather than EasyPost, pending explicit confirmation EasyPost offers it). Given Tyler explicitly named USPS and FedEx: USPS's new REST API is mandatory going forward regardless of path (Web Tools is dead as of Jan 25 2026), and both USPS and FedEx require a registered account/credentials and (for FedEx) a real account number just to get a rate, so a thin `httpx`-based adapter per carrier is a reasonable fallback/supplement even while EasyPost serves as the default rating path — no new Python dependency is required for any of the four vendors, since all are plain HTTPS/JSON REST APIs and `httpx` (already likely present) is sufficient; official SDKs exist only confirmed for EasyPost (Python included) and are optional conveniences, not requirements.
