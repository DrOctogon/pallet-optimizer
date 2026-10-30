import { describe, expect, it } from 'vitest'
import { mixedPalletInputsSchema, mixedPalletResultSchema, mixedSkuSchema } from './mixedSchema.ts'
import MIXED_FIXTURE_REQUEST from '../../../docs/contract/mixed-pallet-request.v4.example.json'
import MIXED_FIXTURE_RESULT from '../../../docs/contract/mixed-pallet-result.v4.example.json'

const VALID_SKU = {
  sku_id: 'X',
  name: null,
  length_mm: 400,
  width_mm: 300,
  height_mm: 250,
  weight_kg: 10,
  qty: 4,
  allowed_upright: ['H'],
  max_load_on_top_kg: null,
  top_only: false,
}

describe('mixedSkuSchema', () => {
  it('parses a valid SKU', () => {
    expect(mixedSkuSchema.safeParse(VALID_SKU).success).toBe(true)
  })

  it('accepts a named SKU with a max_load_on_top_kg limit', () => {
    const sku = { ...VALID_SKU, name: 'Widget', max_load_on_top_kg: 50 }
    expect(mixedSkuSchema.safeParse(sku).success).toBe(true)
  })

  it('rejects extra fields (strict)', () => {
    expect(mixedSkuSchema.safeParse({ ...VALID_SKU, extra: true }).success).toBe(false)
  })

  it('rejects a sku_id with an illegal character', () => {
    expect(mixedSkuSchema.safeParse({ ...VALID_SKU, sku_id: 'X#1' }).success).toBe(false)
  })

  it('accepts a sku_id using every allowed punctuation character', () => {
    expect(mixedSkuSchema.safeParse({ ...VALID_SKU, sku_id: 'A-1_2.3/B 4' }).success).toBe(true)
  })

  it('rejects a sku_id over 40 chars', () => {
    expect(mixedSkuSchema.safeParse({ ...VALID_SKU, sku_id: 'X'.repeat(41) }).success).toBe(false)
  })

  it('rejects an empty sku_id', () => {
    expect(mixedSkuSchema.safeParse({ ...VALID_SKU, sku_id: '' }).success).toBe(false)
  })

  it('rejects duplicate allowed_upright entries', () => {
    expect(mixedSkuSchema.safeParse({ ...VALID_SKU, allowed_upright: ['H', 'H'] }).success).toBe(false)
  })

  it('rejects qty 0 and qty over 20000', () => {
    expect(mixedSkuSchema.safeParse({ ...VALID_SKU, qty: 0 }).success).toBe(false)
    expect(mixedSkuSchema.safeParse({ ...VALID_SKU, qty: 20001 }).success).toBe(false)
  })

  it('rejects weight_kg over 10000 and non-positive weight_kg', () => {
    expect(mixedSkuSchema.safeParse({ ...VALID_SKU, weight_kg: 10000.1 }).success).toBe(false)
    expect(mixedSkuSchema.safeParse({ ...VALID_SKU, weight_kg: 0 }).success).toBe(false)
  })

  it('rejects a negative max_load_on_top_kg', () => {
    expect(mixedSkuSchema.safeParse({ ...VALID_SKU, max_load_on_top_kg: -1 }).success).toBe(false)
  })

  it('rejects a missing top_only field', () => {
    const { top_only: _omit, ...rest } = VALID_SKU
    expect(mixedSkuSchema.safeParse(rest).success).toBe(false)
  })
})

