import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useSolve } from './useSolve.ts'
import { useAppStore } from '../state/store.ts'
import { makeResult } from '../test/factories.ts'
import type { SolveResult } from './schema.ts'
import * as api from './api.ts'

vi.mock('./api.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./api.ts')>()
  return { ...actual, solveRequest: vi.fn() }
})

function makeWrapper() {
  const client = new QueryClient()
  return function wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
}

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  vi.mocked(api.solveRequest).mockReset()
  vi.useFakeTimers()
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('useSolve', () => {
  it('does not call solveRequest before the 300ms debounce elapses', async () => {
    vi.mocked(api.solveRequest).mockResolvedValue(makeResult())
    renderHook(() => useSolve(), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100)
    })
    expect(api.solveRequest).not.toHaveBeenCalled()
  })

  it('calls solveRequest once the debounce elapses, for enabled valid inputs', async () => {
    vi.mocked(api.solveRequest).mockResolvedValue(makeResult())
    renderHook(() => useSolve(), { wrapper: makeWrapper() })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(api.solveRequest).toHaveBeenCalledTimes(1))
  })

  it('is disabled when a field error is present, and never calls solveRequest', async () => {
    act(() => {
      useAppStore.getState().setFieldError('case-length', 'bad input')
    })
    const { result } = renderHook(() => useSolve(), { wrapper: makeWrapper() })
    expect(result.current.enabled).toBe(false)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    expect(api.solveRequest).not.toHaveBeenCalled()
  })

  it('is disabled when inputs fail schema validation', () => {
    act(() => {
      useAppStore.getState().setInputs((i) => ({
        ...i,
        constraints: { ...i.constraints, max_load_height_mm: i.pallet.height_mm },
      }))
    })
    const { result } = renderHook(() => useSolve(), { wrapper: makeWrapper() })
    expect(result.current.enabled).toBe(false)
  })

  it('renders the response matching the latest inputs when an earlier request resolves later', async () => {
    let resolveFirst!: (v: SolveResult) => void
    let resolveSecond!: (v: SolveResult) => void
    const first = new Promise<SolveResult>((resolve) => {
      resolveFirst = resolve
    })
    const second = new Promise<SolveResult>((resolve) => {
      resolveSecond = resolve
    })
    vi.mocked(api.solveRequest).mockImplementationOnce(() => first).mockImplementationOnce(() => second)

    const { result } = renderHook(() => useSolve(), { wrapper: makeWrapper() })

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(api.solveRequest).toHaveBeenCalledTimes(1))

    act(() => {
      useAppStore.getState().setInputs((i) => ({ ...i, case: { ...i.case, weight_kg: 15 } }))
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(api.solveRequest).toHaveBeenCalledTimes(2))

    const firstResult = makeResult(undefined, { timings_ms: { total: 1 } })
    const secondResult = makeResult(undefined, { timings_ms: { total: 2 } })

    // Second (newer) request resolves first; first (stale) request resolves after.
    resolveSecond(secondResult)
    await act(async () => {
      await Promise.resolve()
    })
    await vi.waitFor(() => expect(result.current.data).toEqual(secondResult))

    resolveFirst(firstResult)
    await act(async () => {
      await Promise.resolve()
    })
    expect(result.current.data).toEqual(secondResult)
  })
})
