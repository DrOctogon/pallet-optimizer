import { z } from 'zod'
import { candidateSchema, caseDesignInputsSchema, caseDesignResultSchema, type CaseDesignInputs } from './caseSchema.ts'

// caseSchema.ts (v2) is frozen: this file extends it with zod's `safeExtend`/`extend`, which add
// or override keys on a cloned schema without touching the original — never by editing it.

// --- Shared enums and primitives (§4.1, §4.6, Wire Formats "inner") -------

const uprightEnum = z.enum(['H', 'W', 'L'])
const innerStyleEnum = z.enum(['rte', 'ste', 'seal_end', 'auto_bottom'])
const basisEnum = z.enum(['outside', 'inside'])
const innerSourceEnum = z.enum(['fixed', 'designed'])

/**
 * R8 (controller ruling): the web v3 candidate warnings must accept exactly the Python
 * `CandidateWarningV3` set (`innerdesign/models.py`) — v2's `warningEnum` (`HEAVY_CASE`,
 * `DERIVED_BLANK`, `PALLET_NOT_PROVEN`) plus the two §5.3 derived warnings. Defined here
 * (not in the frozen `caseSchema.ts`) and overridden onto `candidateV3Schema` below.
 */
const candidateWarningV3Enum = z.enum(['HEAVY_CASE', 'DERIVED_BLANK', 'PALLET_NOT_PROVEN', 'DERIVED_INNER_BLANK', 'DERIVED_PAPERBOARD'])
export type CandidateWarningV3 = z.infer<typeof candidateWarningV3Enum>

const uprightListSchema = z
  .array(uprightEnum)
  .min(1)
  .refine((arr) => new Set(arr).size === arr.length, { message: 'allowed_upright must not contain duplicates' })

/** A length-mm triple keyed `length`/`width`/`height` (mirrors caseSchema.ts's internal `dims3Schema`). */
const dims3Schema = z
  .object({
    length: z.number().gt(0),
    width: z.number().gt(0),
    height: z.number().gt(0),
  })
  .strict()

// --- PaperBoard, InnerSpec (§4.1, §4.2, §4.6) ------------------------------

export const paperboardSchema = z
  .object({
    key: z.string(),
    name: z.string(),
    caliper_mm: z.number().gte(0.1).lte(3.0),
    grammage_gsm: z.number().gte(50).lte(2000),
    derived: z.boolean(),
  })
  .strict()
export type PaperBoard = z.infer<typeof paperboardSchema>

const innerBlankSchema = z
  .object({
    glue_mm: z.number().gte(0).lte(100),
    tuck_mm: z.number().gte(0).lte(100),
  })
  .strict()

const innerClearanceSchema = z
  .object({
    length: z.number().gte(0).lte(100),
    width: z.number().gte(0).lte(100),
    height: z.number().gte(0).lte(100),
  })
  .strict()

const innerDimsMmSchema = z
  .object({
    length: z.number().gte(1).lte(5000),
    width: z.number().gte(1).lte(5000),
    height: z.number().gte(1).lte(5000),
  })
  .strict()

const innerSizingFixedSchema = z
  .object({
    kind: z.literal('fixed'),
    basis: basisEnum,
    dims_mm: innerDimsMmSchema,
    units: z.number().int().gte(1).lte(200),
  })
  .strict()

const innerSizingDesignedSchema = z
  .object({
    kind: z.literal('designed'),
    units_per_inner: z.array(z.number().int().gte(1).lte(200)).min(1).max(30),
  })
  .strict()

const innerSizingSchema = z.discriminatedUnion('kind', [innerSizingFixedSchema, innerSizingDesignedSchema])

export const innerSpecSchema = z
  .object({
    style: innerStyleEnum,
    board: paperboardSchema,
    blank: innerBlankSchema,
    clearance_mm: innerClearanceSchema,
    allowed_upright: uprightListSchema,
    sizing: innerSizingSchema,
  })
  .strict()
export type InnerSpec = z.infer<typeof innerSpecSchema>

// --- CaseDesignInputsV3 (§4.1, Wire Formats "Case design v3 request") -----

export type CaseDesignInputsV3 = Omit<CaseDesignInputs, 'schema_version'> & {
  schema_version: 3
  inner: InnerSpec | null
}

/**
 * The v2 request (`caseSchema.ts`'s `caseDesignInputsSchema`, frozen) with `schema_version: 3` and
 * one more top-level field, `inner`. `.safeExtend` clones the v2 schema (keeping its `library_cases`
 * cross-check) and adds the §4.1 rule that a Designed inner requires case `sizing.kind === "search"`.
 *
 * zod's `SafeExtendShape` type forbids narrowing an existing literal field (`2` to `3`): `schema_version`
 * is cast past that compile-time-only constraint (verified separately: `.safeExtend`, unlike `.extend`,
 * does not carry a runtime guard against overriding keys on a schema with refinements), and the whole
 * chain is cast to its true output type at the end.
 */