describe('mixedPalletInputsSchema', () => {
  it('parses the committed v4 contract example request (criterion 11)', () => {
    const result = mixedPalletInputsSchema.safeParse(MIXED_FIXTURE_REQUEST)
    expect(result.success).toBe(true)
  })

  it('rejects schema_version other than 4', () => {
    expect(mixedPalletInputsSchema.safeParse({ ...MIXED_FIXTURE_REQUEST, schema_version: 3 }).success).toBe(false)
  })

  it('rejects an empty skus array', () => {
    expect(mixedPalletInputsSchema.safeParse({ ...MIXED_FIXTURE_REQUEST, skus: [] }).success).toBe(false)
  })

  it('rejects extra top-level fields (strict)', () => {
    expect(mixedPalletInputsSchema.safeParse({ ...MIXED_FIXTURE_REQUEST, extra: 1 }).success).toBe(false)
  })

  it('rejects a duplicate sku_id, flagging the second occurrence (§4.1)', () => {
    const bad = { ...MIXED_FIXTURE_REQUEST, skus: [...MIXED_FIXTURE_REQUEST.skus, { ...MIXED_FIXTURE_REQUEST.skus[0]! }] }
    const result = mixedPalletInputsSchema.safeParse(bad)
    expect(result.success).toBe(false)
    if (!result.success) {
      const issue = result.error.issues.find((i) => i.path[0] === 'skus' && i.path[2] === 'sku_id')
      expect(issue?.path).toEqual(['skus', 3, 'sku_id'])
    }
  })

  it('rejects total qty over the 20,000-case cap, at path ["skus"]', () => {
    const bad = {
      ...MIXED_FIXTURE_REQUEST,
      skus: [{ ...MIXED_FIXTURE_REQUEST.skus[0]!, qty: 20001 }],
    }
    const result = mixedPalletInputsSchema.safeParse(bad)
    expect(result.success).toBe(false)
    if (!result.success) expect(result.error.issues.some((i) => i.path.join('.') === 'skus')).toBe(true)
  })

  it('rejects max_load_height_mm not exceeding the pallet height', () => {
    const bad = { ...MIXED_FIXTURE_REQUEST, constraints: { ...MIXED_FIXTURE_REQUEST.constraints, max_load_height_mm: 150 } }
    expect(mixedPalletInputsSchema.safeParse(bad).success).toBe(false)
  })

  it('rejects max_gross_weight_kg not exceeding the pallet weight', () => {
    const bad = { ...MIXED_FIXTURE_REQUEST, constraints: { ...MIXED_FIXTURE_REQUEST.constraints, max_gross_weight_kg: 25 } }
    expect(mixedPalletInputsSchema.safeParse(bad).success).toBe(false)
  })

  it('rejects min_support_frac outside 0.5..1.0', () => {
    const bad = { ...MIXED_FIXTURE_REQUEST, constraints: { ...MIXED_FIXTURE_REQUEST.constraints, min_support_frac: 0.4 } }
    expect(mixedPalletInputsSchema.safeParse(bad).success).toBe(false)
  })

  // --- B2/B6 (task W13): max_cog_offset_mm, optional, defaults to null ----------------------
  it('defaults constraints.max_cog_offset_mm to null when the field is absent (old v4 requests)', () => {
    const rest = { ...MIXED_FIXTURE_REQUEST.constraints } as Record<string, unknown>
    delete rest.max_cog_offset_mm
    const candidate = { ...MIXED_FIXTURE_REQUEST, constraints: rest }
    const result = mixedPalletInputsSchema.safeParse(candidate)
    expect(result.success).toBe(true)
    if (result.success) expect(result.data.constraints.max_cog_offset_mm).toBeNull()
  })

  it('accepts an explicit max_cog_offset_mm of 0 (a limit of exactly centred)', () => {
    const candidate = { ...MIXED_FIXTURE_REQUEST, constraints: { ...MIXED_FIXTURE_REQUEST.constraints, max_cog_offset_mm: 0 } }
    expect(mixedPalletInputsSchema.safeParse(candidate).success).toBe(true)
  })

  it('accepts a positive max_cog_offset_mm within 0..5000', () => {
    const candidate = { ...MIXED_FIXTURE_REQUEST, constraints: { ...MIXED_FIXTURE_REQUEST.constraints, max_cog_offset_mm: 50 } }
    expect(mixedPalletInputsSchema.safeParse(candidate).success).toBe(true)
  })

  it('rejects a negative max_cog_offset_mm', () => {
    const candidate = { ...MIXED_FIXTURE_REQUEST, constraints: { ...MIXED_FIXTURE_REQUEST.constraints, max_cog_offset_mm: -1 } }
    expect(mixedPalletInputsSchema.safeParse(candidate).success).toBe(false)
  })

  it('rejects a max_cog_offset_mm over 5000', () => {
    const candidate = { ...MIXED_FIXTURE_REQUEST, constraints: { ...MIXED_FIXTURE_REQUEST.constraints, max_cog_offset_mm: 5000.1 } }
    expect(mixedPalletInputsSchema.safeParse(candidate).success).toBe(false)
  })
})

