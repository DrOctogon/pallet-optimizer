import { Matrix4 } from 'three'
import type { Inputs, Solution } from '../lib/schema.ts'
import type { Vehicle, VehicleLoadResult } from '../lib/vehicleSchema.ts'
import { boxMatrices, type Box3 } from './caseScene.ts'

export const MAX_VEHICLE_CASE_INSTANCES = 50000
export type PalletScene = { solution: Solution; inputs: Inputs }

/** Floor placements stay in the wire coordinate frame: front at x=0, door at max x. */
export function vehiclePlacements(result: VehicleLoadResult, layoutKey: string | null): Box3[] {
  return (layoutKey ? result.layouts[layoutKey]?.placements ?? [] : []).map(p => ({ ...p, z_mm: 0, dz_mm: 0 }))
}

export function vehicleFrame(vehicle: Vehicle): { target: [number, number, number]; spans: [number, number, number] } {
  const d = vehicle.inside_mm
  return { target: [d.length / 2000, d.height / 2000, d.width / 2000], spans: [d.length / 1000, d.height / 1000, d.width / 1000] }
}

export function vehicleDoor(vehicle: Vehicle): Box3 {
  return { x_mm: vehicle.inside_mm.length, y_mm: (vehicle.inside_mm.width - vehicle.door_mm.width) / 2, z_mm: 0, dx_mm: 0, dy_mm: vehicle.door_mm.width, dz_mm: vehicle.door_mm.height }
}

function loadFootprint({ solution, inputs: { pallet } }: PalletScene) {
  const all = [...solution.layer_a, ...(solution.layer_b ?? [])]
  const minX = Math.min(0, ...all.map(p => p.x_mm))
  const minY = Math.min(0, ...all.map(p => p.y_mm))
  const length = Math.max(pallet.length_mm, ...all.map(p => p.x_mm + p.dx_mm)) - minX
  const width = Math.max(pallet.width_mm, ...all.map(p => p.y_mm + p.dy_mm)) - minY
  return { minX, minY, length, width }
}

/** Normal decks use physical pallet dimensions in the same translated/rotated frame as
 * cases. Only the solid-load fallback uses the entire floor envelope and load height. */
export function palletsOnVehicle(placements: Box3[], context: PalletScene, solidHeight?: number): Matrix4[] {
  if (solidHeight !== undefined) return boxMatrices(placements.map(p => ({ ...p, dz_mm: solidHeight })))
  const { pallet } = context.inputs
  const { minX, minY, length, width } = loadFootprint(context)
  return boxMatrices(placements.map(p => {
    const turned = Math.abs(p.dx_mm - width) < Math.abs(p.dx_mm - length)
    return { x_mm: p.x_mm + (turned ? width + minY - pallet.width_mm : -minX), y_mm: p.y_mm + (turned ? -minX : -minY), z_mm: 0, dx_mm: turned ? pallet.width_mm : pallet.length_mm, dy_mm: turned ? pallet.length_mm : pallet.width_mm, dz_mm: pallet.height_mm }
  }))
}

/** Rotate the complete unit load, not individual cases. Centre the actual overhanging
 * bounds on the floor footprint so negative local coordinates never cross its edge. */
export function casesOnVehicle(placements: Box3[], { solution, inputs }: PalletScene): Matrix4[] {
  const perPallet = solution.layer_sequence.reduce((n, label) => n + (label === 'A' ? solution.layer_a.length : solution.layer_b?.length ?? 0), 0)
  if (placements.length * perPallet > MAX_VEHICLE_CASE_INSTANCES) return []
  const { pallet } = inputs
  const { minX, minY, length, width } = loadFootprint({ solution, inputs })
  const height = solution.upright === 'H' ? inputs.case.height_mm : solution.upright === 'W' ? inputs.case.width_mm : inputs.case.length_mm
  const boxes: Box3[] = []
  for (const placement of placements) {
    const turned = Math.abs(placement.dx_mm - width) < Math.abs(placement.dx_mm - length)
    for (let layer = 0; layer < solution.layer_sequence.length; layer++) {
      const cases = solution.layer_sequence[layer] === 'A' ? solution.layer_a : solution.layer_b ?? []
      for (const p of cases) {
        const x = p.x_mm - minX
        const y = p.y_mm - minY
        boxes.push({ x_mm: placement.x_mm + (turned ? width - y - p.dy_mm : x), y_mm: placement.y_mm + (turned ? x : y), z_mm: pallet.height_mm + layer * height, dx_mm: turned ? p.dy_mm : p.dx_mm, dy_mm: turned ? p.dx_mm : p.dy_mm, dz_mm: height })
      }
    }
  }
  return boxMatrices(boxes)
}
