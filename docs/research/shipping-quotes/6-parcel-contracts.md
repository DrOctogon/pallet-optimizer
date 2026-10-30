# Parcel Rate API Wire Contracts

Extracted 2026-10-29 from official vendor docs only. Every fact has its source URL.
Anything unverified is marked `?` — do not guess these.

---

## 1. EasyPost

### Base URL & auth
- Base URL: `https://api.easypost.com` (v2 resources at `/v2/...`, beta resources at `/beta/...`).
  Source: https://docs.easypost.com/llms.txt — "Base URL: `https://api.easypost.com/v2`"; beta path confirmed on https://docs.easypost.com/docs/shipments/rates
- Auth: **HTTP Basic**, API key as username, password left **empty** (`-u "EASYPOST_API_KEY":`).
  Source: https://docs.easypost.com/llms.txt and https://docs.easypost.com/docs/shipments/rates
- Test vs production: distinguished entirely by **which API key you use** (test key vs prod key), not by a URL or header flag. Test-mode objects/rates carry `"mode": "test"` in the response. Negotiated/contracted carrier rates are **only available in Production mode** (test mode returns list/retail-like placeholder rates).
  Source: https://docs.easypost.com/guides/getting-started ("Negotiated rates are only available in Production mode"); https://docs.easypost.com/docs/shipments/rates (response shows `"mode": "test"`)

### Rate-only (stateless) endpoint — `POST /beta/rates`
- **BETA** — EasyPost explicitly flags this as subject to change.
- Purpose: get `Rate`s without creating a persisted `Shipment` object (no IDs on returned rates).
  Source: https://docs.easypost.com/docs/shipments/rates

Request shape — top-level key IS `{"shipment": {...}}`:
```json
{
  "shipment": {
    "to_address": {
      "name": "Dr. Steve Brule",
      "street1": "179 N Harbor Dr",
      "city": "Redondo Beach",
      "state": "CA",
      "zip": "90277",
      "country": "US",
      "phone": "8573875756",
      "email": "dr_steve_brule@gmail.com"
    },
    "from_address": {
      "name": "EasyPost",
      "street1": "417 Montgomery Street",
      "street2": "5th Floor",
      "city": "San Francisco",
      "state": "CA",
      "zip": "94104",
      "country": "US",
      "phone": "4153334445",
      "email": "support@easypost.com"
    },
    "parcel": {
      "length": "20.2",
      "width": "10.9",
      "height": "5",
      "weight": "65.0"
    }
  }
}
```
Source (verbatim curl): https://docs.easypost.com/docs/shipments/rates

Request parameters documented for `/beta/rates` specifically (per the "Retrieve Rates for a Shipment" section):
- `reference` (string) — optional, substitutable for `id` elsewhere
- `to_address` — Address by ID or inline attrs (verified inline)
- `from_address` — Address by ID or inline attrs (verified inline)
- `parcel` — Parcel object
- `carrier_accounts` — array of CarrierAccount IDs, e.g. `["ca_..."]` — limits which carriers are rated
- `service` — e.g. `"Priority"` — restrict to one service level
Source: https://docs.easypost.com/docs/shipments/rates

**ZIP-only estimate address fields**: docs show full `to_address`/`from_address` objects in every example (name/street1/city/state/zip/country/phone/email). The docs do **not** show a worked example using only `zip` (no street1/city/state) for `/beta/rates`. EasyPost's Address object generally requires at minimum `zip`+`country` to resolve a zone for domestic US rating per carrier docs, but the exact minimal required field set for a ZIP-only `/beta/rates` call is `?` (not explicitly stated as a minimal-fields example on this page).

**Parcel units**: confirmed — `length`/`width`/`height` in **inches**, `weight` in **ounces (oz)**.
Source: https://docs.easypost.com/guides/getting-started ("Set parcel `weight` in ounces (oz)")

