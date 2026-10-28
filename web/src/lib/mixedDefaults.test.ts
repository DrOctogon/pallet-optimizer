import { describe, expect, it } from 'vitest'
import { MIXED_AUTORUN_MAX_CASES, newMixedPalletInputs } from './mixedDefaults.ts'
import { mixedPalletInputsSchema } from './mixedSchema.ts'

describe('newMixedPalletInputs', () => {
  it('fills in the three criterion 11 SKUs: X, Y (both 400x300x250mm, upright H), T (top-only)', () => {
    const inputs = newMixedPalletInputs('metric')
    expect(inputs.schema_version).toBe(4)
    expect(inputs.mode).toBe('mixed_pallet')
    expect(inputs.skus.map((s) => s.sku_id)).toEqual(['X', 'Y', 'T'])

    const x = inputs.skus[0]!
    expect(x).toMatchObject({ length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 10, qty: 4, top_only: false })
    expect(x.allowed_upright).toEqual(['H'])

    const y = inputs.skus[1]!
    expect(y).toMatchObject({ length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 8, qty: 4, top_only: false })

    const t = inputs.skus[2]!
    expect(t).toMatchObject({ length_mm: 300, width_mm: 200, height_mm: 150, weight_kg: 1, qty: 2, top_only: true })
  })

  it('uses the 1524mm / 1500kg / 0.75 starter constraints regardless of unit system', () => {
    for (const unit of ['metric', 'imperial'] as const) {
      const inputs = newMixedPalletInputs(unit)
      expect(inputs.constraints).toEqual({ max_load_height_mm: 1524, max_gross_weight_kg: 1500, min_support_frac: 0.75, max_cog_offset_mm: null })
    }
  })

  it('uses the GMA pallet for imperial and EUR 1 for metric (mirrors caseDefaults.ts)', () => {
    expect(newMixedPalletInputs('imperial').pallet.name).toBe('GMA 48×40 in')
    expect(newMixedPalletInputs('metric').pallet.name).toBe('EUR 1 (EPAL) 1200×800')
  })

  it('produces inputs that validate against mixedPalletInputsSchema for both unit systems', () => {
    expect(mixedPalletInputsSchema.safeParse(newMixedPalletInputs('metric')).success).toBe(true)
    expect(mixedPalletInputsSchema.safeParse(newMixedPalletInputs('imperial')).success).toBe(true)
  })
})

/** R23 (criterion 8 fallback): the exact threshold above which the results area stops
 * auto-running on edits and shows a "Build pallets" button instead. */
describe('MIXED_AUTORUN_MAX_CASES', () => {
  it('is 4000', () => {
    expect(MIXED_AUTORUN_MAX_CASES).toBe(4000)
  })
})
