import type { UnitSystem } from './schema.ts'
import type { MixedLayer } from './mixedSchema.ts'

// --- Sentence builders (task W5, spec §8 "Results", "Build list", §8.1) ----------------------
//
// Every function here is pure string formatting from already-known numbers: the caller (a
// component) decides *which* numbers to show (e.g. which allowed upright gives the SKU's
// vertical dim or footprint) — this file only renders them into the exact verbatim sentences.
//
// §8.1's sentences show rounded whole numbers with a thousands separator (e.g. "1,500 mm",
// "1,219 × 1,016 mm"), unlike `units.ts`'s decimal round-trip formatters (`formatLength`,
// `formatWeight`), so this file has its own small mm/kg → in/lb conversion — duplicated from
// `units.ts`'s private `MM_PER_IN`/`KG_PER_LB` constants (same precedent as `mixedApi.ts`
// duplicating `api.ts`'s helpers rather than exporting them just for this).

const MM_PER_IN = 25.4
const KG_PER_LB = 0.45359237

function intWithCommas(n: number): string {
  return Math.round(n).toLocaleString('en-US')
}

/** A length, rounded to the nearest whole unit with a thousands separator (§8.1 sentences). */
function sentenceLength(mm: number, u: UnitSystem): string {
  return u === 'imperial' ? `${intWithCommas(mm / MM_PER_IN)} in` : `${intWithCommas(mm)} mm`
}

/** A weight, rounded to the nearest whole unit with a thousands separator (§8.1 sentences). */
function sentenceWeight(kg: number, u: UnitSystem): string {
  return u === 'imperial' ? `${intWithCommas(kg / KG_PER_LB)} lb` : `${intWithCommas(kg)} kg`
}

function plural(n: number, singular: string, pluralForm: string = `${singular}s`): string {
  return n === 1 ? singular : pluralForm
}

// --- Empty and separate-strategy states (§8, §8.1) -------------------------------------------

/** §8.1 "Empty order" sentence, verbatim (the Paste/Template buttons are the caller's own). */
export const EMPTY_ORDER_MESSAGE = 'Add SKUs or paste rows from a spreadsheet to build pallets'

/** §8: shown "when strategy = separate and more than one SKU", verbatim. */
export const SEPARATE_STRATEGY_SENTENCE = "Each SKU on its own pallets — mixing didn't save a pallet."

/** R27.2 (controller finding): shown above the summary whenever the displayed result's
 * request no longer matches the current (large) order — not yet built since the last edit,
 * or edited again since the last build — alongside the `is-stale` dimming treatment. */
export const STALE_RESULTS_MESSAGE = 'These results are for the previous order. Press Build pallets to update.'

// --- Summary line (§8) -------------------------------------------------------------------------

// `mixedSchema.ts` doesn't export a standalone `MixedSummary` type (only the inferred
// `MixedPalletResult['summary']` shape), so the fields this builder needs are spelled out here.
export type SummaryLineFields = {
  pallets: number
  builds: number
  cases: number
  lower_bound: { value: number }
  volume_used_frac: number
  mixed_layers: number
}

/**
 * §8's summary line, e.g. "7 pallets (3 builds) · 1,240 cases · at least 5 pallets · 71% of
 * usable volume · 2 mixed layers". The mixed-layers clause is omitted when there are none
 * (every layer is full/partial/top, so "mixed" would be misleading noise).
 */
export function summaryLine(summary: SummaryLineFields, _unit: UnitSystem): string {
  const parts = [
    `${intWithCommas(summary.pallets)} ${plural(summary.pallets, 'pallet')} (${intWithCommas(summary.builds)} ${plural(summary.builds, 'build')})`,
    `${intWithCommas(summary.cases)} ${plural(summary.cases, 'case')}`,
    `at least ${intWithCommas(summary.lower_bound.value)} ${plural(summary.lower_bound.value, 'pallet')}`,
    `${Math.round(summary.volume_used_frac * 100)}% of usable volume`,
  ]
  if (summary.mixed_layers > 0) {
    parts.push(`${intWithCommas(summary.mixed_layers)} ${plural(summary.mixed_layers, 'mixed layer')}`)
  }
  return parts.join(' · ')
}

// --- Order grid totals line (task W3, §8; wording/number-formatting fixed under R27.4) -------

/** A weight for the order totals line: the same 1-dp decimal precision as `units.ts`'s
 * `formatWeight`, but with a thousands separator on the integer part (R27.4: "4,001 cases ·
 * 20,005.0 kg", consistent with the large-order banner's own comma convention) — duplicated
 * conversion logic rather than reformatting `formatWeight`'s string (same precedent as this
 * file's header note: a small local helper beats importing and re-parsing another module's
 * formatted output). */
