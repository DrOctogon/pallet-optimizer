import { describe, expect, it } from 'vitest'
import { unitLoadSchema, vehicleLoadInputsSchema, vehicleLoadResultSchema, vehicleSchema, vehicleSettingsSchema } from './vehicleSchema.ts'

/** The Wire Formats `Vehicle` entity (global-constraints.md), one of the §6.3 presets. */
const WIRE_VEHICLE = {
  key: 'iso-40hc',
  name: "40' high cube",
  kind: 'container',
  inside_mm: { length: 12032, width: 2352, height: 2698 },
  door_mm: { width: 2340, height: 2577 },
  max_payload_kg: 26460,
  source: 'Maersk and Hapag-Lloyd spec sheets',
}

const WIRE_UNIT_LOAD = {
  key: 'pallet-1',
  length_mm: 1219.2,
  width_mm: 1016.0,
  height_mm: 1500.0,
  gross_weight_kg: 850.0,
  units: 102,
}

const WIRE_VEHICLE_LOAD_REQUEST = {
  schema_version: 1,
  mode: 'vehicle_load',
  vehicle: WIRE_VEHICLE,
  loads: [WIRE_UNIT_LOAD],
  gap_mm: 0.0,
  allow_rotation: true,
}

describe('vehicleSchema', () => {
  it('parses a §6.3 preset vehicle', () => {
    expect(vehicleSchema.safeParse(WIRE_VEHICLE).success).toBe(true)
  })

  it('accepts source: "" for custom vehicles', () => {
    expect(vehicleSchema.safeParse({ ...WIRE_VEHICLE, kind: 'custom', source: '' }).success).toBe(true)
  })

  it('rejects inside_mm.length outside 1,000..20,000', () => {
    expect(vehicleSchema.safeParse({ ...WIRE_VEHICLE, inside_mm: { ...WIRE_VEHICLE.inside_mm, length: 999 } }).success).toBe(false)
    expect(vehicleSchema.safeParse({ ...WIRE_VEHICLE, inside_mm: { ...WIRE_VEHICLE.inside_mm, length: 20001 } }).success).toBe(false)
  })

  it('rejects max_payload_kg above 60,000', () => {
    expect(vehicleSchema.safeParse({ ...WIRE_VEHICLE, max_payload_kg: 60001 }).success).toBe(false)
  })

  it('rejects a door wider than the inside', () => {
    expect(vehicleSchema.safeParse({ ...WIRE_VEHICLE, door_mm: { width: 99999, height: 2577 } }).success).toBe(false)
  })

  it('rejects extra fields (strict)', () => {
    expect(vehicleSchema.safeParse({ ...WIRE_VEHICLE, extra: 1 }).success).toBe(false)
  })
})

describe('unitLoadSchema', () => {
  it('parses a valid unit load', () => {
    expect(unitLoadSchema.safeParse(WIRE_UNIT_LOAD).success).toBe(true)
  })

  it('rejects a footprint side below 300 mm', () => {
    expect(unitLoadSchema.safeParse({ ...WIRE_UNIT_LOAD, length_mm: 299 }).success).toBe(false)
  })

  it('rejects height above 4,500 mm', () => {
    expect(unitLoadSchema.safeParse({ ...WIRE_UNIT_LOAD, height_mm: 4501 }).success).toBe(false)
  })

  it('rejects units below 1', () => {
    expect(unitLoadSchema.safeParse({ ...WIRE_UNIT_LOAD, units: 0 }).success).toBe(false)
  })

  it('rejects a key longer than 120 characters', () => {
    expect(unitLoadSchema.safeParse({ ...WIRE_UNIT_LOAD, key: 'x'.repeat(121) }).success).toBe(false)
  })
})