### Response shape — `rates[]`
Rate object fields (from the Rate object table + example):
```json
{
  "rates": [
    {
      "id": "rate_1ad9f7990aa6453d8060325fd7f17d8a",
      "object": "Rate",
      "created_at": "2025-05-09T20:39:58Z",
      "updated_at": "2025-05-09T20:39:58Z",
      "mode": "test",
      "service": "Priority",
      "carrier": "USPS",
      "rate": "11.01",
      "currency": "USD",
      "retail_rate": "15.40",
      "retail_currency": "USD",
      "list_rate": "11.01",
      "list_currency": "USD",
      "billing_type": "easypost",
      "delivery_days": 2,
      "delivery_date": null,
      "delivery_date_guaranteed": false,
      "est_delivery_days": 2,
      "shipment_id": "shp_d121498c06864586b0c9d961e971f509",
      "carrier_account_id": "ca_9685a1198a75477885a3cdca37559bac"
    }
  ]
}
```
Note: the `/beta/rates` (stateless) variant's returned Rate objects **omit `id` and `shipment_id`** per the page text ("The `Rate` objects returned by this endpoint do not include IDs."); other fields (`mode`, `service`, `carrier`, `rate`, `currency`, `retail_rate`, `list_rate`, `delivery_days`, `delivery_date`, `delivery_date_guaranteed`, `carrier_account_id`) still apply.
Rate object field table source: https://docs.easypost.com/docs/shipments/rates

Three pricing tiers per rate: `rate`/`currency` (purchasable rate), `list_rate`/`list_currency` (carrier published non-discounted rate), `retail_rate`/`retail_currency` (carrier retail/in-store rate). International-eligible shipments may also carry a `landed_cost` object (duties/taxes/fees) — see EasyPost's Landed Cost Guide.
Source: https://docs.easypost.com/docs/shipments/rates

**`messages[]` per-carrier errors**: EasyPost's `Shipment` object (full `POST /v2/shipments` create, not `/beta/rates`) carries a `"messages": []` array at the shipment level for per-carrier rating failures (confirmed present, empty, in a sample Shipment/Form response: `"messages": []`). The exact message object shape (fields like `carrier`, `type`, `message`) was **not captured verbatim** on the pages read — `?`.
Source: https://docs.easypost.com/docs/shipments/forms (shows `"messages": []` on a Shipment object)

### Error response shape and HTTP codes
Not captured verbatim from a dedicated Errors page in this pass — general EasyPost API error envelope (`{"error": {"code": ..., "message": ..., "errors": [...]}}`) is widely known from EasyPost's public API reference but was **not read directly** in this session. Mark as `?` for exact field names; do not guess.

### Rate limits
Not stated on the pages read in this pass. `?`

### `POST /shipments` (full shipment create) — fallback
- Endpoint: `POST https://api.easypost.com/v2/shipments`
- Same nested shape: `{"shipment": {"to_address": {...}, "from_address": {...}, "parcel": {...}}}` — creating the Shipment auto-retrieves `rates[]` on the returned Shipment object (same Rate object shape as above, but these DO include `id`/`shipment_id`).
Source: https://docs.easypost.com/guides/getting-started

### Carrier Accounts

`GET /carrier_accounts` — lists all CarrierAccounts the authenticated key has configured (i.e., which carriers a key can rate with).
- **Production API Key only** — this call (and all CarrierAccount CRUD) only works with a Production key.
```
curl -X GET https://api.easypost.com/v2/carrier_accounts \
  -u "EASYPOST_API_KEY":
```
Source: https://docs.easypost.com/docs/carrier-accounts

Other CarrierAccount endpoints (all Production-key only):
- `POST /carrier_accounts` — create (`{"carrier_account": {"type": "...", "description": "...", "credentials": {...}, "test_credentials": {...}}}`)
- `GET /carrier_accounts/:id` — retrieve one
- `PATCH /carrier_accounts/:id` — modify
- `DELETE /carrier_accounts/:id` — delete
Source: https://docs.easypost.com/docs/carrier-accounts

"Cheap test connection" call: the docs do not name a dedicated connection-test endpoint. The practical cheap-connection-test equivalent is `GET /carrier_accounts` (unpaginated list, no request body, Production key required) — confirms the key is valid and shows which `CarrierType`s (carriers) are wired up. For a **test**-key-safe no-op check, `GET /v2/shipments` (empty list) or any lightweight GET with a test key would validate auth without touching carrier systems, but this specific pattern is not documented as an official "test connection" endpoint — `?`.

