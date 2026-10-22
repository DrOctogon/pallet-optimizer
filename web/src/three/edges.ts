import { useEffect, useMemo } from 'react'
import * as THREE from 'three'

/**
 * The 12 true edges of a unit box (±0.5 on each axis), as a flat position array (24
 * vertices × 3 floats = 72 floats). `THREE.EdgesGeometry` keeps only edges whose two
 * adjoining faces are NOT coplanar (default `thresholdAngle = 1°`) — on a plain
 * `BoxGeometry` that's exactly the 12 cube edges; the diagonal edges introduced by each
 * face's two triangles are coplanar (0°) and are dropped. Built once at module load.
 */
const UNIT_BOX_EDGES_GEOMETRY = new THREE.EdgesGeometry(new THREE.BoxGeometry(1, 1, 1))
export const UNIT_BOX_EDGE_POSITIONS = Float32Array.from(
  UNIT_BOX_EDGES_GEOMETRY.getAttribute('position').array as ArrayLike<number>,
)
export const EDGE_VERTICES_PER_CASE = UNIT_BOX_EDGE_POSITIONS.length / 3 // 24

/**
 * Builds one merged, CPU-transformed position buffer holding every case's true 12 box
 * edges (24 vertices × 3 floats per case) — no diagonals, no per-case `Object3D`. Reuses
 * the same column-major scale+translate instance matrices `toInstances` builds
 * (`instances.ts`'s `buildMatrices`: identity rotation on every case, so the 12 edge
 * vertices only need scale+translate, not a full matrix multiply). Suitable for a single
 * `LineSegments` per layer type (recommended approach (b): fine up to ~50,000 cases /
 * 1.2M vertices).
 */
export function buildEdgePositions(matrices: Float32Array): Float32Array {
  const caseCount = matrices.length / 16
  const out = new Float32Array(caseCount * EDGE_VERTICES_PER_CASE * 3)
  let outOffset = 0
  for (let c = 0; c < caseCount; c++) {
    const m = c * 16
    const sx = matrices[m]
    const sy = matrices[m + 5]
    const sz = matrices[m + 10]
    const tx = matrices[m + 12]
    const ty = matrices[m + 13]
    const tz = matrices[m + 14]
    for (let v = 0; v < EDGE_VERTICES_PER_CASE; v++) {
      const vi = v * 3
      out[outOffset] = UNIT_BOX_EDGE_POSITIONS[vi]! * sx + tx
      out[outOffset + 1] = UNIT_BOX_EDGE_POSITIONS[vi + 1]! * sy + ty
      out[outOffset + 2] = UNIT_BOX_EDGE_POSITIONS[vi + 2]! * sz + tz
      outOffset += 3
    }
  }
  return out
}

/**
 * Builds (and memoizes) a `THREE.BufferGeometry` of every visible case's true box edges
 * from `matrices` (same buffer `LayerMesh` already uses for the case `InstancedMesh`, so
 * hiding layers via the layer slider hides their edges too — both are derived from the
 * same already-filtered matrices). Disposes the previous geometry in the effect cleanup
 * whenever `matrices` changes (new solve / layer-slider move) or the component unmounts,
 * so re-solving never leaks GPU buffers.
 */
export function useEdgeGeometry(matrices: Float32Array): THREE.BufferGeometry {
  const geometry = useMemo(() => {
    const geom = new THREE.BufferGeometry()
    geom.setAttribute('position', new THREE.BufferAttribute(buildEdgePositions(matrices), 3))
    return geom
  }, [matrices])

  useEffect(() => {
    return () => {
      geometry.dispose()
    }
  }, [geometry])

  return geometry
}
