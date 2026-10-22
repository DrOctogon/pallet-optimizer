import { describe, expect, it } from 'vitest'
import { BOARDS, CASE_PRESETS, defaultAllowances, newCaseDesignInputs } from './caseDefaults.ts'
import { caseDesignInputsSchema } from './caseSchema.ts'

describe('BOARDS', () => {
  it('matches the §4.3 board table defaults, in key order e,b,c,eb,bc', () => {
    expect(BOARDS).toEqual([
      { key: 'e', name: 'E flute single wall', caliper_mm: 1.5, grammage_gsm: 462.4 },
      { key: 'b', name: 'B flute single wall', caliper_mm: 3.0, grammage_gsm: 468.4 },
      { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
      { key: 'eb', name: 'EB double wall', caliper_mm: 4.5, grammage_gsm: 750.8 },
      { key: 'bc', name: 'BC double wall', caliper_mm: 7.0, grammage_gsm: 770.0 },
    ])
  })
})

describe('CASE_PRESETS', () => {
  it('has the 6 ISO modular presets in spec table order, outside basis, null height', () => {
    const iso = CASE_PRESETS.filter((p) => p.group === 'iso_modular')
    expect(iso.map((p) => p.key)).toEqual([
      'iso-600x400',
      'iso-600x200',
      'iso-400x300',
      'iso-300x200',
      'iso-300x400',
      'iso-200x150',
    ])
    for (const preset of iso) {
      expect(preset.basis).toBe('outside')
      expect(preset.height_mm).toBeNull()
      expect(preset.source).toBe('ISO 3394:2012 module 600×400 and sub-multiples (DIN 55510 selection series)')
    }
    expect(CASE_PRESETS.find((p) => p.key === 'iso-600x400')).toEqual({
      key: 'iso-600x400',
      name: '600 × 400 mm',
      group: 'iso_modular',
      basis: 'outside',
      length_mm: 600,
      width_mm: 400,
      height_mm: null,
      source: 'ISO 3394:2012 module 600×400 and sub-multiples (DIN 55510 selection series)',
    })
  })

  it('has the 12 US stock presets in spec table order, inside basis, inches × 25.4 exactly', () => {
    const us = CASE_PRESETS.filter((p) => p.group === 'us_stock')
    expect(us.map((p) => p.key)).toEqual([
      'us-8x8x8',
      'us-10x10x10',
      'us-12x9x6',
      'us-12x12x12',
      'us-14x14x14',
      'us-16x12x8',
      'us-16x12x12',
      'us-18x12x12',
      'us-18x18x16',
      'us-20x16x12',
      'us-24x18x16',
      'us-24x18x18',
    ])
    for (const preset of us) {
      expect(preset.basis).toBe('inside')
      expect(preset.source).toBe('Common US stock RSC sizes (box-seller catalogues; inside dimensions)')
    }
    expect(CASE_PRESETS.find((p) => p.key === 'us-16x12x12')).toEqual({
      key: 'us-16x12x12',
      name: '16 × 12 × 12 in',
      group: 'us_stock',
      basis: 'inside',
      length_mm: 406.4,
      width_mm: 304.8,
      height_mm: 304.8,
      source: 'Common US stock RSC sizes (box-seller catalogues; inside dimensions)',
    })
    expect(CASE_PRESETS.find((p) => p.key === 'us-12x9x6')).toEqual({
      key: 'us-12x9x6',
      name: '12 × 9 × 6 in',
      group: 'us_stock',
      basis: 'inside',
      length_mm: 304.8,
      width_mm: 228.6,
      height_mm: 152.4,
      source: 'Common US stock RSC sizes (box-seller catalogues; inside dimensions)',
    })
  })

  it('has exactly 18 presets with no duplicate keys', () => {
    expect(CASE_PRESETS).toHaveLength(18)
    expect(new Set(CASE_PRESETS.map((p) => p.key)).size).toBe(18)
  })
})

describe('defaultAllowances', () => {
  it('matches the §4.3 allowances table', () => {
    expect(defaultAllowances('rsc')).toEqual({ length_t: 2, width_t: 2, height_t: 4 })
    expect(defaultAllowances('fol')).toEqual({ length_t: 2, width_t: 2, height_t: 6 })
    expect(defaultAllowances('wrap')).toEqual({ length_t: 4, width_t: 2, height_t: 2 })
  })
})

describe('newCaseDesignInputs', () => {
  it('fills in the brief starter case for metric', () => {
    const inputs = newCaseDesignInputs('metric')
    expect(inputs.schema_version).toBe(2)
    expect(inputs.mode).toBe('case_design')
    expect(inputs.product).toEqual({
      name: '',
      length_mm: 100,
      width_mm: 50,
      height_mm: 200,
      weight_kg: 0.5,
      allowed_upright: ['H'],
    })
    expect(inputs.sizing).toEqual({ kind: 'search', counts: [12] })
    expect(inputs.case.style).toBe('rsc')
    expect(inputs.case.board.key).toBe('c')
    expect(inputs.case.rounding_mm).toBe(1)
    expect(inputs.pallet.name).toBe('EUR 1 (EPAL) 1200×800')
    expect(inputs.constraints.max_load_height_mm).toBe(1500)
    expect(inputs.constraints.max_gross_weight_kg).toBe(1000)
  })

  it('fills in the brief starter case for imperial (1.5875 mm rounding, GMA pallet)', () => {
    const inputs = newCaseDesignInputs('imperial')
    expect(inputs.case.rounding_mm).toBe(1.5875)
    expect(inputs.pallet.name).toBe('GMA 48×40 in')
    expect(inputs.constraints.max_load_height_mm).toBe(1524)
    expect(inputs.constraints.max_gross_weight_kg).toBe(997.9032)
  })

  it('produces inputs that validate against caseDesignInputsSchema for both unit systems', () => {
    expect(caseDesignInputsSchema.safeParse(newCaseDesignInputs('metric')).success).toBe(true)
    expect(caseDesignInputsSchema.safeParse(newCaseDesignInputs('imperial')).success).toBe(true)
  })
})