Carrier Metadata (bonus, adjacent): `GET /v2/metadata/carriers` returns service levels/packages/options per carrier available on the platform (not account-specific).
Source: https://docs.easypost.com/docs/carrier-metadata

### Normalisation (EasyPost → canonical)
| Canonical field | EasyPost source field |
|---|---|
| carrier | `rates[].carrier` |
| service_code / service_name | `rates[].service` (EasyPost has one `service` field, not separate code/name) |
| amount | `rates[].rate` (purchasable) — or `list_rate` / `retail_rate` for the other two tiers |
| currency | `rates[].currency` (paired with whichever amount field is used) |
| transit_days | `rates[].delivery_days` (also `est_delivery_days`) |
| delivery_date | `rates[].delivery_date` (nullable) |
| rate_kind | derive from which amount field used: `rate`→`account`(or negotiated/`easypost` per `billing_type`), `list_rate`→`list`, `retail_rate`→`retail`; `mode`=="test" marks the whole rate as `test` |
| billable_weight | not present in Rate object (EasyPost doesn't return dim-weight on `Rate`; it's computed server-side) — `?` |

---

## 2. USPS Prices v3

### OAuth token endpoint
- Grant type: `client_credentials` (also supports `refresh_token`, `authorization_code`)
- Production: `POST https://api.private.usps.com/oauth2/v3/token` — **(the onboarding-guide PDF and some live docs show the public host `https://apis.usps.com/oauth2/v3/token`; the OpenAPI servers block under devs.usps.com/Oauth shows `api.private.usps.com`. Both forms appear across USPS materials — treat `apis.usps.com` as the externally-reachable production host and `api.private.usps.com` as the internal/OpenAPI-declared one. Confirm against your actual onboarding credentials before hardcoding — flag `?` on which exact hostname a given developer app is provisioned against.)**
- Test (TEM): `https://api-tem.private.usps.com/oauth2/v3/token` per OpenAPI; onboarding guide PDF says `https://apis-tem.usps.com/oauth2/v3/token`. Same host-naming ambiguity as above — `?`.
Sources:
  - https://devs.usps.com/Oauth ("Production Environment Endpoint: https://api.private.usps.com/oauth2/v3/token", "Testing Environment Endpoint: https://api-tem.private.usps.com/oauth2/v3/token")
  - https://www.usps.com/business/web-tools-apis/onboarding-guide.pdf ("configure your API endpoint to https://apis-tem.usps.com/oauth2/v3/token" for TEM, "https://apis.usps.com/oauth2/v3/token" for PROD)

Request body (`application/json` or `application/x-www-form-urlencoded`):
```json
{
  "grant_type": "client_credentials",
  "client_id": "123456789",
  "client_secret": "A1B2c3d4E5"
}
```
(`client_id` = Consumer Key, `client_secret` = Consumer Secret from the USPS Developer Portal "Add App" flow. Optional `scope` field to request a narrower-than-default scope.)
Source: https://devs.usps.com/Oauth

Response:
```json
{
  "access_token": "eyJraWQiOiIxMDEwMTAiLCJ0eXAi...<JWT>",
  "token_type": "Bearer",
  "issued_at": 1680888985929,
  "expires_in": 28799,
  "status": "approved",
  "scope": "addresses international-prices subscriptions payments pickup tracking labels scan-forms companies service-delivery-standards locations international-labels prices",
  "issuer": "https://api.usps.com/realms/USPS",
  "client_id": "hyr7b3vCRtpYtAHM1a8cdUrkyyFmNkbg",
  "application_name": "Silver Shipper Developer",
  "api_products": "[Shipping-Silver]",
  "public_key": "<base64 PEM>"
}
```
- Token lifetime: `expires_in` ≈ 28799 seconds (~8 hours) per this sample; the onboarding guide separately states tokens are "valid for 8 hours." Treat 8h as the documented standard lifetime (exact seconds may vary per response).
- Access token is a self-contained JWT; placed in `Authorization: Bearer <token>` header on every subsequent call.
Source: https://devs.usps.com/Oauth; https://www.usps.com/business/web-tools-apis/onboarding-guide.pdf

