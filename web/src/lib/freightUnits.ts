import type { Solution } from './schema.ts'
import type { PalletBuild } from './mixedSchema.ts'
import type { ByCarrier, FreightHandlingUnitIn, OrderParcelPackageIn } from './shippingSchema.ts'

// Freight handling-unit and parcel-package builders (spec §2.3, §1.3, §4.3): pure functions,
// no I/O, mirroring `unitLoad.ts`'s `unitLoadFromSolution` shape but for the shipping-estimate
// wire (`FreightHandlingUnitIn`) rather than the vehicle-load solver's `UnitLoad`.

type PalletFootprint = { length_mm: number; width_mm: number }

/**
 * Pallet tool handling unit (spec §2.3: "`max(pallet.length_mm, load_length_mm)` x
 * `max(pallet.width_mm, load_width_mm)` x `load_height_mm`"). `count` is the user-entered
 * "Pallets to ship" value (default 1), not `solution.cases_per_pallet` — that's a case count,
 * not a pallet count.
 */
export function palletHandlingUnit(
  ref: string,
  solution: Solution,
  pallet: PalletFootprint,
  count: number,
  stackable = false,
): FreightHandlingUnitIn {
  return {
    ref,
    length_mm: Math.max(pallet.length_mm, solution.load_length_mm),
    width_mm: Math.max(pallet.width_mm, solution.load_width_mm),
    height_mm: solution.load_height_mm,
    weight_kg: solution.gross_weight_kg,
    count,
    stackable,
  }
}

export type PlacementLike = { x_mm: number; y_mm: number; dx_mm: number; dy_mm: number }

/** The min-to-max extent of a set of placements (spec §2.3: "the bounding box of every
 * placement in the build"), not just the maximum coordinate from the origin — a build whose
 * placements don't start at (0, 0) still gets its true footprint. `{0, 0}` for no placements
 * (an empty build never widens the deck). */
export function placementsBoundingBox(placements: PlacementLike[]): { length_mm: number; width_mm: number } {
  if (placements.length === 0) return { length_mm: 0, width_mm: 0 }
  const minX = Math.min(...placements.map((p) => p.x_mm))
  const maxX = Math.max(...placements.map((p) => p.x_mm + p.dx_mm))
  const minY = Math.min(...placements.map((p) => p.y_mm))
  const maxY = Math.max(...placements.map((p) => p.y_mm + p.dy_mm))
  return { length_mm: maxX - minX, width_mm: maxY - minY }
}

/**
 * Mixed-pallet handling unit, one per build (spec §2.3: "the deck, or the bounding box of
 * every placement in the build if larger, x `load_height_mm`"). `count` is `build.copies`.
 * The bounding box spans every layer's placements together (a build's footprint doesn't
 * shrink just because an upper layer is narrower).
 */
export function mixedBuildHandlingUnit(build: PalletBuild, pallet: PalletFootprint, stackable = false): FreightHandlingUnitIn {
  const allPlacements = build.layers.flatMap((l) => l.placements)
  const bbox = placementsBoundingBox(allPlacements)
  return {
    ref: build.build_id,
    length_mm: Math.max(pallet.length_mm, bbox.length_mm),
    width_mm: Math.max(pallet.width_mm, bbox.width_mm),
    height_mm: build.load_height_mm,
    weight_kg: build.gross_weight_kg,
    count: build.copies,
    stackable,
  }
}

// --- Parcel-mode packages (spec §1.3 "Parcel mode", §4.3 "parcel_packages") ------------------

type CaseSpecLike = { length_mm: number; width_mm: number; height_mm: number; weight_kg: number }

/** Pallet tool's parcel packages: one distinct case size, shipped `totalCases` times (spec
 * §1.3: "one case size x cases_per_pallet x pallet count"). `units_per_case` is 1 because the
 * freight parcel-mode quote is priced per case, not per product unit inside the case. */
export function palletParcelPackages(caseSpec: CaseSpecLike, totalCases: number): OrderParcelPackageIn[] {
  if (totalCases <= 0) return []
  return [{ ref: 'case', length_mm: caseSpec.length_mm, width_mm: caseSpec.width_mm, height_mm: caseSpec.height_mm, weight_kg: caseSpec.weight_kg, units_per_case: 1, count: totalCases }]
}

type SkuLike = { sku_id: string; length_mm: number; width_mm: number; height_mm: number; weight_kg: number; qty: number }

/** Mixed tool's parcel packages: one per distinct order SKU, `count` = its qty (spec §1.3:
 * "derive cases from the order SKUs"). */
export function mixedParcelPackages(skus: SkuLike[]): OrderParcelPackageIn[] {
  return skus.map((s) => ({ ref: s.sku_id, length_mm: s.length_mm, width_mm: s.width_mm, height_mm: s.height_mm, weight_kg: s.weight_kg, units_per_case: 1, count: s.qty }))
}

export type ParcelAvailability = { available: true } | { available: false; reason: string }

// The §2.2 "Over max" flag codes across all three carriers (FedEx/UPS share "Over max";
// USPS has its own "USPS over max" — see solver/src/palletopt_solver/shipping/parcel.py).
const OVER_MAX_CODES = new Set(['Over max', 'USPS over max'])

/**
 * Parcel mode's availability gate (spec §1.3: "available when the order has <= 200 cases and
 * every case passes the parcel limits"): <= 10 distinct package sizes (the request limit,
 * spec §4.3 R2), <= 200 total cases, and no package flagged "Over max"/"USPS over max" by any
 * carrier in its `/api/shipping/estimate` package estimate. `estimates` is keyed by package
 * `ref`; a package with no estimate yet (still loading) is treated as passing — the caller is
 * expected to gate the whole freight panel on the estimate query's own loading state instead
 * of flashing "not available" while the first estimate is still in flight.
 */
export function parcelAvailability(packages: OrderParcelPackageIn[], estimates: Record<string, ByCarrier> | undefined): ParcelAvailability {
  if (packages.length === 0) return { available: false, reason: 'no cases to quote' }
  if (packages.length > 10) return { available: false, reason: 'more than 10 distinct case sizes' }
  const totalCases = packages.reduce((sum, p) => sum + p.count, 0)
  if (totalCases > 200) return { available: false, reason: 'more than 200 cases' }
  if (estimates) {
    for (const p of packages) {
      const est = estimates[p.ref]
      if (!est) continue
      const flagged = (['fedex', 'ups', 'usps'] as const).some((c) => est[c].flags.some((f) => OVER_MAX_CODES.has(f.code)))
      if (flagged) return { available: false, reason: 'a case exceeds carrier size or weight limits' }
    }
  }
  return { available: true }
}
