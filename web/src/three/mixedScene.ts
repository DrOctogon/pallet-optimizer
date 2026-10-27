import { buildEdgePositions } from './edges.ts'
import type { MixedPlacement, PalletBuild } from '../lib/mixedSchema.ts'

/**
 * Fixed 12-colour categorical palette (§8 "exactly two colours today... no
 * per-arbitrary-category colour precedent exists" — seams §3.5; this is the new precedent
 * for mixed). Picked for mutual contrast under the scene's lights and distinctness from
 * the pallet-tool's cardboard (#c8a876) / overhang (#e0923a) colours and the deck brown
 * (#8a6d3b) so a mixed SKU is never mistaken for the deck or an overhang tint.
 */
export const MIXED_PALETTE: readonly string[] = [
  '#4e79a7',
  '#f28e2b',
  '#59a14f',
  '#e15759',
  '#b07aa1',
  '#76b7b2',
  '#edc948',
  '#ff9da7',
  '#9c755f',
  '#bab0ac',
  '#5f4690',
  '#1d6996',
]

/** Instance cap per build (seams §3.5 risk 1: "nothing today bounds [the] sum" across
 * SKUs). §8: "Instance cap = 50,000 per build (always met: one pallet ≤ 20,000 cases)" —
 * kept as a real safety net, not merely documentation, mirroring
 * `vehicleScene.ts`'s `MAX_VEHICLE_CASE_INSTANCES` (same cap value, same "empty meshes
 * above the cap" fallback shape). */
export const MAX_MIXED_INSTANCES_PER_BUILD = 50000

export type MixedMesh = { skuId: string; colorIndex: number; matrices: Float32Array; count: number }
export type MixedSceneBounds = { minX: number; maxX: number; minZ: number; maxZ: number; height: number }
export type MixedScene = { meshes: MixedMesh[]; edges: Float32Array; bounds: MixedSceneBounds }

/** One visible placement plus the (0-indexed) layer it came from — the layer index isn't
 * carried on `MixedPlacement` itself (§4.2), so this is the single place that pairs them,
 * used both to build `buildMixedScene`'s per-SKU matrices (below) and by `MixedViewer3D`'s
 * hover tooltip (same grouping, so an instance index always resolves to the right placement). */
export type MixedScenePlacement = { placement: MixedPlacement; layerIndex: number }

/**
 * Every placement visible at `visibleLayers` (layer `index < visibleLayers`, §4.2's
 * bottom-up `index`, mirroring `instances.ts`'s 1-indexed layer-count convention), grouped
 * by `sku_id` in layer-then-emission order — the same order `buildMixedScene` turns into
 * one `InstancedMesh`'s matrices per SKU, so `map.get(skuId)![i]` is always instance `i`
 * of that SKU's mesh.
 */
export function visiblePlacementsBySku(build: PalletBuild, visibleLayers: number): Map<string, MixedScenePlacement[]> {
  const map = new Map<string, MixedScenePlacement[]>()
  for (const layer of build.layers) {
    if (layer.index >= visibleLayers) continue
    for (const placement of layer.placements) {
      const list = map.get(placement.sku_id)
      if (list) list.push({ placement, layerIndex: layer.index })
      else map.set(placement.sku_id, [{ placement, layerIndex: layer.index }])
    }
  }
  return map
}

/**
 * Palette index per SKU: position among the BUILD's SKUs (`build.sku_counts`, not just the
 * currently visible ones) in `skuOrder`'s input order, mod `MIXED_PALETTE.length` (§8: "the
 * selected build's SKUs (in input order) take the fixed 12-colour palette in turn"). Keyed
 * off the full build — not `visiblePlacementsBySku`'s filtered map — so a SKU's colour never
 * shifts as the layer slider hides/reveals its layer.
 */
function colorIndexBySku(build: PalletBuild, skuOrder: string[]): Map<string, number> {
  const present = new Set(build.sku_counts.map((c) => c.sku_id))
  const ordered = skuOrder.filter((id) => present.has(id))
  const map = new Map<string, number>()
  ordered.forEach((id, i) => map.set(id, i % MIXED_PALETTE.length))
  return map
}

/**
 * Column-major 4×4 scale+translate instance matrices (metres, identity rotation — same
 * no-allocation-per-case layout as `instances.ts`'s `buildMatrices`), one per placement, in
 * the deck's own corner-origin frame: X = `x_mm` (pallet length), Z = `y_mm` (pallet width),
 * Y = `z_mm` (height above the deck top, §4.2). `MixedViewer3D` translates the whole group to
 * the pallet-centred, deck-topped world frame the rest of the app's viewers use — this
 * function stays frame-agnostic so it needs no pallet dimensions to be pure and testable.
 */