TEM vs PROD hosts for the Prices API itself (not just OAuth):
- Production: `https://api.private.usps.com/prices/v3` (OpenAPI `servers:` block) — again, public docs/examples elsewhere reference `apis.usps.com` as the externally callable host; treat with same caveat as OAuth host above.
- Testing (TEM): `https://api-tem.private.usps.com/prices/v3`
Source: domestic-prices OpenAPI spec, https://devs.usps.com/sites/default/files/apidoc_specs/domestic-prices_p_18.yaml (`servers:` block, version 3.4.32)

### `POST /prices/v3/base-rates/search`
Returns price for **one mail class at a time** (mailClass is a required request field). If you need all eligible mail classes for one package, you must use `/total-rates/search` instead (per the API description: *"If all mail classes are needed, please use the /total-rates/search endpoint."*).
Source: https://devs.usps.com/domesticpricesv3 ; OpenAPI spec (same URL as above)

### `POST /prices/v3/total-rates/search`
Returns **multiple mail classes / products** (and extra-service fees) for one package in a single call — the "all services for this package" endpoint. Response is `rateOptions[]`, each containing a nested `rates[]` with its own `mailClass`.
Source: OpenAPI spec `/total-rates/search` path + `TotalRatesSearchExample`

Request fields for `base-rates/search` (`BaseRatesQuery` schema — required fields per OpenAPI: `destinationZIPCode`, `height`, `length`, `mailClass`, `originZIPCode`, `priceType`, `processingCategory`, `rateIndicator`, `weight`):

| Field | Type | Notes |
|---|---|---|
| `originZIPCode` | string, required | regex `^\d{5}(?:[-\s]\d{4})?$` |
| `destinationZIPCode` | string, required | same regex |
| `weight` | number (double), required | **pounds**. "The greater of dimWeight and weight will be used to calculate the rate." |
| `length` | number (double), required | **inches**; max dimension always length |
| `width` | number (double), required | inches; 2nd-longest dimension |
| `height` | number (double), required | inches |
| `mailClass` | string enum, required | `PARCEL_SELECT`, `PARCEL_SELECT_LIGHTWEIGHT`(deprecated→PARCEL_SELECT), `PRIORITY_MAIL_EXPRESS`, `PRIORITY_MAIL`, `FIRST-CLASS_PACKAGE_SERVICE`(deprecated→USPS_GROUND_ADVANTAGE), `LIBRARY_MAIL`, `MEDIA_MAIL`, `BOUND_PRINTED_MATTER`, `USPS_CONNECT_LOCAL`, `USPS_CONNECT_MAIL`, `USPS_CONNECT_REGIONAL`, `USPS_GROUND_ADVANTAGE`, `USPS_GROUND_ADVANTAGE_RETURN_SERVICE`, `USPS_RETAIL_GROUND`(no longer supported→400), `GROUND_RETURN_SERVICE`(deprecated), `FIRST-CLASS_PACKAGE_RETURN_SERVICE`(deprecated), `PRIORITY_MAIL_RETURN_SERVICE`, `PRIORITY_MAIL_EXPRESS_RETURN_SERVICE`, `MARKETING_MAIL_PARCELS` |
| `processingCategory` | string enum, required | `LETTERS`, `FLATS`, `MACHINABLE`, `IRREGULAR`(deprecated→NONSTANDARD), `NON_MACHINABLE`(deprecated→NONSTANDARD), `NONSTANDARD` |
| `rateIndicator` | string, required | 2-letter code, e.g. `SP`, `3D`, `5D`, `DE`, `DF`, `BA`, `BB`, `BM`, `C1`-`C5`, `CP`, `CM`, `DC`, `DN`, `DR`, etc. (long enumerated list — ~40 codes; full list in OpenAPI spec `rateIndicator` description) |
| `destinationEntryFacilityType` | string enum, optional | `NONE`, `DESTINATION_NETWORK_DISTRIBUTION_CENTER`, `DESTINATION_SECTIONAL_CENTER_FACILITY`, `DESTINATION_DELIVERY_UNIT`, `DESTINATION_SERVICE_HUB`, `DESTINATION_REGIONAL_PROCESSING_DISTRIBUTION_CENTER` |
| `priceType` | string enum, required | `RETAIL`, `COMMERCIAL`, `CONTRACT`, `NSA`(deprecated) |
| `mailingDate` | string (date), optional | RFC 3339 full-date; today +0..+7 days |
| `accountType` | string enum, optional | `EPS`, `PERMIT`, `METER`, `MID` (METER only for PC Postage providers; MID only for return mail classes) |
| `extraServices` | array of ints, optional | extra service codes (910, 911, 930, 931, 934, 940, 941, 955, 957, 985) |
| `itemValue` | number, optional | required for insurance extra services |
Source: OpenAPI `BaseRatesQuery` schema, https://devs.usps.com/sites/default/files/apidoc_specs/domestic-prices_p_18.yaml ; field table https://devs.usps.com/domesticpricesv3

