import type { UnitSystem } from './schema.ts'
import type { MixedPalletInputs } from './mixedSchema.ts'
import { FALLBACK_PALLETS } from './defaults.ts'

/** Controller ruling R23 (criterion 8 fallback, S6-perf concern): the worst legal request is
 * over the spec's 3s end-to-end auto-run budget, so orders above this many total cases don't
 * auto-run on edits — the results area shows a "Build pallets" button instead (`MixedSummary`,
 * `useMixedPallet.ts`). Orders at or below this threshold keep auto-run unchanged. */
export const MIXED_AUTORUN_MAX_CASES = 4000

/** New-order defaults for the Mixed pallet tool (plan "W1" brief): the three criterion 11 SKUs
 * (X, Y mixing to save a pallet, plus top-only T), the GMA/EUR-1 pallet (unit-dependent, mirrors
 * `caseDefaults.ts`'s `newCaseDesignInputs`) and the 1524 mm / 1500 kg / 0.75 starter limits. */
export function newMixedPalletInputs(unit: UnitSystem): MixedPalletInputs {
  const pallet = unit === 'imperial' ? FALLBACK_PALLETS[0]! : FALLBACK_PALLETS[1]!
  return {
    schema_version: 4,
    mode: 'mixed_pallet',
    skus: [
      {
        sku_id: 'X',
        name: null,
        length_mm: 400,
        width_mm: 300,
        height_mm: 250,
        weight_kg: 10,
        qty: 4,
        allowed_upright: ['H'],
        max_load_on_top_kg: null,
        top_only: false,
      },
      {
        sku_id: 'Y',
        name: null,
        length_mm: 400,
        width_mm: 300,
        height_mm: 250,
        weight_kg: 8,
        qty: 4,
        allowed_upright: ['H'],
        max_load_on_top_kg: null,
        top_only: false,
      },
      {
        sku_id: 'T',
        name: null,
        length_mm: 300,
        width_mm: 200,
        height_mm: 150,
        weight_kg: 1,
        qty: 2,
        allowed_upright: ['H'],
        max_load_on_top_kg: null,
        top_only: true,
      },
    ],
    pallet: { name: pallet.name, length_mm: pallet.length_mm, width_mm: pallet.width_mm, height_mm: pallet.height_mm, weight_kg: pallet.weight_kg },
    constraints: { max_load_height_mm: 1524, max_gross_weight_kg: 1500, min_support_frac: 0.75, max_cog_offset_mm: null },
  }
}
