import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useMixedPallet } from './useMixedPallet.ts'
import { useMixedStore } from '../state/mixedStore.ts'
import { MIXED_FIXTURE_RESULT } from '../test/mixedFixtures.ts'
import type { MixedPalletResult } from './mixedSchema.ts'
import { ApiError } from './api.ts'
import * as mixedApi from './mixedApi.ts'

vi.mock('./mixedApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./mixedApi.ts')>()
  return { ...actual, postMixedPallet: vi.fn() }
})

function makeWrapper() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return function wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
}

beforeEach(() => {
  useMixedStore.setState(useMixedStore.getInitialState(), true)
  vi.mocked(mixedApi.postMixedPallet).mockReset()
  vi.useFakeTimers()
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('useMixedPallet', () => {
  it('does not call postMixedPallet before the 300ms debounce elapses', async () => {
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue(MIXED_FIXTURE_RESULT)
    renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100)
    })
    expect(mixedApi.postMixedPallet).not.toHaveBeenCalled()
  })

  it('calls postMixedPallet once the debounce elapses, with the store rows assembled into MixedPalletInputs', async () => {
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue(MIXED_FIXTURE_RESULT)
    renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1))
    const sent = vi.mocked(mixedApi.postMixedPallet).mock.calls[0]![0]
    expect(sent.schema_version).toBe(4)
    expect(sent.skus.map((s) => s.sku_id)).toEqual(['X', 'Y', 'T'])
  })

  it('never calls postMixedPallet when enabled=false (criterion 8 Build-button fallback)', async () => {
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue(MIXED_FIXTURE_RESULT)
    renderHook(() => useMixedPallet(false), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5000)
    })
    expect(mixedApi.postMixedPallet).not.toHaveBeenCalled()
  })

  it('never calls postMixedPallet while the store rows are invalid (missing sku_id)', async () => {
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue(MIXED_FIXTURE_RESULT)
    act(() => {
      const [first] = useMixedStore.getState().rows
      useMixedStore.getState().updateRow(first!.id, { sku_id: '' })
    })
    renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(500)
    })
    expect(mixedApi.postMixedPallet).not.toHaveBeenCalled()
  })

  it('isCurrent is true once a result for the settled inputs has loaded', async () => {
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue(MIXED_FIXTURE_RESULT)
    const { result } = renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    expect(result.current.isCurrent).toBe(false)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(result.current.data).toBeDefined())
    expect(result.current.isCurrent).toBe(true)
    expect(result.current.data?.schema_version).toBe(4)
  })

  it('isCurrent stays false while a newer request supersedes a stale (keepPreviousData) one', async () => {
    let resolveFirst!: (v: MixedPalletResult) => void
    const first = new Promise<MixedPalletResult>((resolve) => {
      resolveFirst = resolve
    })
    vi.mocked(mixedApi.postMixedPallet).mockImplementationOnce(() => first)

    const { result } = renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1))
    resolveFirst(MIXED_FIXTURE_RESULT)
    await act(async () => {
      await Promise.resolve()
    })
    await vi.waitFor(() => expect(result.current.isCurrent).toBe(true))

    let resolveSecond!: (v: MixedPalletResult) => void
    const second = new Promise<MixedPalletResult>((resolve) => {
      resolveSecond = resolve
    })
    vi.mocked(mixedApi.postMixedPallet).mockImplementationOnce(() => second)

    act(() => {
      useMixedStore.getState().setPallet({ ...useMixedStore.getState().pallet, weight_kg: 30 })
    })
    expect(result.current.isCurrent).toBe(false)
    expect(result.current.data).toBeDefined() // stale placeholder still shown

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(2))
    expect(result.current.isCurrent).toBe(false)

    resolveSecond(MIXED_FIXTURE_RESULT)
    await act(async () => {
      await Promise.resolve()
    })
    await vi.waitFor(() => expect(result.current.isCurrent).toBe(true))
  })

  it('surfaces a 4xx error via ApiError without retrying', async () => {
    vi.mocked(mixedApi.postMixedPallet).mockRejectedValue(new ApiError(422, null, 'This order has 25000 cases (limit 20000).'))
    const { result } = renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(result.current.error).not.toBeNull())
    expect(result.current.error).toBeInstanceOf(ApiError)
    expect(result.current.error?.status).toBe(422)
  })

  describe('isLongRunning (mirrors useCaseDesign)', () => {
    it('becomes true once the request has been pending for more than 3s', async () => {
      let resolveFirst!: (v: MixedPalletResult) => void
      const pending = new Promise<MixedPalletResult>((resolve) => {
        resolveFirst = resolve
      })
      vi.mocked(mixedApi.postMixedPallet).mockImplementationOnce(() => pending)

      const { result } = renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      expect(result.current.isFetching).toBe(true)

      await act(async () => {
        await vi.advanceTimersByTimeAsync(3000)
      })
      expect(result.current.isLongRunning).toBe(true)

      resolveFirst(MIXED_FIXTURE_RESULT)
    })
  })
})
