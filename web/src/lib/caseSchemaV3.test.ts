import { describe, expect, it } from 'vitest'
import { caseDesignInputsV3Schema, caseDesignResultV3Schema, candidateV3Schema, innerSpecSchema, upgradeV2Inputs } from './caseSchemaV3.ts'
import { caseDesignInputsSchema, caseDesignResultSchema } from './caseSchema.ts'

/** Wire Formats v2 request (global-constraints.md), used as the base for the v3 upgrade. */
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

/** The Wire Formats v3 `inner` block (global-constraints.md, field names exact). */
const WIRE_V3_INNER = {
  style: 'rte',
  board: { key: 'sbs-18', name: 'SBS 18 pt', caliper_mm: 0.457, grammage_gsm: 396.0, derived: false },
  blank: { glue_mm: 15.0, tuck_mm: 15.0 },
  clearance_mm: { length: 1.0, width: 1.0, height: 1.0 },
  allowed_upright: ['H', 'W', 'L'],
  sizing: { kind: 'designed', units_per_inner: [6] },
}

const WIRE_V3_REQUEST = { ...WIRE_V2_REQUEST, schema_version: 3, sizing: { kind: 'search', counts: [4] }, inner: WIRE_V3_INNER }

describe('innerSpecSchema', () => {
  it('parses the Wire Formats v3 inner block', () => {
    expect(innerSpecSchema.safeParse(WIRE_V3_INNER).success).toBe(true)
  })

  it('parses the Fixed variant with basis and units', () => {
    const fixed = {
      ...WIRE_V3_INNER,
      sizing: { kind: 'fixed', basis: 'inside', dims_mm: { length: 300, width: 100, height: 200 }, units: 6 },
    }
    expect(innerSpecSchema.safeParse(fixed).success).toBe(true)
  })

  it('rejects an unknown style', () => {
    expect(innerSpecSchema.safeParse({ ...WIRE_V3_INNER, style: 'bogus' }).success).toBe(false)
  })

  it('rejects extra fields (strict)', () => {
    expect(innerSpecSchema.safeParse({ ...WIRE_V3_INNER, extra: true }).success).toBe(false)
  })
})

describe('caseDesignInputsV3Schema', () => {
  it('parses the Wire Formats v3 request', () => {
    const result = caseDesignInputsV3Schema.safeParse(WIRE_V3_REQUEST)
    expect(result.success).toBe(true)
  })

  it('parses with inner: null exactly like a v2 request', () => {
    const result = caseDesignInputsV3Schema.safeParse({ ...WIRE_V2_REQUEST, schema_version: 3, inner: null })
    expect(result.success).toBe(true)
  })

  it('rejects schema_version 2', () => {
    expect(caseDesignInputsV3Schema.safeParse({ ...WIRE_V2_REQUEST, inner: null }).success).toBe(false)
  })

  it('rejects a missing inner field', () => {
    expect(caseDesignInputsV3Schema.safeParse(WIRE_V2_REQUEST).success).toBe(false)
  })

  it('still enforces the v2 library_cases cross-check', () => {
    const bad = { ...WIRE_V3_REQUEST, sizing: { kind: 'library', case_ids: ['a'] }, library_cases: [] }
    expect(caseDesignInputsV3Schema.safeParse(bad).success).toBe(false)
  })

  it('rejects a Designed inner when the case sizing is not "search" (§4.1)', () => {
    const bad = { ...WIRE_V3_REQUEST, sizing: { kind: 'fixed', basis: 'outside', dims_mm: { length: 400, width: 150, height: 200 } } }
    const result = caseDesignInputsV3Schema.safeParse(bad)
    expect(result.success).toBe(false)
  })

  it('does not reject a Fixed inner when the case sizing is not "search"', () => {
    const ok = {
      ...WIRE_V3_REQUEST,
      inner: { ...WIRE_V3_INNER, sizing: { kind: 'fixed', basis: 'inside', dims_mm: { length: 300, width: 100, height: 200 }, units: 6 } },
      sizing: { kind: 'fixed', basis: 'outside', dims_mm: { length: 400, width: 150, height: 200 } },
    }
    expect(caseDesignInputsV3Schema.safeParse(ok).success).toBe(true)
  })

  it('rejects unknown (extra) top-level fields', () => {
    expect(caseDesignInputsV3Schema.safeParse({ ...WIRE_V3_REQUEST, extra_field: true }).success).toBe(false)
  })
})

describe('upgradeV2Inputs', () => {
  it('sets schema_version: 3 and inner: null, and parses as v3 request', () => {
    const v2 = caseDesignInputsSchema.parse(WIRE_V2_REQUEST)
    const v3 = upgradeV2Inputs(v2)
    expect(v3.schema_version).toBe(3)
    expect(v3.inner).toBeNull()
    expect(caseDesignInputsV3Schema.safeParse(v3).success).toBe(true)
  })

  it('keeps every other v2 field unchanged', () => {
    const v2 = caseDesignInputsSchema.parse(WIRE_V2_REQUEST)
    const v3 = upgradeV2Inputs(v2)
    expect(v3.product).toEqual(v2.product)
    expect(v3.case).toEqual(v2.case)
    expect(v3.pallet).toEqual(v2.pallet)
    expect(v3.sizing).toEqual(v2.sizing)
  })
})

/** Wire Formats v2 result (caseSchema.test.ts), used as the base for the v3 candidate/result shape. */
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

