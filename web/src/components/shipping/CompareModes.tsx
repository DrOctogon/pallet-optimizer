import type { CompareEntry } from '../../lib/shippingSchema.ts'
import { formatCents } from './QuoteHistory.tsx'

const MODE_LABEL: Record<CompareEntry['mode'], string> = { ltl: 'LTL', ftl: 'FTL', parcel: 'Parcel' }

// R30d: a display label for the raw wire `provider` id (e.g. "fake", "fedex") — shown
// once alongside `service_name` instead of the raw lowercase id next to a Title-Case
// service name (e.g. the fixed bug: "fake Fake LTL"). Known providers get their short
// carrier code in caps; an unrecognized future provider id falls back to its own
// uppercased form rather than ever surfacing the raw lowercase id verbatim.
const PROVIDER_LABEL: Record<string, string> = {
  easypost: 'EASYPOST',
  usps: 'USPS',
  fedex: 'FEDEX',
  loadsmart: 'LOADSMART',
  fake: 'FAKE',
}

function providerLabel(provider: string): string {
  return PROVIDER_LABEL[provider] ?? provider.toUpperCase()
}

/** The cheapest-comparison key (spec §1.3: "the cheapest highlighted"): cost per unit when
 * every mode shares a common `totalUnits` basis, falling back to the raw total otherwise (a
 * `cost_per_unit_cents` of `null` happens when the caller has no `total_units` to divide by,
 * spec §4.3). */
function compareKey(entry: CompareEntry): number {
  return entry.cost_per_unit_cents ?? entry.total_cents
}

function chipLabel(entry: CompareEntry, totalUnits: number | null | undefined): string {
  if (entry.mode === 'parcel' && entry.basis === 'scaled_estimate') {
    const perUnit = entry.cost_per_unit_cents ?? entry.total_cents
    const n = totalUnits ?? '?'
    return `Parcel — ${formatCents(perUnit)}/unit (estimate, ${n} × single-case rate)`
  }
  const perUnitText = entry.cost_per_unit_cents !== null ? ` (${formatCents(entry.cost_per_unit_cents)}/unit)` : ''
  return `${MODE_LABEL[entry.mode]} — ${formatCents(entry.total_cents)}${perUnitText} · ${providerLabel(entry.provider)} ${entry.service_name}`
}

export type CompareModesProps = {
  /** `QuoteFreightResult.compare` (spec §4.3): one entry per mode with at least one line. */
  entries: CompareEntry[]
  /** The shipment's total units (cases/pallets) — only used to render the parcel chip's "N x
   * single-case rate" count; `null`/`undefined` renders "?" rather than guessing. */
  totalUnits?: number | null
}

/**
 * The freight quote's "Compare modes" strip (spec §1.3): one chip per mode (parcel/LTL/FTL)
 * with its total and cost per unit, the cheapest highlighted (spec P-M1-style emphasis,
 * reusing the same "cheapest" convention as the case designer's top-5 badge).
 */
export function CompareModes({ entries, totalUnits }: CompareModesProps) {
  if (entries.length === 0) return null
  const cheapest = entries.reduce((best, e) => (compareKey(e) < compareKey(best) ? e : best), entries[0]!)

  return (
    <div className="compare-modes" data-testid="compare-modes">
      {entries.map((entry) => (
        <span
          key={entry.mode}
          data-testid={`compare-chip-${entry.mode}`}
          className={entry === cheapest ? 'compare-chip compare-chip-cheapest' : 'compare-chip'}
        >
          {chipLabel(entry, totalUnits)}
          {entry === cheapest && <span className="visually-hidden"> (cheapest)</span>}
        </span>
      ))}
    </div>
  )
}
