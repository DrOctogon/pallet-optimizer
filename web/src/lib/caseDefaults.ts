import type { UnitSystem } from './schema.ts'
import type { Board, CaseDesignInputs, CasePreset } from './caseSchema.ts'
import { FALLBACK_PALLETS } from './defaults.ts'

export type CaseStyle = 'rsc' | 'fol' | 'wrap'

/** Board table defaults (spec §4.3): calipers and grammage from cited public sources, key order e,b,c,eb,bc. */
export const BOARDS: Board[] = [
  { key: 'e', name: 'E flute single wall', caliper_mm: 1.5, grammage_gsm: 462.4 },
  { key: 'b', name: 'B flute single wall', caliper_mm: 3.0, grammage_gsm: 468.4 },
  { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
  { key: 'eb', name: 'EB double wall', caliper_mm: 4.5, grammage_gsm: 750.8 },
  { key: 'bc', name: 'BC double wall', caliper_mm: 7.0, grammage_gsm: 770.0 },
]

const ISO_SOURCE = 'ISO 3394:2012 module 600×400 and sub-multiples (DIN 55510 selection series)'
const US_SOURCE = 'Common US stock RSC sizes (box-seller catalogues; inside dimensions)'

// US stock inch dims × 25.4 exactly, computed once and written as decimal literals (all exact to
// 1 dp) so the catalog doesn't depend on `inches * 25.4` floating-point rounding at runtime.
const IN6_MM = 152.4
const IN8_MM = 203.2
const IN9_MM = 228.6
const IN10_MM = 254.0
const IN12_MM = 304.8
const IN14_MM = 355.6
const IN16_MM = 406.4
const IN18_MM = 457.2
const IN20_MM = 508.0
const IN24_MM = 609.6

/** Standard case-size presets (spec §4.3a): ISO modular (plan-only) then US stock RSC sizes, spec table order. */
export const CASE_PRESETS: CasePreset[] = [
  { key: 'iso-600x400', name: '600 × 400 mm', group: 'iso_modular', basis: 'outside', length_mm: 600, width_mm: 400, height_mm: null, source: ISO_SOURCE },
  { key: 'iso-600x200', name: '600 × 200 mm', group: 'iso_modular', basis: 'outside', length_mm: 600, width_mm: 200, height_mm: null, source: ISO_SOURCE },
  { key: 'iso-400x300', name: '400 × 300 mm', group: 'iso_modular', basis: 'outside', length_mm: 400, width_mm: 300, height_mm: null, source: ISO_SOURCE },
  { key: 'iso-300x200', name: '300 × 200 mm', group: 'iso_modular', basis: 'outside', length_mm: 300, width_mm: 200, height_mm: null, source: ISO_SOURCE },
  { key: 'iso-300x400', name: '300 × 400 mm', group: 'iso_modular', basis: 'outside', length_mm: 300, width_mm: 400, height_mm: null, source: ISO_SOURCE },
  { key: 'iso-200x150', name: '200 × 150 mm', group: 'iso_modular', basis: 'outside', length_mm: 200, width_mm: 150, height_mm: null, source: ISO_SOURCE },
  { key: 'us-8x8x8', name: '8 × 8 × 8 in', group: 'us_stock', basis: 'inside', length_mm: IN8_MM, width_mm: IN8_MM, height_mm: IN8_MM, source: US_SOURCE },
  { key: 'us-10x10x10', name: '10 × 10 × 10 in', group: 'us_stock', basis: 'inside', length_mm: IN10_MM, width_mm: IN10_MM, height_mm: IN10_MM, source: US_SOURCE },
  { key: 'us-12x9x6', name: '12 × 9 × 6 in', group: 'us_stock', basis: 'inside', length_mm: IN12_MM, width_mm: IN9_MM, height_mm: IN6_MM, source: US_SOURCE },
  { key: 'us-12x12x12', name: '12 × 12 × 12 in', group: 'us_stock', basis: 'inside', length_mm: IN12_MM, width_mm: IN12_MM, height_mm: IN12_MM, source: US_SOURCE },
  { key: 'us-14x14x14', name: '14 × 14 × 14 in', group: 'us_stock', basis: 'inside', length_mm: IN14_MM, width_mm: IN14_MM, height_mm: IN14_MM, source: US_SOURCE },
  { key: 'us-16x12x8', name: '16 × 12 × 8 in', group: 'us_stock', basis: 'inside', length_mm: IN16_MM, width_mm: IN12_MM, height_mm: IN8_MM, source: US_SOURCE },
  { key: 'us-16x12x12', name: '16 × 12 × 12 in', group: 'us_stock', basis: 'inside', length_mm: IN16_MM, width_mm: IN12_MM, height_mm: IN12_MM, source: US_SOURCE },
  { key: 'us-18x12x12', name: '18 × 12 × 12 in', group: 'us_stock', basis: 'inside', length_mm: IN18_MM, width_mm: IN12_MM, height_mm: IN12_MM, source: US_SOURCE },
  { key: 'us-18x18x16', name: '18 × 18 × 16 in', group: 'us_stock', basis: 'inside', length_mm: IN18_MM, width_mm: IN18_MM, height_mm: IN16_MM, source: US_SOURCE },
  { key: 'us-20x16x12', name: '20 × 16 × 12 in', group: 'us_stock', basis: 'inside', length_mm: IN20_MM, width_mm: IN16_MM, height_mm: IN12_MM, source: US_SOURCE },
  { key: 'us-24x18x16', name: '24 × 18 × 16 in', group: 'us_stock', basis: 'inside', length_mm: IN24_MM, width_mm: IN18_MM, height_mm: IN16_MM, source: US_SOURCE },
  { key: 'us-24x18x18', name: '24 × 18 × 18 in', group: 'us_stock', basis: 'inside', length_mm: IN24_MM, width_mm: IN18_MM, height_mm: IN18_MM, source: US_SOURCE },
]

type Allowances = { length_t: number; width_t: number; height_t: number }

/** Default allowances per case style (spec §4.3; FOL and wrap are derived). */
export function defaultAllowances(style: CaseStyle): Allowances {
  switch (style) {
    case 'rsc':
      return { length_t: 2, width_t: 2, height_t: 4 }
    case 'fol':
      return { length_t: 2, width_t: 2, height_t: 6 }
    case 'wrap':
      return { length_t: 4, width_t: 2, height_t: 2 }
  }
}

const BOARD_C = BOARDS[2]!

/** RSC C flute default allowances (§4.3's `defaultAllowances('rsc')`) applied to `BOARD_C`'s
 * caliper, in mm. `CasePresetPicker` uses this to *estimate* a preset's other basis (inside↔
 * outside) from its nominal one; kept here so it can't drift from the allowances/board tables. */
export const RSC_C_MM = {
  length: defaultAllowances('rsc').length_t * BOARD_C.caliper_mm,
  width: defaultAllowances('rsc').width_t * BOARD_C.caliper_mm,
  height: defaultAllowances('rsc').height_t * BOARD_C.caliper_mm,
}

/** New-project defaults for the Case Designer: starter v2 inputs pre-filled per unit system. */
export function newCaseDesignInputs(unit: UnitSystem): CaseDesignInputs {
  const pallet = unit === 'imperial' ? FALLBACK_PALLETS[0]! : FALLBACK_PALLETS[1]!
  return {
    schema_version: 2,
    mode: 'case_design',
    product: {
      name: '',
      length_mm: 100,
      width_mm: 50,
      height_mm: 200,
      weight_kg: 0.5,
      allowed_upright: ['H'],
    },
    clearance: { length_mm: 0, width_mm: 0, height_mm: 0 },
    case: {
      style: 'rsc',
      board: BOARD_C,
      allowances: null,
      blank: { joint_mm: 35, flap_gap_mm: 3 },
      dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
      rounding_mm: unit === 'imperial' ? 1.5875 : 1,
      allowed_upright: ['H'],
    },
    sizing: { kind: 'search', counts: [12] },
    limits: {
      max_inside_mm: { length: null, width: null, height: null },
      max_case_gross_kg: null,
      warn_case_gross_kg: 23,
      max_aspect_ratio: null,
    },
    library_cases: [],
    pallet,
    constraints: {
      max_load_height_mm: unit === 'imperial' ? 1524 : 1500,
      max_gross_weight_kg: unit === 'imperial' ? 997.9032 : 1000,
      max_overhang_mm: { length: 0, width: 0 },
      max_underhang_mm: { length: null, width: null },
      max_layers: null,
    },
  }
}
