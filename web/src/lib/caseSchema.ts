import { z } from 'zod'

// --- Shared enums and primitives (v2 wire format; §4, §6, Wire Format v2) --

const uprightEnum = z.enum(['H', 'W', 'L'])
const caseStyleEnum = z.enum(['rsc', 'fol', 'wrap'])
const candidateSourceEnum = z.enum(['search', 'fixed', 'library'])
const warningEnum = z.enum(['HEAVY_CASE', 'DERIVED_BLANK', 'PALLET_NOT_PROVEN'])
const limitingFactorEnum = z.enum(['height', 'weight', 'max_layers'])
const familyEnum = z.enum(['column', 'two_block', 'pinwheel', 'guillotine', 'optimized'])
const excludedReasonEnum = z.enum(['PALLET_PROBLEM_TOO_LARGE', 'NO_PALLET_FIT'])
const metaReasonEnum = z.enum(['PRODUCT_DOES_NOT_FIT'])
const presetGroupEnum = z.enum(['iso_modular', 'us_stock'])
const basisEnum = z.enum(['outside', 'inside'])

const uprightListSchema = z
  .array(uprightEnum)
  .min(1)
  .refine((arr) => new Set(arr).size === arr.length, { message: 'allowed_upright must not contain duplicates' })

/** A length-mm triple keyed `length`/`width`/`height` (as opposed to the flat `*_mm` entities). */
const dims3Schema = z
  .object({
    length: z.number().gt(0),
    width: z.number().gt(0),
    height: z.number().gt(0),
  })
  .strict()

// --- Catalog entities (§4.3, §4.3a, §4.4) ----------------------------------

export const boardSchema = z
  .object({
    key: z.string(),
    name: z.string(),
    caliper_mm: z.number().gte(0.1).lte(20),
    grammage_gsm: z.number().gte(50).lte(3000),
  })
  .strict()
export type Board = z.infer<typeof boardSchema>

export const casePresetSchema = z
  .object({
    key: z.string(),
    name: z.string(),
    group: presetGroupEnum,
    basis: basisEnum,
    length_mm: z.number().gt(0),
    width_mm: z.number().gt(0),
    height_mm: z.number().gt(0).nullable(),
    source: z.string(),
  })
  .strict()
export type CasePreset = z.infer<typeof casePresetSchema>

const allowancesSchema = z
  .object({
    length_t: z.number().gte(0).lte(10),
    width_t: z.number().gte(0).lte(10),
    height_t: z.number().gte(0).lte(10),
  })
  .strict()

const blankParamsSchema = z
  .object({
    joint_mm: z.number().gte(0),
    flap_gap_mm: z.number().gte(0),
  })
  .strict()

const dividersSchema = z
  .object({
    enabled: z.boolean(),
    thickness_mm: z.number().gt(0),
    grammage_gsm: z.number().gt(0),
  })
  .strict()

const caseSpecSchema = z
  .object({
    style: caseStyleEnum,
    board: boardSchema,
    allowances: allowancesSchema.nullable(),
    blank: blankParamsSchema,
    dividers: dividersSchema,
    rounding_mm: z.number().gte(0).lte(25.4),
    allowed_upright: uprightListSchema,
  })
  .strict()

/**
 * A saved "My cases" entry (`/api/cases`, §7 persistence). Not in the Wire Format v2 cross-lane
 * contract text, so this shape is this task's own derivation from the `custom_cases` table and the
 * `LibraryCase` entity; the P9/P10 API tasks confirm or adjust it against the real response.
 */
export const customCaseSchema = z
  .object({
    id: z.string(),
    name: z.string().min(1).max(80),
    basis: basisEnum,
    dims_mm: dims3Schema,
    style: caseStyleEnum,
    board: boardSchema,
    allowances: allowancesSchema.nullable(),
    blank: blankParamsSchema,
    dividers: dividersSchema,
    rounding_mm: z.number().gte(0).lte(25.4),
    version: z.number().int().gte(1),
    created_at: z.string(),
    updated_at: z.string(),
  })
  .strict()
