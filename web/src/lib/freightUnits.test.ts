import { describe, expect, it } from 'vitest'
import {
  palletHandlingUnit,
  mixedBuildHandlingUnit,
  placementsBoundingBox,
  palletParcelPackages,
  mixedParcelPackages,
  parcelAvailability,
} from './freightUnits.ts'
import type { Solution } from './schema.ts'
import type { PalletBuild } from './mixedSchema.ts'
import type { ByCarrier } from './shippingSchema.ts'
import MIXED_FIXTURE_RESULT from '../../../docs/contract/mixed-pallet-result.v4.example.json'
import { E1_ESTIMATE, E6_ESTIMATE } from '../test/shippingFixtures.ts'

const PALLET = { length_mm: 1219.2, width_mm: 1016 }

function makeSolution(overrides?: Partial<Solution>): Solution {
  return {
    solution_key: 's1',
    upright: 'H',
    family: 'column',
    stack_mode: 'column',
    interlock_transform: null,
    cases_per_layer: 10,
    layers: 5,
    cases_per_pallet: 50,
    load_length_mm: 1219.2,
    load_width_mm: 1016,
    load_height_mm: 1500,
    gross_weight_kg: 600,
    // Extra fields some Solution variants carry; cast through unknown if the real
    // type requires more — kept minimal to the fields freightUnits.ts actually reads.
    ...(overrides as object),
  } as Solution
}

describe('palletHandlingUnit (spec §2.3: max(deck, load) x load height)', () => {
  it('widens to the load footprint when the load overhangs the deck', () => {
    const solution = makeSolution({ load_length_mm: 1300, load_width_mm: 900, load_height_mm: 1500, gross_weight_kg: 600 })
    const hu = palletHandlingUnit('s1', solution, { length_mm: 1219.2, width_mm: 1016 }, 8)
    expect(hu).toEqual({ ref: 's1', length_mm: 1300, width_mm: 1016, height_mm: 1500, weight_kg: 600, count: 8, stackable: false })
  })

  it('uses the pallet deck when the load is smaller than the deck on both sides', () => {
    const solution = makeSolution({ load_length_mm: 1000, load_width_mm: 900, load_height_mm: 1500, gross_weight_kg: 600 })
    const hu = palletHandlingUnit('s1', solution, PALLET, 1)
    expect(hu.length_mm).toBe(1219.2)
    expect(hu.width_mm).toBe(1016)
  })

  it('passes the stackable flag through, default off', () => {
    const solution = makeSolution()
    expect(palletHandlingUnit('s1', solution, PALLET, 3).stackable).toBe(false)
    expect(palletHandlingUnit('s1', solution, PALLET, 3, true).stackable).toBe(true)
  })
})

describe('placementsBoundingBox', () => {
  it('returns zero for no placements', () => {
    expect(placementsBoundingBox([])).toEqual({ length_mm: 0, width_mm: 0 })
  })

  it('spans the min-to-max extent, not just the max coordinate from the origin', () => {
    const placements = [
      { x_mm: 100, y_mm: 50, dx_mm: 200, dy_mm: 100 }, // spans x 100..300, y 50..150
      { x_mm: 350, y_mm: 80, dx_mm: 100, dy_mm: 60 }, // spans x 350..450, y 80..140
    ]
    expect(placementsBoundingBox(placements)).toEqual({ length_mm: 350, width_mm: 100 }) // x 100..450=350; y 50..150=100
  })
})

