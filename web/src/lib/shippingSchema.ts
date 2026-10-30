import { z } from 'zod'

// Zod mirror of the Python wire models (solver/src/palletopt_solver/shipping/models.py,
// api/src/palletopt_api/quotes/models.py, quotes/errors.py), field-for-field. `.strict()`
// objects throughout, matching every other schema module in this directory (vehicleSchema.ts
// etc.) and the Python side's `extra="forbid"`. Money is always integer cents (`z.number().int()`,
// C8); `nmfc_class` stays a string so a half class like "92.5" can never become a float.

const ZIP_PATTERN = /^\d{5}(-\d{4})?$/

// --- shipping estimate (spec §2.5) ------------------------------------------

const packageInSchema = z
  .object({
    ref: z.string().min(1).max(120),
    length_mm: z.number().gte(1).lte(20000),
    width_mm: z.number().gte(1).lte(20000),
    height_mm: z.number().gte(1).lte(20000),
    weight_kg: z.number().gt(0).lte(50000),
  })
  .strict()
export type PackageIn = z.infer<typeof packageInSchema>

const handlingUnitInSchema = z
  .object({
    ref: z.string().min(1).max(120),
    length_mm: z.number().gte(1).lte(20000),
    width_mm: z.number().gte(1).lte(20000),
    height_mm: z.number().gte(1).lte(20000),
    weight_kg: z.number().gt(0).lte(50000),
    count: z.number().int().gte(1).lte(2000),
    stackable: z.boolean().default(false),
  })
  .strict()
export type HandlingUnitIn = z.infer<typeof handlingUnitInSchema>

export const estimateRequestSchema = z
  .object({
    schema_version: z.literal(1),
    packages: z.array(packageInSchema).max(200).default([]),
    handling_units: z.array(handlingUnitInSchema).max(60).default([]),
  })
  .strict()
  .refine((v) => v.packages.length > 0 || v.handling_units.length > 0, {
    message: 'give at least one package or handling unit',
    path: ['packages'],
  })
export type EstimateRequest = z.infer<typeof estimateRequestSchema>

export const flagSchema = z
  .object({
    code: z.string(),
    sub: z.string().nullable().default(null),
    text: z.string(),
  })
  .strict()
export type Flag = z.infer<typeof flagSchema>

export const carrierParcelEstimateSchema = z
  .object({
    dims_in: z.tuple([z.number().int(), z.number().int(), z.number().int()]),
    cube_in3: z.number().int(),
    actual_lb: z.number(),
    actual_lb_up: z.number().int(),
    dim_lb: z.number().int().nullable(),
    billable_lb: z.number().int(),
    flags: z.array(flagSchema),
    notes: z.array(z.string()),
  })
  .strict()
export type CarrierParcelEstimate = z.infer<typeof carrierParcelEstimateSchema>

const byCarrierSchema = z
  .object({
    fedex: carrierParcelEstimateSchema,
    ups: carrierParcelEstimateSchema,
    usps: carrierParcelEstimateSchema,
  })
  .strict()
export type ByCarrier = z.infer<typeof byCarrierSchema>

export const packageEstimateSchema = z
  .object({
    ref: z.string(),
    by_carrier: byCarrierSchema,
  })
  .strict()
export type PackageEstimate = z.infer<typeof packageEstimateSchema>

const trucksBasisEnum = z.enum(['exact', 'approximate', 'rough'])

export const handlingUnitEstimateSchema = z
  .object({
    ref: z.string(),
    count: z.number().int(),
    dims_in: z.tuple([z.number().int(), z.number().int(), z.number().int()]),
    cube_ft3: z.number(),
    weight_lb: z.number(),
    density_lb_ft3: z.number(),
    nmfc_class: z.string(),
  })
  .strict()
export type HandlingUnitEstimate = z.infer<typeof handlingUnitEstimateSchema>

export const shipmentEstimateSchema = z
  .object({
    pallets: z.number().int(),
    weight_lb: z.number(),
    linear_ft: z.number(),
    volume_ltl_advisory: z.boolean(),
    trucks_53ft: z.number().int(),
    trucks_basis: trucksBasisEnum,
    ftl_suggested: z.boolean(),
  })
  .strict()
export type ShipmentEstimate = z.infer<typeof shipmentEstimateSchema>

export const estimateResultSchema = z
  .object({
    schema_version: z.literal(1),
    rules_effective_from: z.string(),
    packages: z.array(packageEstimateSchema),
    handling_units: z.array(handlingUnitEstimateSchema),
    shipment: shipmentEstimateSchema.nullable(),
  })
  .strict()