function commaWeight(kg: number, u: UnitSystem): string {
  const converted = u === 'imperial' ? kg / KG_PER_LB : kg
  const [intPart, decPart] = converted.toFixed(1).split('.')
  return `${Number(intPart).toLocaleString('en-US')}.${decPart} ${u === 'imperial' ? 'lb' : 'kg'}`
}

/**
 * §8's order-grid totals line, e.g. "3 SKUs · 10 cases · 74.0 kg total weight" or, past 1,000,
 * "1 SKU · 4,001 cases · 20,005.0 kg total weight" (R27.4: singular "SKU" at exactly one,
 * thousands separators on every count/weight, matching the R23 large-order banner's own
 * comma convention rather than `units.ts`'s uncomma'd `formatWeight`).
 */
export function orderTotalsLine(skuCount: number, cases: number, totalWeightKg: number, unit: UnitSystem): string {
  return `${intWithCommas(skuCount)} ${plural(skuCount, 'SKU')} · ${intWithCommas(cases)} ${plural(cases, 'case')} · ${commaWeight(totalWeightKg, unit)} total weight`
}

// --- Build list (§8 "Build list") ---------------------------------------------------------------

/** "Build B1 × 12 pallets" (§8: "copies noted"). */
export function buildCopiesNote(buildId: string, copies: number): string {
  return `Build ${buildId} × ${intWithCommas(copies)} ${plural(copies, 'pallet')}`
}

const LAYER_KIND_LABEL: Record<MixedLayer['kind'], string> = {
  full: 'Full',
  partial: 'Partial',
  mixed: 'Mixed',
  top: 'Top only',
}

export type LayerLineEntry = { sku_id: string; count: number }
export type LayerLineDims = { length_mm: number; width_mm: number; height_mm: number }

/** A dims triple for a single-SKU layer line, e.g. "400 × 300 × 250 mm" (rounded, §8). */
function dimsTriple(dims: LayerLineDims, u: UnitSystem): string {
  if (u === 'imperial') {
    return `${intWithCommas(dims.length_mm / MM_PER_IN)} × ${intWithCommas(dims.width_mm / MM_PER_IN)} × ${intWithCommas(dims.height_mm / MM_PER_IN)} in`
  }
  return `${intWithCommas(dims.length_mm)} × ${intWithCommas(dims.width_mm)} × ${intWithCommas(dims.height_mm)} mm`
}

/**
 * One build-list line (§8), e.g. "Layer 1 · Full · 10 × A (400 × 300 × 250 mm)",
 * "Layer 6 · Mixed · 3 × B, 1 × C", "Layer 7 · Top only · 2 × T". `dims` (the single SKU's
 * canonical L × W × H, looked up by the caller) is shown only for `full`/`partial` layers,
 * which the data model guarantees hold exactly one SKU; `entries` is in input order.
 */
export function layerLine(layerIndex: number, kind: MixedLayer['kind'], entries: LayerLineEntry[], unit: UnitSystem, dims?: LayerLineDims): string {
  const header = `Layer ${layerIndex + 1} · ${LAYER_KIND_LABEL[kind]} · `
  const countsText = entries.map((e) => `${intWithCommas(e.count)} × ${e.sku_id}`).join(', ')
  if ((kind === 'full' || kind === 'partial') && dims) {
    return `${header}${countsText} (${dimsTriple(dims, unit)})`
  }
  return `${header}${countsText}`
}

// --- Unplaceable SKU sentences (§8.1) ----------------------------------------------------------

/** §8.1 `TOO_TALL`: "SKU K is 1,500 mm tall in its allowed orientations; the pallet allows
 * 1,374 mm of load." */
export function tooTallSentence(skuId: string, heightMm: number, allowedLoadHeightMm: number, unit: UnitSystem): string {
  return `SKU ${skuId} is ${sentenceLength(heightMm, unit)} tall in its allowed orientations; the pallet allows ${sentenceLength(allowedLoadHeightMm, unit)} of load.`
}

/** A length pair, rounded with a thousands separator and a single trailing unit, e.g.
 * "1,300 × 1,100 mm" (never "1,300 mm × 1,100 mm") — used by `footprintTooLargeSentence`. */
function sentenceLengthPair(aMm: number, bMm: number, u: UnitSystem): string {
  if (u === 'imperial') return `${intWithCommas(aMm / MM_PER_IN)} × ${intWithCommas(bMm / MM_PER_IN)} in`
  return `${intWithCommas(aMm)} × ${intWithCommas(bMm)} mm`
}