describe('mixedPalletResultSchema', () => {
  it('parses the committed v4 contract example result (criterion 11)', () => {
    const result = mixedPalletResultSchema.safeParse(MIXED_FIXTURE_RESULT)
    expect(result.success).toBe(true)
  })

  it('rejects an unknown layer kind', () => {
    const bad = structuredClone(MIXED_FIXTURE_RESULT)
    bad.builds[0]!.layers[0]!.kind = 'bogus'
    expect(mixedPalletResultSchema.safeParse(bad).success).toBe(false)
  })

  it('rejects an unknown unplaceable reason', () => {
    const bad = {
      ...MIXED_FIXTURE_RESULT,
      unplaceable: [{ sku_id: 'Z', qty: 1, reason: 'NOT_A_REASON', detail: 'x' }],
    }
    expect(mixedPalletResultSchema.safeParse(bad).success).toBe(false)
  })

  it('rejects extra top-level fields (strict)', () => {
    expect(mixedPalletResultSchema.safeParse({ ...MIXED_FIXTURE_RESULT, extra: 1 }).success).toBe(false)
  })

  it('rejects a plans_tried entry missing abandoned', () => {
    const bad = structuredClone(MIXED_FIXTURE_RESULT) as unknown as { meta: { plans_tried: Array<Record<string, unknown>> } }
    delete bad.meta.plans_tried[0]!.abandoned
    expect(mixedPalletResultSchema.safeParse(bad).success).toBe(false)
  })

  // --- B6 (task W13): PalletBuild.cog_offset_mm/cog_within_limit, MixedSummary.max_cog_offset_mm,
  // every result field below is required — the server always sends it. ----------------------
  it('rejects a build missing cog_offset_mm', () => {
    const bad = structuredClone(MIXED_FIXTURE_RESULT) as unknown as { builds: Array<Record<string, unknown>> }
    delete bad.builds[0]!.cog_offset_mm
    expect(mixedPalletResultSchema.safeParse(bad).success).toBe(false)
  })

  it('rejects a build missing cog_within_limit', () => {
    const bad = structuredClone(MIXED_FIXTURE_RESULT) as unknown as { builds: Array<Record<string, unknown>> }
    delete bad.builds[0]!.cog_within_limit
    expect(mixedPalletResultSchema.safeParse(bad).success).toBe(false)
  })

  it('accepts cog_within_limit as true, false or null', () => {
    // Independent of the real-contract fixture's own regeneration status (S9): this fixture's
    // build/summary are topped up with the new required fields explicitly, so only
    // cog_within_limit varies.
    for (const v of [true, false, null]) {
      const build = { ...MIXED_FIXTURE_RESULT.builds[0]!, cog_offset_mm: 10, cog_within_limit: v }
      const candidate = { ...MIXED_FIXTURE_RESULT, summary: { ...MIXED_FIXTURE_RESULT.summary, max_cog_offset_mm: 10 }, builds: [build] }
      expect(mixedPalletResultSchema.safeParse(candidate).success).toBe(true)
    }
  })

  it('rejects a negative cog_offset_mm', () => {
    const build = { ...MIXED_FIXTURE_RESULT.builds[0]!, cog_offset_mm: -1 }
    const candidate = { ...MIXED_FIXTURE_RESULT, builds: [build] }
    expect(mixedPalletResultSchema.safeParse(candidate).success).toBe(false)
  })

  it('rejects a summary missing max_cog_offset_mm', () => {
    const bad = structuredClone(MIXED_FIXTURE_RESULT) as unknown as { summary: Record<string, unknown> }
    delete bad.summary.max_cog_offset_mm
    expect(mixedPalletResultSchema.safeParse(bad).success).toBe(false)
  })
})
