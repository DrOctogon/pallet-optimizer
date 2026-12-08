import type {
  EstimateResult,
  HandlingUnitEstimate,
  QuoteParcelResult,
  QuoteFreightResult,
  CarrierStatus,
} from '../lib/shippingSchema.ts'

// Shared fixtures for shippingSchema/shippingApi/shippingStore tests, computed by hand from
// the design spec's worked examples (§2.2 table, §2.3 F1) so every one is a real, parseable
// wire value rather than an arbitrary placeholder. Values recomputed and cross-checked against
// the spec's table at docs/superpowers/specs/2026-10-29-shipping-quotes-design.md §2.2.

const UPS_NOTE = 'UPS DIM assumes daily/account rates (÷139)'

// --- E1: 400x300x250mm, 12kg -> 16,12,10 in, cube 1920, no flags on any carrier ------------

export const E1_ESTIMATE: EstimateResult = {
  schema_version: 1,
  rules_effective_from: '2026-07-12',
  packages: [
    {
      ref: 'E1',
      by_carrier: {
        fedex: { dims_in: [16, 12, 10], cube_in3: 1920, actual_lb: 26.455, actual_lb_up: 27, dim_lb: 14, billable_lb: 27, flags: [], notes: [] },
        ups: { dims_in: [16, 12, 10], cube_in3: 1920, actual_lb: 26.455, actual_lb_up: 27, dim_lb: 14, billable_lb: 27, flags: [], notes: [UPS_NOTE] },
        usps: { dims_in: [16, 12, 10], cube_in3: 1920, actual_lb: 26.455, actual_lb_up: 27, dim_lb: 14, billable_lb: 27, flags: [], notes: [] },
      },
    },
  ],
  handling_units: [],
  shipment: null,
}

// --- E5: 762x762x355.6mm (30x30x14 in), 2kg -> cube 12,600, UPS AH (cube>10368), FedEx AH
// (L+girth 118>105), USPS DIM capped at 70 with usps_dim_capped + oversize + nonstd flags -----

export const E5_ESTIMATE: EstimateResult = {
  schema_version: 1,
  rules_effective_from: '2026-07-12',
  packages: [
    {
      ref: 'E5',
      by_carrier: {
        fedex: {
          dims_in: [30, 30, 14],
          cube_in3: 12600,
          actual_lb: 4.409,
          actual_lb_up: 5,
          dim_lb: 91,
          billable_lb: 91,
          flags: [{ code: 'AH', sub: null, text: 'length + girth 118 in exceeds 105 in' }],
          notes: [],
        },
        ups: {
          dims_in: [30, 30, 14],
          cube_in3: 12600,
          actual_lb: 4.409,
          actual_lb_up: 5,
          dim_lb: 91,
          billable_lb: 91,
          flags: [{ code: 'AH', sub: null, text: 'cube 12,600 in3 exceeds 10,368 in3' }],
          notes: [UPS_NOTE],
        },
        usps: {
          dims_in: [30, 30, 14],
          cube_in3: 12600,
          actual_lb: 4.409,
          actual_lb_up: 5,
          dim_lb: 91,
          billable_lb: 70,
          flags: [
            { code: 'USPS nonstd', sub: 'length_22_30', text: 'longest side 30 in is between 22 and 30 in' },
            { code: 'USPS nonstd', sub: 'volume_over_2ft3', text: 'cube 12,600 in3 exceeds 2 ft3 (3,456 in3)' },
            { code: 'usps_dim_capped', sub: null, text: 'DIM weight 91 lb is billed at the 70 lb USPS cap' },
            { code: 'USPS oversize', sub: null, text: 'length + girth 118 in is between 108 and 130 in' },
          ],
          notes: [],
        },
      },
    },
  ],
  handling_units: [],
  shipment: null,
}

// --- E6: 2540x254x203.2mm (100x10x8 in), 2kg -> cube 8000, UPS Large (longest>96, suppresses
// AH) billable forced to 90, FedEx AH (longest>48 and L+girth>105), USPS over max + nonstd -----

