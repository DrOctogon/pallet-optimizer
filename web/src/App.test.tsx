import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import App from './App.tsx'
import { useAppStore } from './state/store.ts'
import { useCaseStore } from './state/caseStore.ts'
import { makeResult, makeSolution } from './test/factories.ts'
import { makeCaseDesignResultV3 } from './test/factories.ts'
import { makeCandidateV3 } from './test/caseFactories.ts'
import type { SolveResult } from './lib/schema.ts'
import * as api from './lib/api.ts'
import * as caseApi from './lib/caseApi.ts'
import * as casesApi from './lib/casesApi.ts'
import * as shippingApi from './lib/shippingApi.ts'
import { F1_HANDLING_UNIT } from './test/shippingFixtures.ts'

vi.mock('./lib/api.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/api.ts')>()
  return { ...actual, solveRequest: vi.fn() }
})

vi.mock('./lib/caseApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/caseApi.ts')>()
  return { ...actual, getBoards: vi.fn(), getCasePresets: vi.fn(), designCases: vi.fn() }
})

// Phase 6: the freight/parcel panels call useEstimate (no network in these tests). Default to
// "no estimate yet"; the handling-unit label test echoes the request's refs back.
vi.mock('./lib/shippingApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/shippingApi.ts')>()
  return { ...actual, useEstimate: vi.fn(() => ({ data: undefined, isLoading: false, error: null, fingerprint: null })) }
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
  vi.mocked(caseApi.designCases).mockReset().mockResolvedValue(makeCaseDesignResultV3())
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
 * Single Pallet view toggle (Important bug, fix round 1): `PalletAppBody` and `Viewer3D`
 * used to each render their own `role="group" aria-label="Pallet view"` toggle bound to
 * the same `palletView` store field — a duplicate landmark/controls pair for assistive
 * tech. Exactly one must exist, in both pallet and vehicle views, and it must still let
 * the user switch back from On vehicle to On pallet.
 */
describe('App — single Pallet view toggle (bug 1)', () => {
  it('renders exactly one Pallet view toggle in pallet view and in vehicle view, and toggles both ways', async () => {
    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })

    expect(screen.getAllByRole('group', { name: 'Pallet view' })).toHaveLength(1)
    expect(screen.getByRole('button', { name: 'On pallet' })).toHaveAttribute('aria-pressed', 'true')

    fireEvent.click(screen.getByRole('button', { name: 'On vehicle' }))
    expect(screen.getAllByRole('group', { name: 'Pallet view' })).toHaveLength(1)
    expect(screen.getByRole('button', { name: 'On vehicle' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByTestId('vehicle-empty')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'On pallet' }))
    expect(screen.getAllByRole('group', { name: 'Pallet view' })).toHaveLength(1)
    expect(screen.getByRole('button', { name: 'On pallet' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.queryByTestId('vehicle-empty')).not.toBeInTheDocument()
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

  it('Case design layout renders the real candidate table/notices/viewer (not W4 placeholders)', async () => {
    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: 'Case design' }))

    // W5/W6/W7 wiring: CaseViewer3D's empty state, CaseNotices' "nothing ranked" state
    // (the default starter inputs' search sizing has no mocked candidates), and the
    // candidate table area (rendered only once a result exists) all replace W4's
    // `data-slot` placeholders.
    expect(document.querySelector('[data-slot="candidates"]')).not.toBeInTheDocument()
    expect(document.querySelector('[data-slot="viewer"]')).not.toBeInTheDocument()
    expect(document.querySelector('[data-slot="notices"]')).not.toBeInTheDocument()
    expect(screen.getByText('Select a candidate to see it in 3D.')).toBeInTheDocument()

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByTestId('notice-nothing-ranked')).toBeInTheDocument())
  })
})

/**
 * Concerns follow-up (task W4, controller ruling a): the "Pallet and constraints"
 * section's `<PalletPicker/>` must read/write `useCaseStore.inputs.pallet` in Case mode,
 * never `useAppStore.inputs.pallet` — and the reverse must hold in Pallet mode. Both
 * stores start with the same default GMA pallet (§4.4/4.5), so a change in one store
 * that leaves the other at its original value is the only way to tell them apart.
 */