/** The §5.4 additions layered onto a v2 candidate, with `inner: null`. */
function v3CandidateWithInner(inner: Record<string, unknown> | null) {
  const base = WIRE_V2_RESULT.candidates[0]!
  return {
    ...base,
    inner,
    inners_per_case: inner ? 4 : 12,
    case_arrangement: { nx: 4, ny: 3, nz: 1, inner_axes: ['L', 'W', 'H'] },
    paperboard_area_per_unit_m2: inner ? 0.01 : 0,
    paperboard_weight_per_unit_g: inner ? 5 : 0,
    corrugated_area_per_unit_m2: 0.03405,
    corrugated_weight_per_unit_g: 16.398681,
    board_weight_per_unit_g: inner ? 21.398681 : 16.398681,
  }
}

describe('candidateV3Schema', () => {
  it('parses a v3 candidate with inner: null', () => {
    expect(candidateV3Schema.safeParse(v3CandidateWithInner(null)).success).toBe(true)
  })

  it('parses a v3 candidate with an inner block', () => {
    const withInner = v3CandidateWithInner({
      inner_key: 'inner|rte|sbs-18|457|15000,15000|1000,1000,1000|301914x101914x201914|6|H,W,L',
      source: 'designed',
      arrangement: { nx: 3, ny: 2, nz: 1, product_axes: ['L', 'W', 'H'], units: 6 },
      inside_mm: { length: 301.0, width: 101.0, height: 201.0 },
      outside_mm: { length: 301.914, width: 101.914, height: 201.914 },
      blank_mm: { length: 820.828, height: 434.371 },
      board_area_m2: 0.356544,
      board_weight_kg: 0.141191,
      gross_weight_kg: 3.141191,
      inner_fill: 0.98,
      style: 'rte',
      board_key: 'sbs-18',
    })
    const result = candidateV3Schema.safeParse(withInner)
    expect(result.success).toBe(true)
  })

  it('rejects an unknown extra field (strict)', () => {
    expect(candidateV3Schema.safeParse({ ...v3CandidateWithInner(null), extra: 1 }).success).toBe(false)
  })

  it('still enforces v2 candidate field bounds (pallet_case.length_mm <= 20000)', () => {
    const bad = v3CandidateWithInner(null)
    bad.pallet_case = { ...bad.pallet_case, length_mm: 20000.1 }
    expect(candidateV3Schema.safeParse(bad).success).toBe(false)
  })

  // R8 (controller ruling): the v3 candidate warnings enum must accept exactly the Python
  // CandidateWarningV3 set — HEAVY_CASE, DERIVED_BLANK, PALLET_NOT_PROVEN (inherited from v2),
  // plus DERIVED_INNER_BLANK and DERIVED_PAPERBOARD (§5.3, new in v3).
  it('parses a candidate carrying both DERIVED_INNER_BLANK and DERIVED_PAPERBOARD (R8)', () => {
    const c = { ...v3CandidateWithInner(null), warnings: ['DERIVED_INNER_BLANK', 'DERIVED_PAPERBOARD'] }
    const result = candidateV3Schema.safeParse(c)
    expect(result.success).toBe(true)
  })

  it('still rejects a warning outside the CandidateWarningV3 set', () => {
    const c = { ...v3CandidateWithInner(null), warnings: ['NOT_A_REAL_WARNING'] }
    expect(candidateV3Schema.safeParse(c).success).toBe(false)
  })
})

describe('caseDesignResultV3Schema', () => {
  it('parses a v3 result built from the v2 result plus §5.4 fields', () => {
    const v3Result = {
      ...WIRE_V2_RESULT,
      schema_version: 3,
      candidates: [v3CandidateWithInner(null)],
      meta: { ...WIRE_V2_RESULT.meta, inner_shapes_raw: 0, inner_shapes_distinct: 0 },
    }
    expect(caseDesignResultV3Schema.safeParse(v3Result).success).toBe(true)
  })

  it('accepts meta.reason: INNER_DOES_NOT_FIT (not legal on the v2 result)', () => {
    const v3Result = {
      ...WIRE_V2_RESULT,
      schema_version: 3,
      candidates: [],
      meta: { ...WIRE_V2_RESULT.meta, inner_shapes_raw: 1, inner_shapes_distinct: 1, reason: 'INNER_DOES_NOT_FIT' },
    }
    expect(caseDesignResultV3Schema.safeParse(v3Result).success).toBe(true)
    expect(caseDesignResultSchema.safeParse({ ...v3Result, schema_version: 2 }).success).toBe(false)
  })

  it('rejects schema_version 2', () => {
    expect(
      caseDesignResultV3Schema.safeParse({
        ...WIRE_V2_RESULT,
        candidates: [v3CandidateWithInner(null)],
        meta: { ...WIRE_V2_RESULT.meta, inner_shapes_raw: 0, inner_shapes_distinct: 0 },
      }).success,
    ).toBe(false)
  })

  it('keeps the excluded entry shape from v2 (PALLET_PROBLEM_TOO_LARGE, NO_PALLET_FIT)', () => {
    const v3Result = {
      ...WIRE_V2_RESULT,
      schema_version: 3,
      candidates: [],
      excluded: [
        {
          candidate_key: 'k',
          arrangement: { nx: 1, ny: 1, nz: 1, product_axes: ['H', 'W', 'L'] },
          outside_mm: { length: 1, width: 1, height: 1 },
          reason: 'NO_PALLET_FIT',
        },
      ],
      meta: { ...WIRE_V2_RESULT.meta, inner_shapes_raw: 0, inner_shapes_distinct: 0 },
    }
    expect(caseDesignResultV3Schema.safeParse(v3Result).success).toBe(true)
  })
})
