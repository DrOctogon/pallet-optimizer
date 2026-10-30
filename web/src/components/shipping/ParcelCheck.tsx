import type { ByCarrier } from '../../lib/shippingSchema.ts'
import { collectFlagSentences } from './ParcelFlags.tsx'

/**
 * Parcel check (spec §1.2 "Shipping panel" / §1.4): the selected candidate's dimensions in
 * inches, actual and billable weight per carrier, USPS DIM shown as "not applied" when the
 * case is at or under 1 ft³ (cube_in3 <= 1728, matching §2.2's `dim_lb` being null exactly
 * when USPS DIM doesn't apply), and every flag explained in a sentence (one per flag
 * instance, via `collectFlagSentences` — not deduped across carriers, since the sentences
 * are meant to be read as a flat explanatory list).
 */
export function ParcelCheck({ estimate }: { estimate: ByCarrier }) {
  const [length, width, height] = estimate.fedex.dims_in
  const uspsDimApplies = estimate.usps.dim_lb !== null
  const sentences = collectFlagSentences(estimate)

  return (
    <div className="parcel-check" data-testid="parcel-check">
      <p className="parcel-check-dims">
        Dimensions: {length} × {width} × {height} in
      </p>
      <p className="parcel-check-actual">Actual weight: {estimate.fedex.actual_lb.toFixed(3)} lb</p>

      <table className="parcel-check-billable">
        <caption>Billable weight by carrier</caption>
        <thead>
          <tr>
            <th scope="col">Carrier</th>
            <th scope="col">Billable weight</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">FedEx</th>
            <td>{estimate.fedex.billable_lb} lb</td>
          </tr>
          <tr>
            <th scope="row">UPS</th>
            <td>{estimate.ups.billable_lb} lb</td>
          </tr>
          <tr>
            <th scope="row">USPS</th>
            <td>{estimate.usps.billable_lb} lb</td>
          </tr>
        </tbody>
      </table>

      <p className="parcel-check-usps-dim" data-testid="usps-dim-note">
        {uspsDimApplies
          ? `USPS DIM weight: ${estimate.usps.dim_lb} lb`
          : 'USPS DIM weight: not applied (cube is 1 ft³ or less)'}
      </p>

      {sentences.length > 0 ? (
        <ul className="parcel-check-flags" data-testid="parcel-check-flag-sentences">
          {sentences.map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ul>
      ) : (
        <p className="parcel-check-no-flags">No carrier flags for this case.</p>
      )}
    </div>
  )
}
