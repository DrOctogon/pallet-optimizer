import { describe, expect, it } from 'vitest'
import { innerBoxes, productsInInners, type CaseSceneCandidate } from './caseScene.ts'
import { vehiclePlacements, casesOnVehicle, vehicleDoor, vehicleFrame, palletsOnVehicle } from './vehicleScene.ts'
import { PerspectiveCamera, Vector3 } from 'three'
import { fitCameraPosition, CAMERA_FOV_DEG, CAMERA_FILL_FRACTION } from './cameraFit.ts'
import { makeSolution } from '../test/factories.ts'
import { starterInputs, FALLBACK_PALLETS } from '../lib/defaults.ts'
import { VEHICLE_PRESETS } from '../lib/vehicleDefaults.ts'
import type { VehicleLoadResult } from '../lib/vehicleSchema.ts'

const product = { name: '', length_mm: 10, width_mm: 20, height_mm: 30, weight_kg: 1, allowed_upright: ['H' as const] }
const candidate: CaseSceneCandidate = {
  arrangement: { nx: 2, ny: 1, nz: 1, product_axes: ['L', 'W', 'H'] },
  inside_mm: { length: 100, width: 100, height: 100 }, outside_mm: { length: 108, width: 108, height: 116 },
  case_arrangement: { nx: 2, ny: 1, nz: 1, inner_axes: ['H', 'L', 'W'] },
  inner: { inner_key: 'inner', source: 'fixed', arrangement: { nx: 2, ny: 1, nz: 1, product_axes: ['L', 'W', 'H'], units: 2 }, inside_mm: { length: 24, width: 24, height: 34 }, outside_mm: { length: 26, width: 26, height: 36 }, blank_mm: { length: 1, height: 1 }, board_area_m2: 1, board_weight_kg: 1, gross_weight_kg: 3, inner_fill: 0.5, style: 'rte', board_key: 'test' },
}

describe('inner scenes', () => {
  it('places oriented inners and permutes the products inside each with board padding', () => {
    expect(innerBoxes(candidate)).toEqual([
      { x_mm: 0, y_mm: 0, z_mm: 0, dx_mm: 36, dy_mm: 26, dz_mm: 26 },
      { x_mm: 36, y_mm: 0, z_mm: 0, dx_mm: 36, dy_mm: 26, dz_mm: 26 },
    ])
    const matrices = productsInInners(candidate, product)
    expect(matrices).toHaveLength(4)
    expect(matrices[0]!.elements[0]).toBeCloseTo(0.03)
    expect(matrices[0]!.elements[5]).toBeCloseTo(0.02)
    expect(matrices[3]!.elements[14]).toBeCloseTo(0.016)
    expect(matrices[2]!.elements[12]).toBeCloseTo(0.052)
  })
  it('truncates a fixed inner grid to its declared units', () => {
    expect(productsInInners({ ...candidate, inner: { ...candidate.inner!, arrangement: { ...candidate.inner!.arrangement, units: 1 } } }, product)).toHaveLength(2)
  })
  it('bounds sparse huge-grid traversal by declared units, not capacity', () => {
    let reads = 0
    const arrangement = new Proxy({ ...candidate.inner!.arrangement, nx: 1000000, ny: 1000000, nz: 1000000, units: 1 }, {
      get(target, key, receiver) {
        // Deterministic work budget: abort a regressed traversal before it can hang the suite.
        if (++reads > 100) throw new Error('unused grid traversal exceeded read budget')
        return Reflect.get(target, key, receiver)
      },
    })
    expect(productsInInners({ ...candidate, inner: { ...candidate.inner!, arrangement } }, product)).toHaveLength(2)
    expect(reads).toBeLessThanOrEqual(100)
  })
  it('enumerates x then y then z, stopping at units or capacity', () => {
    const c = { ...candidate, case_arrangement: { nx: 1, ny: 1, nz: 1, inner_axes: ['L', 'W', 'H'] as ['L', 'W', 'H'] }, inner: { ...candidate.inner!, arrangement: { ...candidate.inner!.arrangement, nx: 2, ny: 2, nz: 2, units: 7 } } }
    const positions = (units: number) => productsInInners({ ...c, inner: { ...c.inner, arrangement: { ...c.inner.arrangement, units } } }, product).map(m => [m.elements[12], m.elements[13], m.elements[14]])
    expect(positions(7)).toEqual([
      [0.006, 0.016, 0.011], [0.016, 0.016, 0.011],
      [0.006, 0.016, 0.031], [0.016, 0.016, 0.031],
      [0.006, 0.046, 0.011], [0.016, 0.046, 0.011],
      [0.006, 0.046, 0.031],
    ])
    expect(positions(9)).toHaveLength(8)
  })
  it('renders exactly 20,000 products, but hides above that threshold before allocation', () => {
    const c = { ...candidate, case_arrangement: { ...candidate.case_arrangement!, nx: 10000 } }
    expect(productsInInners(c, product)).toHaveLength(20000)
    expect(productsInInners({ ...c, case_arrangement: { ...c.case_arrangement, nx: 10001 } }, product)).toHaveLength(0)
  })
  it('has no inner geometry for a Phase 2 candidate', () => {
    expect(innerBoxes({ ...candidate, inner: null })).toEqual([])
  })
})