export const E6_ESTIMATE: EstimateResult = {
  schema_version: 1,
  rules_effective_from: '2026-07-12',
  packages: [
    {
      ref: 'E6',
      by_carrier: {
        fedex: {
          dims_in: [100, 10, 8],
          cube_in3: 8000,
          actual_lb: 4.409,
          actual_lb_up: 5,
          dim_lb: 58,
          billable_lb: 58,
          flags: [{ code: 'AH', sub: null, text: 'longest side 100 in exceeds 48 in' }],
          notes: [],
        },
        ups: {
          dims_in: [100, 10, 8],
          cube_in3: 8000,
          actual_lb: 4.409,
          actual_lb_up: 5,
          dim_lb: 58,
          billable_lb: 90,
          flags: [{ code: 'Large', sub: null, text: 'longest side 100 in exceeds 96 in; AH is suppressed and billable is at least 90 lb' }],
          notes: [UPS_NOTE],
        },
        usps: {
          dims_in: [100, 10, 8],
          cube_in3: 8000,
          actual_lb: 4.409,
          actual_lb_up: 5,
          dim_lb: 58,
          billable_lb: 58,
          flags: [
            { code: 'USPS over max', sub: null, text: 'length + girth 136 in exceeds 130 in' },
            { code: 'USPS nonstd', sub: 'length_over_30', text: 'longest side 100 in exceeds 30 in' },
            { code: 'USPS nonstd', sub: 'volume_over_2ft3', text: 'cube 8,000 in3 exceeds 2 ft3 (3,456 in3)' },
          ],
          notes: [],
        },
      },
    },
  ],
  handling_units: [],
  shipment: null,
}

// --- F1: the v4 mixed-pallet contract example's build B1, 48x40x22 in, 218.258 lb,
// density 8.9287 lb/ft3 -> NMFC class "100" (spec §2.3) ----------------------------------------

export const F1_HANDLING_UNIT: HandlingUnitEstimate = {
  ref: 'B1',
  count: 1,
  dims_in: [48, 40, 22],
  cube_ft3: 24.4444,
  weight_lb: 218.258,
  density_lb_ft3: 8.9287,
  nmfc_class: '100',
}

// --- a parcel quote with 2 provider lines (one environment "test") and 1 error --------------

export const PARCEL_QUOTE_RESULT: QuoteParcelResult = {
  schema_version: 1,
  quoted_at: '2026-10-29T18:00:00Z',
  lane: { from_zip: '93101', to_zip: '10001', residential: false },
  packages: [
    {
      ref: 'c1',
      units_per_case: 24,
      estimate: E1_ESTIMATE.packages[0]!.by_carrier,
      lines: [
        {
          provider: 'easypost',
          carrier: 'USPS',
          service_code: 'GroundAdvantage',
          service_name: 'USPS Ground Advantage',
          amount_cents: 820,
          currency: 'USD',
          transit_days: 3,
          delivery_date: null,
          rate_kind: 'account',
          environment: 'test',
          billable_weight_lb: 27,
          quote_id: null,
          expires_at: null,
          package_ref: 'c1',
          notes: [],
          basis: 'quoted',
        },
        {
          provider: 'fedex',
          carrier: 'FedEx',
          service_code: 'FEDEX_GROUND',
          service_name: 'FedEx Ground',
          amount_cents: 1540,
          currency: 'USD',
          transit_days: 4,
          delivery_date: null,
          rate_kind: 'account',
          environment: 'production',
          billable_weight_lb: 27,
          quote_id: 'q-fedex-1',
          expires_at: '2026-10-30T18:00:00Z',
          package_ref: 'c1',
          notes: ['List $18.40'],
          basis: 'quoted',
        },
      ],
      cheapest: { line_index: 0, cost_per_unit_cents: 35 },
    },
  ],
  errors: [{ provider: 'usps', code: 'auth_failed', message: 'USPS credentials rejected', mode: null, package_ref: 'c1', retry_after_s: null }],
  meta: { timings_ms: { easypost: 320, fedex: 410, usps: 180 } },
}

// --- a freight quote with LTL, FTL, parcel (basis "scaled_estimate") and compare entries -----

