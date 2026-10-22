import { describe, expect, it } from 'vitest'
import { isOverhanging, toInstances, viewBounds } from './instances.ts'
import { makeSolution } from '../test/factories.ts'

const pallet = { length_mm: 1219.2, width_mm: 1016.0, height_mm: 152.4 }
const CASE_H = 254

describe('toInstances', () => {
  it('count = cases_per_layer × visibleLayers, split by layer type', () => {
    const solution = makeSolution({
      cases_per_layer: 2,
      layers: 3,
      stack_mode: 'interlock',
      layer_a: [
        { x_mm: 0, y_mm: 0, dx_mm: 406.4, dy_mm: 304.8 },
        { x_mm: 406.4, y_mm: 0, dx_mm: 406.4, dy_mm: 304.8 },
      ],
      layer_b: [
        { x_mm: 0, y_mm: 304.8, dx_mm: 406.4, dy_mm: 304.8 },
        { x_mm: 406.4, y_mm: 304.8, dx_mm: 406.4, dy_mm: 304.8 },
      ],
      layer_sequence: ['A', 'B', 'A'],
    })

    const { a, b } = toInstances(solution, pallet, CASE_H, 3)

    expect(a.length / 16).toBe(4) // layers 1 and 3 are A, 2 cases each
    expect(b.length / 16).toBe(2) // layer 2 is B, 2 cases
    expect(a.length / 16 + b.length / 16).toBe(solution.cases_per_layer * 3)
  })

  it('respects visibleLayers (fewer layers shown than solution.layers)', () => {
    const solution = makeSolution({
      cases_per_layer: 1,
      layers: 3,
      layer_a: [{ x_mm: 0, y_mm: 0, dx_mm: 406.4, dy_mm: 304.8 }],
      layer_b: null,
      layer_sequence: ['A', 'A', 'A'],
    })

    const { a, b } = toInstances(solution, pallet, CASE_H, 2)

    expect(a.length / 16).toBe(2)
    expect(b.length / 16).toBe(0)
  })

  it('maps a known placement to the exact translation (metres, centred on the pallet)', () => {
    const solution = makeSolution({
      cases_per_layer: 1,
      layers: 1,
      layer_a: [{ x_mm: 100, y_mm: 50, dx_mm: 406.4, dy_mm: 304.8 }],
      layer_b: null,
      layer_sequence: ['A'],
    })

    const { a } = toInstances(solution, pallet, CASE_H, 1)

    const expectedX = (100 + 406.4 / 2 - pallet.length_mm / 2) / 1000
    const expectedZ = (50 + 304.8 / 2 - pallet.width_mm / 2) / 1000
    const expectedY = (pallet.height_mm + 0.5 * CASE_H) / 1000

    // column-major 4x4: translation lives at indices 12 (x), 13 (y), 14 (z)
    expect(a[12]).toBeCloseTo(expectedX, 6)
    expect(a[13]).toBeCloseTo(expectedY, 6)
    expect(a[14]).toBeCloseTo(expectedZ, 6)

    // scale lives on the diagonal: 0 (x/length), 5 (y/height), 10 (z/width)
    expect(a[0]).toBeCloseTo(406.4 / 1000, 6)
    expect(a[5]).toBeCloseTo(CASE_H / 1000, 6)
    expect(a[10]).toBeCloseTo(304.8 / 1000, 6)
    expect(a[15]).toBe(1)
  })

  it('handles negative placement coordinates', () => {
    const solution = makeSolution({
      cases_per_layer: 1,
      layers: 1,
      layer_a: [{ x_mm: -10, y_mm: 0, dx_mm: 406.4, dy_mm: 304.8 }],
      layer_b: null,
      layer_sequence: ['A'],
    })

    const { a } = toInstances(solution, pallet, CASE_H, 1)
    const expectedX = (-10 + 406.4 / 2 - pallet.length_mm / 2) / 1000
    expect(a[12]).toBeCloseTo(expectedX, 6)
  })
})

