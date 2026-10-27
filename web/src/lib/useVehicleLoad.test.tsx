import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useVehicleLoad } from './useVehicleLoad.ts'
import { ApiError } from './api.ts'
import { VEHICLE_PRESETS } from './vehicleDefaults.ts'
import type { VehicleLoadInputs, VehicleLoadResult } from './vehicleSchema.ts'
import * as vehicleApi from './vehicleApi.ts'

vi.mock('./vehicleApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./vehicleApi.ts')>()
  return { ...actual, vehicleLoad: vi.fn() }
})

const VEHICLE = VEHICLE_PRESETS[0]!

function makeInputs(overrides?: Partial<VehicleLoadInputs>): VehicleLoadInputs {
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

function makeResult(overrides?: Partial<VehicleLoadResult>): VehicleLoadResult {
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

function makeWrapper() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return function wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
}

beforeEach(() => {
  vi.mocked(vehicleApi.vehicleLoad).mockReset()
  vi.useFakeTimers()
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('useVehicleLoad', () => {
  it('returns no data and is not current when inputs is null (no vehicle picked)', () => {
    const { result } = renderHook(() => useVehicleLoad(null), { wrapper: makeWrapper() })
    expect(result.current.data).toBeUndefined()
    expect(result.current.isCurrent).toBe(false)
    expect(result.current.isFetching).toBe(false)
    expect(vehicleApi.vehicleLoad).not.toHaveBeenCalled()
  })

  it('does not call vehicleLoad before the 300ms debounce elapses', async () => {
    vi.mocked(vehicleApi.vehicleLoad).mockResolvedValue(makeResult())
    renderHook(() => useVehicleLoad(makeInputs()), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100)
    })
    expect(vehicleApi.vehicleLoad).not.toHaveBeenCalled()
  })

  it('calls vehicleLoad once the debounce elapses, keyed on the full canonical JSON of inputs', async () => {
    vi.mocked(vehicleApi.vehicleLoad).mockResolvedValue(makeResult())
    renderHook(() => useVehicleLoad(makeInputs()), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(vehicleApi.vehicleLoad).toHaveBeenCalledTimes(1))
    expect(vi.mocked(vehicleApi.vehicleLoad).mock.calls[0]![0]).toEqual(makeInputs())
  })

  it('isCurrent is true once a result for the settled inputs has loaded', async () => {
    vi.mocked(vehicleApi.vehicleLoad).mockResolvedValue(makeResult())
    const inputs = makeInputs()
    const { result } = renderHook(() => useVehicleLoad(inputs), { wrapper: makeWrapper() })
    expect(result.current.isCurrent).toBe(false)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(result.current.data).toBeDefined())
    expect(result.current.isCurrent).toBe(true)
  })

  it(
    'isCurrent is false during debounce and in-flight, including after changing gap_mm ' +
      'while a prior result is still shown (Review Focus 5)',
    async () => {
      let resolveFirst!: (v: VehicleLoadResult) => void
      const first = new Promise<VehicleLoadResult>((resolve) => {
        resolveFirst = resolve
      })
      vi.mocked(vehicleApi.vehicleLoad).mockImplementationOnce(() => first)

      const { result, rerender } = renderHook(({ inputs }: { inputs: VehicleLoadInputs | null }) => useVehicleLoad(inputs), {
        wrapper: makeWrapper(),
        initialProps: { inputs: makeInputs() },
      })

      expect(result.current.isCurrent).toBe(false)
      await act(async () => {
        await vi.advanceTimersByTimeAsync(200)
      })
      expect(vehicleApi.vehicleLoad).not.toHaveBeenCalled()
      expect(result.current.isCurrent).toBe(false)

      await act(async () => {
        await vi.advanceTimersByTimeAsync(100)
      })
      await vi.waitFor(() => expect(vehicleApi.vehicleLoad).toHaveBeenCalledTimes(1))
      expect(result.current.isFetching).toBe(true)
      expect(result.current.isCurrent).toBe(false)

      resolveFirst(makeResult())
      await act(async () => {
        await Promise.resolve()
      })
      await vi.waitFor(() => expect(result.current.isCurrent).toBe(true))

      // Change gap_mm: a second request starts. isCurrent must go false for the stale
      // (previous-gap) result immediately, and stay false through debounce + in-flight.
      let resolveSecond!: (v: VehicleLoadResult) => void
      const second = new Promise<VehicleLoadResult>((resolve) => {
        resolveSecond = resolve
      })
      vi.mocked(vehicleApi.vehicleLoad).mockImplementationOnce(() => second)

      rerender({ inputs: makeInputs({ gap_mm: 25 }) })
      expect(result.current.isCurrent).toBe(false)
      expect(result.current.data).toBeDefined() // stale data still shown

      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      await vi.waitFor(() => expect(vehicleApi.vehicleLoad).toHaveBeenCalledTimes(2))
      expect(result.current.data).toBeDefined()
      expect(result.current.isCurrent).toBe(false)

      resolveSecond(makeResult())
      await act(async () => {
        await Promise.resolve()
      })
      await vi.waitFor(() => expect(result.current.isCurrent).toBe(true))
    },
  )

  describe('422 on ["loads"] maps to error.kind = "too_many_footprints"', () => {
    it('exposes the detail message with kind "too_many_footprints"', async () => {
      const body = { detail: [{ loc: ['body', 'loads'], msg: 'Value error, too many distinct footprints (60, limit 50)', type: 'value_error' }] }
      vi.mocked(vehicleApi.vehicleLoad).mockRejectedValue(new ApiError(422, body, 'too many distinct footprints (60, limit 50)'))
      const inputs = makeInputs()
      const { result } = renderHook(() => useVehicleLoad(inputs), { wrapper: makeWrapper() })

      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      await vi.waitFor(() => expect(result.current.error).not.toBeNull())
      expect(result.current.error).toEqual({ kind: 'too_many_footprints', message: 'too many distinct footprints (60, limit 50)' })
    })

    it('maps any other error to kind "other"', async () => {
      vi.mocked(vehicleApi.vehicleLoad).mockRejectedValue(new ApiError(500, null, 'server error'))
      const inputs = makeInputs()
      const { result } = renderHook(() => useVehicleLoad(inputs), { wrapper: makeWrapper() })

      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      await vi.waitFor(() => expect(result.current.error).not.toBeNull())
      expect(result.current.error).toEqual({ kind: 'other', message: 'server error' })
    })
  })
})