describe('mixedBuildHandlingUnit — F1 worked example (spec §2.3)', () => {
  it('build B1 of the v4 contract example gives 1219.2 x 1016 x 550 mm, 99 kg (48x40x22 in, 218.258 lb)', () => {
    const build = MIXED_FIXTURE_RESULT.builds[0] as unknown as PalletBuild
    const hu = mixedBuildHandlingUnit(build, { length_mm: 1219.2, width_mm: 1016 })
    expect(hu).toEqual({ ref: 'B1', length_mm: 1219.2, width_mm: 1016, height_mm: 550, weight_kg: 99, count: 1, stackable: false })
  })

  it('widens to the placement bounding box when it exceeds the deck', () => {
    const build: PalletBuild = {
      build_id: 'B2',
      copies: 3,
      load_height_mm: 400,
      gross_weight_kg: 120,
      sku_counts: [],
      layers: [
        {
          index: 0,
          kind: 'full',
          z_mm: 0,
          height_mm: 400,
          weight_kg: 120,
          placements: [{ sku_id: 'X', x_mm: 0, y_mm: 0, z_mm: 0, dx_mm: 1300, dy_mm: 900, dz_mm: 400, upright: 'H', build_order: 1 }],
        },
      ],
      cog_offset_mm: 0,
      cog_within_limit: null,
    }
    const hu = mixedBuildHandlingUnit(build, { length_mm: 1219.2, width_mm: 1016 })
    expect(hu.length_mm).toBe(1300) // overhangs the 1219.2 deck
    expect(hu.width_mm).toBe(1016) // 900 is under the 1016 deck, stays at deck
    expect(hu.count).toBe(3) // copies
  })
})

describe('palletParcelPackages', () => {
  it('builds one package: the case, count = cases_per_pallet x pallet count', () => {
    const pkgs = palletParcelPackages({ length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 12 }, 50 * 8)
    expect(pkgs).toEqual([{ ref: 'case', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 12, units_per_case: 1, count: 400 }])
  })

  it('is empty when there are no cases', () => {
    expect(palletParcelPackages({ length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 12 }, 0)).toEqual([])
  })
})

describe('mixedParcelPackages', () => {
  it('builds one package per SKU, ref = sku_id, count = qty', () => {
    const skus = [
      { sku_id: 'X', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 10, qty: 4 },
      { sku_id: 'Y', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 8, qty: 4 },
    ]
    expect(mixedParcelPackages(skus)).toEqual([
      { ref: 'X', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 10, units_per_case: 1, count: 4 },
      { ref: 'Y', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 8, units_per_case: 1, count: 4 },
    ])
  })
})

describe('parcelAvailability', () => {
  const okEstimate = E1_ESTIMATE.packages[0]!.by_carrier // no flags on any carrier
  const overMaxEstimate = E6_ESTIMATE.packages[0]!.by_carrier // UPS Large; not Over max itself — use a synthetic one below

  it('is available for ≤ 10 packages, ≤ 200 total cases, with no Over max flag', () => {
    const pkgs = mixedParcelPackages([{ sku_id: 'X', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 10, qty: 4 }])
    const estimates: Record<string, ByCarrier> = { X: okEstimate }
    expect(parcelAvailability(pkgs, estimates)).toEqual({ available: true })
  })

  it('is unavailable with more than 10 distinct package sizes', () => {
    const pkgs = Array.from({ length: 11 }, (_, i) => ({ ref: `s${i}`, length_mm: 100, width_mm: 100, height_mm: 100, weight_kg: 1, units_per_case: 1, count: 1 }))
    const result = parcelAvailability(pkgs, {})
    expect(result).toEqual({ available: false, reason: 'more than 10 distinct case sizes' })
  })

  it('is unavailable with more than 200 total cases', () => {
    const pkgs = [{ ref: 'a', length_mm: 100, width_mm: 100, height_mm: 100, weight_kg: 1, units_per_case: 1, count: 201 }]
    expect(parcelAvailability(pkgs, {})).toEqual({ available: false, reason: 'more than 200 cases' })
  })

  it('is unavailable when any case is flagged Over max (FedEx/UPS) or USPS over max', () => {
    const flaggedEstimate: ByCarrier = {
      fedex: { ...overMaxEstimate.fedex, flags: [{ code: 'Over max', sub: null, text: 'too big' }] },
      ups: overMaxEstimate.ups,
      usps: overMaxEstimate.usps,
    }
    const pkgs = [{ ref: 'big', length_mm: 3000, width_mm: 100, height_mm: 100, weight_kg: 90, units_per_case: 1, count: 1 }]
    expect(parcelAvailability(pkgs, { big: flaggedEstimate })).toEqual({ available: false, reason: 'a case exceeds carrier size or weight limits' })
  })

  it('is unavailable when there are no cases at all', () => {
    expect(parcelAvailability([], {})).toEqual({ available: false, reason: 'no cases to quote' })
  })
})
