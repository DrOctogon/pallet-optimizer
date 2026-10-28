import { z } from 'zod'

// --- Shared enums and primitives (v4 wire format; §4.1, §4.2) -------------
// Own enums, redeclared here rather than imported from schema.ts/caseSchema.ts (seams §3.3,
// "per-tool schema files"; mirrors caseSchema.ts/vehicleSchema.ts each redeclaring uprightEnum).

const uprightEnum = z.enum(['H', 'W', 'L'])
const layerKindEnum = z.enum(['full', 'partial', 'mixed', 'top'])
const strategyEnum = z.enum(['separate', 'mixed'])
const unplaceableReasonEnum = z.enum(['TOO_TALL', 'TOO_HEAVY', 'FOOTPRINT_TOO_LARGE', 'FOOTPRINT_TOO_FINE'])

const uprightListSchema = z
  .array(uprightEnum)
  .min(1)
  .refine((arr) => new Set(arr).size === arr.length, { message: 'allowed_upright must not contain duplicates' })

const positiveLengthMm = z.number().gte(1).lte(20000)

// §4.4 problem-size limits mirrored here for client-side feedback only (measured constants
// live server-side in mixed/limits.py; these are not literal-synced, just the current values).
const MAX_SKUS = 150
const MAX_TOTAL_CASES = 20_000

// --- MixedSku, MixedConstraints (§4.1) -------------------------------------

const SKU_ID_RE = /^[A-Za-z0-9 ._/-]+$/

export const mixedSkuSchema = z
  .object({
    sku_id: z.string().min(1).max(40).regex(SKU_ID_RE, { message: 'sku_id may only contain letters, digits, space, . _ / -' }),
    name: z.string().max(80).nullable(),
    length_mm: positiveLengthMm,
    width_mm: positiveLengthMm,
    height_mm: positiveLengthMm,
    weight_kg: z.number().gt(0).lte(10000),
    qty: z.number().int().gte(1).lte(20000),
    allowed_upright: uprightListSchema,
    max_load_on_top_kg: z.number().gte(0).nullable(),
    top_only: z.boolean(),
  })
  .strict()
export type MixedSku = z.infer<typeof mixedSkuSchema>

export const mixedConstraintsSchema = z
  .object({
    max_load_height_mm: positiveLengthMm,
    max_gross_weight_kg: z.number().gt(0),
    min_support_frac: z.number().gte(0.5).lte(1.0),
    // B2 (Phase 4.1): the load's centre-of-gravity offset limit, mm — optional, defaults to
    // `null` (no limit) so an old v4 request missing this field entirely still parses, and the
    // server's own choices stay byte-identical to Phase 4 when it's never set.
    max_cog_offset_mm: z.number().gte(0).lte(5000).nullable().default(null),
  })
  .strict()
export type MixedConstraints = z.infer<typeof mixedConstraintsSchema>

/** Slice-1 `Pallet`, reused (§4.1: "`pallet: Pallet` # slice 1 model, reused"); redeclared here
 * (own `_Wire`, seams §1.1) rather than imported from schema.ts/caseSchema.ts's unexported ones. */
const mixedPalletSchema = z
  .object({
    name: z.string(),
    length_mm: positiveLengthMm,
    width_mm: positiveLengthMm,
    height_mm: positiveLengthMm,
    weight_kg: z.number().gte(0),
  })
  .strict()
export type MixedPallet = z.infer<typeof mixedPalletSchema>

// --- MixedPalletInputs (§4.1) -----------------------------------------------

/**
 * §4.1's cross-field rules this mirror checks: duplicate `sku_id` (second occurrence),
 * total qty over `MAX_TOTAL_CASES`, SKU count over `MAX_SKUS`, `max_load_height_mm` over the
 * pallet height, `max_gross_weight_kg` over the pallet weight. The §4.4 *raw bound* (pre-search
 * volume/weight pallet-count estimate) is deliberately not reproduced here — it duplicates
 * solver math server-side owns; the API's 422 at `["skus"]` is the source of truth for it, the
 * same way any other 422 flows through `useMixedPallet`/`mixedApi.ts`.
 */
export const mixedPalletInputsSchema = z
  .object({
    schema_version: z.literal(4),
    mode: z.literal('mixed_pallet'),
    skus: z.array(mixedSkuSchema).min(1),
    pallet: mixedPalletSchema,
    constraints: mixedConstraintsSchema,
  })
  .strict()
  .superRefine((data, ctx) => {
    if (data.skus.length > MAX_SKUS) {
      ctx.addIssue({ code: 'custom', path: ['skus'], message: `This order has ${data.skus.length} SKUs (limit ${MAX_SKUS}).` })
    }

    const seen = new Set<string>()
    for (let i = 0; i < data.skus.length; i++) {
      const id = data.skus[i]!.sku_id
      if (seen.has(id)) {
        ctx.addIssue({ code: 'custom', path: ['skus', i, 'sku_id'], message: `duplicate sku_id "${id}"` })
      }
      seen.add(id)
    }

    const totalQty = data.skus.reduce((sum, s) => sum + s.qty, 0)
    if (totalQty > MAX_TOTAL_CASES) {
      ctx.addIssue({ code: 'custom', path: ['skus'], message: `This order has ${totalQty} cases (limit ${MAX_TOTAL_CASES}).` })
    }

    if (data.constraints.max_load_height_mm <= data.pallet.height_mm) {
      ctx.addIssue({
        code: 'custom',
        path: ['constraints', 'max_load_height_mm'],
        message: 'max_load_height_mm must exceed pallet.height_mm',
      })
    }
    if (data.constraints.max_gross_weight_kg <= data.pallet.weight_kg) {
      ctx.addIssue({
        code: 'custom',
        path: ['constraints', 'max_gross_weight_kg'],
        message: 'max_gross_weight_kg must exceed pallet.weight_kg',
      })
    }
  })
