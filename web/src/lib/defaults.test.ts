import { describe, expect, it, vi } from 'vitest'
import { FALLBACK_PALLETS, PRESET_KEYS_DEFAULT, starterInputs } from './defaults.ts'
import { inputsSchema } from './schema.ts'

const gma = FALLBACK_PALLETS[0]!
const eur1 = FALLBACK_PALLETS[1]!

describe('PRESET_KEYS_DEFAULT', () => {
  it('matches §4.5 defaults', () => {
    expect(PRESET_KEYS_DEFAULT).toEqual({ imperial: 'gma-48x40', metric: 'eur-1' })
  })
})

describe('FALLBACK_PALLETS', () => {
  it('matches the GMA and EUR-1 rows of spec §4.4', () => {
    expect(gma).toEqual({ name: 'GMA 48×40 in', length_mm: 1219.2, width_mm: 1016, height_mm: 152.4, weight_kg: 21.8 })
    expect(eur1).toEqual({
      name: 'EUR 1 (EPAL) 1200×800',
      length_mm: 1200,
      width_mm: 800,
      height_mm: 144,
      weight_kg: 25.0,
    })
  })
})

describe('starterInputs', () => {
  it('fills in the §1 criterion-1 starter case and §4.5 limits for imperial', () => {
    vi.stubGlobal('crypto', { randomUUID: () => 'fixed-uuid' })
    const inputs = starterInputs('imperial', gma)
    expect(inputs.schema_version).toBe(1)
    expect(inputs.mode).toBe('single_sku_case')
    expect(inputs.case).toEqual({
      id: 'fixed-uuid',
      length_mm: 406.4,
      width_mm: 304.8,
      height_mm: 254,
      weight_kg: 9.97903214,
      allowed_upright: ['H'],
    })
    expect(inputs.constraints.max_load_height_mm).toBe(1524)
    expect(inputs.constraints.max_gross_weight_kg).toBe(997.9032)
    expect(inputs.constraints.max_overhang_mm).toEqual({ length: 0, width: 0 })
    expect(inputs.constraints.max_underhang_mm).toEqual({ length: null, width: null })
    expect(inputs.constraints.max_layers).toBeNull()
    vi.unstubAllGlobals()
  })

  it('fills in metric limits', () => {
    const inputs = starterInputs('metric', eur1)
    expect(inputs.constraints.max_load_height_mm).toBe(1500)
    expect(inputs.constraints.max_gross_weight_kg).toBe(1000)
  })

  it('produces inputs that validate against inputsSchema for every fallback pallet', () => {
    for (const pallet of FALLBACK_PALLETS) {
      expect(inputsSchema.safeParse(starterInputs('imperial', pallet)).success).toBe(true)
      expect(inputsSchema.safeParse(starterInputs('metric', pallet)).success).toBe(true)
    }
  })

  it('assigns a fresh, distinct case id each call', () => {
    const a = starterInputs('imperial', gma)
    const b = starterInputs('imperial', gma)
    expect(typeof a.case.id).toBe('string')
    expect(a.case.id).not.toBe(b.case.id)
  })
})
