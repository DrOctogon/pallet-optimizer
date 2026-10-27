import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useCaseDesign } from './useCaseDesign.ts'
import { useCaseStore } from '../state/caseStore.ts'
import { makeCaseDesignResultV3 } from '../test/factories.ts'
import type { CaseDesignResultV3 } from './caseSchemaV3.ts'
import { ApiError } from './api.ts'
import * as caseApi from './caseApi.ts'

vi.mock('./caseApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./caseApi.ts')>()
  return { ...actual, designCases: vi.fn() }
})

function makeWrapper() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return function wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
}

beforeEach(() => {
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  vi.mocked(caseApi.designCases).mockReset()
  vi.useFakeTimers()
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('useCaseDesign', () => {
  it('does not call designCases before the 300ms debounce elapses', async () => {
    vi.mocked(caseApi.designCases).mockResolvedValue(makeCaseDesignResultV3())
    renderHook(() => useCaseDesign(), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100)
    })
    expect(caseApi.designCases).not.toHaveBeenCalled()
  })

  it('calls designCases once the debounce elapses, with the store\'s v3 inputs', async () => {
    vi.mocked(caseApi.designCases).mockResolvedValue(makeCaseDesignResultV3())
    renderHook(() => useCaseDesign(), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(caseApi.designCases).toHaveBeenCalledTimes(1))
    const sentInputs = vi.mocked(caseApi.designCases).mock.calls[0]![0]
    expect(sentInputs.schema_version).toBe(3)
    expect(sentInputs.inner).toBeNull()
  })

  it('isCurrent is true once a v3 result for the settled inputs has loaded', async () => {
    vi.mocked(caseApi.designCases).mockResolvedValue(makeCaseDesignResultV3())
    const { result } = renderHook(() => useCaseDesign(), { wrapper: makeWrapper() })
    expect(result.current.isCurrent).toBe(false)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(result.current.data).toBeDefined())
    expect(result.current.isCurrent).toBe(true)
    expect(result.current.data?.schema_version).toBe(3)
  })

  it('isCurrent is false during the debounce window and while the request is in flight (review focus 5)', async () => {
    let resolveFirst!: (v: CaseDesignResultV3) => void
    const first = new Promise<CaseDesignResultV3>((resolve) => {
      resolveFirst = resolve
    })
    vi.mocked(caseApi.designCases).mockImplementationOnce(() => first)

    const { result } = renderHook(() => useCaseDesign(), { wrapper: makeWrapper() })

    // Within the debounce window: no request yet, not current.
    expect(result.current.isCurrent).toBe(false)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(200)
    })
    expect(caseApi.designCases).not.toHaveBeenCalled()
    expect(result.current.isCurrent).toBe(false)

    // Debounce elapses: the request is in flight (pending), still not current.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100)
    })
    await vi.waitFor(() => expect(caseApi.designCases).toHaveBeenCalledTimes(1))
    expect(result.current.isFetching).toBe(true)
    expect(result.current.isCurrent).toBe(false)

    // Resolves: now current.
    resolveFirst(makeCaseDesignResultV3())
    await act(async () => {
      await Promise.resolve()
    })
    await vi.waitFor(() => expect(result.current.isCurrent).toBe(true))

    // Change inputs: a second request starts. While it's debouncing and in flight, the old
    // (stale) result is still rendered via keepPreviousData — isCurrent must stay false for
    // that stale data, not just for "no data yet" (this is what the settled + stableKey guard
    // catches that a naive `data !== undefined && !isPlaceholderData` check would miss).
    let resolveSecond!: (v: CaseDesignResultV3) => void
    const second = new Promise<CaseDesignResultV3>((resolve) => {
      resolveSecond = resolve
    })
    vi.mocked(caseApi.designCases).mockImplementationOnce(() => second)

    act(() => {
      useCaseStore.getState().patchInputs({ pallet: { ...useCaseStore.getState().inputs.pallet, weight_kg: 30 } })
    })
    expect(result.current.isCurrent).toBe(false)
    expect(result.current.data).toBeDefined() // stale data still shown

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(caseApi.designCases).toHaveBeenCalledTimes(2))
    expect(result.current.data).toBeDefined() // still the stale placeholder
    expect(result.current.isCurrent).toBe(false)

    resolveSecond(makeCaseDesignResultV3())
    await act(async () => {
      await Promise.resolve()
    })
    await vi.waitFor(() => expect(result.current.isCurrent).toBe(true))
  })

  describe('422 on ["inner","sizing"] (brief: "useCaseDesign puts a 422 detail ... into caseStore.fieldErrors")', () => {
    it('sets caseStore.fieldErrors["inner.sizing"] from the detail message, as sent', async () => {
      const body = {
        detail: [{ loc: ['body', 'inner', 'sizing'], msg: 'Value error, this would check up to 40,000 combinations', type: 'value_error' }],
      }
      vi.mocked(caseApi.designCases).mockRejectedValue(new ApiError(422, body, 'this would check up to 40,000 combinations'))
      renderHook(() => useCaseDesign(), { wrapper: makeWrapper() })

      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      await vi.waitFor(() => expect(caseApi.designCases).toHaveBeenCalledTimes(1))
      await vi.waitFor(() =>
        expect(useCaseStore.getState().fieldErrors['inner.sizing']).toBe('this would check up to 40,000 combinations'),
      )
    })

    it('clears caseStore.fieldErrors["inner.sizing"] on the next input change', async () => {
      const body = {
        detail: [{ loc: ['body', 'inner', 'sizing'], msg: 'Value error, too many combinations', type: 'value_error' }],
      }
      vi.mocked(caseApi.designCases).mockRejectedValue(new ApiError(422, body, 'too many combinations'))
      renderHook(() => useCaseDesign(), { wrapper: makeWrapper() })

      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      await vi.waitFor(() => expect(useCaseStore.getState().fieldErrors['inner.sizing']).toBe('too many combinations'))

      vi.mocked(caseApi.designCases).mockResolvedValue(makeCaseDesignResultV3())
      act(() => {
        useCaseStore.getState().patchInputs({ pallet: { ...useCaseStore.getState().inputs.pallet, weight_kg: 31 } })
      })

      expect(useCaseStore.getState().fieldErrors['inner.sizing']).toBeUndefined()
    })

    it('does not set the field error for a 422 on an unrelated field', async () => {
      const body = {
        detail: [{ loc: ['body', 'case'], msg: 'Value error, case is too small', type: 'value_error' }],
      }
      vi.mocked(caseApi.designCases).mockRejectedValue(new ApiError(422, body, 'case is too small'))
      renderHook(() => useCaseDesign(), { wrapper: makeWrapper() })

      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      await vi.waitFor(() => expect(caseApi.designCases).toHaveBeenCalledTimes(1))
      expect(useCaseStore.getState().fieldErrors['inner.sizing']).toBeUndefined()
    })
  })

  describe('isLongRunning (task W8, controller ruling R11)', () => {
    it('stays false for the first 3s of an in-flight request', async () => {
      let resolveFirst!: (v: CaseDesignResultV3) => void
      const first = new Promise<CaseDesignResultV3>((resolve) => {
        resolveFirst = resolve
      })
      vi.mocked(caseApi.designCases).mockImplementationOnce(() => first)

      const { result } = renderHook(() => useCaseDesign(), { wrapper: makeWrapper() })
      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      expect(result.current.isFetching).toBe(true)

      await act(async () => {
        await vi.advanceTimersByTimeAsync(2999)
      })
      expect(result.current.isLongRunning).toBe(false)

      resolveFirst(makeCaseDesignResultV3())
    })

    it('becomes true once the request has been pending for more than 3s', async () => {
      let resolveFirst!: (v: CaseDesignResultV3) => void
      const first = new Promise<CaseDesignResultV3>((resolve) => {
        resolveFirst = resolve
      })
      vi.mocked(caseApi.designCases).mockImplementationOnce(() => first)

      const { result } = renderHook(() => useCaseDesign(), { wrapper: makeWrapper() })
      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      expect(result.current.isFetching).toBe(true)

      await act(async () => {
        await vi.advanceTimersByTimeAsync(3000)
      })
      expect(result.current.isLongRunning).toBe(true)

      resolveFirst(makeCaseDesignResultV3())
    })

    it('clears once the request resolves', async () => {
      let resolveFirst!: (v: CaseDesignResultV3) => void
      const first = new Promise<CaseDesignResultV3>((resolve) => {
        resolveFirst = resolve
      })
      vi.mocked(caseApi.designCases).mockImplementationOnce(() => first)

      const { result } = renderHook(() => useCaseDesign(), { wrapper: makeWrapper() })
      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      await act(async () => {
        await vi.advanceTimersByTimeAsync(3500)
      })
      expect(result.current.isLongRunning).toBe(true)

      resolveFirst(makeCaseDesignResultV3())
      await act(async () => {
        await Promise.resolve()
      })
      await vi.waitFor(() => expect(result.current.isLongRunning).toBe(false))
    })

    it('clears and restarts when inputs change mid-flight, before the old request settled', async () => {
      let resolveFirst!: (v: CaseDesignResultV3) => void
      const first = new Promise<CaseDesignResultV3>((resolve) => {
        resolveFirst = resolve
      })
      vi.mocked(caseApi.designCases).mockImplementationOnce(() => first)

      const { result } = renderHook(() => useCaseDesign(), { wrapper: makeWrapper() })
      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      await act(async () => {
        await vi.advanceTimersByTimeAsync(3500)
      })
      expect(result.current.isLongRunning).toBe(true)

      const second = new Promise<CaseDesignResultV3>(() => {
        // never resolves within this test
      })
      vi.mocked(caseApi.designCases).mockImplementationOnce(() => second)
      act(() => {
        useCaseStore.getState().patchInputs({ pallet: { ...useCaseStore.getState().inputs.pallet, weight_kg: 33 } })
      })

      // Still mid-debounce: the superseding request hasn't actually started yet, so the old
      // (still genuinely in-flight) request's notice must not flicker off on every keystroke.
      expect(result.current.isLongRunning).toBe(true)

      // Debounce settles on the new inputs: a genuinely new request begins, so the old
      // request's already-elapsed time must not carry over to it.
      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      expect(result.current.isLongRunning).toBe(false)

      await act(async () => {
        await vi.advanceTimersByTimeAsync(3500)
      })
      expect(result.current.isLongRunning).toBe(true)

      resolveFirst(makeCaseDesignResultV3())
    })

    it('stays false when the request errors before 3s elapses', async () => {
      vi.mocked(caseApi.designCases).mockRejectedValueOnce(new ApiError(500, null, 'boom'))

      const { result } = renderHook(() => useCaseDesign(), { wrapper: makeWrapper() })
      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      await vi.waitFor(() => expect(result.current.error).not.toBeNull())

      await act(async () => {
        await vi.advanceTimersByTimeAsync(10000)
      })
      expect(result.current.isLongRunning).toBe(false)
    })
  })
})
