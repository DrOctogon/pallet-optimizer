import { describe, expect, it } from 'vitest'
import { fitCameraPosition, fitDistance, projectedHalfHeight } from './cameraFit.ts'

describe('projectedHalfHeight', () => {
  it('for a cube viewed straight-on (direction along +Z), the projected half-height is half the cube edge', () => {
    // direction=[0,0,1] means camera looks along -Z toward target; "up" stays world +Y,
    // so a cube's vertical extent projects 1:1 onto screen-up.
    expect(projectedHalfHeight([4, 4, 4], [0, 0, 1])).toBeCloseTo(2, 10)
  })

  it('is larger than a naive bounding-sphere radius would be for a box that is tall along Y', () => {
    // A box that's mostly tall (small footprint) viewed obliquely: its screen-up extent
    // should be close to its actual height, not shrunk toward the (smaller) footprint.
    const h = projectedHalfHeight([1, 10, 1], [1.4, 1.2, 1.8])
    expect(h).toBeGreaterThan(4) // most of the 10-tall box's height should show up as "up"
  })

  it('for an elongated box viewed obliquely, does not exceed the true half-diagonal (sanity upper bound)', () => {
    const spans: [number, number, number] = [20, 1, 1]
    const h = projectedHalfHeight(spans, [1.4, 1.2, 1.8])
    const halfDiagonal = Math.sqrt(20 ** 2 + 1 ** 2 + 1 ** 2) / 2
    expect(h).toBeLessThanOrEqual(halfDiagonal + 1e-9)
  })

  it('is invariant to the direction vector\'s magnitude (only orientation matters)', () => {
    const a = projectedHalfHeight([3, 5, 2], [1.4, 1.2, 1.8])
    const b = projectedHalfHeight([3, 5, 2], [2.8, 2.4, 3.6])
    expect(a).toBeCloseTo(b, 10)
  })

  it('a degenerate (zero-size) box has zero projected half-height', () => {
    expect(projectedHalfHeight([0, 0, 0], [1.4, 1.2, 1.8])).toBe(0)
  })
})

describe('fitDistance', () => {
  it('matches the textbook right-triangle case: fov=90, fill=1 -> distance = halfExtent', () => {
    // tan(45deg) = 1, so distance = halfExtent / (1 * 1) = halfExtent.
    expect(fitDistance(5, 90, 1)).toBeCloseTo(5, 10)
  })

  it('is inversely proportional to the fill fraction (half the fill -> double the distance)', () => {
    const full = fitDistance(10, 60, 1)
    const half = fitDistance(10, 60, 0.5)
    expect(half).toBeCloseTo(full * 2, 10)
  })

  it('a larger field of view needs a shorter distance to fill the same fraction', () => {
    const narrow = fitDistance(10, 30, 0.75)
    const wide = fitDistance(10, 90, 0.75)
    expect(wide).toBeLessThan(narrow)
  })

  it('round-trips: placing the camera at the computed distance makes the content fill exactly fillFraction of the frame height', () => {
    const halfExtent = 2.5
    const fovDeg = 50
    const fillFraction = 0.75
    const distance = fitDistance(halfExtent, fovDeg, fillFraction)
    const halfFovRad = (fovDeg / 2) * (Math.PI / 180)
    const visibleHalfHeight = distance * Math.tan(halfFovRad)
    const actualFill = (2 * halfExtent) / (2 * visibleHalfHeight)
    expect(actualFill).toBeCloseTo(fillFraction, 10)
  })
})

describe('fitCameraPosition', () => {
  it('places the camera along the given direction, offset from target, at the fitted distance', () => {
    const target: [number, number, number] = [1, 2, 3]
    const direction: [number, number, number] = [1.4, 1.2, 1.8]
    const spans: [number, number, number] = [4, 4, 4]
    const [x, y, z] = fitCameraPosition(target, direction, spans, 50, 0.75)

    const halfExtent = projectedHalfHeight(spans, direction)
    const distance = fitDistance(halfExtent, 50, 0.75)
    const dirLen = Math.sqrt(1.4 ** 2 + 1.2 ** 2 + 1.8 ** 2)
    const scale = distance / dirLen

    expect(x).toBeCloseTo(1 + 1.4 * scale, 10)
    expect(y).toBeCloseTo(2 + 1.2 * scale, 10)
    expect(z).toBeCloseTo(3 + 1.8 * scale, 10)
  })

  it('normalizes the direction, so a scaled-up direction vector yields the same position', () => {
    const target: [number, number, number] = [0, 0, 0]
    const spans: [number, number, number] = [6, 3, 9]
    const a = fitCameraPosition(target, [1.4, 1.2, 1.8], spans, 50, 0.75)
    const b = fitCameraPosition(target, [2.8, 2.4, 3.6], spans, 50, 0.75)
    expect(a[0]).toBeCloseTo(b[0], 10)
    expect(a[1]).toBeCloseTo(b[1], 10)
    expect(a[2]).toBeCloseTo(b[2], 10)
  })

  it('a bigger (uniformly scaled) bounding box needs a proportionally larger camera distance from target', () => {
    const target: [number, number, number] = [0, 0, 0]
    const direction: [number, number, number] = [1.4, 1.2, 1.8]
    const small = fitCameraPosition(target, direction, [1, 1, 1], 50, 0.75)
    const big = fitCameraPosition(target, direction, [2, 2, 2], 50, 0.75)
    const dist = (p: [number, number, number]) => Math.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2)
    expect(dist(big)).toBeCloseTo(dist(small) * 2, 10)
  })
})
