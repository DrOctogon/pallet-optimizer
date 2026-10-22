import { z } from 'zod'

export type UnitSystem = 'imperial' | 'metric'

const uprightEnum = z.enum(['H', 'W', 'L'])
export type Upright = z.infer<typeof uprightEnum>

const familyEnum = z.enum(['column', 'two_block', 'pinwheel', 'guillotine', 'optimized'])
export type Family = z.infer<typeof familyEnum>

const stackModeEnum = z.enum(['column', 'interlock'])
const interlockTransformEnum = z.enum(['rotate_180', 'mirror_length', 'mirror_width'])
const limitingFactorEnum = z.enum(['height', 'weight', 'max_layers'])
const infeasibleReasonEnum = z.enum(['NO_FIT', 'CASE_TOO_TALL', 'LAYER_TOO_HEAVY', 'ALL_HIDDEN_BY_UNDERHANG'])
const layerLabelEnum = z.enum(['A', 'B'])

const positiveLengthMm = z.number().gte(1).lte(20000)

// --- Inputs (§4.2, §4.3) --------------------------------------------------

const caseSchema = z
  .object({
    id: z.string().nullable(),
    length_mm: positiveLengthMm,
    width_mm: positiveLengthMm,
    height_mm: positiveLengthMm,
    weight_kg: z.number().gt(0).lte(10000),
    allowed_upright: z
      .array(uprightEnum)
      .min(1)
      .refine((arr) => new Set(arr).size === arr.length, { message: 'allowed_upright must not contain duplicates' }),
  })
  .strict()

const palletSchema = z
  .object({
    name: z.string(),
    length_mm: positiveLengthMm,
    width_mm: positiveLengthMm,
    height_mm: positiveLengthMm,
    weight_kg: z.number().gte(0),
  })
  .strict()

const overhangMmSchema = z
  .object({
    length: z.number().gte(0),
    width: z.number().gte(0),
  })
  .strict()

const underhangMmSchema = z
  .object({
    length: z.number().gte(0).nullable(),
    width: z.number().gte(0).nullable(),
  })
  .strict()

const constraintsSchema = z
  .object({
    max_load_height_mm: positiveLengthMm,
    max_gross_weight_kg: z.number().gt(0),
    max_overhang_mm: overhangMmSchema,
    max_underhang_mm: underhangMmSchema,
    max_layers: z.number().int().gte(1).nullable(),
  })
  .strict()

export const inputsSchema = z
  .object({
    schema_version: z.literal(1),
    mode: z.literal('single_sku_case'),
    case: caseSchema,
    pallet: palletSchema,
    constraints: constraintsSchema,
  })
  .strict()
  .superRefine((data, ctx) => {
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

export type Inputs = z.infer<typeof inputsSchema>

// --- SolveResult (Wire Format / §5.5, §5.7) -------------------------------

const placementSchema = z
  .object({
    x_mm: z.number(),
    y_mm: z.number(),
    dx_mm: z.number(),
    dy_mm: z.number(),
  })
  .strict()

const solutionSchema = z
  .object({
    solution_key: z.string(),
    upright: uprightEnum,
    family: familyEnum,
    stack_mode: stackModeEnum,
    interlock_transform: interlockTransformEnum.nullable(),
    cases_per_layer: z.number().int().gt(0),
    layers: z.number().int().gt(0),
    cases_per_pallet: z.number().int().gt(0),
    load_length_mm: z.number(),
    load_width_mm: z.number(),
    load_height_mm: z.number(),
    gross_weight_kg: z.number(),
    overhang_mm: z.object({ length: z.number(), width: z.number() }).strict(),
    underhang_mm: z.object({ length: z.number().gte(0), width: z.number().gte(0) }).strict(),
    area_efficiency: z.number(),
    cube_efficiency: z.number(),
    bridging_ratio: z.number(),
    limiting_factor: limitingFactorEnum,
    layer_upper_bound: z.number().int().gt(0),
    proven_optimal: z.boolean(),
    layer_a: z.array(placementSchema),
    layer_b: z.array(placementSchema).nullable(),
    layer_sequence: z.array(layerLabelEnum),
  })
  .strict()
  .superRefine((data, ctx) => {
    if (data.stack_mode === 'column' && data.layer_b !== null) {
      ctx.addIssue({ code: 'custom', path: ['layer_b'], message: 'layer_b must be null when stack_mode is column' })
    }
    if (data.layer_sequence.length !== data.layers) {
      ctx.addIssue({ code: 'custom', path: ['layer_sequence'], message: 'layer_sequence length must equal layers' })
    }
  })

export type Solution = z.infer<typeof solutionSchema>

const infeasibleEntrySchema = z
  .object({
    upright: uprightEnum,
    reason: infeasibleReasonEnum,
  })
  .strict()

const metaSchema = z
  .object({
    search_complete: z.boolean(),
    hidden_by_underhang: z.number().int().gte(0),
    infeasible: z.array(infeasibleEntrySchema),
    timings_ms: z.record(z.string(), z.number()),
  })
  .strict()

export const solveResultSchema = z
  .object({
    schema_version: z.literal(1),
    solver_version: z.string(),
    solutions: z.array(solutionSchema),
    meta: metaSchema,
  })
  .strict()

export type SolveResult = z.infer<typeof solveResultSchema>
