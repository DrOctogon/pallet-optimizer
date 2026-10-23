import { afterEach, describe, expect, it, vi } from 'vitest'
import { createVehicle, deleteVehicle, listVehicles, vehicleLoad } from './vehicleApi.ts'
import { ApiError } from './api.ts'
import { VEHICLE_PRESETS } from './vehicleDefaults.ts'
import type { VehicleLoadInputs, VehicleLoadResult } from './vehicleSchema.ts'

type MockResponseOptions = { status?: number; body?: unknown }

function mockResponse({ status = 200, body = null }: MockResponseOptions) {
  return { ok: status >= 200 && status < 300, status, statusText: 'Error', json: async () => body }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

const VEHICLE = VEHICLE_PRESETS[0]!

function makeLoadInputs(overrides?: Partial<VehicleLoadInputs>): VehicleLoadInputs {
  return {
    schema_version: 1,
    mode: 'vehicle_load',
    vehicle: VEHICLE,
    loads: [{ key: 'gma-50', length_mm: 1219.2, width_mm: 1016, height_mm: 1193, gross_weight_kg: 520.72, units: 50 }],
    gap_mm: 0,
    allow_rotation: true,
    ...overrides,
  }
}

function makeLoadResult(overrides?: Partial<VehicleLoadResult>): VehicleLoadResult {
  return {
    schema_version: 1,
    solver_version: '0.1.0',
    loads: [
      {
        key: 'gma-50',
        count: 30,
        floor_count: 30,
        payload_count: 34,
        units_per_vehicle: 1500,
        limiting: 'floor',
        reason: null,
        turned_count: 0,
        orientations: 'both',
        payload_used_kg: 15622,
        payload_used_frac: 0.861,
        floor_used_frac: 0.97,
        cube_used_frac: 0.5,
        layout_key: 'floor-1',
      },
    ],
    layouts: { 'floor-1': { family: 'column', proven_optimal: true, placements: [] } },
    meta: { distinct_footprints: 1, pool_degraded: false, timings_ms: { total: 1 } },
    ...overrides,
  }
}

describe('vehicleLoad', () => {
  it('POSTs to /api/vehicle-load and parses a valid VehicleLoadResult', async () => {
    const inputs = makeLoadInputs()
    const result = makeLoadResult()
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: result }))
    vi.stubGlobal('fetch', fetchMock)

    const got = await vehicleLoad(inputs)

    expect(got).toEqual(result)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/vehicle-load')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual(inputs)
  })

  it('throws ApiError(422) with the parsed detail message', async () => {
    const body = { detail: [{ loc: ['body', 'loads'], msg: 'Value error, too many distinct footprints', type: 'value_error' }] }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 422, body })))
    await expect(vehicleLoad(makeLoadInputs())).rejects.toBeInstanceOf(ApiError)
    await expect(vehicleLoad(makeLoadInputs())).rejects.toMatchObject({ status: 422, message: 'too many distinct footprints' })
  })
})

describe('listVehicles', () => {
  it('parses presets and custom vehicles', async () => {
    const custom = { ...VEHICLE, key: 'custom-1', source: '', id: 'v1' }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: { presets: VEHICLE_PRESETS, custom: [custom] } })))
    const got = await listVehicles()
    expect(got.presets).toEqual(VEHICLE_PRESETS)
    expect(got.custom).toEqual([custom])
  })
})

describe('createVehicle', () => {
  it('POSTs the vehicle and returns the created record with an id', async () => {
    const newVehicle = { ...VEHICLE, key: 'custom-1', source: '' }
    const created = { ...newVehicle, id: 'v1' }
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: created }))
    vi.stubGlobal('fetch', fetchMock)

    const got = await createVehicle(newVehicle)

    expect(got).toEqual(created)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/vehicles')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual(newVehicle)
  })
})

describe('deleteVehicle', () => {
  it('DELETEs /api/vehicles/{id}', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ status: 204 }))
    vi.stubGlobal('fetch', fetchMock)

    await deleteVehicle('v1')

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/vehicles/v1')
    expect(init.method).toBe('DELETE')
  })
})