### Example request/response (base-rates/search)
Exact literal request body was not shown verbatim on the pages read (only the field table + schema); constructed from required fields per schema:
```json
{
  "originZIPCode": "20500",
  "destinationZIPCode": "10001",
  "weight": 1.2,
  "length": 20,
  "width": 10,
  "height": 5,
  "mailClass": "USPS_GROUND_ADVANTAGE",
  "processingCategory": "NONSTANDARD",
  "rateIndicator": "SP",
  "priceType": "COMMERCIAL",
  "destinationEntryFacilityType": "NONE"
}
```
(`?` — this exact example JSON is assembled from the schema, not copied verbatim as a full request sample; the docs rendered the request schema as a field table rather than a single literal JSON body for `base-rates/search`. The **response** example below IS copied verbatim.)

Response (`BaseRatesSearchExample`, verbatim from OpenAPI examples):
```yaml
totalBasePrice: 8.65
rates:
  - SKU: DUXP0XXXUC01080
    description: USPS Ground Advantage Nonstandard Single-piece
    priceType: COMMERCIAL
    price: 4.65
    weight: 0.5
    dimWeight: 0
    fees:
      - name: Nonstandard Length > 22
        SKU: D811XUXXXXX0000
        price: 4
        startDate: "2025-07-13"
        endDate: "2025-10-04"
    warnings:
      - warningCode: "001"
        warningDescription: Contract rate not found for request. Published rate returned.
    mailClass: USPS_GROUND_ADVANTAGE
    zone: "01"
    processingCategory: NONSTANDARD
    destinationEntryFacilityType: NONE
    rateIndicator: SP
```
Source: https://devs.usps.com/sites/default/files/apidoc_specs/domestic-prices_p_18.yaml (`BaseRatesSearchExample`)

`total-rates/search` response example (verbatim, shows multiple mail classes for one package):
```yaml
rateOptions:
  - totalBasePrice: 9.17
    totalPrice: 9.17
    rates:
      - description: 'Connect Local Nonstandard DDU '
        priceType: COMMERCIAL
        price: 7.17
        weight: 8.0
        dimWeight: 0.0
        fees:
          - name: Nonstandard Length > 22
            SKU: D811XVUXXXX0000
            price: 2.00
            startDate: "2025-07-13"
            endDate: "2025-10-04"
        mailClass: USPS_CONNECT_LOCAL
        zone: "05"
        productName: ""
        productDefinition: ""
        processingCategory: NONSTANDARD
        rateIndicator: LC
        destinationEntryFacilityType: DESTINATION_DELIVERY_UNIT
        SKU: DVGXXXXUXC00080
        extraServices:
          - extraService: "920"
            name: USPS Tracking
            priceType: COMMERCIAL
            price: 0.00
        warnings:
          - warningCode: "001"
            warningDescription: Contract rate not found for request. Published rate returned.
        SKU: DXTV0EXXXCX0000
```
Source: same OpenAPI file, `TotalRatesSearchExample`