export type CustomCase = z.infer<typeof customCaseSchema>

const libraryCaseSchema = z
  .object({
    id: z.string(),
    name: z.string().max(80),
    basis: basisEnum,
    dims_mm: dims3Schema,
    style: caseStyleEnum,
    board: boardSchema,
    allowances: allowancesSchema.nullable(),
    blank: blankParamsSchema,
    dividers: dividersSchema,
    rounding_mm: z.number().gte(0).lte(25.4),
  })
  .strict()

// --- CaseDesignInputs (§4.1, §4.4, Wire Format v2) -------------------------

const productSchema = z
  .object({
    name: z.string().max(80),
    length_mm: z.number().gte(1).lte(5000),
    width_mm: z.number().gte(1).lte(5000),
    height_mm: z.number().gte(1).lte(5000),
    weight_kg: z.number().gt(0).lte(1000),
    allowed_upright: uprightListSchema,
  })
  .strict()

const clearanceSchema = z
  .object({
    length_mm: z.number().gte(0),
    width_mm: z.number().gte(0),
    height_mm: z.number().gte(0),
  })
  .strict()

const sizingFixedSchema = z
  .object({
    kind: z.literal('fixed'),
    basis: basisEnum,
    dims_mm: dims3Schema,
  })
  .strict()

const sizingSearchSchema = z
  .object({
    kind: z.literal('search'),
    counts: z.array(z.number().int().gte(1).lte(500)).min(1).max(60),
  })
  .strict()

const sizingLibrarySchema = z
  .object({
    kind: z.literal('library'),
    case_ids: z.array(z.string()).min(1).max(200),
  })
  .strict()

const sizingSchema = z.discriminatedUnion('kind', [sizingFixedSchema, sizingSearchSchema, sizingLibrarySchema])

const searchLimitsSchema = z
  .object({
    max_inside_mm: z
      .object({
        length: z.number().gt(0).nullable(),
        width: z.number().gt(0).nullable(),
        height: z.number().gt(0).nullable(),
      })
      .strict(),
    max_case_gross_kg: z.number().gt(0).nullable(),
    warn_case_gross_kg: z.number().gt(0),
    max_aspect_ratio: z.number().gte(1).nullable(),
  })
  .strict()

const casePalletSchema = z
  .object({
    name: z.string(),
    length_mm: z.number().gte(1).lte(20000),
    width_mm: z.number().gte(1).lte(20000),
    height_mm: z.number().gte(1).lte(20000),
    weight_kg: z.number().gte(0),
  })
  .strict()

const caseOverhangMmSchema = z.object({ length: z.number().gte(0), width: z.number().gte(0) }).strict()
const caseUnderhangMmSchema = z
  .object({ length: z.number().gte(0).nullable(), width: z.number().gte(0).nullable() })
  .strict()

const caseConstraintsSchema = z
  .object({
    max_load_height_mm: z.number().gte(1).lte(20000),
    max_gross_weight_kg: z.number().gt(0),
    max_overhang_mm: caseOverhangMmSchema,
    max_underhang_mm: caseUnderhangMmSchema,
    max_layers: z.number().int().gte(1).nullable(),
  })
  .strict()

export const caseDesignInputsSchema = z
  .object({
    schema_version: z.literal(2),
    mode: z.literal('case_design'),
    product: productSchema,
    clearance: clearanceSchema,
    case: caseSpecSchema,
    sizing: sizingSchema,
    limits: searchLimitsSchema,
    library_cases: z.array(libraryCaseSchema),
    pallet: casePalletSchema,
    constraints: caseConstraintsSchema,
  })
  .strict()
  .superRefine((data, ctx) => {
    if (data.sizing.kind === 'library' && data.library_cases.length === 0) {
      ctx.addIssue({
        code: 'custom',
        path: ['library_cases'],
        message: 'library_cases is required when sizing.kind is "library"',
      })
    }
  })

