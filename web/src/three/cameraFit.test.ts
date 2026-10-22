import { describe, expect, it } from 'vitest'
import { cornerNdc, fitCameraPosition, fitDistance, maxAbsNdc, projectedHalfHeight } from './cameraFit.ts'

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

describe('cornerNdc (perspective + aspect correct corner projection)', () => {
  it('a cube dead ahead (camera on +Z looking at the origin) projects its near corners farther from centre than its far corners (true perspective)', () => {
    const camPos: [number, number, number] = [0, 0, 10]
    const target: [number, number, number] = [0, 0, 0]
    const spans: [number, number, number] = [4, 4, 4]
    const corners = cornerNdc(camPos, target, spans, 50, 1)
    // z = +2 (near the camera, z=10) vs z = -2 (far): group by which half the corner's
    // |y| ndc is larger for — near corners (world z=+2, closer to camPos at z=10) must
    // read a bigger |ndc.y| than far corners (world z=-2) for the same |y|=2 offset.
    const nearYs = corners.filter((_: { x: number; y: number }, i: number) => [1, 3, 5, 7].includes(i)).map((c: { x: number; y: number }) => Math.abs(c.y)) // sz=+1 (world z=+2)
    const farYs = corners.filter((_: { x: number; y: number }, i: number) => [0, 2, 4, 6].includes(i)).map((c: { x: number; y: number }) => Math.abs(c.y)) // sz=-1 (world z=-2)
    expect(Math.min(...nearYs)).toBeGreaterThan(Math.max(...farYs))
  })

  it('a wider aspect ratio (horizontal fov derived from vertical fov * aspect) shrinks horizontal NDC for the same box/camera', () => {
    const camPos: [number, number, number] = [3, 2, 4]
    const target: [number, number, number] = [0, 0, 0]
    const spans: [number, number, number] = [4, 2, 3]
    const narrow = cornerNdc(camPos, target, spans, 50, 0.6)
    const wide = cornerNdc(camPos, target, spans, 50, 2.2)
    const maxX = (list: { x: number; y: number }[]) => Math.max(...list.map((c: { x: number; y: number }) => Math.abs(c.x)))
    expect(maxX(wide)).toBeLessThan(maxX(narrow))
  })

  it('a corner behind the camera (negative view-space forward) reports an infinite NDC, never a finite but wrong value', () => {
    const camPos: [number, number, number] = [0, 0, 1]
    const target: [number, number, number] = [0, 0, 0]
    // A box so big relative to the camera distance that the near face wraps past the camera.
    const spans: [number, number, number] = [1, 1, 10]
    const corners = cornerNdc(camPos, target, spans, 50, 1)
    expect(corners.some((c) => !Number.isFinite(c.x) || !Number.isFinite(c.y))).toBe(true)
  })

  it('returns 8 corners', () => {
    expect(cornerNdc([0, 0, 5], [0, 0, 0], [2, 2, 2], 50, 1)).toHaveLength(8)
  })
})

describe('maxAbsNdc', () => {
  it('equals the largest |x| or |y| across all 8 corners', () => {
    const camPos: [number, number, number] = [0, 0, 10]
    const target: [number, number, number] = [0, 0, 0]
    const spans: [number, number, number] = [4, 4, 4]
    const corners = cornerNdc(camPos, target, spans, 50, 1)
    const expected = Math.max(...corners.flatMap((c: { x: number; y: number }) => [Math.abs(c.x), Math.abs(c.y)]))
    expect(maxAbsNdc(camPos, target, spans, 50, 1)).toBeCloseTo(expected, 10)
  })
})