describe('App — Case mode "Pallet and constraints" binds to the case store, not useAppStore', () => {
  it('selecting a different pallet in Case mode updates caseStore and leaves useAppStore untouched', () => {
    render(<App />)
    const initialAppPallet = useAppStore.getState().inputs.pallet
    const initialCasePallet = useCaseStore.getState().inputs.pallet
    expect(initialCasePallet).toEqual(initialAppPallet) // same starter default (GMA), per caseDefaults.ts

    fireEvent.click(screen.getByRole('button', { name: 'Case design' }))
    const select = screen.getByTestId('case-pallet-section').querySelector('#pallet-select') as HTMLSelectElement
    const otherOption = Array.from(select.options).find((o) => o.value !== select.value)!
    fireEvent.change(select, { target: { value: otherOption.value } })

    expect(useCaseStore.getState().inputs.pallet).not.toEqual(initialCasePallet)
    expect(useAppStore.getState().inputs.pallet).toEqual(initialAppPallet)
  })

  it('editing a pallet dimension in Case mode updates caseStore and leaves useAppStore untouched', () => {
    render(<App />)
    const initialAppPallet = useAppStore.getState().inputs.pallet

    fireEvent.click(screen.getByRole('button', { name: 'Case design' }))
    const lengthInput = screen.getByTestId('case-pallet-section').querySelector('#pallet-length') as HTMLInputElement
    fireEvent.change(lengthInput, { target: { value: '55' } })

    expect(useCaseStore.getState().inputs.pallet.length_mm).not.toBe(initialAppPallet.length_mm)
    expect(useAppStore.getState().inputs.pallet).toEqual(initialAppPallet)
  })

  it('editing a pallet dimension in Pallet mode updates useAppStore and leaves caseStore untouched (vice versa)', () => {
    render(<App />)
    const initialCasePallet = useCaseStore.getState().inputs.pallet

    const lengthInput = screen.getByTestId('pallet-section').querySelector('#pallet-length') as HTMLInputElement
    fireEvent.change(lengthInput, { target: { value: '55' } })

    expect(useAppStore.getState().inputs.pallet.length_mm).not.toBe(initialCasePallet.length_mm)
    expect(useCaseStore.getState().inputs.pallet).toEqual(initialCasePallet)
  })
})

/**
 * Concerns follow-up (task W4, controller ruling b): `useSolve`'s `enabled` gate (§8)
 * reads only `useAppStore.fieldErrors` to decide whether slice 1 may auto-solve. Before
 * this fix, every `useNumberField` call — including Case Designer's — stored its local
 * syntax error in that same map, so a bad value typed into a Case-mode field would wedge
 * Pallet mode's solve gate off even though the Pallet-mode inputs were untouched and
 * valid. Each store now keeps its own `fieldErrors`.
 */
describe('App — Case-mode field errors do not leak into slice 1\'s fieldErrors bookkeeping', () => {
  it('a bad value in a Case-mode field sets caseStore.fieldErrors, not useAppStore.fieldErrors', () => {
    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: 'Case design' }))
    const input = screen.getByLabelText('Max load height') as HTMLInputElement
    fireEvent.change(input, { target: { value: 'abc' } })

    expect(useCaseStore.getState().fieldErrors['case-constraint-max-height']).toBeTruthy()
    expect(useAppStore.getState().fieldErrors).toEqual({})
  })

  it('a bad value in a Pallet-mode field sets useAppStore.fieldErrors, not caseStore.fieldErrors (vice versa)', () => {
    render(<App />)
    const input = screen.getByTestId('limits-section').querySelector('#limit-max-height') as HTMLInputElement
    fireEvent.change(input, { target: { value: 'abc' } })

    expect(useAppStore.getState().fieldErrors['limit-max-height']).toBeTruthy()
    expect(useCaseStore.getState().fieldErrors).toEqual({})
  })

  it('a stray Case-mode field error does not disable slice 1\'s auto-solve', async () => {
    vi.mocked(api.solveRequest).mockResolvedValueOnce(makeResult([makeSolution()]))
    render(<App />)

    fireEvent.click(screen.getByRole('button', { name: 'Case design' }))
    const input = screen.getByLabelText('Max load height') as HTMLInputElement
    fireEvent.change(input, { target: { value: 'abc' } })
    expect(useCaseStore.getState().fieldErrors['case-constraint-max-height']).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Pallet' }))
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByTestId('solve-live-region')).toHaveTextContent('1 arrangements found'))
  })
})