### Error shape
`ErrorMessage` schema referenced across all 4xx/5xx responses (400/401/403/404/429/503). Exact field-level breakdown of `ErrorMessage` (e.g. `error`, `errors[]`, `code`, `title`, `detail`) was **not captured verbatim** in this pass — only the schema reference name, not its expanded fields. `?`
HTTP codes documented per endpoint: `400` (bad request), `401` (unauthorized, includes `WWW-Authenticate` header), `403` (access denied), `404` (not found), `429` (too many requests, includes `Retry-After` header), `503` (service unavailable), plus a generic `default` for other errors.
Source: OpenAPI spec responses block, domestic-prices_p_18.yaml

`429` header: `Retry-After: 30` (example). `401` header: `WWW-Authenticate: Bearer realm="https://api.usps.com"` (example).
Source: OpenAPI spec `headers:` section, domestic-prices_p_18.yaml

### Normalisation (USPS → canonical)
| Canonical field | USPS source field |
|---|---|
| carrier | constant `"USPS"` (not returned by API — caller sets it) |
| service_code | `rates[].SKU` |
| service_name | `rates[].description` (or `rates[].mailClass` for the class) |
| amount | `rates[].price` (per-SKU) or `totalBasePrice` / `rateOptions[].totalPrice` (total incl. fees, from total-rates) |
| currency | not returned — USD implied, not an explicit field (`?`) |
| transit_days | not present in Prices v3 response — use separate Service Standards API (`?`, out of scope here) |
| delivery_date | not present — same as above (`?`) |
| rate_kind | `rates[].priceType` → `RETAIL`\|`COMMERCIAL`\|`CONTRACT` maps to canonical `retail`/`account`(commercial)/`account`(contract); request's `priceType` input mirrors this |
| billable_weight | `rates[].dimWeight` (0 if not dim-weight priced) vs request `weight`; "greater of dimWeight and weight" is billed |

---

## 3. FedEx

