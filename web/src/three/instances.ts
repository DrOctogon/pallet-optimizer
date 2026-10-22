import { Matrix4, Quaternion, Vector3 } from 'three'
import type { Solution } from '../lib/schema.ts'

export type PalletDims = { length_mm: number; width_mm: number; height_mm: number }
type Placement = Solution['layer_a'][number]

const IDENTITY_ROTATION = new Quaternion()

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
 */
function buildMatrices(placements: Placement[], layers: number[], pallet: PalletDims, caseHeightMm: number): Float32Array {
  const out = new Float32Array(placements.length * layers.length * 16)
  let offset = 0
  for (const layer of layers) {
    const y = (pallet.height_mm + (layer - 0.5) * caseHeightMm) / 1000
    for (const p of placements) {
      const x = (p.x_mm + p.dx_mm / 2 - pallet.length_mm / 2) / 1000
      const z = (p.y_mm + p.dy_mm / 2 - pallet.width_mm / 2) / 1000
      const scale = new Vector3(p.dx_mm / 1000, caseHeightMm / 1000, p.dy_mm / 1000)
      const matrix = new Matrix4().compose(new Vector3(x, y, z), IDENTITY_ROTATION, scale)
      out.set(matrix.toArray(), offset)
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