export type EstimateResult = z.infer<typeof estimateResultSchema>

// --- lanes (spec §4.2-4.3) ---------------------------------------------------

export const accessorialEnum = z.enum([
  'liftgate_pickup',
  'liftgate_delivery',
  'residential_delivery',
  'limited_access_pickup',
  'limited_access_delivery',
  'inside_delivery',
  'appointment',
])
export type Accessorial = z.infer<typeof accessorialEnum>

export const laneSchema = z
  .object({
    from_zip: z.string().regex(ZIP_PATTERN),
    to_zip: z.string().regex(ZIP_PATTERN),
    residential: z.boolean().default(false),
    ship_date: z.string().nullable().optional(),
    from_city: z.string().max(60).nullable().optional(),
    from_state: z.string().regex(/^[A-Z]{2}$/).nullable().optional(),
    to_city: z.string().max(60).nullable().optional(),
    to_state: z.string().regex(/^[A-Z]{2}$/).nullable().optional(),
  })
  .strict()
export type Lane = z.infer<typeof laneSchema>

export const freightLaneSchema = z
  .object({
    from_zip: z.string().regex(ZIP_PATTERN),
    to_zip: z.string().regex(ZIP_PATTERN),
    pickup_date: z.string(),
    accessorials: z
      .array(accessorialEnum)
      .default([])
      .refine((v) => new Set(v).size === v.length, { message: 'accessorials must not repeat' }),
  })
  .strict()
export type FreightLane = z.infer<typeof freightLaneSchema>

// --- quote requests (spec §4.3) ---------------------------------------------

const toolEnum = z.enum(['case', 'pallet', 'mixed'])
export type Tool = z.infer<typeof toolEnum>

const parcelPackageInSchema = z
  .object({
    ref: z.string().min(1).max(120),
    length_mm: z.number().gte(1).lte(20000),
    width_mm: z.number().gte(1).lte(20000),
    height_mm: z.number().gte(1).lte(20000),
    weight_kg: z.number().gt(0).lte(50000),
    units_per_case: z.number().int().gte(1).lte(1_000_000),
  })
  .strict()
export type ParcelPackageIn = z.infer<typeof parcelPackageInSchema>

const orderParcelPackageInSchema = parcelPackageInSchema.safeExtend({
  count: z.number().int().gte(1).lte(200),
})
export type OrderParcelPackageIn = z.infer<typeof orderParcelPackageInSchema>

export const quoteParcelRequestSchema = z
  .object({
    schema_version: z.literal(1),
    tool: toolEnum,
    lane: laneSchema,
    packages: z.array(parcelPackageInSchema).min(1).max(5),
    providers: z.array(z.string()).nullable().optional(),
    hazmat: z.boolean().default(false),
  })
  .strict()
export type QuoteParcelRequest = z.infer<typeof quoteParcelRequestSchema>

const freightHandlingUnitInSchema = z
  .object({
    ref: z.string().min(1).max(120),
    length_mm: z.number().gte(1).lte(20000),
    width_mm: z.number().gte(1).lte(20000),
    height_mm: z.number().gte(1).lte(20000),
    weight_kg: z.number().gt(0).lte(50000),
    count: z.number().int().gte(1).lte(2000),
    stackable: z.boolean().default(false),
  })
  .strict()
export type FreightHandlingUnitIn = z.infer<typeof freightHandlingUnitInSchema>

export const quoteFreightRequestSchema = z
  .object({
    schema_version: z.literal(1),
    tool: toolEnum,
    hazmat: z.boolean().default(false),
    lane: freightLaneSchema,
    handling_units: z.array(freightHandlingUnitInSchema).min(1).max(20),
    modes: z.array(z.enum(['ltl', 'ftl'])).min(1).max(2),
    total_units: z.number().int().gte(1).nullable().optional(),
    parcel_packages: z.array(orderParcelPackageInSchema).max(10).nullable().optional(),
    providers: z.array(z.string()).nullable().optional(),
  })
  .strict()
  .refine((v) => new Set(v.modes).size === v.modes.length, { message: 'modes must not repeat', path: ['modes'] })
  .refine((v) => v.handling_units.reduce((sum, hu) => sum + hu.count, 0) <= 2000, {
    message: 'pallets is over the limit of 2000',
    path: ['handling_units'],
  })
  .refine((v) => !v.parcel_packages || v.parcel_packages.reduce((sum, p) => sum + p.count, 0) <= 200, {
    message: 'cases is over the parcel-mode limit of 200',
    path: ['parcel_packages'],
  })
