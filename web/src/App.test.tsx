import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, render, screen } from '@testing-library/react'
import App from './App.tsx'
import { useAppStore } from './state/store.ts'
import { makeResult, makeSolution } from './test/factories.ts'
import type { SolveResult } from './lib/schema.ts'
import * as api from './lib/api.ts'

vi.mock('./lib/api.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/api.ts')>()
  return { ...actual, solveRequest: vi.fn() }
})

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  vi.mocked(api.solveRequest).mockReset()
  vi.useFakeTimers()
})

afterEach(() => {
  cleanup()
  window.location.hash = ''
  vi.useRealTimers()
})

/**
 * Results live region (Important #4, §8): a polite `role="status"` region announces
 * "Solving…" while an auto-solve is in flight and "<N> arrangements found" (or the
 * no-fit message) once a *current* (non-placeholder) result lands — so a screen-reader
 * user gets feedback for the app's core auto-solve interaction loop.
 */
describe('App — results live region (Important #4)', () => {
  it('announces "Solving…" while fetching, then the arrangement count once the current result lands', async () => {
    let resolveFirst!: (v: SolveResult) => void
    const pending = new Promise<SolveResult>((resolve) => {
      resolveFirst = resolve
    })
    vi.mocked(api.solveRequest).mockImplementationOnce(() => pending)

    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByTestId('solve-live-region')).toHaveTextContent('Solving…'))

    resolveFirst(makeResult([makeSolution(), makeSolution({ solution_key: 'b' })]))
    await act(async () => {
      await Promise.resolve()
    })
    await vi.waitFor(() => expect(screen.getByTestId('solve-live-region')).toHaveTextContent('2 arrangements found'))
  })

  it('announces the no-fit message when the current result has zero solutions', async () => {
    vi.mocked(api.solveRequest).mockResolvedValue(makeResult([], { infeasible: [{ upright: 'H', reason: 'CASE_TOO_TALL' }] }))

    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })

    await vi.waitFor(() =>
      expect(screen.getByTestId('solve-live-region')).toHaveTextContent('No arrangement fits — see the reasons above.'),
    )
  })

  it('updates the announced count after a re-solve from a changed input', async () => {
    vi.mocked(api.solveRequest).mockResolvedValueOnce(makeResult([makeSolution()]))

    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByTestId('solve-live-region')).toHaveTextContent('1 arrangements found'))

    vi.mocked(api.solveRequest).mockResolvedValueOnce(makeResult([makeSolution(), makeSolution({ solution_key: 'b' })]))
    act(() => {
      useAppStore.getState().setInputs((i) => ({ ...i, case: { ...i.case, weight_kg: 20 } }))
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByTestId('solve-live-region')).toHaveTextContent('2 arrangements found'))
  })

  it('does not announce an arrangement count for placeholder (stale) data while a newer solve is in flight', async () => {
    vi.mocked(api.solveRequest).mockResolvedValueOnce(makeResult([makeSolution()]))
    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByTestId('solve-live-region')).toHaveTextContent('1 arrangements found'))

    let resolveSecond!: (v: SolveResult) => void
    const pending = new Promise<SolveResult>((resolve) => {
      resolveSecond = resolve
    })
    vi.mocked(api.solveRequest).mockImplementationOnce(() => pending)
    act(() => {
      useAppStore.getState().setInputs((i) => ({ ...i, case: { ...i.case, weight_kg: 20 } }))
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })

    // keepPreviousData is still showing the stale 1-solution result, but the live
    // region must say "Solving…", not repeat the stale count.
    await vi.waitFor(() => expect(screen.getByTestId('solve-live-region')).toHaveTextContent('Solving…'))

    resolveSecond(makeResult([makeSolution(), makeSolution({ solution_key: 'b' })]))
    await act(async () => {
      await Promise.resolve()
    })
    await vi.waitFor(() => expect(screen.getByTestId('solve-live-region')).toHaveTextContent('2 arrangements found'))
  })
})
