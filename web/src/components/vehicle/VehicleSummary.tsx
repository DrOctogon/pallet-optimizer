import type { UnitSystem } from '../../lib/schema.ts'
import type { UnitLoad, VehicleLoadResult, VehicleSettings } from '../../lib/vehicleSchema.ts'
import { formatVehicleLength } from './vehicleUnits.ts'

export type VehicleLoadEntry = VehicleLoadResult['loads'][number]
const number = (n: number) => Math.round(n).toLocaleString('en-US')

/** Same quantized closed-form raster estimate as the floor solver's size guard. The
 * v1 result contains the reason, but not the estimate, so derive this display-only N. */
function floorPositions(load: UnitLoad, settings: VehicleSettings): number {
  const q = (n: number) => Math.round(n * 1000)
  const a = q(load.length_mm) + q(settings.gap_mm)
  const b = q(load.width_mm) + q(settings.gap_mm)
  let x = a, y = b
  while (y) [x, y] = [y, x % y]
  return Math.max(...[settings.vehicle.inside_mm.length, settings.vehicle.inside_mm.width].map(d => {
    const D = q(d) + q(settings.gap_mm)
    return Math.min((Math.floor(D / a) + 1) * (Math.floor(D / b) + 1), Math.floor(D / x) + 1)
  }))
}

export function vehicleReason(result: VehicleLoadEntry, load: UnitLoad, settings: VehicleSettings, unitSystem: UnitSystem): string | null {
  const { vehicle } = settings
  const dim = (n: number) => unitSystem === 'metric' ? `${number(n)} mm` : formatVehicleLength(n, unitSystem)
  switch (result.reason) {
    case 'TOO_TALL': return `This load is ${dim(load.height_mm)} tall; the vehicle is ${dim(vehicle.inside_mm.height)} inside.`
    case 'DOOR_TOO_LOW': return `This load is ${dim(load.height_mm)} tall; the door opening is ${dim(vehicle.door_mm.height)}.`
    case 'DOOR_TOO_NARROW': return `This load is ${unitSystem === 'metric' ? `${number(load.length_mm)} × ${number(load.width_mm)} mm` : `${dim(load.length_mm)} × ${dim(load.width_mm)}`}; the door is ${dim(vehicle.door_mm.width)} wide, so it can't go in either way round.`
    case 'FOOTPRINT_TOO_FINE': return `This load's footprint is too small to plan on this vehicle floor (about ${number(floorPositions(load, settings))} positions along the floor; the limit is 1,220).`
    default: return null
  }
}

export function VehicleSummary({ result, load, settings, unitSystem, unitLabel = 'cases', isCurrent = true }: {
  result: VehicleLoadEntry | undefined
  load: UnitLoad
  settings: VehicleSettings
  unitSystem: UnitSystem
  unitLabel?: 'cases' | 'units'
  isCurrent?: boolean
}) {
  if (!isCurrent || !result) return <p role="status" className="viewer3d-empty">Updating…</p>
  const reason = vehicleReason(result, load, settings, unitSystem)
  if (result.count === 0 && reason) return <p role="status">{reason}</p>
  const kg = unitSystem === 'metric'
  const weight = (n: number) => number(kg ? n : n / 0.45359237)
  return <p role="status" data-testid="vehicle-summary">{`${number(result.count)} pallets · ${number(load.units)} ${unitLabel} each · ${number(result.units_per_vehicle)} ${unitLabel} · payload ${weight(result.payload_used_kg)} of ${weight(settings.vehicle.max_payload_kg)} ${kg ? 'kg' : 'lb'} (${number(result.payload_used_frac * 100)}%) · limited by ${result.limiting ?? 'floor'}${result.turned_count > 0 ? ` · ${number(result.turned_count)} of ${number(result.count)} pallets turned to fit more` : ''}`}</p>
}
