import type { UnitSystem } from '../../lib/schema.ts'
import { formatFtIn, parseFtIn } from '../../lib/units.ts'

/**
 * Vehicle inside/door length fields (spec §9 "Units"): ft-in for imperial, plain mm
 * (1 dp, trimmed) for metric. Shared by `VehiclePicker`'s editable dims and
 * `VehicleDialog`'s new-vehicle form so both format/parse identically. Deliberately not
 * `formatInputLength`/`parseLength` (decimal inches) — those are for the gap field, which
 * stays decimal per the brief ("a gap field (mm or in)").
 */
export function formatVehicleLength(mm: number, u: UnitSystem): string {
  if (u === 'imperial') return formatFtIn(mm)
  const rounded = Math.round(mm * 10) / 10
  return String(rounded)
}

export function parseVehicleLength(text: string, u: UnitSystem): number | null {
  if (u === 'imperial') return parseFtIn(text)
  const trimmed = text.trim()
  if (trimmed === '') return null
  const mm = Number(trimmed)
  if (!Number.isFinite(mm) || mm <= 0) return null
  return Math.round(mm * 1000) / 1000
}
