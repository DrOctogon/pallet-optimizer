import type { MixedConstraints, MixedPallet, MixedSku, UnplaceableEntry } from '../../lib/mixedSchema.ts'
import type { UnitSystem, Upright } from '../../lib/schema.ts'
import { casesNotPlacedSuffix, footprintTooFineSentence, footprintTooLargeSentence, tooHeavySentence, tooTallSentence } from '../../lib/mixedText.ts'

// --- Numeric derivation from a SKU + pallet + constraints (§8.1: "the web rebuilds the
// sentence from the result's numbers in the current unit system") --------------------------
//
// `detail` on `UnplaceableEntry` is the *metric* sentence for the API/logs only (§4.2), so the
// web independently recomputes the numbers it needs from the order's own SKU/pallet/constraints
// — the same inputs the solver validated against. Every reason only fires when *every* allowed
// upright fails (§4.3/§5.1 step 2, except `TOO_HEAVY` which doesn't depend on upright at all),
// so for display we pick the upright that came *closest* to fitting: the smallest vertical dim
// for `TOO_TALL`, the smallest footprint area for `FOOTPRINT_TOO_LARGE`, the largest per-layer
// count for `FOOTPRINT_TOO_FINE` — each a defensible "best attempt that still failed".

// Mirrors `arrange.py`'s `_FOOTPRINT_FOR_UPRIGHT`/vertical-axis convention (upright H/W/L is
// the SKU's own height_mm/width_mm/length_mm standing vertical; the other two form the
// footprint, in that order): H -> (L, W) footprint, H vertical; W -> (L, H) footprint, W
// vertical; L -> (W, H) footprint, L vertical.
function verticalMm(s: MixedSku, upright: Upright): number {
  if (upright === 'H') return s.height_mm
  if (upright === 'W') return s.width_mm
  return s.length_mm
}

function footprintMm(s: MixedSku, upright: Upright): [number, number] {
  if (upright === 'H') return [s.length_mm, s.width_mm]
  if (upright === 'W') return [s.length_mm, s.height_mm]
  return [s.width_mm, s.height_mm]
}

/** The best (smallest) vertical dim the SKU could stand at, among its allowed uprights. */
function bestVerticalMm(s: MixedSku): number {
  return Math.min(...s.allowed_upright.map((u) => verticalMm(s, u)))
}

/** The best (smallest-area) footprint among the SKU's allowed uprights. */
function bestFootprintMm(s: MixedSku): [number, number] {
  let best: [number, number] | null = null
  for (const u of s.allowed_upright) {
    const fp = footprintMm(s, u)
    if (!best || fp[0] * fp[1] < best[0] * best[1]) best = fp
  }
  return best!
}

/** Cases that fit in one layer for a given footprint on a given deck, trying both in-plane
 * rotations of the footprint (§4.3: placers may turn a case 90° in-plane) and taking the max. */
function perLayerCount(deckLengthMm: number, deckWidthMm: number, footprintLengthMm: number, footprintWidthMm: number): number {
  const straight = Math.floor(deckLengthMm / footprintLengthMm) * Math.floor(deckWidthMm / footprintWidthMm)
  const rotated = Math.floor(deckLengthMm / footprintWidthMm) * Math.floor(deckWidthMm / footprintLengthMm)
  return Math.max(straight, rotated)
}

/** The best (largest) per-layer count among the SKU's allowed uprights' footprints. */
function bestPerLayerCount(s: MixedSku, deckLengthMm: number, deckWidthMm: number): number {
  return Math.max(...s.allowed_upright.map((u) => {
    const [fl, fw] = footprintMm(s, u)
    return perLayerCount(deckLengthMm, deckWidthMm, fl, fw)
  }))
}

function reasonSentence(entry: UnplaceableEntry, s: MixedSku, pallet: MixedPallet, constraints: MixedConstraints, unit: UnitSystem): string {
  switch (entry.reason) {
    case 'TOO_TALL': {
      const allowedLoadHeightMm = constraints.max_load_height_mm - pallet.height_mm
      return tooTallSentence(entry.sku_id, bestVerticalMm(s), allowedLoadHeightMm, unit)
    }
    case 'FOOTPRINT_TOO_LARGE': {
      const [footLen, footWid] = bestFootprintMm(s)
      return footprintTooLargeSentence(entry.sku_id, footLen, footWid, pallet.length_mm, pallet.width_mm, unit)
    }
    case 'TOO_HEAVY': {
      const allowedLoadWeightKg = constraints.max_gross_weight_kg - pallet.weight_kg
      return tooHeavySentence(entry.sku_id, s.weight_kg, allowedLoadWeightKg, unit)
    }
    case 'FOOTPRINT_TOO_FINE': {
      return footprintTooFineSentence(entry.sku_id, bestPerLayerCount(s, pallet.length_mm, pallet.width_mm))
    }
  }
}

export type UnplaceableBannerProps = {
  unplaceable: UnplaceableEntry[]
  /** The current order's SKUs (for dims/weight/allowed_upright lookup by id); an entry whose
   * SKU isn't found (e.g. the order changed since the last solve) is skipped rather than
   * crashing — a stale banner is tolerable, a crash isn't. */
  skus: MixedSku[]
  pallet: MixedPallet
  constraints: MixedConstraints
  unitSystem: UnitSystem
}

/**
 * The unplaceable-SKU banner (task W5, spec §8.1, criterion 12: "a dropped SKU must be
 * loud"): one item per unplaceable entry, in the result's own (input) order, each the exact
 * §8.1 reason sentence rebuilt from the order's numbers in the current unit system, plus the
 * "N cases not placed" count.
 */
export function UnplaceableBanner({ unplaceable, skus, pallet, constraints, unitSystem }: UnplaceableBannerProps) {
  if (unplaceable.length === 0) return null

  const skuById = new Map(skus.map((s) => [s.sku_id, s]))

  return (
    <div className="unplaceable-banner" role="alert" data-testid="unplaceable-banner">
      <ul role="list">
        {unplaceable.map((entry) => {
          const s = skuById.get(entry.sku_id)
          if (!s) return null
          return (
            <li key={entry.sku_id} role="listitem">
              {reasonSentence(entry, s, pallet, constraints, unitSystem)} {casesNotPlacedSuffix(entry.qty)}
            </li>
          )
        })}
      </ul>
    </div>
  )
}