const result: VehicleLoadResult = { schema_version: 1, solver_version: '0.1.0', loads: [], layouts: { trimmed: { family: 'column', proven_optimal: true, placements: [{ x_mm: 0, y_mm: 20, dx_mm: 1016, dy_mm: 1219.2 }] } }, meta: { distinct_footprints: 1, pool_degraded: false, timings_ms: {} } }
const inputs = starterInputs('metric', FALLBACK_PALLETS[0]!)
describe('vehicle scenes', () => {
  it.each([0.6, 1, 1.8])('fits all eight true vehicle corners at canvas aspect %s', aspect => {
    const vehicle = VEHICLE_PRESETS[4]!
    const { target, spans } = vehicleFrame(vehicle)
    expect(spans).toEqual([16.002, 2.7432, 2.4892])
    const position = fitCameraPosition(target, [1.4, 1.2, 1.8], spans, CAMERA_FOV_DEG, aspect, CAMERA_FILL_FRACTION)
    const camera = new PerspectiveCamera(CAMERA_FOV_DEG, aspect, 0.1, 2000)
    camera.position.set(...position)
    camera.lookAt(...target)
    camera.updateMatrixWorld()
    const d = vehicle.inside_mm
    for (const x of [0, d.length / 1000]) for (const y of [0, d.height / 1000]) for (const z of [0, d.width / 1000]) {
      const point = new Vector3(x, y, z).project(camera)
      expect(Math.abs(point.x)).toBeLessThanOrEqual(CAMERA_FILL_FRACTION + 1e-9)
      expect(Math.abs(point.y)).toBeLessThanOrEqual(CAMERA_FILL_FRACTION + 1e-9)
    }
  })
  it('uses only the selected trimmed layout and marks the door at max x', () => {
    expect(vehiclePlacements(result, 'trimmed')).toHaveLength(1)
    expect(vehiclePlacements(result, null)).toEqual([])
    expect(vehiclePlacements(result, 'missing')).toEqual([])
    const vehicle = VEHICLE_PRESETS.find(v => v.key === 'us-53-van')!
    expect(vehicleDoor(vehicle).x_mm).toBe(16002)
    expect(vehicleDoor(vehicle).dy_mm).toBe(2387.6)
  })
  it('transforms alternating layers and turned pallets, including overhang offsets', () => {
    const solution = makeSolution({ layers: 2, layer_sequence: ['A', 'B'], layer_a: [{ x_mm: -10, y_mm: 20, dx_mm: 400, dy_mm: 300 }], layer_b: [{ x_mm: 30, y_mm: 40, dx_mm: 300, dy_mm: 400 }] })
    const matrices = casesOnVehicle(vehiclePlacements(result, 'trimmed'), { solution, inputs })
    expect(matrices).toHaveLength(2)
    expect(matrices[0]!.elements[0]).toBeCloseTo(0.3)
    expect(matrices[0]!.elements[10]).toBeCloseTo(0.4)
    expect(matrices[1]!.elements[13] - matrices[0]!.elements[13]).toBeCloseTo(inputs.case.height_mm / 1000)
  })
  it.each([false, true])('positions actual decks and overhanging cases within the envelope (turned=%s)', turned => {
    const sceneInputs = { ...inputs, pallet: { ...inputs.pallet, length_mm: 1000, width_mm: 800, height_mm: 100 } }
    const solution = makeSolution({ layer_a: [{ x_mm: -100, y_mm: -50, dx_mm: 1300, dy_mm: 1000 }], layer_b: null, layer_sequence: ['A'] })
    const placements = [{ x_mm: 2000, y_mm: 3000, z_mm: 0, dx_mm: turned ? 1000 : 1300, dy_mm: turned ? 1300 : 1000, dz_mm: 0 }]
    const context = { solution, inputs: sceneInputs }
    const deck = palletsOnVehicle(placements, context)[0]!.elements
    expect([deck[0], deck[5], deck[10]]).toEqual(turned ? [0.8, 0.1, 1] : [1, 0.1, 0.8])
    expect([deck[12], deck[13], deck[14]]).toEqual(turned ? [2.55, 0.05, 3.6] : [2.6, 0.05, 3.45])
    const load = casesOnVehicle(placements, context)[0]!.elements
    expect([load[12], load[14]]).toEqual(turned ? [2.5, 3.65] : [2.65, 3.5])
    // Both negative-origin and far-edge overhang remain visible relative to the actual deck.
    expect(load[12]! - load[0]! / 2).toBeLessThan(deck[12]! - deck[0]! / 2)
    expect(load[14]! + load[10]! / 2).toBeGreaterThan(deck[14]! + deck[10]! / 2)
    const solid = palletsOnVehicle(placements, context, 1500)[0]!.elements
    expect([solid[0], solid[5], solid[10]]).toEqual(turned ? [1, 1.5, 1.3] : [1.3, 1.5, 1])
    expect([solid[12], solid[13], solid[14]]).toEqual(turned ? [2.5, 0.75, 3.65] : [2.65, 0.75, 3.5])
  })
  it('includes 50,000 case instances and uses solid unit loads above that threshold', () => {
    const p = vehiclePlacements(result, 'trimmed')[0]!
    const solution = makeSolution({ cases_per_pallet: 2 })
    expect(casesOnVehicle(Array(25000).fill(p), { solution, inputs })).toHaveLength(50000)
    expect(casesOnVehicle(Array(25001).fill(p), { solution, inputs })).toHaveLength(0)
  })
})
