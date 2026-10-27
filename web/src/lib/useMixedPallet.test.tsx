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

/** Sets the store to a single valid row (SKU `X`'s default dims) with the given qty, so a
 * test can hit an exact total-case count without fighting the three-row starter default. */
function setSingleRowWithQty(qty: number) {
  const base = useMixedStore.getState().rows[0]!
  useMixedStore.getState().setRows([{ ...base, qty: { raw: String(qty), value: qty } }])
}

// --- Appended by task W8 (controller ruling R23: criterion 8 Build-pallets button fallback) ---

describe('R23 — MIXED_AUTORUN_MAX_CASES threshold (3,999 / 4,000 / 4,001 cases)', () => {
  it('auto-runs at 3,999 total cases (below the threshold)', async () => {
    setSingleRowWithQty(3999)
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue(MIXED_FIXTURE_RESULT)
    renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1))
  })

  it('auto-runs at exactly 4,000 total cases (at the threshold, still "at or below")', async () => {
    setSingleRowWithQty(4000)
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue(MIXED_FIXTURE_RESULT)
    renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1))
  })

  it('does NOT auto-run at 4,001 total cases (above the threshold), even after a long wait', async () => {
    setSingleRowWithQty(4001)
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue(MIXED_FIXTURE_RESULT)
    renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5000)
    })
    expect(mixedApi.postMixedPallet).not.toHaveBeenCalled()
  })

  it('exposes totalCases and isLargeOrder derived from the store rows', () => {
    setSingleRowWithQty(4001)
    const { result } = renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    expect(result.current.totalCases).toBe(4001)
    expect(result.current.isLargeOrder).toBe(true)
  })

  it('isLargeOrder is false at exactly 4,000 cases', () => {
    setSingleRowWithQty(4000)
    const { result } = renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    expect(result.current.isLargeOrder).toBe(false)
  })
})

describe('R23 — armBuild lets one build run for a large order, then disarms itself', () => {
  it('a large order only calls postMixedPallet after armBuild(), and only once', async () => {
    setSingleRowWithQty(4001)
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue(MIXED_FIXTURE_RESULT)
    renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    expect(mixedApi.postMixedPallet).not.toHaveBeenCalled()

    act(() => {
      useMixedStore.getState().armBuild()
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1))
  })

  it('disarms buildArmed once the armed fetch starts', async () => {
    setSingleRowWithQty(4001)
    let resolveFirst!: (v: MixedPalletResult) => void
    const pending = new Promise<MixedPalletResult>((resolve) => {
      resolveFirst = resolve
    })
    vi.mocked(mixedApi.postMixedPallet).mockImplementationOnce(() => pending)
    useMixedStore.getState().armBuild()

    renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1))
    await vi.waitFor(() => expect(useMixedStore.getState().buildArmed).toBe(false))

    resolveFirst(MIXED_FIXTURE_RESULT)
  })
})

describe('R23 — stale state: an edit after a large-order build does not auto-run again', () => {
  it('goes stale on edit and stays stale (no second fetch) until armBuild() is called again', async () => {
    setSingleRowWithQty(4001)
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue(MIXED_FIXTURE_RESULT)
    useMixedStore.getState().armBuild()

    const { result } = renderHook(() => useMixedPallet(true), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(result.current.isCurrent).toBe(true))
    expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1)
    expect(useMixedStore.getState().buildArmed).toBe(false)

    // Edit again: goes stale immediately, and the debounce settling on the new inputs must
    // not trigger a second auto-fetch (buildArmed is false again, order is still large).
    act(() => {
      useMixedStore.getState().setPallet({ ...useMixedStore.getState().pallet, weight_kg: 30 })
    })
    expect(result.current.isCurrent).toBe(false)

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1) // still just the one armed call
    expect(result.current.isCurrent).toBe(false) // still stale

    // Pressing "Build pallets" again runs exactly one more build.
    act(() => {
      useMixedStore.getState().armBuild()
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(2))
    await vi.waitFor(() => expect(result.current.isCurrent).toBe(true))

    // W8-M2 (review finding, fixed under W9/R27.5): the second armed build must actually
    // carry the edited inputs (the `pallet.weight_kg: 30` change above), not a stale/cached
    // payload — a positive check on the second call's body, not just the call count.
    expect(vi.mocked(mixedApi.postMixedPallet).mock.calls[1]![0].pallet.weight_kg).toBe(30)
  })
})
