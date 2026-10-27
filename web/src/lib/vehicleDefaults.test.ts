import { describe, expect, it } from 'vitest'
import { isEditedPreset, VEHICLE_GROUPS, VEHICLE_PRESETS } from './vehicleDefaults.ts'
import { vehicleSchema } from './vehicleSchema.ts'

const US_PAYLOAD_KG = 40000 * 0.45359237 // 18143.6948: 40,000 lb exactly, per the controller ruling

/** §6.3 presets table, hard-coded from the spec (not re-derived from the implementation). */
const EXPECTED = [
  { key: 'iso-20', name: "20' container", kind: 'container', inside_mm: { length: 5898, width: 2352, height: 2393 }, door_mm: { width: 2340, height: 2274 }, max_payload_kg: 28200 },
  { key: 'iso-40', name: "40' container", kind: 'container', inside_mm: { length: 12032, width: 2352, height: 2393 }, door_mm: { width: 2340, height: 2274 }, max_payload_kg: 26700 },
  { key: 'iso-40hc', name: "40' high cube", kind: 'container', inside_mm: { length: 12032, width: 2352, height: 2698 }, door_mm: { width: 2340, height: 2577 }, max_payload_kg: 26460 },
  { key: 'iso-45hc', name: "45' high cube", kind: 'container', inside_mm: { length: 13556, width: 2352, height: 2698 }, door_mm: { width: 2340, height: 2585 }, max_payload_kg: 25660 },
  { key: 'us-53-van', name: "53' dry van", kind: 'trailer', inside_mm: { length: 16002, width: 2489.2, height: 2743.2 }, door_mm: { width: 2387.6, height: 2387.6 }, max_payload_kg: US_PAYLOAD_KG },
  { key: 'us-48-van', name: "48' dry van", kind: 'trailer', inside_mm: { length: 14478, width: 2489.2, height: 2743.2 }, door_mm: { width: 2387.6, height: 2387.6 }, max_payload_kg: US_PAYLOAD_KG },
  { key: 'eu-136-curtain', name: '13.6 m curtainsider', kind: 'trailer', inside_mm: { length: 13600, width: 2450, height: 2600 }, door_mm: { width: 2450, height: 2600 }, max_payload_kg: 24000 },
  { key: 'eu-136-mega', name: '13.6 m mega trailer', kind: 'trailer', inside_mm: { length: 13600, width: 2480, height: 3000 }, door_mm: { width: 2480, height: 3000 }, max_payload_kg: 22000 },
]

describe('VEHICLE_PRESETS', () => {
  it('has exactly the §6.3 keys in table order', () => {
    expect(VEHICLE_PRESETS.map((v) => v.key)).toEqual(EXPECTED.map((v) => v.key))
  })

  it('matches every §6.3 field exactly (name, kind, inside_mm, door_mm, max_payload_kg)', () => {
    for (const expected of EXPECTED) {
      const actual = VEHICLE_PRESETS.find((v) => v.key === expected.key)
      expect(actual, `missing preset ${expected.key}`).toBeDefined()
      expect(actual?.name).toBe(expected.name)
      expect(actual?.kind).toBe(expected.kind)
      expect(actual?.inside_mm).toEqual(expected.inside_mm)
      expect(actual?.door_mm).toEqual(expected.door_mm)
      expect(actual?.max_payload_kg).toBeCloseTo(expected.max_payload_kg, 6)
    }
  })

  it('US vans use inches × 25.4 exactly for inside and door dims', () => {
    const van53 = VEHICLE_PRESETS.find((v) => v.key === 'us-53-van')!
    expect(van53.inside_mm).toEqual({ length: 630 * 25.4, width: 98 * 25.4, height: 108 * 25.4 })
    expect(van53.door_mm).toEqual({ width: 94 * 25.4, height: 94 * 25.4 })
  })

  it('US van payload is 40,000 lb converted exactly (18,143.6948 kg)', () => {
    const van53 = VEHICLE_PRESETS.find((v) => v.key === 'us-53-van')!
    expect(van53.max_payload_kg).toBe(18143.6948)
  })

  it('every preset parses against vehicleSchema and has a non-empty source', () => {
    for (const preset of VEHICLE_PRESETS) {
      expect(vehicleSchema.safeParse(preset).success).toBe(true)
      expect(preset.source.length).toBeGreaterThan(0)
    }
  })

  it('has exactly 8 presets with no duplicate keys', () => {
    expect(VEHICLE_PRESETS).toHaveLength(8)
    expect(new Set(VEHICLE_PRESETS.map((v) => v.key)).size).toBe(8)
  })
})

describe('VEHICLE_GROUPS', () => {
  it('groups presets into Containers, US trailers and EU trailers covering every preset key once', () => {
    const labels = VEHICLE_GROUPS.map((g) => g.label)
    expect(labels).toEqual(['Containers', 'US trailers', 'EU trailers'])
    const containers = VEHICLE_GROUPS.find((g) => g.label === 'Containers')!
    const usTrailers = VEHICLE_GROUPS.find((g) => g.label === 'US trailers')!
    const euTrailers = VEHICLE_GROUPS.find((g) => g.label === 'EU trailers')!
    expect(containers.keys).toEqual(['iso-20', 'iso-40', 'iso-40hc', 'iso-45hc'])
    expect(usTrailers.keys).toEqual(['us-53-van', 'us-48-van'])
    expect(euTrailers.keys).toEqual(['eu-136-curtain', 'eu-136-mega'])

    const allGroupedKeys = VEHICLE_GROUPS.flatMap((g) => g.keys)
    expect(new Set(allGroupedKeys)).toEqual(new Set(VEHICLE_PRESETS.map((v) => v.key)))
    expect(allGroupedKeys).toHaveLength(VEHICLE_PRESETS.length)
  })
})

describe('isEditedPreset', () => {
  it('is false for an unmodified preset', () => {
    const preset = VEHICLE_PRESETS.find((v) => v.key === 'iso-40hc')!
    expect(isEditedPreset(preset)).toBe(false)
  })

  it('is true when a value differs but the key still matches a preset', () => {
    const preset = VEHICLE_PRESETS.find((v) => v.key === 'iso-40hc')!
    const edited = { ...preset, max_payload_kg: preset.max_payload_kg - 100 }
    expect(isEditedPreset(edited)).toBe(true)
  })

  it('is true when a nested field (door_mm.width) differs', () => {
    const preset = VEHICLE_PRESETS.find((v) => v.key === 'iso-40hc')!
    const edited = { ...preset, door_mm: { ...preset.door_mm, width: preset.door_mm.width + 1 } }
    expect(isEditedPreset(edited)).toBe(true)
  })

  it('is false for a custom vehicle whose key matches no preset', () => {
    const custom = { key: 'my-custom-van', name: 'My van', kind: 'custom' as const, inside_mm: { length: 10000, width: 2400, height: 2500 }, door_mm: { width: 2300, height: 2400 }, max_payload_kg: 20000, source: '' }
    expect(isEditedPreset(custom)).toBe(false)
  })
})
