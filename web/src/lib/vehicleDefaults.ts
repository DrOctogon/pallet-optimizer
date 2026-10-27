import type { Vehicle } from './vehicleSchema.ts'
import { stableKey } from './stableKey.ts'

const US_VAN_PAYLOAD_KG = 40000 * 0.45359237 // 40,000 lb exactly, in kg: 18,143.6948 (§6.3)

const IN = 25.4 // US vans: inches × 25.4 exactly (§6.3)

/** Vehicle presets (§6.3), the conservative end of each published range, in spec table order. */
export const VEHICLE_PRESETS: Vehicle[] = [
  {
    key: 'iso-20',
    name: "20' container",
    kind: 'container',
    inside_mm: { length: 5898, width: 2352, height: 2393 },
    door_mm: { width: 2340, height: 2274 },
    max_payload_kg: 28200,
    source: 'Maersk and Hapag-Lloyd spec sheets; payload: the lower of the two',
  },
  {
    key: 'iso-40',
    name: "40' container",
    kind: 'container',
    inside_mm: { length: 12032, width: 2352, height: 2393 },
    door_mm: { width: 2340, height: 2274 },
    max_payload_kg: 26700,
    source: 'Maersk and Hapag-Lloyd spec sheets; lower of Hapag-Lloyd 26,700 vs Maersk 28,800',
  },
  {
    key: 'iso-40hc',
    name: "40' high cube",
    kind: 'container',
    inside_mm: { length: 12032, width: 2352, height: 2698 },
    door_mm: { width: 2340, height: 2577 },
    max_payload_kg: 26460,
    source: 'Maersk and Hapag-Lloyd spec sheets; lower ends',
  },
  {
    key: 'iso-45hc',
    name: "45' high cube",
    kind: 'container',
    inside_mm: { length: 13556, width: 2352, height: 2698 },
    door_mm: { width: 2340, height: 2585 },
    max_payload_kg: 25660,
    source: 'Hapag-Lloyd published ranges, lower ends',
  },
  {
    key: 'us-53-van',
    name: "53' dry van",
    kind: 'trailer',
    inside_mm: { length: 630 * IN, width: 98 * IN, height: 108 * IN },
    door_mm: { width: 94 * IN, height: 94 * IN },
    max_payload_kg: US_VAN_PAYLOAD_KG,
    source: 'migway, repackify, otrucking, cargo-planner; door: majority view',
  },
  {
    key: 'us-48-van',
    name: "48' dry van",
    kind: 'trailer',
    inside_mm: { length: 570 * IN, width: 98 * IN, height: 108 * IN },
    door_mm: { width: 94 * IN, height: 94 * IN },
    max_payload_kg: US_VAN_PAYLOAD_KG,
    source: 'migway, repackify, otrucking, cargo-planner',
  },
  {
    key: 'eu-136-curtain',
    name: '13.6 m curtainsider',
    kind: 'trailer',
    inside_mm: { length: 13600, width: 2450, height: 2600 },
    door_mm: { width: 2450, height: 2600 },
    max_payload_kg: 24000,
    source: 'loadoptima, calcargo, loadplan; side loading, so the door equals the inside cross-section',
  },
  {
    key: 'eu-136-mega',
    name: '13.6 m mega trailer',
    kind: 'trailer',
    inside_mm: { length: 13600, width: 2480, height: 3000 },
    door_mm: { width: 2480, height: 3000 },
    max_payload_kg: 22000,
    source: 'loadoptima, calcargo, loadplan',
  },
]

/** Vehicle picker groups (§9): preset keys in display order, covering every `VEHICLE_PRESETS` entry once. */
export const VEHICLE_GROUPS: { label: 'Containers' | 'US trailers' | 'EU trailers'; keys: string[] }[] = [
  { label: 'Containers', keys: ['iso-20', 'iso-40', 'iso-40hc', 'iso-45hc'] },
  { label: 'US trailers', keys: ['us-53-van', 'us-48-van'] },
  { label: 'EU trailers', keys: ['eu-136-curtain', 'eu-136-mega'] },
]

/** True when `v.key` matches a preset's key but any field differs from that preset ("edited" note, §9). */
export function isEditedPreset(v: Vehicle): boolean {
  const preset = VEHICLE_PRESETS.find((p) => p.key === v.key)
  if (!preset) return false
  return stableKey(preset) !== stableKey(v)
}
