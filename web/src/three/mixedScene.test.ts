import { describe, expect, it } from 'vitest'
import { buildMixedScene, MAX_MIXED_INSTANCES_PER_BUILD, visiblePlacementsBySku } from './mixedScene.ts'
import { MIXED_FIXTURE_REQUEST, MIXED_FIXTURE_RESULT } from '../test/mixedFixtures.ts'
import type { MixedPlacement, PalletBuild } from '../lib/mixedSchema.ts'

const build = MIXED_FIXTURE_RESULT.builds[0]!
const skuOrder = MIXED_FIXTURE_REQUEST.skus.map((s) => s.sku_id) // ['X', 'Y', 'T']

function meshFor(meshes: ReturnType<typeof buildMixedScene>['meshes'], skuId: string) {
  return meshes.find((m) => m.skuId === skuId)!
}

describe('buildMixedScene — W1 fixture (criterion 11: X×4, Y×4 mixed layer, T×2 top layer)', () => {
  it('builds one mesh per SKU with the right counts, dims and z when every layer is visible', () => {
    const scene = buildMixedScene(build, skuOrder, 2)
    expect(scene.meshes).toHaveLength(3)

    const x = meshFor(scene.meshes, 'X')
    expect(x.count).toBe(4)
    expect(x.colorIndex).toBe(0) // skuOrder[0]
    // scale: dx/dy/dz on the matrix diagonal (indices 0, 10, 5 — X length, Z width, Y height)
    expect(x.matrices[0]).toBeCloseTo(0.4, 6)
    expect(x.matrices[10]).toBeCloseTo(0.3, 6)
    expect(x.matrices[5]).toBeCloseTo(0.25, 6)
    // layer 0 is on the deck (z_mm=0, dz_mm=250): translation y = (0 + 250/2) / 1000
    expect(x.matrices[13]).toBeCloseTo(0.125, 6)

    const y = meshFor(scene.meshes, 'Y')
    expect(y.count).toBe(4)
    expect(y.colorIndex).toBe(1)

    const t = meshFor(scene.meshes, 'T')
    expect(t.count).toBe(2)
    expect(t.colorIndex).toBe(2)
    expect(t.matrices[0]).toBeCloseTo(0.3, 6) // T's dx_mm = 300
    expect(t.matrices[10]).toBeCloseTo(0.2, 6) // T's dy_mm = 200
    expect(t.matrices[5]).toBeCloseTo(0.15, 6) // T's dz_mm = 150
    // layer 1 (z_mm=250, dz_mm=150): translation y = (250 + 150/2) / 1000
    expect(t.matrices[13]).toBeCloseTo(0.325, 6)

    expect(scene.bounds.height).toBeCloseTo(build.load_height_mm / 1000, 6) // 0.4
    expect(scene.edges.length).toBeGreaterThan(0)
  })

  it('slices by visibleLayers (layer 1, the top-only layer, drops out) without shifting colours', () => {
    const scene = buildMixedScene(build, skuOrder, 1)
    expect(scene.meshes.map((m) => m.skuId).sort()).toEqual(['X', 'Y'])
    expect(meshFor(scene.meshes, 'X').colorIndex).toBe(0)
    expect(meshFor(scene.meshes, 'Y').colorIndex).toBe(1)
    expect(scene.meshes.reduce((n, m) => n + m.count, 0)).toBe(8)
  })

  it('shows no cases below layer 1 (visibleLayers=0)', () => {
    const scene = buildMixedScene(build, skuOrder, 0)
    expect(scene.meshes).toHaveLength(0)
    expect(scene.edges).toHaveLength(0)
  })
})

/** A 13-SKU synthetic build (A0..A12), one case each, all in a single mixed layer — exact
 * placement geometry is irrelevant to this test (no legality is checked by this pure
 * function), only that colour indices wrap after the 12-colour palette. */
function build13Skus(): PalletBuild {
  const skuIds = Array.from({ length: 13 }, (_, i) => `A${i}`)
  const placements: MixedPlacement[] = skuIds.map((sku_id, i) => ({
    sku_id,
    x_mm: i * 10,
    y_mm: 0,
    z_mm: 0,
    dx_mm: 10,
    dy_mm: 10,
    dz_mm: 10,
    upright: 'H',
    build_order: i + 1,
  }))
  return {
    build_id: 'B1',
    copies: 1,
    load_height_mm: 10,
    gross_weight_kg: 13,
    sku_counts: skuIds.map((sku_id) => ({ sku_id, cases: 1 })),
    layers: [{ index: 0, kind: 'mixed', z_mm: 0, height_mm: 10, weight_kg: 13, placements }],
    // B6 (task W13): neutral values — this test is about colour-index wraparound, not balance.
    cog_offset_mm: 0,
    cog_within_limit: null,
  }
}