export type CaseDesignInputs = z.infer<typeof caseDesignInputsSchema>

// --- CaseDesignResult (§6.2, Wire Format v2) -------------------------------

const arrangementSchema = z
  .object({
    nx: z.number().int().gt(0),
    ny: z.number().int().gt(0),
    nz: z.number().int().gt(0),
    product_axes: z.tuple([uprightEnum, uprightEnum, uprightEnum]),
  })
  .strict()

// Bounds mirror slice-1's `Case` (`web/src/lib/schema.ts`'s `positiveLengthMm`/`weight_kg`),
// since §6.2 calls `pallet_case` "the slice-1 Case used for the pallet stage".
const candidatePalletCaseSchema = z
  .object({
    id: z.string().nullable(),
    length_mm: z.number().gte(1).lte(20000),
    width_mm: z.number().gte(1).lte(20000),
    height_mm: z.number().gte(1).lte(20000),
    weight_kg: z.number().gt(0).lte(10000),
    allowed_upright: uprightListSchema,
  })
  .strict()

const candidatePalletSummarySchema = z
  .object({
    solution_key: z.string(),
    family: familyEnum,
    cases_per_layer: z.number().int().gte(0),
    layers: z.number().int().gte(0),
    cases_per_pallet: z.number().int().gte(0),
    upright: uprightEnum,
    proven_optimal: z.boolean(),
    cube_efficiency: z.number(),
    load_height_mm: z.number(),
    gross_weight_kg: z.number(),
    limiting_factor: limitingFactorEnum,
  })
  .strict()

export const candidateSchema = z
  .object({
    candidate_key: z.string(),
    rank: z.number().int().gt(0),
    source: candidateSourceEnum,
    library_case_id: z.string().nullable(),
    arrangement: arrangementSchema,
    units_per_case: z.number().int().gt(0),
    inside_mm: dims3Schema,
    outside_mm: dims3Schema,
    blank_mm: z.object({ length: z.number().gt(0), height: z.number().gt(0) }).strict(),
    board_area_m2: z.number().gte(0),
    board_weight_kg: z.number().gte(0),
    gross_weight_kg: z.number().gt(0),
    case_fill: z.number().gte(0).lte(1),
    pallet_case: candidatePalletCaseSchema,
    pallet: candidatePalletSummarySchema,
    units_per_pallet: z.number().int().gte(0),
    upper_bound_units: z.number().int().gte(0),
    board_area_per_unit_m2: z.number().gte(0),
    board_weight_per_unit_g: z.number().gte(0),
    best_tradeoff: z.boolean(),
    warnings: z.array(warningEnum),
  })
  .strict()
export type Candidate = z.infer<typeof candidateSchema>

const excludedEntrySchema = z
  .object({
    candidate_key: z.string(),
    arrangement: arrangementSchema,
    outside_mm: dims3Schema,
    reason: excludedReasonEnum,
  })
  .strict()

const caseDesignMetaSchema = z
  .object({
    search_complete: z.boolean(),
    raw_candidates: z.number().int().gte(0),
    distinct_candidates: z.number().int().gte(0),
    duplicates: z.number().int().gte(0),
    solved: z.number().int().gte(0),
    excluded_total: z.number().int().gte(0),
    not_solved: z.number().int().gte(0),
    best_unsolved_bound: z.number().int().nullable(),
    pool_degraded: z.boolean(),
    filtered: z.record(z.string(), z.number().int().gte(0)),
    reason: metaReasonEnum.nullable(),
    timings_ms: z.record(z.string(), z.number()),
  })
  .strict()

export const caseDesignResultSchema = z
  .object({
    schema_version: z.literal(2),
    solver_version: z.string(),
    candidates: z.array(candidateSchema),
    excluded: z.array(excludedEntrySchema),
    meta: caseDesignMetaSchema,
  })
  .strict()
export type CaseDesignResult = z.infer<typeof caseDesignResultSchema>