describe('fitCameraPosition (perspective + aspect correct, binary search on distance)', () => {
  it('places the camera along the given direction from target (same oblique viewing angle)', () => {
    const target: [number, number, number] = [1, 2, 3]
    const direction: [number, number, number] = [1.4, 1.2, 1.8]
    const spans: [number, number, number] = [4, 4, 4]
    const [x, y, z] = fitCameraPosition(target, direction, spans, 50, 1, 0.75)
    const offset = [x - target[0], y - target[1], z - target[2]]
    const dirUnit = [1.4, 1.2, 1.8].map((d) => d / Math.sqrt(1.4 ** 2 + 1.2 ** 2 + 1.8 ** 2))
    const offsetLen = Math.sqrt(offset[0] ** 2 + offset[1] ** 2 + offset[2] ** 2)
    // offset must be a positive multiple of dirUnit
    for (let i = 0; i < 3; i++) expect(offset[i]! / offsetLen).toBeCloseTo(dirUnit[i]!, 6)
  })

  it('the resulting camera position makes every one of the 8 corners fit within the target fraction (no clipping)', () => {
    const target: [number, number, number] = [0, 0, 0]
    const direction: [number, number, number] = [1.4, 1.2, 1.8]
    const spans: [number, number, number] = [5, 2, 3]
    const fillFraction = 0.75
    const position = fitCameraPosition(target, direction, spans, 50, 1.4, fillFraction)
    const m = maxAbsNdc(position, target, spans, 50, 1.4)
    expect(m).toBeCloseTo(fillFraction, 3)
  })

  it('normalizes the direction, so a scaled-up direction vector yields the same position', () => {
    const target: [number, number, number] = [0, 0, 0]
    const spans: [number, number, number] = [6, 3, 9]
    const a = fitCameraPosition(target, [1.4, 1.2, 1.8], spans, 50, 1, 0.75)
    const b = fitCameraPosition(target, [2.8, 2.4, 3.6], spans, 50, 1, 0.75)
    expect(a[0]).toBeCloseTo(b[0], 6)
    expect(a[1]).toBeCloseTo(b[1], 6)
    expect(a[2]).toBeCloseTo(b[2], 6)
  })

  it('a bigger (uniformly scaled) bounding box needs a proportionally larger camera distance from target (projective similarity)', () => {
    const target: [number, number, number] = [0, 0, 0]
    const direction: [number, number, number] = [1.4, 1.2, 1.8]
    const small = fitCameraPosition(target, direction, [1, 1, 1], 50, 1.2, 0.75)
    const big = fitCameraPosition(target, direction, [2, 2, 2], 50, 1.2, 0.75)
    const dist = (p: [number, number, number]) => Math.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2)
    expect(dist(big)).toBeCloseTo(dist(small) * 2, 6)
  })

  describe('no-clipping matrix: box shapes x aspects', () => {
    const shapes: Record<string, [number, number, number]> = {
      cube: [3, 3, 3],
      'long 3:1:1': [9, 3, 3],
      'tall 1:1:4': [2, 8, 2],
      'flat 4:4:1': [8, 8, 2],
    }
    const aspects = [0.6, 1.0, 2.2]
    const direction: [number, number, number] = [1.4, 1.2, 1.8]
    const target: [number, number, number] = [0, 0, 0]
    const fovDeg = 50
    const fillFraction = 0.75

    for (const [shapeName, spans] of Object.entries(shapes)) {
      for (const aspect of aspects) {
        it(`${shapeName} at aspect ${aspect}: every corner's NDC is within [-0.85, 0.85] and the max is >= 0.6`, () => {
          const position = fitCameraPosition(target, direction, spans, fovDeg, aspect, fillFraction)
          const corners: { x: number; y: number }[] = cornerNdc(position, target, spans, fovDeg, aspect)
          for (const c of corners) {
            expect(Math.abs(c.x)).toBeLessThanOrEqual(0.85)
            expect(Math.abs(c.y)).toBeLessThanOrEqual(0.85)
          }
          const maxV = Math.max(...corners.flatMap((c: { x: number; y: number }) => [Math.abs(c.x), Math.abs(c.y)]))
          expect(maxV).toBeGreaterThanOrEqual(0.6)
        })
      }
    }
  })
})
