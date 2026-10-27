import { describe, expect, it } from 'vitest'
import { unitLoadFromSolution } from './unitLoad.ts'
import type { Solution } from './schema.ts'

function makeSolution(overrides: Partial<Solution> = {}): Solution {
  return {
    solution_key: 'H|column|column',
    upright: 'H',
    family: 'column',
    stack_mode: 'column',
    interlock_transform: null,
    cases_per_layer: 10,
    layers: 5,
    cases_per_pallet: 50,
    load_length_mm: 1219.2,
    load_width_mm: 1016.0,
    load_height_mm: 1500.0,
    gross_weight_kg: 850.0,
    overhang_mm: { length: 0, width: 0 },
    underhang_mm: { length: 0, width: 0 },
    area_efficiency: 0.9,
    cube_efficiency: 0.85,
    bridging_ratio: 1,
    limiting_factor: 'height',
    layer_upper_bound: 10,
    proven_optimal: true,
    layer_a: [],
    layer_b: null,
    layer_sequence: ['A', 'A', 'A', 'A', 'A'],
    ...overrides,
  }
}

const PALLET = { length_mm: 1219.2, width_mm: 1016.0 }

describe('unitLoadFromSolution (§6.1 Unit-load footprint)', () => {
  it('matches the pallet footprint when the load does not overhang', () => {
    const solution = makeSolution({ load_length_mm: 1219.2, load_width_mm: 1016.0, load_height_mm: 1500.0, gross_weight_kg: 850.0 })
    const load = unitLoadFromSolution('k', solution, PALLET, 50)
    expect(load).toEqual({
      key: 'k',
      length_mm: 1219.2,
      width_mm: 1016.0,
      height_mm: 1500.0,
      gross_weight_kg: 850.0,
      units: 50,
    })
  })

  it('takes the load dimension, not the pallet, when the load overhangs', () => {
    const solution = makeSolution({ load_length_mm: 1240, load_width_mm: 1016.0 })
    const load = unitLoadFromSolution('k', solution, PALLET, 50)
    expect(load.length_mm).toBe(1240)
    expect(load.width_mm).toBe(1016.0)
  })

  it('never shrinks below the pallet footprint even if the load is nominally smaller', () => {
    const solution = makeSolution({ load_length_mm: 1000, load_width_mm: 900 })
    const load = unitLoadFromSolution('k', solution, PALLET, 50)
    expect(load.length_mm).toBe(1219.2)
    expect(load.width_mm).toBe(1016.0)
  })

  it('carries the key, height, gross weight and units through unchanged', () => {
    const solution = makeSolution({ load_height_mm: 1875.3, gross_weight_kg: 999.1 })
    const load = unitLoadFromSolution('my-key', solution, PALLET, 102)
    expect(load.key).toBe('my-key')
    expect(load.height_mm).toBe(1875.3)
    expect(load.gross_weight_kg).toBe(999.1)
    expect(load.units).toBe(102)
  })
})