describe('vehicleLoadInputsSchema', () => {
  it('parses the Wire Formats vehicle-load v1 request', () => {
    expect(vehicleLoadInputsSchema.safeParse(WIRE_VEHICLE_LOAD_REQUEST).success).toBe(true)
  })

  it('rejects an empty loads array', () => {
    expect(vehicleLoadInputsSchema.safeParse({ ...WIRE_VEHICLE_LOAD_REQUEST, loads: [] }).success).toBe(false)
  })

  it('rejects more than 200 loads', () => {
    const loads = Array.from({ length: 201 }, (_, i) => ({ ...WIRE_UNIT_LOAD, key: `p${i}` }))
    expect(vehicleLoadInputsSchema.safeParse({ ...WIRE_VEHICLE_LOAD_REQUEST, loads }).success).toBe(false)
  })

  it('rejects gap_mm above 200', () => {
    expect(vehicleLoadInputsSchema.safeParse({ ...WIRE_VEHICLE_LOAD_REQUEST, gap_mm: 201 }).success).toBe(false)
  })
})

describe('vehicleLoadResultSchema', () => {
  it('parses a §6.2 vehicle-load result', () => {
    const result = {
      schema_version: 1,
      solver_version: '0.1.0',
      loads: [
        {
          key: 'pallet-1',
          count: 21,
          floor_count: 21,
          payload_count: 21,
          units_per_vehicle: 2142,
          limiting: 'floor',
          reason: null,
          turned_count: 0,
          orientations: 'both',
          payload_used_kg: 17850.0,
          payload_used_frac: 0.6747,
          floor_used_frac: 0.9,
          cube_used_frac: 0.5,
          layout_key: '1219200x1016000|g0|both:21',
        },
      ],
      layouts: {
        '1219200x1016000|g0|both:21': {
          family: 'guillotine',
          proven_optimal: true,
          placements: [{ x_mm: 0, y_mm: 0, dx_mm: 1219.2, dy_mm: 1016.0 }],
        },
      },
      meta: { distinct_footprints: 1, pool_degraded: false, timings_ms: { total: 1.2 } },
    }
    expect(vehicleLoadResultSchema.safeParse(result).success).toBe(true)
  })

  it('accepts count 0 with layout_key: null and a reason', () => {
    const result = {
      schema_version: 1,
      solver_version: '0.1.0',
      loads: [
        {
          key: 'too-tall',
          count: 0,
          floor_count: 0,
          payload_count: 0,
          units_per_vehicle: 0,
          limiting: 'height',
          reason: 'TOO_TALL',
          turned_count: 0,
          orientations: null,
          payload_used_kg: 0,
          payload_used_frac: 0,
          floor_used_frac: 0,
          cube_used_frac: 0,
          layout_key: null,
        },
      ],
      layouts: {},
      meta: { distinct_footprints: 1, pool_degraded: false, timings_ms: {} },
    }
    expect(vehicleLoadResultSchema.safeParse(result).success).toBe(true)
  })

  it('rejects an unknown reason', () => {
    const result = {
      schema_version: 1,
      solver_version: '0.1.0',
      loads: [
        {
          key: 'x',
          count: 0,
          floor_count: 0,
          payload_count: 0,
          units_per_vehicle: 0,
          limiting: 'height',
          reason: 'BOGUS',
          turned_count: 0,
          orientations: null,
          payload_used_kg: 0,
          payload_used_frac: 0,
          floor_used_frac: 0,
          cube_used_frac: 0,
          layout_key: null,
        },
      ],
      layouts: {},
      meta: { distinct_footprints: 1, pool_degraded: false, timings_ms: {} },
    }
    expect(vehicleLoadResultSchema.safeParse(result).success).toBe(false)
  })
})

describe('vehicleSettingsSchema', () => {
  it('parses a VehicleSettings payload', () => {
    expect(
      vehicleSettingsSchema.safeParse({ vehicle: WIRE_VEHICLE, gap_mm: 25, allow_rotation: true, rank_by_vehicle: false }).success,
    ).toBe(true)
  })

  it('rejects a missing rank_by_vehicle', () => {
    expect(vehicleSettingsSchema.safeParse({ vehicle: WIRE_VEHICLE, gap_mm: 25, allow_rotation: true }).success).toBe(false)
  })
})
