import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useVehicles } from './useVehicles.ts'
import { VEHICLE_PRESETS } from './vehicleDefaults.ts'
import * as vehicleApi from './vehicleApi.ts'

vi.mock('./vehicleApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./vehicleApi.ts')>()
  return { ...actual, listVehicles: vi.fn(), createVehicle: vi.fn(), deleteVehicle: vi.fn() }
})

function makeWrapper() {
  const client = new QueryClient()
  return function wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
}

const CUSTOM = { ...VEHICLE_PRESETS[0]!, key: 'custom-1', source: '', id: 'v1' }

beforeEach(() => {
  vi.mocked(vehicleApi.listVehicles).mockReset()
  vi.mocked(vehicleApi.createVehicle).mockReset()
  vi.mocked(vehicleApi.deleteVehicle).mockReset()
})

afterEach(() => {
  cleanup()
})

describe('useVehicles', () => {
  it('fetches presets and custom vehicles via listVehicles', async () => {
    vi.mocked(vehicleApi.listVehicles).mockResolvedValue({ presets: VEHICLE_PRESETS, custom: [CUSTOM] })
    const { result } = renderHook(() => useVehicles(), { wrapper: makeWrapper() })

    await waitFor(() => expect(result.current.data).toBeDefined())
    expect(result.current.data?.presets).toEqual(VEHICLE_PRESETS)
    expect(result.current.data?.custom).toEqual([CUSTOM])
  })

  it('createVehicle calls the API and invalidates the list', async () => {
    vi.mocked(vehicleApi.listVehicles).mockResolvedValue({ presets: VEHICLE_PRESETS, custom: [] })
    vi.mocked(vehicleApi.createVehicle).mockResolvedValue(CUSTOM)
    const { result } = renderHook(() => useVehicles(), { wrapper: makeWrapper() })
    await waitFor(() => expect(result.current.data).toBeDefined())

    vi.mocked(vehicleApi.listVehicles).mockResolvedValue({ presets: VEHICLE_PRESETS, custom: [CUSTOM] })
    const newVehicle = { ...VEHICLE_PRESETS[0]!, key: 'custom-1', source: '' }
    await result.current.createVehicle(newVehicle)

    expect(vi.mocked(vehicleApi.createVehicle).mock.calls[0]![0]).toEqual(newVehicle)
    await waitFor(() => expect(result.current.data?.custom).toEqual([CUSTOM]))
  })

  it('deleteVehicle calls the API and invalidates the list', async () => {
    vi.mocked(vehicleApi.listVehicles).mockResolvedValue({ presets: VEHICLE_PRESETS, custom: [CUSTOM] })
    vi.mocked(vehicleApi.deleteVehicle).mockResolvedValue(undefined)
    const { result } = renderHook(() => useVehicles(), { wrapper: makeWrapper() })
    await waitFor(() => expect(result.current.data).toBeDefined())

    vi.mocked(vehicleApi.listVehicles).mockResolvedValue({ presets: VEHICLE_PRESETS, custom: [] })
    await result.current.deleteVehicle('v1')

    expect(vi.mocked(vehicleApi.deleteVehicle).mock.calls[0]![0]).toBe('v1')
    await waitFor(() => expect(result.current.data?.custom).toEqual([]))
  })
})
