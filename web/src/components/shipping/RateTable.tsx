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

/**
 * The rate table for one quoted package (spec §1.2 "Quote this case", §1.4 "Test rates"):
 * carrier, service, price, transit days, rate kind, itemised surcharge notes (§4.2 P-I3) and
 * cost per unit. Rows from a test-environment key carry a TEST badge (with an sr-only text
 * equivalent, spec §7), and the panel shows "Test rates are not real prices" above the table
 * when any row is TEST (spec §1.4).
 */
export function RateTable({ lines, unitsPerCase }: { lines: RateLine[]; unitsPerCase: number }) {
  if (lines.length === 0) return null
  const anyTest = lines.some((l) => l.environment === 'test')

  return (
    <div className="rate-table">
      {anyTest && <p className="rate-table-test-header">Test rates are not real prices</p>}
      <table data-testid="rate-table">
        <thead>
          <tr>
            <th scope="col">Carrier</th>
            <th scope="col">Service</th>
            <th scope="col">Price</th>
            <th scope="col">Transit days</th>
            <th scope="col">Rate kind</th>
            <th scope="col">Notes</th>
            <th scope="col">Cost per unit</th>
          </tr>
        </thead>
        <tbody>
          {lines.map((line, i) => (
            <tr key={`${line.provider}-${line.service_code}-${i}`} data-testid={`rate-line-${i}`}>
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
              <td data-testid={`rate-line-${i}-cost-per-unit`}>{formatCents(costPerUnitCents(line.amount_cents, unitsPerCase))}/unit</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