/**
 * App wiring — CaseNotices' buttons reach CaseInputPanel's real state (task W7, controller
 * addition): "Open Limits" expands the Limits disclosure, and "Switch to Search" (from the
 * empty-library notice) flips the visible Sizing tab back to Search — both via
 * `useCaseStore`, not a local fallback that can't reach another component's state.
 */
describe('App — CaseNotices buttons wire into CaseInputPanel\'s real disclosure/tab state', () => {
  it('"Open Limits" (nothing-ranked notice) expands the Limits disclosure', async () => {
    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: 'Case design' }))
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByTestId('notice-nothing-ranked')).toBeInTheDocument())

    expect(screen.queryByLabelText('Max case gross weight')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Open Limits' }))

    expect(screen.getByLabelText('Max case gross weight')).toBeInTheDocument()
    expect(useCaseStore.getState().limitsOpen).toBe(true)
  })

  it('"Search" (empty-library notice) switches the visible Sizing tab back to Search', async () => {
    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: 'Case design' }))
    fireEvent.click(screen.getByRole('tab', { name: 'My cases' }))
    await vi.waitFor(() => expect(screen.getByTestId('notice-empty-library')).toBeInTheDocument())

    fireEvent.click(screen.getByRole('button', { name: 'Search' }))

    expect(useCaseStore.getState().inputs.sizing.kind).toBe('search')
    expect(screen.getByRole('tab', { name: 'Search' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByTestId('sizing-search')).toBeInTheDocument()
  })
})

/**
 * App wiring — the selected candidate feeds `CaseViewer3D` (task W7): once a design
 * result with candidates lands and one is selected, `CaseViewer3D` receives the real
 * candidate/product/case spec instead of its "no candidate" empty state.
 */
describe('App — CaseViewer3D receives the selected candidate from the design result', () => {
  it('shows the 3D empty state before any result, then the toolbar once a candidate is selected', async () => {
    vi.mocked(caseApi.designCases).mockResolvedValue(makeCaseDesignResultV3({ candidates: [makeCandidateV3()] }))
    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: 'Case design' }))

    expect(screen.getByText('Select a candidate to see it in 3D.')).toBeInTheDocument()

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByTestId('case-viewer3d')).toBeInTheDocument())
    expect(useCaseStore.getState().selectedKey).toBe('rsc|c|4000|2,2,4|0|408000x158000x216000|12|H')
  })
})

/**
 * Fix round 1, Critical #1 (task-W7-review.md): `TopBar.tsx:52` dropped `isCurrent` when
 * dispatching to `CaseActions`, so the real `isCurrent` computed by `App.tsx`'s one
 * `useCaseDesign()` call never reached it — `CaseActions` fell back to its own
 * `isCurrent = true` default and Share/PDF stayed enabled even while a newer debounced
 * case-design request was in flight. This renders the real `App` (not `CaseActions`
 * directly, which is how the bug went undetected) to exercise the whole
 * `App → TopBar → CaseActions` composition.
 */
