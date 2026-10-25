import { describe, expect, it } from 'vitest'
import { innerBoxes, productsInInners, type CaseSceneCandidate } from './caseScene.ts'
import { vehiclePlacements, casesOnVehicle, vehicleDoor, vehicleFrame } from './vehicleScene.ts'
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
  it('includes 50,000 case instances and uses solid unit loads above that threshold', () => {
    const p = vehiclePlacements(result, 'trimmed')[0]!
    const solution = makeSolution({ cases_per_pallet: 2 })
    expect(casesOnVehicle(Array(25000).fill(p), { solution, inputs })).toHaveLength(50000)
    expect(casesOnVehicle(Array(25001).fill(p), { solution, inputs })).toHaveLength(0)
  })
})