describe('isOverhanging', () => {
  it('is false for a placement fully inside [0,L]×[0,W]', () => {
    expect(isOverhanging({ x_mm: 0, y_mm: 0, dx_mm: 406.4, dy_mm: 304.8 }, pallet)).toBe(false)
  })

  it('is true when the footprint extends past the pallet length edge', () => {
    expect(isOverhanging({ x_mm: 1000, y_mm: 0, dx_mm: 406.4, dy_mm: 304.8 }, pallet)).toBe(true)
  })

  it('is true for negative coordinates', () => {
    expect(isOverhanging({ x_mm: -10, y_mm: 0, dx_mm: 406.4, dy_mm: 304.8 }, pallet)).toBe(true)
  })
})

describe('viewBounds', () => {
  it('equals the pallet footprint (centred) when the load has no overhang', () => {
    const solution = makeSolution({
      layer_a: [{ x_mm: 0, y_mm: 0, dx_mm: 406.4, dy_mm: 304.8 }],
      layer_b: null,
      layer_sequence: ['A'],
    })

    const bounds = viewBounds(solution, pallet)

    expect(bounds.minX).toBeCloseTo(-pallet.length_mm / 2 / 1000, 6)
    expect(bounds.maxX).toBeCloseTo(pallet.length_mm / 2 / 1000, 6)
    expect(bounds.minZ).toBeCloseTo(-pallet.width_mm / 2 / 1000, 6)
    expect(bounds.maxZ).toBeCloseTo(pallet.width_mm / 2 / 1000, 6)
    expect(bounds.height).toBeCloseTo(solution.load_height_mm / 1000, 6)
  })

  it('expands to contain every overhanging case, including negative coordinates', () => {
    // Case A sticks out past the length-min edge (x_mm = -50); case B sticks out past the
    // length-max edge (x_mm + dx_mm = pallet.length_mm + 80); neither is representable by
    // load_length_mm/load_width_mm alone (those give a span, not an offset).
    const solution = makeSolution({
      cases_per_layer: 2,
      layers: 1,
      load_length_mm: pallet.length_mm + 130, // span only — doesn't say which side overhangs
      layer_a: [
        { x_mm: -50, y_mm: 0, dx_mm: 406.4, dy_mm: 304.8 },
        { x_mm: pallet.length_mm - 326.4, y_mm: 0, dx_mm: 406.4, dy_mm: 304.8 }, // edge at L + 80
      ],
      layer_b: null,
      layer_sequence: ['A'],
    })

    const bounds = viewBounds(solution, pallet)
    const placements = solution.layer_a

    for (const p of placements) {
      const caseMinX = (p.x_mm - pallet.length_mm / 2) / 1000
      const caseMaxX = (p.x_mm + p.dx_mm - pallet.length_mm / 2) / 1000
      const caseMinZ = (p.y_mm - pallet.width_mm / 2) / 1000
      const caseMaxZ = (p.y_mm + p.dy_mm - pallet.width_mm / 2) / 1000
      expect(bounds.minX).toBeLessThanOrEqual(caseMinX)
      expect(bounds.maxX).toBeGreaterThanOrEqual(caseMaxX)
      expect(bounds.minZ).toBeLessThanOrEqual(caseMinZ)
      expect(bounds.maxZ).toBeGreaterThanOrEqual(caseMaxZ)
    }

    // And it's not just "contains" — it's tight to the actual overhang, confirming the
    // fix reads placements rather than pallet dims (would be constant otherwise).
    expect(bounds.minX).toBeCloseTo((-50 - pallet.length_mm / 2) / 1000, 6)
    expect(bounds.maxX).toBeCloseTo((pallet.length_mm + 80 - pallet.length_mm / 2) / 1000, 6)
    expect(bounds.height).toBeCloseTo(solution.load_height_mm / 1000, 6)
  })
})