export type QuoteFreightRequest = z.infer<typeof quoteFreightRequestSchema>

// --- quote results (spec §4.2-4.3) ------------------------------------------

const rateKindEnum = z.enum(['account', 'list', 'retail'])
const basisEnum = z.enum(['quoted', 'scaled_estimate'])
const quoteModeEnum = z.enum(['parcel', 'ltl', 'ftl'])

export const rateLineSchema = z
  .object({
    provider: z.string(),
    carrier: z.string(),
    service_code: z.string(),
    service_name: z.string(),
    amount_cents: z.number().int().gte(0),
    currency: z.string().min(3).max(3),
    transit_days: z.number().int().nullable().optional(),
    delivery_date: z.string().nullable().optional(),
    rate_kind: rateKindEnum,
    environment: z.enum(['test', 'production']),
    billable_weight_lb: z.number().nullable().optional(),
    quote_id: z.string().nullable().optional(),
    expires_at: z.string().nullable().optional(),
    package_ref: z.string().nullable().optional(),
    notes: z.array(z.string()).default([]),
    basis: basisEnum.default('quoted'),
  })
  .strict()
export type RateLine = z.infer<typeof rateLineSchema>

// R24 (W-I1): the known §4.4 error vocabulary, exported for UI copy (choosing display text per
// code) — NOT used to validate the wire `code` field below. The Python wire model
// (`ProviderErrorOut.code: str`, api/src/palletopt_api/quotes/models.py) has no `Literal`;
// only `quotes/errors.py`'s `ProviderError.__init__` enforces membership in `ERROR_CODES` at
// construction time, before serialization. A closed zod enum on the wire field would throw on
// the *whole* response the day the API adds a 15th code before the web redeploys, which would
// take down the successful lines along with the one unrecognized error — exactly what
// `errors: []` exists to avoid for partial degradation (spec §1.4 "Partial").
export const errorCodeEnum = z.enum([
  'not_connected',
  'provider_not_available',
  'hazmat_unsupported',
  'quotes_busy',
  'auth_failed',
  'env_mismatch',
  'invalid_request',
  'no_rates',
  'rate_limited',
  'timeout',
  'blocked_host',
  'carrier_unavailable',
  'carrier_error',
])
export type KnownErrorCode = z.infer<typeof errorCodeEnum>

export const providerErrorOutSchema = z
  .object({
    provider: z.string().nullable(),
    code: z.string(),
    message: z.string(),
    mode: quoteModeEnum.nullable().optional(),
    package_ref: z.string().nullable().optional(),
    retry_after_s: z.number().int().nullable().optional(),
  })
  .strict()
export type ProviderErrorOut = z.infer<typeof providerErrorOutSchema>

const cheapestSchema = z
  .object({
    line_index: z.number().int(),
    cost_per_unit_cents: z.number().int(),
  })
  .strict()
export type Cheapest = z.infer<typeof cheapestSchema>

const parcelPackageResultSchema = z
  .object({
    ref: z.string(),
    units_per_case: z.number().int(),
    estimate: byCarrierSchema,
    lines: z.array(rateLineSchema),
    cheapest: cheapestSchema.nullable(),
  })
  .strict()
export type ParcelPackageResult = z.infer<typeof parcelPackageResultSchema>

const quoteMetaSchema = z
  .object({
    timings_ms: z.record(z.string(), z.number()),
  })
  .strict()
export type QuoteMeta = z.infer<typeof quoteMetaSchema>

export const quoteParcelResultSchema = z
  .object({
    schema_version: z.literal(1),
    quoted_at: z.string(),
    lane: laneSchema,
    packages: z.array(parcelPackageResultSchema),
    errors: z.array(providerErrorOutSchema),
    meta: quoteMetaSchema,
  })
  .strict()
export type QuoteParcelResult = z.infer<typeof quoteParcelResultSchema>

export const compareEntrySchema = z
  .object({
    mode: quoteModeEnum,
    total_cents: z.number().int(),
    cost_per_unit_cents: z.number().int().nullable(),
    provider: z.string(),
    service_name: z.string(),
    basis: basisEnum,
  })
  .strict()
export type CompareEntry = z.infer<typeof compareEntrySchema>

