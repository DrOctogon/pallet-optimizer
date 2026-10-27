import type { OrderRow } from '../../state/mixedStore.ts'
import type { UnitSystem } from '../../lib/schema.ts'
import { orderTotalsLine } from '../../lib/mixedText.ts'

/**
 * Order grid totals line (task W3, spec §8 "Totals line: SKUs, cases, total weight"): one
 * row of the grid is one SKU, so SKU count is simply `rows.length`; cases and total weight
 * sum the parsed `qty`/`weight` cells, treating a blank or still-invalid cell as zero rather
 * than `NaN` so a mid-edit row never breaks the line. Pure/presentational — no store access,
 * so it's trivially testable with hand-built rows (mirrors the fixture in `mixedFixtures.ts`).
 *
 * R27.4 (controller finding): the line is built by `mixedText.ts`'s `orderTotalsLine` (not
 * assembled inline here any more) so it gets the same singular/plural "SKU"/"SKUs" and
 * thousands-separator treatment every other mixed-pallet sentence gets, instead of this
 * component's own ad hoc "always plural, never comma'd" string.
 */
export function OrderTotals({ rows, unitSystem }: { rows: OrderRow[]; unitSystem: UnitSystem }) {
  const skus = rows.length
  const cases = rows.reduce((sum, r) => sum + (r.qty.value ?? 0), 0)
  const totalWeightKg = rows.reduce((sum, r) => sum + (r.weight.value ?? 0) * (r.qty.value ?? 0), 0)
  return (
    <p className="order-totals" data-testid="order-totals">
      {orderTotalsLine(skus, cases, totalWeightKg, unitSystem)}
    </p>
  )
}