describe('App — Case mode Share/PDF are disabled while the design result is not current (Fix round 1, Critical #1)', () => {
  it('disables Share link and PDF during the debounce window after an input change, then re-enables once current again', async () => {
    vi.mocked(caseApi.designCases).mockResolvedValue(makeCaseDesignResultV3({ candidates: [makeCandidateV3()] }))
    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: 'Case design' }))

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(useCaseStore.getState().selectedKey).not.toBeNull())

    expect(screen.getByRole('button', { name: 'Share link' })).not.toBeDisabled()
    expect(screen.getByRole('button', { name: 'PDF' })).not.toBeDisabled()

    // Mutate `inputs` directly on the store (bypassing `patchInputs`/`setInputs`, which
    // also clear `selectedKey` as a side effect of a real field edit) so the *only* thing
    // that changes is the design result's currency — isolating the `isCurrent` gate from
    // the separate "no selection" gate, which would mask this regression otherwise.
    act(() => {
      const s = useCaseStore.getState()
      useCaseStore.setState({ inputs: { ...s.inputs, product: { ...s.inputs.product, weight_kg: s.inputs.product.weight_kg + 1 } } })
    })

    expect(useCaseStore.getState().selectedKey).not.toBeNull()
    expect(screen.getByRole('button', { name: 'Share link' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PDF' })).toBeDisabled()

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Share link' })).not.toBeDisabled())
    expect(screen.getByRole('button', { name: 'PDF' })).not.toBeDisabled()
  })
})

/**
 * No retry on client 4xx errors (Important bug, fix round 1): the shared `QueryClient`
 * (`App.tsx`) used to rely on react-query's default `retry` (3 attempts with backoff),
 * which also retries a permanent validation error — e.g. a 422 — turning an instantly
 * rejected request into a ~7s delay plus 3 extra failed network calls before the error
 * ever surfaces. `retry` must give up immediately for any `ApiError` with a 4xx status,
 * while still retrying network errors and 5xx up to the existing default of 3 attempts.
 */
describe('App — shared QueryClient does not retry client 4xx errors (bug 2)', () => {
  it('surfaces a 422 after exactly one request, with no retry backoff delay', async () => {
    vi.mocked(api.solveRequest).mockRejectedValue(new api.ApiError(422, { detail: [] }, 'over the limit of 30,000'))
    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(50)
    })
    // No real delay needed: a 4xx must not wait out any retry backoff before erroring.
    expect(api.solveRequest).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('alert')).toHaveTextContent("Couldn't calculate: over the limit of 30,000")

    // Advancing well past the default backoff window (~1s + 2s + 4s) must not add calls.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(8000)
    })
    expect(api.solveRequest).toHaveBeenCalledTimes(1)
  })

  it('still retries a transient 503 up to the default 3 times', async () => {
    vi.mocked(api.solveRequest).mockRejectedValue(new api.ApiError(503, null, 'server unavailable'))
    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(8000)
    })
    expect(api.solveRequest).toHaveBeenCalledTimes(4)
    expect(screen.getByRole('alert')).toHaveTextContent("Couldn't calculate: server unavailable")
  })
})

/** Controller ego-lite pass (1920 px): the Pallet freight panel's handling-unit row showed
 * the raw solution key (e.g. "H|two_block|column"). It must read as a human label. */
describe('App — Pallet freight panel handling-unit label', () => {
  it('labels the selected pallet "Selected pallet", never the raw solution key', async () => {
    vi.mocked(api.solveRequest).mockResolvedValue(makeResult([makeSolution({ solution_key: 'H|two_block|column' })]))
    vi.mocked(shippingApi.useEstimate).mockImplementation(((request: { handling_units?: { ref: string; count: number }[] } | null) => ({
      data: request?.handling_units
        ? { packages: [], handling_units: request.handling_units.map((h) => ({ ...F1_HANDLING_UNIT, ref: h.ref, count: h.count })), shipment: null }
        : undefined,
      isLoading: false,
      error: null,
      fingerprint: 'fp',
    })) as unknown as typeof shippingApi.useEstimate)
    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByTestId('freight-panel')).toBeInTheDocument())
    const panel = screen.getByTestId('freight-panel')
    await vi.waitFor(() => expect(screen.getByTestId('handling-unit-table')).toBeInTheDocument())
    expect(panel).toHaveTextContent('Selected pallet')
    expect(panel).not.toHaveTextContent('H|two_block|column')
  })
})
