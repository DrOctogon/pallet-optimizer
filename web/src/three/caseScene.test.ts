import { describe, expect, it } from 'vitest'
import { buildCaseScene, outsideBoxBounds, toInstanceMatrices } from './caseScene.ts'
import type { Product, CaseSpec } from './caseScene.ts'
import type { Candidate } from '../lib/caseSchema.ts'

// Spec §criterion 1 worked example: product 100×50×200 mm, arrangement 4×3×1 (product's L
// along the case length), RSC on board C (caliper 4.0 mm), inside 400×150×200, outside
// 408×158×216 (allowances 2t/2t/4t).
const CRITERION1_PRODUCT: Product = {
  name: '',
  length_mm: 100,
  width_mm: 50,
  height_mm: 200,
  weight_kg: 0.5,
  allowed_upright: ['H'],
}

const CRITERION1_CASE_SPEC: CaseSpec = {
  style: 'rsc',
  board: { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
  allowances: null,
  blank: { joint_mm: 35, flap_gap_mm: 3 },
  dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
  rounding_mm: 1,
  allowed_upright: ['H'],
}

function makeCriterion1Candidate(overrides?: Partial<Candidate>): Candidate {
  const base: Candidate = {
    candidate_key: 'rsc|c|4000|2,2,4|0|400x150x200|12|H',
    rank: 1,
    source: 'search',
    library_case_id: null,
    arrangement: { nx: 4, ny: 3, nz: 1, product_axes: ['L', 'W', 'H'] },
    units_per_case: 12,
    inside_mm: { length: 400, width: 150, height: 200 },
    outside_mm: { length: 408, width: 158, height: 216 },
    blank_mm: { length: 1151, height: 355 },
    board_area_m2: 0.408605,
    board_weight_kg: 0.19678,
    gross_weight_kg: 6.197,
    case_fill: 1,
    pallet_case: { id: null, length_mm: 408, width_mm: 158, height_mm: 216, weight_kg: 6.197, allowed_upright: ['H'] },
    pallet: {
      solution_key: 'H|pinwheel|column',
      family: 'pinwheel',
      cases_per_layer: 17,
      layers: 6,
      cases_per_pallet: 102,
      upright: 'H',
      proven_optimal: true,
      cube_efficiency: 0.7,
      load_height_mm: 1296,
      gross_weight_kg: 632.094,
      limiting_factor: 'height',
    },
    units_per_pallet: 1224,
    upper_bound_units: 1224,
    board_area_per_unit_m2: 0.03405,
    board_weight_per_unit_g: 16.4,
    best_tradeoff: true,
    warnings: [],
  }
  return { ...base, ...overrides }
}

describe('buildCaseScene — products', () => {
  it('places 12 product boxes on a 4×3×1 grid, first at the inside origin and last at (300,100,0) mm', () => {
    const scene = buildCaseScene(makeCriterion1Candidate(), CRITERION1_PRODUCT, CRITERION1_CASE_SPEC)

    expect(scene.products).toHaveLength(12)
    expect(scene.products[0]).toEqual({ x_mm: 0, y_mm: 0, z_mm: 0, dx_mm: 100, dy_mm: 50, dz_mm: 200 })
    const last = scene.products[scene.products.length - 1]!
    expect(last.x_mm).toBe(300)
    expect(last.y_mm).toBe(100)
    expect(last.z_mm).toBe(0)
    expect(last.dx_mm).toBe(100)
    expect(last.dy_mm).toBe(50)
    expect(last.dz_mm).toBe(200)
  })
})

describe('buildCaseScene — walls', () => {
  it('builds 6 wall slabs of board caliper thickness forming the outside box', () => {
    const scene = buildCaseScene(makeCriterion1Candidate(), CRITERION1_PRODUCT, CRITERION1_CASE_SPEC)

    expect(scene.walls).toHaveLength(6)
    for (const wall of scene.walls) {
      const thicknesses = [wall.dx_mm, wall.dy_mm, wall.dz_mm]
      expect(thicknesses.filter((t) => t === 4.0)).toHaveLength(1)
    }
  })

  it('reports outside bounds 408 × 158 × 216 mm', () => {
    const scene = buildCaseScene(makeCriterion1Candidate(), CRITERION1_PRODUCT, CRITERION1_CASE_SPEC)
    expect(scene.bounds).toEqual({ length_mm: 408, width_mm: 158, height_mm: 216 })
  })
})

describe('buildCaseScene — dividers', () => {
  it('is empty when dividers are disabled', () => {
    const scene = buildCaseScene(makeCriterion1Candidate(), CRITERION1_PRODUCT, CRITERION1_CASE_SPEC)
    expect(scene.dividers).toEqual([])
  })

  it('builds (nx-1) + (ny-1) = 3 + 2 = 5 divider slabs when enabled, for a 4×3 arrangement', () => {
    const caseSpecWithDividers: CaseSpec = {
      ...CRITERION1_CASE_SPEC,
      dividers: { enabled: true, thickness_mm: 2, grammage_gsm: 400 },
    }
    const scene = buildCaseScene(makeCriterion1Candidate(), CRITERION1_PRODUCT, caseSpecWithDividers)
    expect(scene.dividers).toHaveLength(5)
    for (const d of scene.dividers) {
      const thicknesses = [d.dx_mm, d.dy_mm, d.dz_mm]
      expect(thicknesses.filter((t) => t === 2)).toHaveLength(1)
    }
  })
})

describe('outsideBoxBounds', () => {
  it('returns the union of the wall slabs, matching the outside dims', () => {
    const scene = buildCaseScene(makeCriterion1Candidate(), CRITERION1_PRODUCT, CRITERION1_CASE_SPEC)
    const b = outsideBoxBounds(scene)
    expect(b.maxX - b.minX).toBeCloseTo(408)
    expect(b.maxY - b.minY).toBeCloseTo(158)
    expect(b.maxZ - b.minZ).toBeCloseTo(216)
  })
})

describe('toInstanceMatrices', () => {
  it('builds a column-major scale+translate matrix per box, centred and metres, Y = up', () => {
    const boxes = [{ x_mm: 0, y_mm: 0, z_mm: 0, dx_mm: 100, dy_mm: 50, dz_mm: 200 }]
    const m = toInstanceMatrices(boxes, { x_mm: 0, y_mm: 0, z_mm: 0 })
    expect(m).toHaveLength(16)
    expect(m[0]).toBeCloseTo(0.1) // scale x = dx_mm/1000
    expect(m[5]).toBeCloseTo(0.2) // scale y (three.js up) = dz_mm/1000
    expect(m[10]).toBeCloseTo(0.05) // scale z = dy_mm/1000
    expect(m[12]).toBeCloseTo(0.05) // translate x = (x_mm + dx_mm/2)/1000
    expect(m[13]).toBeCloseTo(0.1) // translate y = (z_mm + dz_mm/2)/1000
    expect(m[14]).toBeCloseTo(0.025) // translate z = (y_mm + dy_mm/2)/1000
    expect(m[15]).toBe(1)
  })
})
