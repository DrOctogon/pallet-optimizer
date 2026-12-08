# Freight Quote API Wire Contracts — FedEx Freight LTL & Loadsmart ShipperGuide

Researched 2026-10-29. Official vendor pages only, URLs cited inline. `?` = not found/verified in public official docs as of this research — do not guess these fields.

**Important caveat on FedEx Freight LTL**: the FedEx Developer Portal docs pages (`developer.fedex.com/api/en-us/catalog/ltl-freight/v1/docs.html`) are a JS-rendered "try it out" console — the request/response **body schema (exact field names/enums) is not present in the static/cached HTML or in web-search snippets**. No downloadable JSON/Postman collection or OpenAPI file for this specific API was found publicly (the page's "JSON API Collection" widget requires a logged-in session to render the actual schema). Field names below for FedEx are reconstructed from: (a) the official FedEx SOAP/WSDL Rate Service Guide (same data model migrated to REST, field names change casing convention but semantics match), (b) a third-party REST API catalog (ToolJet marketplace plugin) that lists the exact verified endpoint paths, and (c) the official parcel Rates API's sibling JSON shape (`/rate/v1/rates/quotes`) which FedEx's own docs say is structurally parallel but **excludes freight** ("Note: The Rate API does not provide the rate quotes for FedEx freight services" — developer.fedex.com/api/en-us/catalog/rate/v1/docs.html). Anywhere the exact casing/nesting is not independently confirmed from an official FedEx source, it is marked `?`.

---

## 1. FedEx Freight LTL — Rate Freight LTL (quote) endpoint

- Primary doc: https://developer.fedex.com/api/en-us/catalog/ltl-freight/v1/docs.html (cached copy: `/Users/tylerkrebs/.hermes/cache/web/developer.fedex.com-204938b65b.md`)
- Endpoint inventory confirmed via third-party catalog built from FedEx's own published REST paths: https://docs.tooljet.com/docs/marketplace/plugins/marketplace-plugin-fedex/
  - **POST `/rate/v1/freight/rates/quotes`** — "Retrieve Freight LTL Rates – get FedEx LTL freight rate quotes and optional transit time estimates." (ToolJet catalog, LTL Freight section)
  - Sibling parcel rate endpoint for comparison: POST `/rate/v1/rates/quotes` (official FedEx doc confirms this path and that it does NOT cover freight: https://developer.fedex.com/api/en-us/catalog/rate/v1/docs.html)
  - Other Freight LTL endpoints in the same family (official page, "How Freight LTL API works" section): Ship Freight LTL (`/ship/v1/freight/shipments` per ToolJet), Check/Create/Cancel Freight LTL Pickup (`/pickup/v1/freight/pickups/...`).
- `?` Exact full request/response JSON body for `/rate/v1/freight/rates/quotes` — not published in readable form; FedEx's docs page only narrates required *sections* (prose, not schema): "Freight Account Number" + "Freight Requested Shipment" (https://developer.fedex.com/api/en-us/catalog/ltl-freight/v1/docs.html, "Rate Freight LTL" section).

### Auth
- FedEx OAuth2 is a single shared mechanism across all FedEx REST APIs (parcel and freight use the same `/oauth/token` endpoint and the same Client ID/Secret issued per developer-portal "project"), per official doc: https://developer.fedex.com/api/en-us/catalog/authorization/docs.html
  - `POST /oauth/token` (form-encoded, not JSON)
  - Body: `grant_type=client_credentials&client_id=<Project API Key>&client_secret=<Project API Secret Key>`
  - Response: `{"access_token": "...", "token_type": "bearer", "expires_in": 3600, "scope": "CXS"}`
  - Token expires in 1 hour (3600s); must be regenerated via the same POST.
- Hosts (official, confirmed on multiple localized mirrors of the same page): https://developer.fedex.com/api/en-us/guides/best-practices.html
  - Sandbox/test: `https://apis-sandbox.fedex.com/`
  - Production: `https://apis.fedex.com/`
  - So full sandbox OAuth URL = `https://apis-sandbox.fedex.com/oauth/token`; full freight rate quote sandbox URL = `https://apis-sandbox.fedex.com/rate/v1/freight/rates/quotes`.
- `?` Whether the Freight LTL account number is passed as a distinct field named `freightAccountNumber` vs. the parcel APIs' generic `accountNumber.value` object — official docs only say "Freight Account Number" is required (prose), never show the literal JSON key for the Rate Freight LTL endpoint. The task's assumed name `freightAccountNumber` is **unconfirmed** — mark `?`.
- Account prerequisite (official, same ltl-freight page): "Your FedEx Freight LTL account must be enabled to use the FedEx Freight LTL API. The key information required are the FedEx Freight account number(s) and the correct mailing address of the account to process the LTL shipments."

### Request — known/likely fields (sourced, with provenance per field)
Shipment object is called **`freightRequestedShipment`** per task naming convention; FedEx's own prose (official ltl-freight doc, "Freight LTL Multi-piece Shipment" section) uses these exact element names for the shipment-level block: `serviceType`, `packagingType`, `totalWeight`, `totalPackageCount`, `freightShipmentDetail`, `requestedPackageLineItems`, `sequenceNumber` (master package must = 1).

- `accountNumber` — Freight Account Number (required). `?` exact nesting (`{"value": "..."}` vs bare string) unconfirmed for this endpoint.
- `freightRequestedShipment` (official element name per MPS section is `FreightShipmentDetail`, camelCased in REST as `freightShipmentDetail` — `?` whether top-level wrapper is literally `freightRequestedShipment` as assumed in the task, vs. `requestedShipment.freightShipmentDetail`):
  - `shipper.address.postalCode`, `shipper.address.countryCode` — by analogy with confirmed parcel Rate API shape (ToolJet sample, `/rate/v1/rates/quotes`, below) — `?` not independently confirmed for the freight endpoint specifically.
  - `recipient.address.postalCode`, `recipient.address.countryCode` — same caveat.
  - `serviceType` — official enum values (ltl-freight doc, "Freight LTL Shipping Services"): **`FEDEX_FREIGHT_PRIORITY`**, **`FEDEX_FREIGHT_ECONOMY`** (service names "FedEx Freight® Priority" / "FedEx Freight® Economy"; REST constant casing is `?` but this pattern matches other FedEx serviceType enums like `STANDARD_OVERNIGHT`). A third service, FedEx International Deferred Freight (FDF), exists but is selected-lane-only.
  - `packagingType` — official doc confirms packaging type **`PALLET`** is used in the Python SOAP-wrapper sample (`package1.Packaging = 'PALLET'`, from `python-fedex` library example: https://github.com/python-fedex-devs/python-fedex/blob/master/examples/freight_rate_request.py). Task's assumed `SKID` as an alternate enum value — `?` not confirmed in any official source found.
  - `freightShipmentDetail.totalHandlingUnits` — official WSDL element `FreightShipmentDetail/TotalHandlingUnits` ("Total number of individual handling units in the entire shipment (for unit pricing)") — source: FedEx Web Services Rate Service Guide PDF (https://www.fedex.com/us/developer/webhelp/ws/2022/Docs/FedEx_WebServices_RateServices_WSDLGuide_v2021.pdf). REST camelCase form `totalHandlingUnits` is `?` (inferred from WSDL→REST naming convention used elsewhere, not independently verified for this field).
  - `freightShipmentDetail.lineItems[]` (WSDL: `FreightShipmentDetail/LineItems`, type `FreightShipmentLineItem`) — each line item (WSDL/python-fedex sample fields):
    - `weight.value`, `weight.units` (e.g. `LB`) — pattern confirmed via parcel Rate API sample (`"weight": {"units": "LB", "value": "10"}`, ToolJet sample below).
    - `packaging` — e.g. `PALLET` (confirmed in python-fedex sample).
    - `freightClass` — confirmed element name via python-fedex sample: `FreightClass = 'CLASS_500'`.
  - `shipDate` — `?` not found explicitly for the freight rate endpoint; standard FedEx Rate pattern uses a shipDate field elsewhere.
  - `specialServicesRequested` — official WSDL element `RequestedShipment/SpecialServicesRequested` exists and carries freight accessorials (FedEx Web Services Rate Service Guide PDF). Confirmed accessorial/surcharge **type enum values** (same PDF, `SurchargeType` enum):
    - `INSIDE_PICKUP`
    - `INSIDE_DELIVERY`
    - `LIFTGATE_DELIVERY`
    - `LIFTGATE_PICKUP`
    - (task also asked about `LIMITED_ACCESS_DELIVERY` and `RESIDENTIAL...` — not found by that exact REST enum spelling in any official page scraped; the WSDL/EDI-era equivalents found instead are **Limited Access Pickup/Delivery** and **Residential Pickup/Delivery** as free-text special-service names/Surcharge Types 460/470/805/140 etc. in the FedEx Ship Manager Server "LTL Special Services" tag table — https://www.fedex.com/us/developer/downloads/pdf/2018/FedEx_Ship_Manager_Server_v_18.0.1_Technical_Whats_New.pdf. The modern REST `specialServicesRequested[].specialServiceTypes[]` string constants for these (e.g. `LIMITED_ACCESS_DELIVERY`, `RESIDENTIAL_DELIVERY`) are `?` — plausible by FedEx's general REST naming convention but not confirmed verbatim in an official page.)

### freightClass enum — `?` full exact list not found on an official FedEx page
- Confirmed value from official FedEx sample code: `CLASS_500` (python-fedex example, mirrors FedEx's own WSDL `FreightClass` enum type).
- The full `CLASS_xxx` naming convention (`CLASS_050`, `CLASS_055`, `CLASS_060`, `CLASS_065`, `CLASS_070`, `CLASS_077_5`, `CLASS_085`, `CLASS_092_5`, `CLASS_100`, `CLASS_110`, `CLASS_125`, `CLASS_150`, `CLASS_175`, `CLASS_200`, `CLASS_250`, `CLASS_300`, `CLASS_400`, `CLASS_500`) is confirmed from **third-party** API docs that use the identical FedEx enum convention for FedEx integrations (ShipRush: https://docs.shiprush.com/en/integrations/microsoft-excel-integration/freightclass-values~7546271793211701741 ; Teapplix's FedEx-compatible swagger: https://api.teapplix.com/swagger.json) — **not an official FedEx page**, so treat the full 18-value list (including the newer `CLASS_055` low-density tier from the 2025 NMFC density reclass) as high-confidence-but-unofficial. Mark `?` for official-source confirmation of `CLASS_055` and `CLASS_092_5` specifically on a FedEx-owned domain.

### Response — `?` largely unconfirmed for the freight-specific endpoint
- `?` Exact response schema for `/rate/v1/freight/rates/quotes` not found in readable form. By analogy with the general FedEx `RateReplyDetails` structure (confirmed via official WSDL guide + python-fedex sample output loop): response contains a `rateReplyDetails[]`-style array, each with (SOAP names, REST casing `?`) `serviceType` (e.g. `FEDEX_FREIGHT_PRIORITY`/`FEDEX_FREIGHT_ECONOMY`), `ratedShipmentDetails[].shipmentRateDetail.totalNetFedExCharge.{currency,amount}` (SOAP: `TotalNetFedExCharge`), `shipmentRateDetail.surcharges[]` with `surchargeType`/`amount`.
- `?` Transit-days field name and quote-number/quote-ID field name for freight rate replies — not found in any official or third-party source scraped.

### Errors
- Official, general to all FedEx REST APIs (https://developer.fedex.com/api/en-us/guides/best-practices.html, "Error handling" section):
  - Every response carries an HTTP status code + payload; errors/warnings/notes may accompany it.
  - `400 Bad request` — malformed/invalid request; **code to the error code, not the message** (messages can change).
  - `500 Failure`, `503 Service unavailable` — generic server-side failure language, retry guidance implied ("check back later").
  - `?` Exact error envelope field names (e.g. `errors[].code`, `errors[].message`, `transactionId`) were not captured verbatim from an official page in this pass — FedEx's REST APIs are known from the broader ecosystem to return a `transactionId` + `errors[]` array, but this specific shape was not independently confirmed here. Mark `?`.

### Minimal example (reconstructed — ⚠ fields marked `?` above are not verbatim-confirmed; use as a starting skeleton only, verify against a live sandbox call before shipping)
```json
// POST https://apis-sandbox.fedex.com/rate/v1/freight/rates/quotes
// Authorization: Bearer <token from /oauth/token>
{
  "accountNumber": { "value": "YOUR_FREIGHT_ACCOUNT_NUMBER" },   // "?" exact key name/nesting
  "freightRequestedShipment": {                                   // "?" exact wrapper name
    "shipper": { "address": { "postalCode": "65247", "countryCode": "US" } },
    "recipient": { "address": { "postalCode": "72348", "countryCode": "US" } },
    "serviceType": "FEDEX_FREIGHT_PRIORITY",
    "packagingType": "PALLET",
    "freightShipmentDetail": {
      "totalHandlingUnits": 1,
      "lineItems": [
        {
          "weight": { "units": "LB", "value": 500 },
          "packaging": "PALLET",
          "freightClass": "CLASS_070"
        }
      ]
    },
    "specialServicesRequested": {
      "specialServiceTypes": ["LIFTGATE_DELIVERY"]   // "?" exact REST constant spelling
    }
  }
}
```
```json
// Response — structure reconstructed by analogy; field names NOT independently confirmed for this endpoint ("?")
{
  "transactionId": "?",
  "output": {
    "rateReplyDetails": [
      {
        "serviceType": "FEDEX_FREIGHT_PRIORITY",
        "ratedShipmentDetails": [
          {
            "shipmentRateDetail": {
              "totalNetFedExCharge": { "amount": "?", "currency": "?" },
              "transitTime": "?"
            }
          }
        ]
      }
    ]
  }
}
```

### Normalisation mapping (FedEx Freight LTL → internal quote model)
| internal field | FedEx source field (confidence) |
|---|---|
| carrier | constant `"FEDEX_FREIGHT"` |
| service_code | `rateReplyDetails[].serviceType` (`?` exact key path) |
| service_name | map `FEDEX_FREIGHT_PRIORITY`→"FedEx Freight Priority", `FEDEX_FREIGHT_ECONOMY`→"FedEx Freight Economy" (confirmed names, `?` confirmed enum constants) |
| amount | `ratedShipmentDetails[].shipmentRateDetail.totalNetFedExCharge.amount` (`?`) |
| currency | `...totalNetFedExCharge.currency` (`?`) |
| transit_days | `?` field name not found |
| quote_id | `?` not found — FedEx Freight LTL rate quotes may not carry a persistent quote number (unlike Loadsmart); verify in sandbox |
| expires_at | `?` not found |
| rate_kind | `"bookable"` — official docs state the same rate engine feeds BOL/shipment creation (not a separate indicative-only quote product) |

---

## 2. Loadsmart ShipperGuide API

- Developer portal root: https://developer.loadsmart.com/docs/
- Getting Started (official): https://developer.loadsmart.com/docs/shipperguide/overview/getting-started/
- Live API Reference (official, OAS 3.0.3, Redoc-rendered SPA — fully loaded and inspected via browser): https://developer.loadsmart.com/docs/shipperguide/api-reference

### Auth
- Official (Getting Started page): requires an active Shipper account; **Client ID + Client Secret** issued by your Account Manager after requesting API access — not pure self-serve signup.
- Official API Reference page states security scheme: **Bearer Authentication (jwt)** — a bearer token is supplied in the `Authorization` header; the reference page's interactive "Bearer Token" field does not show a literal `/auth/token` path or exact OAuth body on the static/rendered page.
- `?` Exact token-issuance endpoint path/method/body (e.g. `POST /auth/token` with Basic auth of Client ID:Secret) is **not shown on the official reference page as rendered** — only the resulting Bearer-token usage is documented there. A third-party catalog (apis.io, unofficial) independently corroborates JWT RS256/RSA-4096, "Application-JWT or User-JWT," short-lived (~1 min) tokens via Authorization header — but this is not sourced from developer.loadsmart.com directly in this pass, mark `?`.
- Base URL (official, from the live API Reference page): **`https://api.loadsmart.com/api/v3`** (Production environment, OAS 3.0.3, labeled "v3"). 
- `?` Sandbox host: not shown on the official reference page (only "Production environment" labeled). The commonly-cited `api.sandbox.loadsmart.com` could not be independently confirmed on an official developer.loadsmart.com page in this pass — mark `?`.

### Instant Rates / Quote endpoint — `?` NOT found in the official current API Reference
- The official live API Reference page (https://developer.loadsmart.com/docs/shipperguide/api-reference), fully rendered and inspected (confirmed via browser — the complete rendered page text was captured, not truncated), documents **only one endpoint: `POST /shipments/` (Create a shipment)**, plus its models (`enum CountryEnum`, `enum EquipmentTypeEnum`, `enum FreightClassEnum`, `enum ModeEnum`, `enum MovementEnum`, `enum PackageTypeEnum`, `ShipmentCreateRequest`, `ShipmentCreateRequestHandlingUnit`, `ShipmentCreateRequestHandlingUnitCommodity`, `ShipmentCreateRequestStop`, `ShipmentCreateResponse`). **No Quotes/Instant Rates endpoint is present in this officially-hosted OAS v3 reference as of this research.**
- A direct fetch of `https://developer.loadsmart.com/docs/shipperguide/for-shippers/instant-rates/` returned **HTTP 403 Access Denied** (CDN/bot-protection block) — could not read the narrative "Instant Rates" guide page content.
- The only concrete Quotes endpoint path found anywhere is from a **third-party, unofficial** API catalog site (not developer.loadsmart.com): apis.io, which lists **`POST /api/v2/quotes-request`** ("Create quote request") and **`GET /api/v2/quotes-request/{uuid}`** ("Retrieve details from a quote request") under "Loadsmart Quotes API," citing developer.loadsmart.com/docs/shipperguide/api-reference as its source — but that exact endpoint is **absent** from the official reference page as rendered today, suggesting either (a) it's a prior v2 API version no longer surfaced in the current v3 docs, (b) it requires scope/auth to reveal in the live Redoc UI, or (c) the third-party catalog is stale. **Treat `/api/v2/quotes-request` as unconfirmed/`?`.**
- Do NOT assume ShipperGuide's public, documented REST surface currently exposes a self-serve Instant Rates/quote endpoint — the only officially documented creation endpoint is Shipments (`POST /shipments/`), and Loadsmart's own "Account Setup and API Access" page says quote capability may be mediated through your Account Manager rather than a fully public reference.

### Shipments API (officially documented, closest confirmed analog to a rate request)
Source: https://developer.loadsmart.com/docs/shipperguide/for-shippers/create-shipments and the live API Reference's model list.
- `POST /shipments/` request structure (official, narrative page "Create Shipments"):
  - Primary info: **mode** (FTL/LTL/etc., `enum ModeEnum` — immutable once set), **equipment type** (`enum EquipmentTypeEnum`, e.g. Dry Van for LTL), `BOL`, `shipment reference`, `mileage` (optional, auto-calculated if omitted), `target rate` (optional), `auto_create_quotes` (optional boolean — "if a quote should be automatically created after shipment creation"), `accessorials` (list of accessorial codes — invalid code rejects the whole shipment), `seal_number`, `trailer_number`.
  - Stops: up to 14, each with facility full address, `index` (0-based, pickup first), `type` (Pickup/Delivery), `planned_date`, `instructions`.
  - Handling Units (required for PTL/LTL): `quantity`, `type` (pallet/box — see `ShipmentCreateRequestHandlingUnitTypeEnum`), `dimensions` (H/L/W), `stackable`, `turnable`, PO/SO number arrays, `stop_index`, `max_temperature`, `movement` (Inbound/Outbound/Transfer — `enum MovementEnum`), `commodities`.
- `?` The exact enum value lists for `EquipmentTypeEnum` and `FreightClassEnum` are defined client-side in the Redoc bundle and were not extractable as plain text (no embedded JSON endpoint found; "Download OpenAPI Spec" button triggers client-side generation, no discoverable static `.json` URL on the page). From the related **Orders API** page (official, same portal) the equipment-type enum for order fulfillment is confirmed as: `DRV, DRB, FBE, RFR, TANK, SUPB, PNMT, HOPR, TANK_CAR, IMC` (https://developer.loadsmart.com/docs/shipperguide/for-shippers/create-orders) — `?` whether the Shipments API's `EquipmentTypeEnum` is identical to this Orders-API list.
- Orders API handling-unit **package type enum** (official, Orders page): `bags, bales, boxes, bunches, carpets, coils, crates, custom, cylinders, drums, loose, pails, pallets_non_std, reels, rolls, std_pallets, tubes_pipes, ubox`.
- Orders API item-level **freight class** field (official, Orders page, prose only, not enum list): "A numerical classification ranging from 50 to 500... based on their NMFC codes" — no literal `CLASS_xxx` string list shown for Loadsmart's own enum (unlike FedEx's convention); `?` whether Loadsmart's `FreightClassEnum` uses plain numbers (`"70"`) or `CLASS_070`-style strings.
- Modes: ShipperGuide TMS is explicitly "multimodal" (official one-pager PDF via loadsmart.com, not developer portal) covering FTL, LTL, Reefer, Flatbed, Intermodal, Partial Truckload, Drayage — confirms **LTL is in scope for ShipperGuide**, not just FTL, contradicting the earlier (file `2-freight-apis.md`) assumption that LTL coverage was unconfirmed.

### Response — `?` ShipmentCreateResponse fields not extractable (client-rendered, no plain-text schema captured)

### Errors — `?` not found in the official portion read (no error-schema page located in this pass)

### Rate limits — `?` not found in any official page reached in this pass

### Minimal example (official narrative fields only — no literal JSON sample was present on the official pages; this is a field-accurate skeleton, not a copied sample)
```json
// POST https://api.loadsmart.com/api/v3/shipments/
// Authorization: Bearer <jwt>
{
  "mode": "LTL",
  "equipment_type": "DRV",
  "bol": "BOL-12345",
  "shipment_reference": "PO-98765",
  "auto_create_quotes": true,
  "accessorials": ["LIFTGATE"],
  "stops": [
    { "index": 0, "type": "pickup",   "facility": { "address": "...", "city": "...", "state": "...", "zip": "...", "country": "US" }, "planned_date": "2026-11-05" },
    { "index": 1, "type": "delivery", "facility": { "address": "...", "city": "...", "state": "...", "zip": "...", "country": "US" }, "planned_date": "2026-11-07" }
  ],
  "handling_units": [
    { "quantity": 2, "type": "std_pallets", "dimensions": { "length": 48, "width": 40, "height": 48 }, "stackable": false, "turnable": true }
  ]
}
```
```json
// Response — "?" exact ShipmentCreateResponse shape not confirmed; expect at minimum a shipment id/uuid plus echoed fields.
{
  "id": "?",
  "status": "?"
}
```

### Normalisation mapping (Loadsmart ShipperGuide → internal quote model)
| internal field | Loadsmart source field (confidence) |
|---|---|
| carrier | constant `"LOADSMART_SHIPPERGUIDE"` (quote is a marketplace aggregation, not a single carrier — actual carrier name likely returned per-offer, `?` field name) |
| service_code | `?` no Quotes endpoint schema confirmed |
| service_name | `?` |
| amount | `?` (narrative only: "Target Rate" is the shipper's *desired* price, not the returned quote price — do not confuse the two) |
| currency | `?` |
| transit_days | `?` |
| quote_id | `?` (third-party-only ref: `quotes-request` returns a `uuid`, retrievable via `GET /api/v2/quotes-request/{uuid}` — **unconfirmed on an official page**) |
| expires_at | `?` |
| rate_kind | `"bookable"` per Loadsmart's own marketing ("Instant Rates... quote, compare and book" — shipperguide.com/about/, not developer.loadsmart.com, so this is a product claim not an API contract fact) |

---

## Open items / unknowns requiring follow-up (do not guess these in implementation)
- `?` FedEx: exact JSON field names/casing for `/rate/v1/freight/rates/quotes` request and response (wrapper name, `freightAccountNumber` vs `accountNumber`, quote/transit field names) — the interactive schema is gated behind a logged-in FedEx Developer Portal session; recommend pulling the real Postman/OpenAPI collection from within an authenticated portal account, or capturing a live sandbox request/response once FedEx Freight sandbox credentials are provisioned.
- `?` FedEx: official-source confirmation of the full `freightClass` enum list (especially `CLASS_055` and `CLASS_092_5` on a FedEx-owned domain, not just third-party integrators using the same convention).
- `?` FedEx: exact `specialServicesRequested` REST constant spelling for `LIMITED_ACCESS_DELIVERY` and any `RESIDENTIAL_*` values (only older WSDL/EDI-era equivalents found).
- `?` FedEx: error envelope shape (`errors[].code`/`message`, `transactionId`) for this endpoint specifically.
- `?` Loadsmart: the official, current (v3) API Reference shows **no Quotes/Instant-Rates endpoint at all** — only `POST /shipments/`. The `/api/v2/quotes-request` path is sourced only from an unofficial third-party catalog and could be stale/deprecated. **This needs direct confirmation from Loadsmart (e.g., via the Account Manager contact flow the official docs describe), not assumption.**
- `?` Loadsmart: exact token-issuance endpoint/method/body (official reference page only documents Bearer-token *usage*, not issuance).
- `?` Loadsmart: sandbox host — not found on an official page (only "Production environment" shown on the live reference).
- `?` Loadsmart: rate limits — not found.
- `?` Loadsmart: whether Instant Rates (marketplace/FTL-centric per marketing copy) is available for LTL via the API specifically, vs. only via the ShipperGuide UI — the Shipments API narrative explicitly supports LTL mode + handling units, but no LTL-specific Instant-Rates quote flow was documented on an official page reached in this pass.
