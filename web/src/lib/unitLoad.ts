import type { Solution } from './schema.ts'
import type { UnitLoad } from './vehicleSchema.ts'

/** The footprint fields of a pallet (slice 1's `Pallet`/`PalletLike`) that bound a unit load (§6.1). */
type PalletFootprint = { length_mm: number; width_mm: number }

/**
 * Builds a vehicle-load `UnitLoad` from a slice 1 `Solution` (§6.1 "Unit-load footprint"):
 * the footprint is the pallet's own size, widened to the load's if the load overhangs it.
 */
export function unitLoadFromSolution(key: string, solution: Solution, pallet: PalletFootprint, units: number): UnitLoad {
  return {
    key,
    length_mm: Math.max(pallet.length_mm, solution.load_length_mm),
    width_mm: Math.max(pallet.width_mm, solution.load_width_mm),
    height_mm: solution.load_height_mm,
    gross_weight_kg: solution.gross_weight_kg,
    units,
  }
}