describe('buildMixedScene — colour palette wraparound (>12 distinct SKUs in one build)', () => {
  it('gives the 1st and 13th SKU (input order) colour index 0, each other SKU its own index', () => {
    const b = build13Skus()
    const order = b.sku_counts.map((c) => c.sku_id) // A0..A12, same as input order
    const scene = buildMixedScene(b, order, 1)
    expect(scene.meshes).toHaveLength(13)
    expect(meshFor(scene.meshes, 'A0').colorIndex).toBe(0)
    expect(meshFor(scene.meshes, 'A1').colorIndex).toBe(1)
    expect(meshFor(scene.meshes, 'A11').colorIndex).toBe(11)
    expect(meshFor(scene.meshes, 'A12').colorIndex).toBe(0) // wraps: 12 % 12 === 0
    const zeroIndexed = scene.meshes.filter((m) => m.colorIndex === 0)
    expect(zeroIndexed.map((m) => m.skuId).sort()).toEqual(['A0', 'A12'])
  })
})

describe('buildMixedScene — instance cap', () => {
  it('returns empty meshes/edges above MAX_MIXED_INSTANCES_PER_BUILD visible instances', () => {
    const placement: MixedPlacement = { sku_id: 'X', x_mm: 0, y_mm: 0, z_mm: 0, dx_mm: 10, dy_mm: 10, dz_mm: 10, upright: 'H', build_order: 1 }
    const overCap: PalletBuild = {
      build_id: 'B1',
      copies: 1,
      load_height_mm: 10,
      gross_weight_kg: 1,
      sku_counts: [{ sku_id: 'X', cases: MAX_MIXED_INSTANCES_PER_BUILD + 1 }],
      layers: [{ index: 0, kind: 'full', z_mm: 0, height_mm: 10, weight_kg: 1, placements: Array(MAX_MIXED_INSTANCES_PER_BUILD + 1).fill(placement) }],
      cog_offset_mm: 0,
      cog_within_limit: null,
    }
    const scene = buildMixedScene(overCap, ['X'], 1)
    expect(scene.meshes).toHaveLength(0)
    expect(scene.edges).toHaveLength(0)
    expect(scene.bounds.height).toBeCloseTo(0.01, 6) // bounds stay real even when nothing is drawn
  })

  it('still renders at exactly the cap', () => {
    const placement: MixedPlacement = { sku_id: 'X', x_mm: 0, y_mm: 0, z_mm: 0, dx_mm: 10, dy_mm: 10, dz_mm: 10, upright: 'H', build_order: 1 }
    const atCap: PalletBuild = {
      build_id: 'B1',
      copies: 1,
      load_height_mm: 10,
      gross_weight_kg: 1,
      sku_counts: [{ sku_id: 'X', cases: MAX_MIXED_INSTANCES_PER_BUILD }],
      layers: [{ index: 0, kind: 'full', z_mm: 0, height_mm: 10, weight_kg: 1, placements: Array(MAX_MIXED_INSTANCES_PER_BUILD).fill(placement) }],
      cog_offset_mm: 0,
      cog_within_limit: null,
    }
    const scene = buildMixedScene(atCap, ['X'], 1)
    expect(scene.meshes).toHaveLength(1)
    expect(scene.meshes[0]!.count).toBe(MAX_MIXED_INSTANCES_PER_BUILD)
  })
})

describe('visiblePlacementsBySku', () => {
  it('pairs each placement with its own layer index, in layer-then-emission order', () => {
    const map = visiblePlacementsBySku(build, 2)
    expect(map.get('X')!.map((e) => e.layerIndex)).toEqual([0, 0, 0, 0])
    expect(map.get('T')!.map((e) => e.layerIndex)).toEqual([1, 1])
  })

  it('excludes layers at or above visibleLayers', () => {
    const map = visiblePlacementsBySku(build, 1)
    expect(map.has('T')).toBe(false)
  })
})
