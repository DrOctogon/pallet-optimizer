import { describe, expect, it } from 'vitest'
import {
  boardSchema,
  caseDesignInputsSchema,
  caseDesignResultSchema,
  casePresetSchema,
  customCaseSchema,
} from './caseSchema.ts'
import { newCaseDesignInputs } from './caseDefaults.ts'

/** Wire Format v2 request JSON (plan §"Wire Format v2"), field names exact. */
const WIRE_V2_REQUEST = {
  schema_version: 2,
  mode: 'case_design',
  product: { name: '', length_mm: 100.0, width_mm: 50.0, height_mm: 200.0, weight_kg: 0.5, allowed_upright: ['H'] },
  clearance: { length_mm: 0.0, width_mm: 0.0, height_mm: 0.0 },
  case: {
    style: 'rsc',
    board: { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
    allowances: null,
    blank: { joint_mm: 35.0, flap_gap_mm: 3.0 },
    dividers: { enabled: false, thickness_mm: 2.0, grammage_gsm: 400.0 },
    rounding_mm: 1.0,
    allowed_upright: ['H'],
  },
  sizing: { kind: 'search', counts: [12] },
  limits: {
    max_inside_mm: { length: null, width: null, height: null },
    max_case_gross_kg: null,
    warn_case_gross_kg: 23.0,
    max_aspect_ratio: null,
  },
  library_cases: [],
  pallet: { name: 'GMA 48×40 in', length_mm: 1219.2, width_mm: 1016.0, height_mm: 152.4, weight_kg: 21.8 },
  constraints: {
    max_load_height_mm: 1524.0,
    max_gross_weight_kg: 997.9032,
    max_overhang_mm: { length: 0.0, width: 0.0 },
    max_underhang_mm: { length: null, width: null },
    max_layers: null,
  },
}

/** Wire Format v2 result JSON (plan §"Wire Format v2"), field names exact. */
const WIRE_V2_RESULT = {
  schema_version: 2,
  solver_version: '0.1.0',
  candidates: [
    {
      candidate_key: 'rsc|c|4000|2,2,4|0|408000x158000x216000|12|H',
      rank: 1,
      source: 'search',
      library_case_id: null,
      arrangement: { nx: 4, ny: 3, nz: 1, product_axes: ['L', 'W', 'H'] },
      units_per_case: 12,
      inside_mm: { length: 400.0, width: 150.0, height: 200.0 },
      outside_mm: { length: 408.0, width: 158.0, height: 216.0 },
      blank_mm: { length: 1151.0, height: 355.0 },
      board_area_m2: 0.408605,
      board_weight_kg: 0.196784,
      gross_weight_kg: 6.196784,
      case_fill: 1.0,
      pallet_case: { id: null, length_mm: 408.0, width_mm: 158.0, height_mm: 216.0, weight_kg: 6.196784, allowed_upright: ['H'] },
      pallet: {
        solution_key: 'k',
        family: 'pinwheel',
        cases_per_layer: 17,
        layers: 6,
        cases_per_pallet: 102,
        upright: 'H',
        proven_optimal: true,
        cube_efficiency: 0.0,
        load_height_mm: 0.0,
        gross_weight_kg: 0.0,
        limiting_factor: 'height',
      },
      units_per_pallet: 1224,
      upper_bound_units: 0,
      board_area_per_unit_m2: 0.03405,
      board_weight_per_unit_g: 16.398681,
      best_tradeoff: true,
      warnings: [],
    },
  ],
  excluded: [],
  meta: {
    search_complete: true,
    raw_candidates: 36,
    distinct_candidates: 14,
    duplicates: 22,
    solved: 14,
    excluded_total: 0,
    not_solved: 0,
    best_unsolved_bound: null,
    pool_degraded: false,
    filtered: {},
    reason: null,
    timings_ms: { total: 0.0 },
  },
}

describe('caseDesignInputsSchema', () => {
  it('parses the Wire Format v2 request JSON', () => {
    const result = caseDesignInputsSchema.safeParse(WIRE_V2_REQUEST)
    expect(result.success).toBe(true)
  })

  it('rejects counts: [0]', () => {
    const bad = { ...WIRE_V2_REQUEST, sizing: { kind: 'search', counts: [0] } }
    expect(caseDesignInputsSchema.safeParse(bad).success).toBe(false)
  })

  it('rejects schema_version 1', () => {
    const bad = { ...WIRE_V2_REQUEST, schema_version: 1 }
    expect(caseDesignInputsSchema.safeParse(bad).success).toBe(false)
  })

  it('rejects unknown (extra) fields — strict mirrors extra=forbid', () => {
    const bad = { ...WIRE_V2_REQUEST, extra_field: true }
    expect(caseDesignInputsSchema.safeParse(bad).success).toBe(false)
  })

  it('rejects a product dim outside 1..5000 mm', () => {
    const tooBig = { ...WIRE_V2_REQUEST, product: { ...WIRE_V2_REQUEST.product, length_mm: 5000.1 } }
    expect(caseDesignInputsSchema.safeParse(tooBig).success).toBe(false)
    const tooSmall = { ...WIRE_V2_REQUEST, product: { ...WIRE_V2_REQUEST.product, length_mm: 0.9 } }
    expect(caseDesignInputsSchema.safeParse(tooSmall).success).toBe(false)
  })

  it('requires library_cases when sizing.kind is "library"', () => {
    const bad = { ...WIRE_V2_REQUEST, sizing: { kind: 'library', case_ids: ['a'] }, library_cases: [] }
    expect(caseDesignInputsSchema.safeParse(bad).success).toBe(false)
  })

  it('accepts newCaseDesignInputs for both unit systems', () => {
    expect(caseDesignInputsSchema.safeParse(newCaseDesignInputs('metric')).success).toBe(true)
    expect(caseDesignInputsSchema.safeParse(newCaseDesignInputs('imperial')).success).toBe(true)
  })

  it('accepts a library_cases entry with allowances: null (null = style default, §11a)', () => {
    const withLibraryCase = {
      ...WIRE_V2_REQUEST,
      sizing: { kind: 'library', case_ids: ['lib-1'] },
      library_cases: [
        {
          id: 'lib-1',
          name: 'Saved box',
          basis: 'outside',
          dims_mm: { length: 400, width: 150, height: 200 },
          style: 'rsc',
          board: { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
          allowances: null,
          blank: { joint_mm: 35, flap_gap_mm: 3 },
          dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
          rounding_mm: 1,
        },
      ],
    }
    expect(caseDesignInputsSchema.safeParse(withLibraryCase).success).toBe(true)
  })
})

describe('caseDesignResultSchema', () => {
  it('parses the Wire Format v2 result JSON', () => {
    const result = caseDesignResultSchema.safeParse(WIRE_V2_RESULT)
    expect(result.success).toBe(true)
  })

  it('rejects pallet_case.length_mm above slice-1 Case bound (20000 mm)', () => {
    const bad = structuredClone(WIRE_V2_RESULT)
    bad.candidates[0].pallet_case.length_mm = 20000.1
    expect(caseDesignResultSchema.safeParse(bad).success).toBe(false)
  })

  it('rejects pallet_case.weight_kg above slice-1 Case bound (10000 kg)', () => {
    const bad = structuredClone(WIRE_V2_RESULT)
    bad.candidates[0].pallet_case.weight_kg = 10000.1
    expect(caseDesignResultSchema.safeParse(bad).success).toBe(false)
  })

  it('accepts an excluded entry with reason NO_PALLET_FIT (§11a)', () => {
    const withExcluded = {
      ...WIRE_V2_RESULT,
      excluded: [
        {
          candidate_key: 'k',
          arrangement: { nx: 1, ny: 1, nz: 1, product_axes: ['H', 'W', 'L'] },
          outside_mm: { length: 1, width: 1, height: 1 },
          reason: 'NO_PALLET_FIT',
        },
      ],
    }
    expect(caseDesignResultSchema.safeParse(withExcluded).success).toBe(true)
  })

  it('rejects an excluded entry with an unknown reason', () => {
    const bad = {
      ...WIRE_V2_RESULT,
      excluded: [
        {
          candidate_key: 'k',
          arrangement: { nx: 1, ny: 1, nz: 1, product_axes: ['H', 'W', 'L'] },
          outside_mm: { length: 1, width: 1, height: 1 },
          reason: 'BOGUS_REASON',
        },
      ],
    }
    expect(caseDesignResultSchema.safeParse(bad).success).toBe(false)
  })
})

describe('boardSchema', () => {
  it('accepts a valid board', () => {
    expect(boardSchema.safeParse({ key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 }).success).toBe(true)
  })

  it('rejects caliper outside 0.1..20 mm', () => {
    expect(boardSchema.safeParse({ key: 'c', name: 'x', caliper_mm: 0.05, grammage_gsm: 481.6 }).success).toBe(false)
  })

  it('rejects grammage outside 50..3000 g/m2', () => {
    expect(boardSchema.safeParse({ key: 'c', name: 'x', caliper_mm: 4, grammage_gsm: 49 }).success).toBe(false)
  })
})

describe('casePresetSchema', () => {
  it('accepts a plan-only ISO preset with null height', () => {
    expect(
      casePresetSchema.safeParse({
        key: 'iso-600x400',
        name: '600 × 400 mm',
        group: 'iso_modular',
        basis: 'outside',
        length_mm: 600,
        width_mm: 400,
        height_mm: null,
        source: 'x',
      }).success,
    ).toBe(true)
  })

  it('rejects an unknown group', () => {
    expect(
      casePresetSchema.safeParse({
        key: 'x',
        name: 'x',
        group: 'bogus',
        basis: 'outside',
        length_mm: 1,
        width_mm: 1,
        height_mm: null,
        source: 'x',
      }).success,
    ).toBe(false)
  })
})

describe('customCaseSchema', () => {
  it('accepts a saved custom case', () => {
    const result = customCaseSchema.safeParse({
      id: 'abc',
      name: 'My case',
      basis: 'outside',
      dims_mm: { length: 400, width: 150, height: 200 },
      style: 'rsc',
      board: { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
      allowances: null,
      blank: { joint_mm: 35, flap_gap_mm: 3 },
      dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
      rounding_mm: 1,
      version: 1,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    })
    expect(result.success).toBe(true)
  })

  it('rejects a saved custom case missing basis (Wave B ruling: CustomCase carries basis)', () => {
    const result = customCaseSchema.safeParse({
      id: 'abc',
      name: 'My case',
      dims_mm: { length: 400, width: 150, height: 200 },
      style: 'rsc',
      board: { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
      allowances: null,
      blank: { joint_mm: 35, flap_gap_mm: 3 },
      dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
      rounding_mm: 1,
      version: 1,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    })
    expect(result.success).toBe(false)
  })

  it('rejects a saved custom case with an empty name', () => {
    const result = customCaseSchema.safeParse({
      id: 'abc',
      name: '',
      basis: 'outside',
      dims_mm: { length: 400, width: 150, height: 200 },
      style: 'rsc',
      board: { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
      allowances: null,
      blank: { joint_mm: 35, flap_gap_mm: 3 },
      dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
      rounding_mm: 1,
      version: 1,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    })
    expect(result.success).toBe(false)
  })
})
