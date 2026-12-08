import type { RateLine } from '../../lib/shippingSchema.ts'
import { formatCents } from './QuoteHistory.tsx'

/** Cost per unit (spec C8, §4.3): ⌈amount_cents / units⌉, done with integer arithmetic
 * only (no float division before the ceiling) — `Math.ceil(a / b)` on two integers is safe
 * in JS doubles for the amounts this app deals with, but the ceiling-division identity
 * `floor((a + b - 1) / b)` avoids floating point division entirely, matching C8's "never a
 * float for money" spirit for every step, not just the final cents-to-dollars render. */
export function costPerUnitCents(amountCents: number, unitsPerCase: number): number {
  return Math.floor((amountCents + unitsPerCase - 1) / unitsPerCase)
}

export type RateTableProps = {
  lines: RateLine[]
  unitsPerCase: number
  /** Phase 6 freight reuse (spec §1.3: "LTL table ... quote number, expiry"; "Truckload
   * table ... quote id, expiry"): adds "Quote #" and "Expires" columns when true. Defaults
   * to false so the case designer's existing parcel usage (and its tests) is unchanged. */
  showQuoteMeta?: boolean
  /** R30a: per-package cost-per-unit divisor, keyed by `RateLine.package_ref` — needed for
   * the freight Parcel table reuse, where each line's `amount_cents` is already the SCALED
   * total for one whole SKU (single-case rate x that SKU's `count`, `quotes/engine.py`),
   * not a single-unit rate. Without this, `unitsPerCase` (a flat divisor meant for a single
   * package/case) divides the whole-SKU total by 1 and shows the entire SKU's cost as its
   * "cost per unit". When supplied, a line whose own `package_ref` has an entry here divides
   * by `count x units_per_case` instead of the flat `unitsPerCase`, and a "Case" column
   * shows the ref so a multi-SKU table's rows stay identifiable. */
  unitsPerCaseByRef?: Record<string, number>
  /** Freight reuse (R30c): rendered as the table's own `<caption>` instead of a sibling
   * paragraph above it — a screen reader associates a caption with its table, so this is
   * the accessible place for "N x single-parcel rate (estimate)", not a standalone `<p>`
   * that duplicates the Compare-modes parcel chip's own count text. */
  caption?: string
}

/**
 * The rate table for one quoted package (spec §1.2 "Quote this case", §1.4 "Test rates"):
 * carrier, service, price, transit days, rate kind, itemised surcharge notes (§4.2 P-I3) and
 * cost per unit. Rows from a test-environment key carry a TEST badge (with an sr-only text
 * equivalent, spec §7), and the panel shows "Test rates are not real prices" above the table
 * when any row is TEST (spec §1.4). `showQuoteMeta` (spec §1.3) adds quote number/expiry
 * columns for the freight LTL/truckload reuse, reading `null` as "—" (no quote issued/no
 * expiry given).
 */
export function RateTable({ lines, unitsPerCase, showQuoteMeta = false, unitsPerCaseByRef, caption }: RateTableProps) {
  if (lines.length === 0) return null
  const anyTest = lines.some((l) => l.environment === 'test')
  const showCaseColumn = unitsPerCaseByRef !== undefined

  function divisorFor(line: RateLine): number {
    if (unitsPerCaseByRef && line.package_ref && unitsPerCaseByRef[line.package_ref] !== undefined) {
      return unitsPerCaseByRef[line.package_ref]!
    }
    return unitsPerCase
  }

  return (
    <div className="rate-table">
      {anyTest && <p className="rate-table-test-header">Test rates are not real prices</p>}
      <table data-testid="rate-table">
        {caption && <caption>{caption}</caption>}
        <thead>
          <tr>
            {showCaseColumn && <th scope="col">Case</th>}
            <th scope="col">Carrier</th>
            <th scope="col">Service</th>
            <th scope="col">Price</th>
            <th scope="col">Transit days</th>
            <th scope="col">Rate kind</th>
            <th scope="col">Notes</th>
            <th scope="col">Cost per unit</th>
            {showQuoteMeta && <th scope="col">Quote #</th>}
            {showQuoteMeta && <th scope="col">Expires</th>}
          </tr>
        </thead>
        <tbody>
          {lines.map((line, i) => (
            <tr key={`${line.provider}-${line.service_code}-${i}`} data-testid={`rate-line-${i}`}>
              {showCaseColumn && <td data-testid={`rate-line-${i}-case`}>{line.package_ref ?? '—'}</td>}
              <td>{line.carrier}</td>
              <td>{line.service_name}</td>
              <td>
                {formatCents(line.amount_cents)}
                {line.environment === 'test' && (
                  <span className="test-badge">
                    TEST<span className="visually-hidden"> rate (not a real price)</span>
                  </span>
                )}
              </td>
              <td>{line.transit_days ?? '—'}</td>
              <td>{line.rate_kind}</td>
              <td>{line.notes.length > 0 ? line.notes.join('; ') : '—'}</td>
              <td data-testid={`rate-line-${i}-cost-per-unit`}>{formatCents(costPerUnitCents(line.amount_cents, divisorFor(line)))}/unit</td>
              {showQuoteMeta && <td data-testid={`rate-line-${i}-quote-id`}>{line.quote_id ?? '—'}</td>}
              {showQuoteMeta && <td data-testid={`rate-line-${i}-expires-at`}>{line.expires_at ?? '—'}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
