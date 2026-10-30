import type { HandlingUnitEstimate, ShipmentEstimate } from '../../lib/shippingSchema.ts'
import type { UnitSystem } from '../../lib/schema.ts'

const MM_PER_IN = 25.4
const KG_PER_LB = 0.45359237

const NMFC_CAVEAT = 'density-based class (estimate); commodities with handling, stowability or liability factors may classify differently (NMFTA)'

function formatDims(dimsIn: readonly [number, number, number], u: UnitSystem): string {
  if (u === 'imperial') {
    return `${dimsIn[0]} × ${dimsIn[1]} × ${dimsIn[2]} in`
  }
  const mm = dimsIn.map((d) => (d * MM_PER_IN).toFixed(1).replace(/\.0$/, ''))
  return `${mm[0]} × ${mm[1]} × ${mm[2]} mm`
}

function formatWeightLb(lb: number, u: UnitSystem): string {
  if (u === 'imperial') return `${lb.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} lb`
  return `${(lb * KG_PER_LB).toFixed(1)} kg`
}

/** Spec §2.3: trucks "needed" with the basis label — no label for an exact single-footprint
 * count, "(approximate)" for a multi-line heuristic sum, "(rough estimate)" for the
 * closed-form fallback (over 8 distinct footprints, or a footprint outside `UnitLoad`'s range). */
function trucksLabel(count: number, basis: ShipmentEstimate['trucks_basis']): string {
  const noun = count === 1 ? 'truck' : 'trucks'
  if (basis === 'exact') return `${count} ${noun}`
  if (basis === 'approximate') return `${count} ${noun} (approximate)`
  return `${count} ${noun} (rough estimate)`
}

export type HandlingUnitTableProps = {
  /** One row per handling-unit line from `/api/shipping/estimate`'s response (spec §2.3):
   * the Pallet tool sends one line (the selected solution x the pallet-count input); the
   * Mixed tool sends one line per build x copies. */
  units: HandlingUnitEstimate[]
  /** `null` while the estimate hasn't returned yet, or when there are no handling units. */
  shipment: ShipmentEstimate | null
  unitSystem: UnitSystem
  /** Per-line stackable overrides, keyed by `ref` (spec §1.3: "per line, default off"). */
  stackable: Record<string, boolean>
  onStackableChange: (ref: string, stackable: boolean) => void
}

/**
 * The freight panel's "Handling units" table plus "Shipment summary" box (spec §1.3, §2.3):
 * one row per handling-unit line (dims in the app's current unit system, weight, density in
 * lb/ft³ — always lb/ft³ regardless of the unit toggle, the NMFTA's own convention — and NMFC
 * class with the density-based-estimate caveat as a tooltip), plus a per-line Stackable
 * toggle. The summary box shows total pallets, total weight, linear feet (with the volume-LTL
 * advisory when it applies) and trucks needed for a 53' dry van, labelled by `trucks_basis`.
 */
export function HandlingUnitTable({ units, shipment, unitSystem, stackable, onStackableChange }: HandlingUnitTableProps) {
  if (units.length === 0) return null

  return (
    <div className="handling-unit-table">
      <table data-testid="handling-unit-table">
        <thead>
          <tr>
            <th scope="col">Handling unit</th>
            <th scope="col">Count</th>
            <th scope="col">Dimensions</th>
            <th scope="col">Weight</th>
            <th scope="col">Density</th>
            <th scope="col">NMFC class</th>
            <th scope="col">Stackable</th>
          </tr>
        </thead>
        <tbody>
          {units.map((u) => (
            <tr key={u.ref} data-testid={`handling-unit-row-${u.ref}`}>
              <th scope="row">{u.ref}</th>
              <td>{u.count}</td>
              <td>{formatDims(u.dims_in, unitSystem)}</td>
              <td>{formatWeightLb(u.weight_lb, unitSystem)}</td>
              <td>{u.density_lb_ft3.toFixed(2)} lb/ft³</td>
              <td data-testid={`handling-unit-row-${u.ref}-class`} title={NMFC_CAVEAT}>
                Class {u.nmfc_class}
              </td>
              <td>
                <label>
                  <input
                    type="checkbox"
                    checked={stackable[u.ref] ?? false}
                    onChange={(e) => onStackableChange(u.ref, e.target.checked)}
                  />
                  <span className="visually-hidden">Stackable</span>
                </label>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="handling-unit-caveat">{NMFC_CAVEAT}</p>

      {shipment && (
        <dl className="shipment-summary" data-testid="shipment-summary">
          <div className="shipment-summary-item">
            <dt>Total pallets</dt>
            <dd>{shipment.pallets}</dd>
          </div>
          <div className="shipment-summary-item">
            <dt>Total weight</dt>
            <dd>{formatWeightLb(shipment.weight_lb, unitSystem)}</dd>
          </div>
          <div className="shipment-summary-item">
            <dt>Linear feet</dt>
            <dd>
              {shipment.linear_ft.toFixed(1)} ft
              {shipment.volume_ltl_advisory && <span className="shipment-volume-advisory"> May be rated as volume LTL</span>}
            </dd>
          </div>
          <div className="shipment-summary-item">
            <dt>Trucks needed (53' dry van)</dt>
            <dd>{trucksLabel(shipment.trucks_53ft, shipment.trucks_basis)}</dd>
          </div>
        </dl>
      )}
    </div>
  )
}
