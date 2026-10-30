# Phase 6 (shipping quotes) — owner decisions

Tyler answered these on 2026-10-29 (clarify form):

| # | Decision | Answer |
|---|---|---|
| D1 | First-release scope | **Quotes only.** Users compare prices; nothing is bought, no labels, no bookings. |
| D2 | Whose rates | **Each user connects their own carrier accounts** (their negotiated rates; this is also the SaaS model). |
| D3 | Freight coverage | **Domestic US LTL pallets + full truckload.** International ocean/air is out of scope. |
| D4 | Accounts Tyler already has | **EasyPost.** He has no USPS or FedEx developer accounts yet; sandbox keys are enough to build. |
| D5 | Order vs Phase 5 (SaaS) | **Build quotes now in the local app**, designed so they carry into the SaaS (per-user credentials, nothing single-tenant baked in). |

## Controller verification (2026-10-29)

These were checked against the official pages after the lanes returned:

- **Confirmed: USPS DIM divisor is 139, effective 2026-07-12** (Federal Register 2026-09785; Postal Bulletin 22705). It applies above 1,728 in³, with dimensions rounded **up** to the whole inch and the DIM weight rounded up.
- **Confirmed: EasyPost `POST /beta/rates`** returns rates without creating a Shipment. A `Rate` carries `rate`, `list_rate`, `retail_rate`, `delivery_days`, `carrier` and `service`. The pricing page shows Wallet free up to 3,000 labels, BYOCA at $20/month, and **Forge** (white-label for platforms; contact sales).
- **Corrected: uShip is not self-serve.** developer.uship.com is "Private Documentation — you must have been invited", so lane 2's "self-serve sandbox" claim is wrong. It is dropped as a first integration.
- **Corrected: Loadsmart ShipperGuide API is not fully self-serve.** The docs are public, but API access needs an active Shipper account plus a request to the Account Manager, who issues a Client ID and Secret.
- **Uber Freight:** the docs require registration, and connecting needs approval by Uber Freight staff.
- **FedEx Freight LTL API:** the docs are public on developer.fedex.com and it gives rate quotes. It sits on the same FedEx developer portal and project model as the FedEx parcel Rate API.
- **Note:** EasyPost also sells a cartonization and load-planning product (MagicLogic), which is a competitor signal.