export const caseDesignInputsV3Schema = caseDesignInputsSchema
  .safeExtend({
    schema_version: z.literal(3) as unknown as never,
    inner: innerSpecSchema.nullable(),
  })
  .superRefine((data, ctx) => {
    if (data.inner && data.inner.sizing.kind === 'designed' && data.sizing.kind !== 'search') {
      ctx.addIssue({
        code: 'custom',
        path: ['inner', 'sizing'],
        message: 'a Designed inner requires case sizing.kind to be "search"',
      })
    }
  }) as unknown as z.ZodType<CaseDesignInputsV3>

/** Upgrades a parsed v2 request to v3: `schema_version: 3`, `inner: null`, every other field unchanged. */
export function upgradeV2Inputs(v2: CaseDesignInputs): CaseDesignInputsV3 {
  return { ...v2, schema_version: 3, inner: null }
}

// --- CandidateV3 (§5.4) ----------------------------------------------------

const innerArrangementSchema = z
  .object({
    nx: z.number().int().gt(0),
    ny: z.number().int().gt(0),
    nz: z.number().int().gt(0),
    product_axes: z.tuple([uprightEnum, uprightEnum, uprightEnum]),
    units: z.number().int().gt(0),
  })
  .strict()

const caseArrangementV3Schema = z
  .object({
    nx: z.number().int().gt(0),
    ny: z.number().int().gt(0),
    nz: z.number().int().gt(0),
    inner_axes: z.tuple([uprightEnum, uprightEnum, uprightEnum]),
  })
  .strict()

const innerResultSchema = z
  .object({
    inner_key: z.string(),
    source: innerSourceEnum,
    arrangement: innerArrangementSchema,
    inside_mm: dims3Schema,
    outside_mm: dims3Schema,
    blank_mm: z.object({ length: z.number().gt(0), height: z.number().gt(0) }).strict(),
    board_area_m2: z.number().gte(0),
    board_weight_kg: z.number().gte(0),
    gross_weight_kg: z.number().gt(0),
    inner_fill: z.number().gte(0).lte(1),
    style: innerStyleEnum,
    board_key: z.string(),
  })
  .strict()

/**
 * `candidateSchema` (v2) extended with §5.4's inner block and per-unit paperboard/corrugated
 * split. `units_per_case` keeps its v2 meaning (products per case); `board_weight_per_unit_g`
 * is inherited unchanged from v2 (paperboard + corrugated per unit).
 *
 * Uses plain `.extend()`, not `.safeExtend()`: R8 requires widening the inherited `warnings`
 * enum to admit `DERIVED_INNER_BLANK`/`DERIVED_PAPERBOARD`, and `SafeExtendShape` rejects that
 * override at the type level (it requires the new field's output to be a *subtype* of the old
 * one — correct for narrowing, but it also blocks this legitimate widening). `candidateSchema`
 * carries no `superRefine` (unlike `caseDesignInputsSchema` above), so `.extend()`'s unrestricted
 * key override is both type- and runtime-safe here; no cast needed.
 */
export const candidateV3Schema = candidateSchema.extend({
  inner: innerResultSchema.nullable(),
  inners_per_case: z.number().int().gt(0),
  case_arrangement: caseArrangementV3Schema,
  paperboard_area_per_unit_m2: z.number().gte(0),
  paperboard_weight_per_unit_g: z.number().gte(0),
  corrugated_area_per_unit_m2: z.number().gte(0),
  corrugated_weight_per_unit_g: z.number().gte(0),
  warnings: z.array(candidateWarningV3Enum),
})
export type CandidateV3 = z.infer<typeof candidateV3Schema>

// --- CaseDesignResultV3 (§5.4) ---------------------------------------------

const metaReasonV3Enum = z.enum(['PRODUCT_DOES_NOT_FIT', 'INNER_DOES_NOT_FIT'])

/** `caseDesignResultSchema`'s (v2) `meta` shape, redeclared here (it isn't exported) with §5.4's additions. */
const caseDesignMetaV3Schema = z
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
    reason: metaReasonV3Enum.nullable(),
    timings_ms: z.record(z.string(), z.number()),
    inner_shapes_raw: z.number().int().gte(0),
    inner_shapes_distinct: z.number().int().gte(0),
  })
  .strict()

/**
 * `caseDesignResultSchema` (v2, no refinements) extended with `candidates: candidateV3Schema[]`
 * and the §5.4 `meta`; `excluded` is inherited unchanged from v2.
 */
export const caseDesignResultV3Schema = caseDesignResultSchema.extend({
  schema_version: z.literal(3),
  candidates: z.array(candidateV3Schema),
  meta: caseDesignMetaV3Schema,
})
export type CaseDesignResultV3 = z.infer<typeof caseDesignResultV3Schema>
