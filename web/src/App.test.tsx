import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import App from './App.tsx'
import { useAppStore } from './state/store.ts'
import { useCaseStore } from './state/caseStore.ts'
import { makeCaseDesignResult, makeResult, makeSolution } from './test/factories.ts'
import type { SolveResult } from './lib/schema.ts'
import * as api from './lib/api.ts'
import * as caseApi from './lib/caseApi.ts'
import * as casesApi from './lib/casesApi.ts'

vi.mock('./lib/api.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/api.ts')>()
  return { ...actual, solveRequest: vi.fn() }
})

vi.mock('./lib/caseApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/caseApi.ts')>()
  return { ...actual, getBoards: vi.fn(), getCasePresets: vi.fn(), designCases: vi.fn() }
})

vi.mock('./lib/casesApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/casesApi.ts')>()
  return { ...actual, listCases: vi.fn() }
})

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  vi.mocked(api.solveRequest).mockReset()
  vi.mocked(caseApi.getBoards).mockReset().mockRejectedValue(new Error('offline'))
  vi.mocked(caseApi.getCasePresets).mockReset().mockRejectedValue(new Error('offline'))
  vi.mocked(caseApi.designCases).mockReset().mockResolvedValue(makeCaseDesignResult())
  vi.mocked(casesApi.listCases).mockReset().mockResolvedValue([])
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

/**
 * Mode switch and routing (task W4, §8): the mode switch lives in the header for both
 * modes. Switching to Case design swaps the whole layout for the case-design shell with
 * W5–W7 placeholder slots; switching back renders the untouched slice 1 layout with its
 * input state intact (a value typed before the switch survives the round trip).
 */
describe('App — mode switch and routing (task W4)', () => {
  it('switching to Case design renders the case panel; switching back renders the pallet panel with state intact', () => {
    render(<App />)

    const lengthInput = screen.getByTestId('case-section').querySelector('#case-length') as HTMLInputElement
    fireEvent.change(lengthInput, { target: { value: '33' } })
    expect(useAppStore.getState().inputs.case.length_mm).not.toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'Case design' }))
    expect(screen.getByTestId('case-input-panel')).toBeInTheDocument()
    expect(screen.queryByTestId('case-section')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Pallet' }))
    expect(screen.queryByTestId('case-input-panel')).not.toBeInTheDocument()
    const restoredInput = screen.getByTestId('case-section').querySelector('#case-length') as HTMLInputElement
    expect(restoredInput.value).toBe('33')
  })

  it('Case design layout exposes placeholder slots for candidates, viewer and notices', async () => {
    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: 'Case design' }))

    expect(document.querySelector('[data-slot="candidates"]')).toBeInTheDocument()
    expect(document.querySelector('[data-slot="viewer"]')).toBeInTheDocument()
    expect(document.querySelector('[data-slot="notices"]')).toBeInTheDocument()
  })
})