function placementMatrices(placements: MixedPlacement[]): Float32Array {
  const out = new Float32Array(placements.length * 16)
  let offset = 0
  for (const p of placements) {
    out[offset] = p.dx_mm / 1000
    out[offset + 5] = p.dz_mm / 1000
    out[offset + 10] = p.dy_mm / 1000
    out[offset + 12] = (p.x_mm + p.dx_mm / 2) / 1000
    out[offset + 13] = (p.z_mm + p.dz_mm / 2) / 1000
    out[offset + 14] = (p.y_mm + p.dy_mm / 2) / 1000
    out[offset + 15] = 1
    offset += 16
  }
  return out
}

function concatFloat32(arrays: Float32Array[]): Float32Array {
  const total = arrays.reduce((n, a) => n + a.length, 0)
  const out = new Float32Array(total)
  let offset = 0
  for (const a of arrays) {
    out.set(a, offset)
    offset += a.length
  }
  return out
}

/**
 * Framing bounds (metres, same corner-origin frame as `placementMatrices`) over the WHOLE
 * build (every layer, not just the visible ones) so the camera never re-frames as the layer
 * slider moves — mirrors `instances.ts`'s `viewBounds`, which is likewise independent of
 * `visibleLayers`. `height` is `build.load_height_mm` (mm → m); falls back to an all-zero box
 * for a build with no placements (shouldn't occur — every build has ≥1 layer with ≥1
 * placement, §4.2 — but keeps this total instead of producing `Infinity`/`-Infinity`).
 */
function boundsForBuild(build: PalletBuild): MixedSceneBounds {
  let minX = Infinity
  let maxX = -Infinity
  let minZ = Infinity
  let maxZ = -Infinity
  for (const layer of build.layers) {
    for (const p of layer.placements) {
      minX = Math.min(minX, p.x_mm)
      maxX = Math.max(maxX, p.x_mm + p.dx_mm)
      minZ = Math.min(minZ, p.y_mm)
      maxZ = Math.max(maxZ, p.y_mm + p.dy_mm)
    }
  }
  if (!Number.isFinite(minX)) {
    minX = 0
    maxX = 0
    minZ = 0
    maxZ = 0
  }
  return { minX: minX / 1000, maxX: maxX / 1000, minZ: minZ / 1000, maxZ: maxZ / 1000, height: build.load_height_mm / 1000 }
}

/**
 * Builds one `InstancedMesh`'s worth of matrices per SKU present in `build` at `visibleLayers`
 * (seams §3.5: "one `InstancedMesh` per distinct SKU... rather than colour-indexing one shared
 * mesh"), plus a single merged edge-position buffer (`edges.ts`'s `buildEdgePositions`, which
 * is geometry-agnostic over any column-major matrix buffer — no change needed there) and
 * camera-framing bounds. Pure and WebGL-free, per the brief.
 *
 * Above `MAX_MIXED_INSTANCES_PER_BUILD` visible instances, `meshes`/`edges` are empty (mirrors
 * `vehicleScene.ts`'s `casesOnVehicle` cap fallback) — `bounds` still reflects the real build,
 * so a caller could still frame/caption it even though nothing is drawn. In practice the cap is
 * never hit (§8: "always met: one pallet ≤ 20,000 cases").
 */
export function buildMixedScene(build: PalletBuild, skuOrder: string[], visibleLayers: number): MixedScene {
  const bySku = visiblePlacementsBySku(build, visibleLayers)
  const totalCount = [...bySku.values()].reduce((n, entries) => n + entries.length, 0)
  const colorIndex = colorIndexBySku(build, skuOrder)

  const meshes: MixedMesh[] =
    totalCount > MAX_MIXED_INSTANCES_PER_BUILD
      ? []
      : [...bySku.entries()].map(([skuId, entries]) => ({
          skuId,
          colorIndex: colorIndex.get(skuId) ?? 0,
          matrices: placementMatrices(entries.map((e) => e.placement)),
          count: entries.length,
        }))

  const edges = meshes.length === 0 ? new Float32Array(0) : buildEdgePositions(concatFloat32(meshes.map((m) => m.matrices)))

  return { meshes, edges, bounds: boundsForBuild(build) }
}