/** §8.1 `FOOTPRINT_TOO_LARGE`: "SKU K is 1,300 × 1,100 mm; the pallet deck is 1,219 × 1,016 mm
 * and mixed pallets don't overhang." */
export function footprintTooLargeSentence(
  skuId: string,
  footprintLengthMm: number,
  footprintWidthMm: number,
  deckLengthMm: number,
  deckWidthMm: number,
  unit: UnitSystem,
): string {
  return `SKU ${skuId} is ${sentenceLengthPair(footprintLengthMm, footprintWidthMm, unit)}; the pallet deck is ${sentenceLengthPair(deckLengthMm, deckWidthMm, unit)} and mixed pallets don't overhang.`
}

/** §8.1 `TOO_HEAVY`: "One case of SKU K weighs 1,600 kg; the pallet allows 1,475 kg of load." */
export function tooHeavySentence(skuId: string, caseWeightKg: number, allowedLoadWeightKg: number, unit: UnitSystem): string {
  return `One case of SKU ${skuId} weighs ${sentenceWeight(caseWeightKg, unit)}; the pallet allows ${sentenceWeight(allowedLoadWeightKg, unit)} of load.`
}

/** R11: slice 1's per-layer cap — the sentence always names this constant, never an estimate
 * of the SKU's own per-layer count. */
export const MAX_CASES_PER_LAYER = 1200

/** §8.1 `FOOTPRINT_TOO_FINE` (R11): "SKU K is very small for this pallet (more than 1,200
 * would fit in one layer). Pack it into a larger case first — the Case design tool can size
 * one." — always names `MAX_CASES_PER_LAYER`, never a per-SKU estimate. */
export function footprintTooFineSentence(skuId: string): string {
  return `SKU ${skuId} is very small for this pallet (more than ${intWithCommas(MAX_CASES_PER_LAYER)} would fit in one layer). Pack it into a larger case first — the Case design tool can size one.`
}

/** §8.1: "Each with 'N cases not placed'" — appended after the reason sentence. */
export function casesNotPlacedSuffix(qty: number): string {
  return `${intWithCommas(qty)} ${plural(qty, 'case')} not placed.`
}

/** R11: fallback for an unplaceable entry whose SKU is no longer in the grid — the dims-based
 * reason sentence can't be rebuilt (no SKU dims to look up), so this uses only the result's own
 * `sku_id` and `reason`: "SKU K can't be placed on this pallet (REASON)." */
export function unplaceableFallbackSentence(skuId: string, reason: string): string {
  return `SKU ${skuId} can't be placed on this pallet (${reason}).`
}

// --- Top-only pallets note (§8.1) --------------------------------------------------------------

/** §8.1: "N pallets carry only top-only items (SKUs …). Unmark Top only to let them go lower." */
export function topOnlyPalletsNote(count: number, topOnlySkuIds: string[]): string {
  const verb = count === 1 ? 'carries' : 'carry'
  return `${intWithCommas(count)} ${plural(count, 'pallet')} ${verb} only top-only items (SKUs ${topOnlySkuIds.join(', ')}). Unmark Top only to let them go lower.`
}

// --- Load balance (task W13, spec B8) -----------------------------------------------------

/** B8: wording shown when a build's load centre of gravity exceeds its configured limit
 * (the build table's "Off-centre" column and the PDF's per-build line, B9). */
export const OVER_LIMIT_TEXT = 'over limit'

/** B5: a one-layer pallet over the limit is still built — stacking can't rebalance it. Same
 * wording as the PDF (report_mixed.py, B9). */
export const SINGLE_LAYER_TEXT = "Single layer — can't be rebalanced by stacking"

/** B5/B8: the extra note for an over-limit build ('' when within limit or no limit set). */
export function overLimitNote(cogWithinLimit: boolean | null, layerCount: number): string {
  if (cogWithinLimit !== false) return ''
  return layerCount === 1 ? `${OVER_LIMIT_TEXT}. ${SINGLE_LAYER_TEXT}` : OVER_LIMIT_TEXT
}

/** B8 "Load centre: N mm off centre" — the build-list header line, one per selected build.
 * Rounded to the nearest whole unit with a thousands separator, same convention as this
 * file's other §8/§8.1 sentences (`sentenceLength`). */
export function loadCentreLine(offsetMm: number, unit: UnitSystem): string {
  return `Load centre: ${sentenceLength(offsetMm, unit)} off centre`
}
