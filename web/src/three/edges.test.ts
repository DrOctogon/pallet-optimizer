import { describe, expect, it, vi } from 'vitest'
import { renderHook } from '@testing-library/react'
import * as THREE from 'three'
import { buildEdgePositions, EDGE_VERTICES_PER_CASE, useEdgeGeometry } from './edges.ts'

/** Builds a column-major scale+translate instance matrix buffer (same shape as `toInstances`). */
function matricesFor(cases: { sx: number; sy: number; sz: number; tx: number; ty: number; tz: number }[]): Float32Array {
  const out = new Float32Array(cases.length * 16)
  cases.forEach((c, i) => {
    const o = i * 16
    out[o] = c.sx
    out[o + 5] = c.sy
    out[o + 10] = c.sz
    out[o + 12] = c.tx
    out[o + 13] = c.ty
    out[o + 14] = c.tz
    out[o + 15] = 1
  })
  return out
}

describe('buildEdgePositions', () => {
  it('count = 24 × cases × 3 floats', () => {
    const matrices = matricesFor([
      { sx: 0.4064, sy: 0.254, sz: 0.3048, tx: 0, ty: 0.127, tz: 0 },
      { sx: 0.4064, sy: 0.254, sz: 0.3048, tx: 0.4064, ty: 0.127, tz: 0 },
    ])
    const out = buildEdgePositions(matrices)
    expect(EDGE_VERTICES_PER_CASE).toBe(24)
    expect(out.length).toBe(24 * 2 * 3)
  })

  it("the first case's 12 edges match the transformed unit-box corners (scale + translate)", () => {
    const sx = 0.4064
    const sy = 0.254
    const sz = 0.3048
    const tx = 0.1
    const ty = 0.2
    const tz = -0.05
    const matrices = matricesFor([{ sx, sy, sz, tx, ty, tz }])
    const out = buildEdgePositions(matrices)

    for (let v = 0; v < EDGE_VERTICES_PER_CASE; v++) {
      const o = v * 3
      // Every vertex is a unit-box corner (±0.5 on each axis) scaled + translated —
      // i.e. each coordinate, once the translation is removed and divided by its scale,
      // is exactly ±0.5 (not some interior/diagonal-only value).
      const lx = (out[o]! - tx) / sx
      const ly = (out[o + 1]! - ty) / sy
      const lz = (out[o + 2]! - tz) / sz
      expect(Math.abs(lx)).toBeCloseTo(0.5, 6)
      expect(Math.abs(ly)).toBeCloseTo(0.5, 6)
      expect(Math.abs(lz)).toBeCloseTo(0.5, 6)
    }
  })

  it('every segment is axis-aligned (no face-diagonal edges)', () => {
    const matrices = matricesFor([{ sx: 1, sy: 2, sz: 3, tx: 0, ty: 0, tz: 0 }])
    const out = buildEdgePositions(matrices)

    const segmentCount = EDGE_VERTICES_PER_CASE / 2 // 12
    for (let s = 0; s < segmentCount; s++) {
      const a = s * 6
      const b = a + 3
      const dx = out[b]! - out[a]!
      const dy = out[b + 1]! - out[a + 1]!
      const dz = out[b + 2]! - out[a + 2]!
      // Axis-aligned: exactly one of the three deltas is nonzero (a true box edge), unlike
      // a face diagonal where two (or three) deltas are nonzero.
      const nonZero = [dx, dy, dz].filter((d) => Math.abs(d) > 1e-9).length
      expect(nonZero).toBe(1)
    }
  })

  it('reflects per-case scale/translate for a second case (not just the first)', () => {
    const matrices = matricesFor([
      { sx: 1, sy: 1, sz: 1, tx: 0, ty: 0, tz: 0 },
      { sx: 2, sy: 2, sz: 2, tx: 10, ty: 0, tz: 0 },
    ])
    const out = buildEdgePositions(matrices)
    const secondCaseStart = EDGE_VERTICES_PER_CASE * 3
    // First vertex of the second case's unit box is (-0.5,0.5,-0.5) scaled by 2, + (10,0,0).
    expect(out[secondCaseStart]).toBeCloseTo(-0.5 * 2 + 10, 6)
    expect(out[secondCaseStart + 1]).toBeCloseTo(0.5 * 2, 6)
    expect(out[secondCaseStart + 2]).toBeCloseTo(-0.5 * 2, 6)
  })
})

describe('useEdgeGeometry', () => {
  it('disposes the previous geometry on re-render with new matrices, and on unmount', () => {
    const disposeSpy = vi.spyOn(THREE.BufferGeometry.prototype, 'dispose')
    const matricesA = matricesFor([{ sx: 1, sy: 1, sz: 1, tx: 0, ty: 0, tz: 0 }])
    const matricesB = matricesFor([{ sx: 2, sy: 2, sz: 2, tx: 1, ty: 1, tz: 1 }])

    const { result, rerender, unmount } = renderHook(({ matrices }) => useEdgeGeometry(matrices), {
      initialProps: { matrices: matricesA },
    })
    const firstGeometry = result.current
    expect(disposeSpy).not.toHaveBeenCalled()

    rerender({ matrices: matricesB })
    expect(disposeSpy).toHaveBeenCalledTimes(1)
    expect(disposeSpy.mock.instances[0]).toBe(firstGeometry)
    expect(result.current).not.toBe(firstGeometry)

    const secondGeometry = result.current
    unmount()
    expect(disposeSpy).toHaveBeenCalledTimes(2)
    expect(disposeSpy.mock.instances[1]).toBe(secondGeometry)

    disposeSpy.mockRestore()
  })

  it('geometry position attribute length matches buildEdgePositions output', () => {
    const matrices = matricesFor([
      { sx: 1, sy: 1, sz: 1, tx: 0, ty: 0, tz: 0 },
      { sx: 1, sy: 1, sz: 1, tx: 1, ty: 0, tz: 0 },
      { sx: 1, sy: 1, sz: 1, tx: 2, ty: 0, tz: 0 },
    ])
    const { result } = renderHook(() => useEdgeGeometry(matrices))
    const position = result.current.getAttribute('position')
    expect(position.array.length).toBe(24 * 3 * 3)
  })
})