export const FREIGHT_QUOTE_RESULT: QuoteFreightResult = {
  schema_version: 1,
  quoted_at: '2026-10-29T18:05:00Z',
  lane: { from_zip: '93101', to_zip: '10001', pickup_date: '2026-11-02', accessorials: ['liftgate_delivery'] },
  estimate: {
    handling_units: [F1_HANDLING_UNIT],
    shipment: { pallets: 8, weight_lb: 1746.1, linear_ft: 26.7, volume_ltl_advisory: true, trucks_53ft: 1, trucks_basis: 'exact', ftl_suggested: true },
  },
  ltl: [
    {
      provider: 'fedex',
      carrier: 'FedEx Freight',
      service_code: 'FXFE',
      service_name: 'FedEx Freight Priority',
      amount_cents: 48500,
      currency: 'USD',
      transit_days: 3,
      delivery_date: null,
      rate_kind: 'account',
      environment: 'test',
      billable_weight_lb: 1746.1,
      quote_id: 'q-ltl-1',
      expires_at: '2026-11-05T00:00:00Z',
      package_ref: null,
      notes: ['Liftgate delivery $65.00'],
      basis: 'quoted',
    },
  ],
  ftl: [
    {
      provider: 'loadsmart',
      carrier: 'Loadsmart',
      service_code: 'FTL_DRY_VAN',
      service_name: 'Full truckload, dry van',
      amount_cents: 185000,
      currency: 'USD',
      transit_days: 2,
      delivery_date: null,
      rate_kind: 'account',
      environment: 'test',
      billable_weight_lb: null,
      quote_id: 'q-ftl-1',
      expires_at: '2026-11-05T00:00:00Z',
      package_ref: null,
      notes: [],
      basis: 'quoted',
    },
  ],
  parcel: {
    lines: [
      {
        provider: 'easypost',
        carrier: 'USPS',
        service_code: 'GroundAdvantage',
        service_name: 'USPS Ground Advantage',
        amount_cents: 6560,
        currency: 'USD',
        transit_days: 3,
        delivery_date: null,
        rate_kind: 'account',
        environment: 'test',
        billable_weight_lb: 27,
        quote_id: null,
        expires_at: null,
        package_ref: 'c1',
        notes: [],
        basis: 'scaled_estimate',
      },
    ],
    total_cents: 6560,
    count_note: '8 x single-parcel rate (estimate)',
  },
  compare: [
    { mode: 'ltl', total_cents: 48500, cost_per_unit_cents: 6063, provider: 'fedex', service_name: 'FedEx Freight Priority', basis: 'quoted' },
    { mode: 'ftl', total_cents: 185000, cost_per_unit_cents: 23125, provider: 'loadsmart', service_name: 'Full truckload, dry van', basis: 'quoted' },
    { mode: 'parcel', total_cents: 6560, cost_per_unit_cents: 820, provider: 'easypost', service_name: 'USPS Ground Advantage', basis: 'scaled_estimate' },
  ],
  errors: [],
  meta: { timings_ms: { fedex: 390, loadsmart: 510, easypost: 300 } },
}

// --- carriers list including a gated row (fedex LTL: "Saved — quotes coming soon") ----------

export const CARRIERS_LIST: CarrierStatus[] = [
  {
    provider: 'easypost',
    label: 'EasyPost',
    modes: ['parcel'],
    connected: true,
    environment: 'test',
    hint: '0000',
    fields_set: ['api_key'],
    last_test: { ok: true, at: '2026-10-29T17:00:00Z', message: 'OK' },
    gates: {},
    help_text: 'Create an EasyPost account, then copy a test or production API key.',
    signup_url: 'https://www.easypost.com/signup',
  },
  {
    provider: 'usps',
    label: 'USPS',
    modes: ['parcel'],
    connected: false,
    environment: null,
    hint: null,
    fields_set: [],
    last_test: null,
    gates: {},
    help_text: 'Register a free developer app at the USPS developer portal and request the Domestic Prices API.',
    signup_url: 'https://developer.usps.com',
  },
  {
    provider: 'fedex',
    label: 'FedEx',
    modes: ['parcel', 'ltl'],
    connected: true,
    environment: 'test',
    hint: '0000',
    fields_set: ['client_id', 'client_secret', 'account_number'],
    last_test: { ok: true, at: '2026-10-29T17:05:00Z', message: 'parcel OK; LTL check after FedEx Freight setup' },
    gates: { ltl: 'FedEx Freight: available after connection setup' },
    help_text: 'Create a free FedEx developer project for the Rate API and Freight LTL API.',
    signup_url: 'https://developer.fedex.com',
  },
  {
    provider: 'loadsmart',
    label: 'Loadsmart',
    modes: ['ftl'],
    connected: false,
    environment: null,
    hint: null,
    fields_set: [],
    last_test: null,
    gates: { ftl: 'Live truckload quotes: available after Loadsmart API access' },
    help_text: 'Create a ShipperGuide shipper account, then ask your Account Manager for API access.',
    signup_url: 'https://loadsmart.com',
  },
]