### OAuth — `POST /oauth/token`
- Sandbox host: `?` — **not explicitly confirmed on the pages read**. FedEx docs describe `POST /oauth/token` as a relative path without stating the sandbox vs prod base hostnames (`apis-sandbox.fedex.com` vs `apis.fedex.com`) on the Authorization API doc page itself. These hostnames are widely known from FedEx's published API structure but were not read verbatim in this pass — mark `?` and verify against the FedEx API Developer Portal's environment selector before hardcoding.
- Grant types: `client_credentials` (standard), `csp_credentials` (Internal/Compatible/Integrator customers), `client_pc_credentials` (Proprietary Parent Child customers)
- Request (form-encoded):
```
POST /oauth/token HTTP/1.1
grant_type=client_credentials&client_id=your client ID&client_secret=Your secret
```
- Response:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpX..",
  "token_type": "bearer",
  "expires_in": 3600,
  "scope": "CXS"
}
```
- Token lifetime: `expires_in` = 3600 seconds (1 hour) — "standard Token expiration time." Must regenerate every 60 minutes.
- For Internal/Compatible/Proprietary-Parent-Child/Integrator customers, additional `child_id`/`child_secret` (aka Customer Key/Customer Password) fields are required alongside `client_id`/`client_secret`.
Source: https://developer.fedex.com/api/en-us/catalog/authorization/v1/docs.html

### Rate API — `POST /rate/v1/rates/quotes`
(Exact path confirmed by task context / FedEx's public API catalog naming; the docs page read is the narrative "Rates and Transit Times API" guide, not the raw path listing — path itself not re-confirmed verbatim in this pass; treat as high-confidence but not re-verified `?`.)

Request body (verbatim from the FedEx "Full_Schema_Quote_Rate" example on the docs page):
```json
{
  "accountNumber": {
    "value": "Your account number"
  },
  "rateRequestControlParameters": {
    "returnTransitTimes": false,
    "servicesNeededOnRateFailure": true,
    "variableOptions": "FREIGHT_GUARANTEE",
    "rateSortOrder": "SERVICENAMETRADITIONAL"
  },
  "requestedShipment": {
    "shipper": {
      "address": {
        "streetLines": ["1550 Union Blvd", "Suite 302"],
        "city": "Beverly Hills",
        "stateOrProvinceCode": "TN",
        "postalCode": "65247",
        "countryCode": "US",
        "residential": false
      }
    },
    "pickupDetail": {
      "readyDateTime": "2025-06-17",
      "latestPickupDateTime": "2025-06-17",
      "courierInstructions": "Leave package at reception",
      "requestType": "FUTURE_DAY",
      "requestSource": "AUTOMATION"
    },
    "recipient": {
      "address": {
        "streetLines": ["1550 Union Blvd", "Suite 302"],
        "city": "Beverly Hills",
        "stateOrProvinceCode": "TN",
        "postalCode": "65247",
        "countryCode": "US",
        "residential": false
      }
    },
    "serviceType": "STANDARD_OVERNIGHT",
    "preferredCurrency": "USD",
    "rateRequestType": ["LIST"],
    "shipDateStamp": "2019-09-05",
    "pickupType": "DROPOFF_AT_FEDEX_LOCATION",
    "requestedPackageLineItems": [
      {
        "subPackagingType": "BAG",
        "groupPackageCount": 1,
        "declaredValue": {
          "amount": "100",
          "currency": "USD"
        },
        "weight": {
          "units": "LB",
          "value": 22
        },
        "dimensions": {
          "length": 10,
          "width": 8,
          "height": 2,
          "units": "IN"
        }
      }
    ]
  },
  "carrierCodes": ["FDXE"]
}
```
(`rateRequestType` array value confirmed as `["LIST"]` in this sample — docs separately state `rateRequestType` can take `LIST` and/or `ACCOUNT` values, where `LIST` alone returns both list AND account-specific rates.)
Source: https://developer.fedex.com/api/en-us/catalog/rate/v1/docs.html (Full_Schema_Quote_Rate example + narrative text)

Key request fields confirmed:
- `accountNumber.value` (required) — FedEx account number
- `rateRequestControlParameters` (optional) — `returnTransitTimes`, `servicesNeededOnRateFailure`, `variableOptions`, `rateSortOrder`
- `requestedShipment` (required): `shipper.address.{streetLines,city,stateOrProvinceCode,postalCode,countryCode,residential}`, `recipient.address.{...same...}`, `pickupType` (e.g. `DROPOFF_AT_FEDEX_LOCATION`), `pickupDetail.{readyDateTime,latestPickupDateTime,requestType,requestSource}` (for `FUTURE_DAY` requestType), `serviceType`, `preferredCurrency`, `rateRequestType` (array: `LIST`, `ACCOUNT`), `shipDateStamp`, `requestedPackageLineItems[]` with `subPackagingType`, `groupPackageCount` (identical-package count), `declaredValue.{amount,currency}`, `weight.{units,value}` (units e.g. `LB`), `dimensions.{length,width,height,units}` (units e.g. `IN`)
- `processingOptions` (array, e.g. `["INCLUDE_PICKUPRATES"]`) — include pickup cost detail in response
- `carrierCodes` (array, e.g. `["FDXE"]`) — filter to specific FedEx operating company: `FDXE` (Express), `FDXG` (Ground), `FXSP` (SmartPost), `FXCC` (Custom Critical)
Source: https://developer.fedex.com/api/en-us/catalog/rate/v1/docs.html

### Response shape
Verbatim response example (trimmed, international-first service shown but structure is representative):
```json
{
  "transactionId": "624deea6-b709-470c-8c39-4b5511281492",
  "customerTransactionId": "AnyCo_order123456789",
  "output": {
    "rateReplyDetails": [
      {
        "serviceType": "INTERNATIONAL_FIRST",
        "serviceName": "FedEx International First",
        "packagingType": "YOUR_PACKAGING",
        "customerMessages": [
          {
            "code": "SERVICE.TYPE.INTERNATIONAL.MESSAGE",
            "message": "Rate does not include duties & taxes, clearance entry fees or other import fees..."
          }
        ],
        "ratedShipmentDetails": [
          {
            "rateType": "ACCOUNT",
            "ratedWeightMethod": "ACTUAL",
            "totalDiscounts": 0,
            "totalBaseCharge": 403.2,
            "totalNetCharge": 445.54,
            "totalVatCharge": 0,
            "totalNetFedExCharge": 445.54,
            "totalDutiesAndTaxes": 0,
            "totalNetTransportationAndPickupCharge": { "amount": 12.45 },
            "totalNetChargeWithDutiesAndTaxes": 445.54,
            "totalDutiesTaxesAndFees": 0
          }
        ]
      }
    ],
    "quoteDate": "2019-09-06",
    "encoded": false,
    "alerts": [
      {
        "code": "MONEYBACKGUARANTEE.NOT.ELIGIBLE",
        "message": "We are unable to process this request. Please try again later or contact FedEx Customer Service.",
        "alertType": "NOTE"
      }
    ]
  }
}
```
Source: https://developer.fedex.com/api/en-us/catalog/rate/v1/docs.html (response example on same page)

Confirmed fields: `transactionId` (top-level, per-request UUID — likely also echoed as a response header `X-Locale`/`X-Transaction-Id`; header name not re-confirmed in this pass, `?`), `customerTransactionId` (caller-supplied), `output.rateReplyDetails[].{serviceType, serviceName, packagingType, customerMessages[], ratedShipmentDetails[]}`, `ratedShipmentDetails[].{rateType (ACCOUNT/LIST/etc.), ratedWeightMethod, totalBaseCharge, totalNetCharge, totalNetChargeWithDutiesAndTaxes, totalDutiesAndTaxes, totalDutiesTaxesAndFees}`, `output.alerts[].{code,message,alertType}`.
Transit-time specific fields (`commit`/`operationalDetail` for delivery date/day) referenced narratively (FedEx Ground/Home Delivery responses "include the estimated days and date the package will be delivered") but exact field names for commit/transit block were **not captured verbatim** — `?`.

### Error shape
Not captured verbatim as a dedicated FedEx error-response JSON example in this pass (the Authorization page shows only OAuth-specific error text inline, not a `errors[].code/message` JSON sample for the Rate API itself). FedEx's general API error envelope is documented elsewhere in their catalog as `{"transactionId": ..., "errors": [{"code": ..., "message": ...}]}` but this exact shape was **not read directly** here — mark `?`.

### Normalisation (FedEx → canonical)
| Canonical field | FedEx source field |
|---|---|
| carrier | constant `"FedEx"` (not returned by API — caller sets it; `carrierCodes` in request implies which FedEx operating company) |
| service_code | `output.rateReplyDetails[].serviceType` |
| service_name | `output.rateReplyDetails[].serviceName` |
| amount | `ratedShipmentDetails[].totalNetCharge` (or `totalNetChargeWithDutiesAndTaxes` for landed cost) |
| currency | not shown explicitly per-charge in this trimmed example — request's `preferredCurrency` governs; exact response currency field (e.g. `currency` sibling to `totalNetCharge`) not confirmed verbatim — `?` |
| transit_days / delivery_date | `commit`/transit block — field names not confirmed verbatim in this pass (`?`); only enabled via `returnTransitTimes: true` |
| rate_kind | `ratedShipmentDetails[].rateType` → `ACCOUNT` \| `LIST` (maps directly to canonical `account`/`list`) |
| billable_weight | `ratedShipmentDetails[].ratedWeightMethod` (e.g. `ACTUAL`) — actual numeric billed weight value not shown in this trimmed excerpt — `?` |

---

## Unverified items summary (`?`)

- EasyPost: exact minimal address field set for a ZIP-only `/beta/rates` estimate; exact `messages[]` per-carrier error object shape; dedicated error-response envelope (code/message fields) and HTTP status codes; rate limits; whether a dedicated "test connection" endpoint exists beyond reusing `GET /carrier_accounts`.
- USPS: whether the externally-reachable OAuth/Prices host is `apis.usps.com` or `api.private.usps.com` (docs are inconsistent across the OpenAPI spec vs. the onboarding PDF); exact `ErrorMessage` schema field names; literal (not schema-derived) example request body for `base-rates/search`; whether/where transit-day or delivery-date fields exist in Prices v3 responses (likely not — separate Service Standards API).
- FedEx: sandbox vs production base hostnames for OAuth and Rate API (not stated on pages read); exact `POST /rate/v1/rates/quotes` path confirmation (inferred, not re-verified verbatim); response header name for transaction id; exact error-response envelope fields; exact transit/commit response field names; per-charge `currency` field name in `ratedShipmentDetails`; numeric billed weight value field.