export type MixedPalletInputs = z.infer<typeof mixedPalletInputsSchema>

// --- MixedPalletResult (§4.2) -----------------------------------------------

const lowerBoundSchema = z
  .object({
    volume: z.number().int().gte(0),
    weight: z.number().int().gte(0),
    value: z.number().int().gte(0),
  })
  .strict()

const planTriedSchema = z
  .object({
    plan: z.string(),
    pallets: z.number().int().gte(0).nullable(),
    abandoned: z.boolean(),
  })
  .strict()

const mixedSummarySchema = z
  .object({
    pallets: z.number().int().gte(0),
    builds: z.number().int().gte(0),
    cases: z.number().int().gte(0),
    lower_bound: lowerBoundSchema,
    volume_used_frac: z.number().gte(0),
    full_layers: z.number().int().gte(0),
    mixed_layers: z.number().int().gte(0),
    strategy: strategyEnum,
    plan: z.string(),
    top_only_pallets: z.number().int().gte(0),
    // B6 (Phase 4.1): the maximum cog_offset_mm over every build (0 for no builds) — always
    // present, the server computes it whether or not a limit is set.
    max_cog_offset_mm: z.number().gte(0),
  })
  .strict()

const mixedPlacementSchema = z
  .object({
    sku_id: z.string(),
    x_mm: z.number(),
    y_mm: z.number(),
    z_mm: z.number(),
    dx_mm: z.number().gt(0),
    dy_mm: z.number().gt(0),
    dz_mm: z.number().gt(0),
    upright: uprightEnum,
    build_order: z.number().int().gt(0),
  })
  .strict()
export type MixedPlacement = z.infer<typeof mixedPlacementSchema>

const mixedLayerSchema = z
  .object({
    index: z.number().int().gte(0),
    kind: layerKindEnum,
    z_mm: z.number().gte(0),
    height_mm: z.number().gt(0),
    weight_kg: z.number().gte(0),
    placements: z.array(mixedPlacementSchema),
  })
  .strict()
export type MixedLayer = z.infer<typeof mixedLayerSchema>

const skuCountSchema = z.object({ sku_id: z.string(), cases: z.number().int().gte(0) }).strict()

const palletBuildSchema = z
  .object({
    build_id: z.string(),
    copies: z.number().int().gte(1),
    load_height_mm: z.number().gte(0),
    gross_weight_kg: z.number().gte(0),
    sku_counts: z.array(skuCountSchema),
    layers: z.array(mixedLayerSchema),
    // B1/B5/B6 (Phase 4.1): always present — the server computes the load's centre of
    // gravity whether or not a limit is set. `cog_within_limit` is `null` with no limit set,
    // `true`/`false` otherwise (B3/B5: a single-layer pallet over the limit is still built).
    cog_offset_mm: z.number().gte(0),
    cog_within_limit: z.boolean().nullable(),
  })
  .strict()
export type PalletBuild = z.infer<typeof palletBuildSchema>

const skuTotalSchema = z
  .object({
    sku_id: z.string(),
    requested: z.number().int().gte(0),
    placed: z.number().int().gte(0),
    unplaceable: z.number().int().gte(0),
  })
  .strict()

const unplaceableEntrySchema = z
  .object({
    sku_id: z.string(),
    qty: z.number().int().gte(0),
    reason: unplaceableReasonEnum,
    detail: z.string(),
  })
  .strict()
export type UnplaceableEntry = z.infer<typeof unplaceableEntrySchema>

const mixedMetaSchema = z
  .object({
    timings_ms: z.record(z.string(), z.number()),
    pool_degraded: z.boolean(),
    plans_tried: z.array(planTriedSchema),
  })
  .strict()

export const mixedPalletResultSchema = z
  .object({
    schema_version: z.literal(4),
    mode: z.literal('mixed_pallet'),
    summary: mixedSummarySchema,
    builds: z.array(palletBuildSchema),
    sku_totals: z.array(skuTotalSchema),
    unplaceable: z.array(unplaceableEntrySchema),
    meta: mixedMetaSchema,
  })
  .strict()
export type MixedPalletResult = z.infer<typeof mixedPalletResultSchema>
