import type { Solution } from '../lib/schema.ts'

export type PalletDims = { length_mm: number; width_mm: number; height_mm: number }
type Placement = Solution['layer_a'][number]

/** 1-indexed layer numbers (within `[1, visibleLayers]`) whose `layer_sequence` entry is `label`. */
function layerNumbersFor(sequence: Solution['layer_sequence'], visibleLayers: number, label: 'A' | 'B'): number[] {
  const limit = Math.min(visibleLayers, sequence.length)
  const numbers: number[] = []
  for (let i = 0; i < limit; i++) {
    if (sequence[i] === label) numbers.push(i + 1)
  }
  return numbers
}

/**
 * Column-major 4×4 instance matrices (metres) for one layer type, repeated once per
 * entry in `layers` (the 1-indexed layer numbers that use this placement list). three.js
 * axes: X = pallet length (centred), Z = pallet width (centred), Y = up.
 *
 * Every case uses an identity rotation, so the matrix is a pure scale+translate; the
 * column-major entries are written directly into the output buffer (no per-case
 * `Matrix4`/`Vector3`/`Quaternion` allocation — matters at 10,000+ instances, acceptance
 * criterion 6) instead of composing a throwaway `Matrix4` per case.
 */
function buildMatrices(placements: Placement[], layers: number[], pallet: PalletDims, caseHeightMm: number): Float32Array {
  const out = new Float32Array(placements.length * layers.length * 16)
  const hM = caseHeightMm / 1000
  let offset = 0
  for (const layer of layers) {
    const y = (pallet.height_mm + (layer - 0.5) * caseHeightMm) / 1000
    for (const p of placements) {
      const x = (p.x_mm + p.dx_mm / 2 - pallet.length_mm / 2) / 1000
      const z = (p.y_mm + p.dy_mm / 2 - pallet.width_mm / 2) / 1000
      const sx = p.dx_mm / 1000
      const sz = p.dy_mm / 1000
      // Column-major scale+translate, identity rotation (Float32Array entries default to 0):
      //   [ sx 0  0  0 ]
      //   [ 0  hM 0  0 ]
      //   [ 0  0  sz 0 ]
      //   [ x  y  z  1 ]
      out[offset] = sx
      out[offset + 5] = hM
      out[offset + 10] = sz
      out[offset + 12] = x
      out[offset + 13] = y
      out[offset + 14] = z
      out[offset + 15] = 1
      offset += 16
    }
  }
  return out
}

/**
 * Builds the instance-matrix buffers (§8) for the visible layers of a solution, split by
 * layer type (A/B) so each drives its own `InstancedMesh`. `layer_sequence[i]` (0-indexed)
 * decides which placement list layer `i+1` uses; only the first `visibleLayers` entries
 * are included. Units are metres (mm / 1000).
 */
export function toInstances(
  solution: Solution,
  pallet: PalletDims,
  caseHeightMm: number,
  visibleLayers: number,
): { a: Float32Array; b: Float32Array } {
  const aLayers = layerNumbersFor(solution.layer_sequence, visibleLayers, 'A')
  const bLayers = layerNumbersFor(solution.layer_sequence, visibleLayers, 'B')
  return {
    a: buildMatrices(solution.layer_a, aLayers, pallet, caseHeightMm),
    b: buildMatrices(solution.layer_b ?? [], bLayers, pallet, caseHeightMm),
  }
}

/** True when a case's footprint extends beyond `[0,L]×[0,W]` (the overhang tint, §8). */
export function isOverhanging(p: Placement, pallet: PalletDims): boolean {
  return p.x_mm < 0 || p.x_mm + p.dx_mm > pallet.length_mm || p.y_mm < 0 || p.y_mm + p.dy_mm > pallet.width_mm
}

export type ViewBounds = { minX: number; maxX: number; minZ: number; maxZ: number; height: number }

/**
 * Framing bounds (metres, centred the same way as `toInstances`) for the orthographic
 * Top/Front/Side view presets: the union of the pallet footprint (`[0,L]×[0,W]`) and the
 * load footprint, the latter read from every placement's actual `x_mm`/`y_mm`/`dx_mm`/
 * `dy_mm` rather than `load_length_mm`/`load_width_mm` — those give a span, not an offset,
 * so they can't tell a Top view how far an overhanging (possibly negative-coordinate)
 * case sticks out past the pallet edge. `height` is `solution.load_height_mm` (metres).
 */
export function viewBounds(solution: Solution, pallet: PalletDims): ViewBounds {
  let minXmm = 0
  let maxXmm = pallet.length_mm
  let minYmm = 0
  let maxYmm = pallet.width_mm

  for (const p of [...solution.layer_a, ...(solution.layer_b ?? [])]) {
    minXmm = Math.min(minXmm, p.x_mm)
    maxXmm = Math.max(maxXmm, p.x_mm + p.dx_mm)
    minYmm = Math.min(minYmm, p.y_mm)
    maxYmm = Math.max(maxYmm, p.y_mm + p.dy_mm)
  }

  return {
    minX: (minXmm - pallet.length_mm / 2) / 1000,
    maxX: (maxXmm - pallet.length_mm / 2) / 1000,
    minZ: (minYmm - pallet.width_mm / 2) / 1000,
    maxZ: (maxYmm - pallet.width_mm / 2) / 1000,
    height: solution.load_height_mm / 1000,
  }
}
