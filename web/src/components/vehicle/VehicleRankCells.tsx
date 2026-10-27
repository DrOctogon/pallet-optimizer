import type { UnitSystem } from '../../lib/schema.ts'
import type { UnitLoad, VehicleLoadResult, VehicleSettings } from '../../lib/vehicleSchema.ts'
import { vehicleReason } from './VehicleSummary.tsx'

export type VehicleRankProps = {
  vehicleRanking?: VehicleLoadResult
  vehicleLoads?: UnitLoad[]
  vehicleSettings?: VehicleSettings | null
}

/** Stable secondary sort preserves the table's existing user-selected order. */
export function rankVehicleRows<T>(rows: T[], key: (row: T) => string, result?: VehicleLoadResult): T[] {
  if (!result) return rows
  const entries = new Map(result.loads.map(load => [load.key, load]))
  return [...rows].sort((a, b) => {
    const left = entries.get(key(a)), right = entries.get(key(b))
    return Number(!left?.count) - Number(!right?.count) || (right?.units_per_vehicle ?? 0) - (left?.units_per_vehicle ?? 0)
  })
}

export function VehicleRankCells({ rowKey, vehicleRanking, vehicleLoads, vehicleSettings, unitSystem }: VehicleRankProps & { rowKey: string; unitSystem: UnitSystem }) {
  if (!vehicleSettings?.rank_by_vehicle) return null
  const entry = vehicleRanking?.loads.find(load => load.key === rowKey)
  const load = vehicleLoads?.find(load => load.key === rowKey)
  const reason = entry?.count === 0 && load ? vehicleReason(entry, load, vehicleSettings, unitSystem) ?? (entry.limiting === 'payload' ? 'One pallet exceeds the vehicle payload.' : 'No pallet fits on this vehicle floor.') : undefined
  return <>
    <td data-testid="cell-pallets_per_vehicle" className="col-pallets_per_vehicle" title={reason ?? undefined} aria-description={reason ?? undefined}>{entry && entry.count > 0 ? entry.count.toLocaleString('en-US') : '—'}</td>
    <td data-testid="cell-units_per_vehicle" className="col-units_per_vehicle">{entry ? entry.units_per_vehicle.toLocaleString('en-US') : '—'}</td>
  </>
}