export const parcelModeResultSchema = z
  .object({
    lines: z.array(rateLineSchema),
    total_cents: z.number().int(),
    count_note: z.string(),
  })
  .strict()
export type ParcelModeResult = z.infer<typeof parcelModeResultSchema>

const freightEstimateSchema = z
  .object({
    handling_units: z.array(handlingUnitEstimateSchema),
    shipment: shipmentEstimateSchema,
  })
  .strict()
export type FreightEstimate = z.infer<typeof freightEstimateSchema>

export const quoteFreightResultSchema = z
  .object({
    schema_version: z.literal(1),
    quoted_at: z.string(),
    lane: freightLaneSchema,
    estimate: freightEstimateSchema,
    ltl: z.array(rateLineSchema),
    ftl: z.array(rateLineSchema),
    parcel: parcelModeResultSchema.nullable(),
    compare: z.array(compareEntrySchema),
    errors: z.array(providerErrorOutSchema),
    meta: quoteMetaSchema,
  })
  .strict()
export type QuoteFreightResult = z.infer<typeof quoteFreightResultSchema>

// --- carriers (spec §3.3) ----------------------------------------------------

export const carrierPutSchema = z
  .object({
    environment: z.enum(['test', 'production']),
    fields: z.record(z.string(), z.string()).default({}),
  })
  .strict()
export type CarrierPut = z.infer<typeof carrierPutSchema>

const carrierLastTestSchema = z
  .object({
    ok: z.boolean(),
    at: z.string(),
    message: z.string(),
  })
  .strict()
export type CarrierLastTest = z.infer<typeof carrierLastTestSchema>

export const carrierStatusSchema = z
  .object({
    provider: z.string(),
    label: z.string(),
    modes: z.array(quoteModeEnum),
    connected: z.boolean(),
    environment: z.enum(['test', 'production']).nullable(),
    hint: z.string().nullable(),
    fields_set: z.array(z.string()),
    last_test: carrierLastTestSchema.nullable(),
    gates: z.record(z.string(), z.string()),
    help_text: z.string(),
    signup_url: z.string(),
  })
  .strict()
export type CarrierStatus = z.infer<typeof carrierStatusSchema>

export const carrierTestResultSchema = z
  .object({
    ok: z.boolean(),
    message: z.string(),
    mode_reported: z.string().nullable().optional(),
  })
  .strict()
export type CarrierTestResult = z.infer<typeof carrierTestResultSchema>

// --- lanes & history (spec §6) -----------------------------------------------

export const savedLaneInSchema = z
  .object({
    name: z.string().min(1).max(80),
    from_zip: z.string().regex(ZIP_PATTERN),
    to_zip: z.string().regex(ZIP_PATTERN),
    residential: z.boolean().default(false),
    accessorials: z.array(accessorialEnum).default([]),
  })
  .strict()
export type SavedLaneIn = z.infer<typeof savedLaneInSchema>

export const savedLaneSchema = savedLaneInSchema.safeExtend({
  id: z.string(),
  created_at: z.string(),
})
export type SavedLane = z.infer<typeof savedLaneSchema>

// R24 (W-I2): plain `z.string()`, matching the Python response model exactly
// (`HistorySummary.from_zip`/`to_zip: str`, no `Field(pattern=...)`, unlike
// Lane/FreightLane/SavedLaneIn which do pattern-validate at write time). This is a read path —
// a row written by something that bypasses the request-time validator (migration, manual DB
// fix, future bulk import) must not take down the whole listHistory() page over one odd ZIP.
export const historySummarySchema = z
  .object({
    id: z.string(),
    created_at: z.string(),
    tool: toolEnum,
    kind: z.enum(['parcel', 'freight']),
    from_zip: z.string(),
    to_zip: z.string(),
    cheapest_cents: z.number().int().nullable(),
    providers: z.array(z.string()),
  })
  .strict()
export type HistorySummary = z.infer<typeof historySummarySchema>

export const historyPageSchema = z
  .object({
    items: z.array(historySummarySchema),
    total: z.number().int(),
  })
  .strict()
export type HistoryPage = z.infer<typeof historyPageSchema>

export const historyEntrySchema = z
  .object({
    id: z.string(),
    created_at: z.string(),
    tool: toolEnum,
    kind: z.enum(['parcel', 'freight']),
    request: z.record(z.string(), z.unknown()),
    response: z.record(z.string(), z.unknown()),
  })
  .strict()
export type HistoryEntry = z.infer<typeof historyEntrySchema>
