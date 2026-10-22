import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { CaseViewer3D } from './CaseViewer3D.tsx'
import { useCaseStore } from '../../state/caseStore.ts'
import * as api from '../../lib/api.ts'
import { makeResult, makeSolution } from '../../test/factories.ts'
import type { Candidate } from '../../lib/caseSchema.ts'

vi.mock('../../lib/api.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/api.ts')>()
  return { ...actual, solveRequest: vi.fn() }
})

function makeCandidate(overrides?: Partial<Candidate>): Candidate {
  const base: Candidate = {
    candidate_key: 'rsc|c|4000|2,2,4|0|400x150x200|12|H',
    rank: 1,
    source: 'search',
    library_case_id: null,
    arrangement: { nx: 4, ny: 3, nz: 1, product_axes: ['L', 'W', 'H'] },
    units_per_case: 12,
    inside_mm: { length: 400, width: 150, height: 200 },
    outside_mm: { length: 408, width: 158, height: 216 },
    blank_mm: { length: 1151, height: 355 },
    board_area_m2: 0.408605,
    board_weight_kg: 0.19678,
    gross_weight_kg: 6.197,
    case_fill: 1,
    pallet_case: { id: null, length_mm: 408, width_mm: 158, height_mm: 216, weight_kg: 6.197, allowed_upright: ['H'] },
    pallet: {
      solution_key: 'H|column|column',
      family: 'pinwheel',
      cases_per_layer: 17,
      layers: 6,
      cases_per_pallet: 102,
      upright: 'H',
      proven_optimal: true,
      cube_efficiency: 0.7,
      load_height_mm: 1296,
      gross_weight_kg: 632.094,
      limiting_factor: 'height',
    },
    units_per_pallet: 1224,
    upper_bound_units: 1224,
    board_area_per_unit_m2: 0.03405,
    board_weight_per_unit_g: 16.4,
    best_tradeoff: true,
    warnings: [],
  }
  return { ...base, ...overrides }
}

const PRODUCT = { name: '', length_mm: 100, width_mm: 50, height_mm: 200, weight_kg: 0.5, allowed_upright: ['H' as const] }
const CASE_SPEC = {
  style: 'rsc' as const,
  board: { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
  allowances: null,
  blank: { joint_mm: 35, flap_gap_mm: 3 },
  dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
  rounding_mm: 1,
  allowed_upright: ['H' as const],
}

function wrapperFor(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
}

function renderViewer(candidate: Candidate | undefined) {
  const client = new QueryClient()
  return { client, ...render(<CaseViewer3D candidate={candidate} product={PRODUCT} caseSpec={CASE_SPEC} />, { wrapper: wrapperFor(client) }) }
}

beforeEach(() => {
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  vi.mocked(api.solveRequest).mockReset().mockResolvedValue(makeResult([makeSolution({ solution_key: 'H|column|column' })]))
})

afterEach(() => {
  cleanup()
})

describe('CaseViewer3D — empty state', () => {
  it('shows a prompt to select a candidate when none is selected', () => {
    renderViewer(undefined)
    expect(screen.getByText(/select a candidate/i)).toBeInTheDocument()
  })
})

describe('CaseViewer3D — view toggle', () => {
  it('defaults to "In case" and shows the WebGL-unavailable message (jsdom has no WebGL)', () => {
    renderViewer(makeCandidate())
    expect(screen.getByRole('button', { name: 'In case' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'On pallet' })).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByText(/3D view needs WebGL/)).toBeInTheDocument()
    expect(api.solveRequest).not.toHaveBeenCalled()
  })

  it('switches to "On pallet" and writes the view to caseStore; shows the same WebGL message', async () => {
    const user = userEvent.setup()
    renderViewer(makeCandidate())

    await user.click(screen.getByRole('button', { name: 'On pallet' }))

    expect(useCaseStore.getState().view).toBe('pallet')
    expect(screen.getByRole('button', { name: 'On pallet' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByText(/3D view needs WebGL/)).toBeInTheDocument()
  })
})

describe('CaseViewer3D — On pallet solve', () => {
  it('calls the solve API once per candidate key, with the pallet_case as the solved case', async () => {
    const user = userEvent.setup()
    renderViewer(makeCandidate())

    await user.click(screen.getByRole('button', { name: 'On pallet' }))
    await vi.waitFor(() => expect(api.solveRequest).toHaveBeenCalledTimes(1))

    const inputs = vi.mocked(api.solveRequest).mock.calls[0]![0]
    expect(inputs.case).toEqual({ id: null, length_mm: 408, width_mm: 158, height_mm: 216, weight_kg: 6.197, allowed_upright: ['H'] })

    // Toggling back and forth on the same candidate must not re-trigger the solve.
    await user.click(screen.getByRole('button', { name: 'In case' }))
    await user.click(screen.getByRole('button', { name: 'On pallet' }))
    expect(api.solveRequest).toHaveBeenCalledTimes(1)
  })

  it('writes the candidate pallet solution key to caseStore once the solve resolves', async () => {
    const user = userEvent.setup()
    renderViewer(makeCandidate())

    await user.click(screen.getByRole('button', { name: 'On pallet' }))
    await vi.waitFor(() => expect(useCaseStore.getState().palletSolutionKey).toBe('H|column|column'))
  })

  it('calls the solve API again for a different candidate key', async () => {
    const user = userEvent.setup()
    const { rerender } = renderViewer(makeCandidate())
    await user.click(screen.getByRole('button', { name: 'On pallet' }))
    await vi.waitFor(() => expect(api.solveRequest).toHaveBeenCalledTimes(1))

    rerender(<CaseViewer3D candidate={makeCandidate({ candidate_key: 'other-key' })} product={PRODUCT} caseSpec={CASE_SPEC} />)
    await vi.waitFor(() => expect(api.solveRequest).toHaveBeenCalledTimes(2))
  })

  it('triggers a new solve after editing the pallet then reselecting the same candidate', async () => {
    const user = userEvent.setup()
    const candidate = makeCandidate()
    const { rerender } = renderViewer(candidate)

    await user.click(screen.getByRole('button', { name: 'On pallet' }))
    await vi.waitFor(() => expect(api.solveRequest).toHaveBeenCalledTimes(1))

    // Simulate editing the pallet (caseStore.patchInputs clears selectedKey in the real app;
    // this component reads `inputs.pallet` straight from the store, so the edit alone is
    // the relevant trigger here).
    const originalPallet = useCaseStore.getState().inputs.pallet
    useCaseStore.setState({ inputs: { ...useCaseStore.getState().inputs, pallet: { ...originalPallet, length_mm: originalPallet.length_mm + 50 } } })

    // Reselect the same candidate (same candidate_key, new object identity as a real re-run would produce).
    rerender(<CaseViewer3D candidate={{ ...candidate }} product={PRODUCT} caseSpec={CASE_SPEC} />)

    await vi.waitFor(() => expect(api.solveRequest).toHaveBeenCalledTimes(2))
    const secondCallInputs = vi.mocked(api.solveRequest).mock.calls[1]![0]
    expect(secondCallInputs.pallet.length_mm).toBe(originalPallet.length_mm + 50)
  })
})

describe('CaseViewer3D — pallet pattern selector and summary (task W8, §8/C3)', () => {
  it('shows the summary line for the selected pallet solution', async () => {
    const user = userEvent.setup()
    vi.mocked(api.solveRequest).mockResolvedValue(
      makeResult([makeSolution({ solution_key: 'H|pinwheel|column', family: 'pinwheel', cases_per_layer: 17, layers: 6, cases_per_pallet: 102, proven_optimal: true })]),
    )
    renderViewer(makeCandidate())

    await user.click(screen.getByRole('button', { name: 'On pallet' }))

    await vi.waitFor(() => expect(screen.getByTestId('pallet-summary')).toHaveTextContent('17 per layer × 6 layers = 102 cases · Pinwheel · Proven optimal'))
  })

  it('shows "Not proven" when the selected solution is not proven optimal', async () => {
    const user = userEvent.setup()
    vi.mocked(api.solveRequest).mockResolvedValue(
      makeResult([makeSolution({ solution_key: 'H|column|column', family: 'column', cases_per_layer: 4, layers: 3, cases_per_pallet: 12, proven_optimal: false })]),
    )
    renderViewer(makeCandidate())

    await user.click(screen.getByRole('button', { name: 'On pallet' }))

    await vi.waitFor(() => expect(screen.getByTestId('pallet-summary')).toHaveTextContent('4 per layer × 3 layers = 12 cases · Column · Not proven'))
  })

  it('lists every solution in a "Pallet pattern" select, defaulting to the first (best) solution', async () => {
    const user = userEvent.setup()
    vi.mocked(api.solveRequest).mockResolvedValue(
      makeResult([
        makeSolution({ solution_key: 'H|pinwheel|column', family: 'pinwheel', cases_per_layer: 17, layers: 6, cases_per_pallet: 102 }),
        makeSolution({ solution_key: 'H|column|column', family: 'column', cases_per_layer: 15, layers: 6, cases_per_pallet: 90 }),
      ]),
    )
    renderViewer(makeCandidate({ pallet: { ...makeCandidate().pallet, solution_key: 'H|pinwheel|column' } }))

    await user.click(screen.getByRole('button', { name: 'On pallet' }))
    await vi.waitFor(() => expect(screen.getByRole('combobox', { name: 'Pallet pattern' })).toBeInTheDocument())

    const select = screen.getByRole('combobox', { name: 'Pallet pattern' }) as HTMLSelectElement
    expect(select).toHaveValue('H|pinwheel|column')
    const options = Array.from(select.options).map((o) => o.textContent)
    expect(options).toEqual(['Pinwheel, 17 × 6 = 102', 'Column, 15 × 6 = 90'])
  })

  it('changing the select updates caseStore.palletSolutionKey and the summary follows', async () => {
    const user = userEvent.setup()
    vi.mocked(api.solveRequest).mockResolvedValue(
      makeResult([
        makeSolution({ solution_key: 'H|pinwheel|column', family: 'pinwheel', cases_per_layer: 17, layers: 6, cases_per_pallet: 102 }),
        makeSolution({ solution_key: 'H|column|column', family: 'column', cases_per_layer: 15, layers: 6, cases_per_pallet: 90 }),
      ]),
    )
    renderViewer(makeCandidate({ pallet: { ...makeCandidate().pallet, solution_key: 'H|pinwheel|column' } }))

    await user.click(screen.getByRole('button', { name: 'On pallet' }))
    const select = await screen.findByRole('combobox', { name: 'Pallet pattern' })
    await vi.waitFor(() => expect((select as HTMLSelectElement).value).toBe('H|pinwheel|column'))

    await user.selectOptions(select, 'H|column|column')

    expect(useCaseStore.getState().palletSolutionKey).toBe('H|column|column')
    expect(screen.getByTestId('pallet-summary')).toHaveTextContent('15 per layer × 6 layers = 90 cases · Column')
  })

  it('defaults the select to caseStore.palletSolutionKey restored from a share load', async () => {
    const user = userEvent.setup()
    vi.mocked(api.solveRequest).mockResolvedValue(
      makeResult([
        makeSolution({ solution_key: 'H|pinwheel|column', family: 'pinwheel', cases_per_layer: 17, layers: 6, cases_per_pallet: 102 }),
        makeSolution({ solution_key: 'H|column|column', family: 'column', cases_per_layer: 15, layers: 6, cases_per_pallet: 90 }),
      ]),
    )
    // Simulate a share load that restored a non-best solution key before this component mounts.
    useCaseStore.setState({ palletSolutionKey: 'H|column|column' })
    renderViewer(makeCandidate({ pallet: { ...makeCandidate().pallet, solution_key: 'H|pinwheel|column' } }))

    await user.click(screen.getByRole('button', { name: 'On pallet' }))

    const select = await screen.findByRole('combobox', { name: 'Pallet pattern' })
    await vi.waitFor(() => expect((select as HTMLSelectElement).value).toBe('H|column|column'))
    expect(screen.getByTestId('pallet-summary')).toHaveTextContent('15 per layer × 6 layers = 90 cases · Column')
  })

  it('resets palletSolutionKey to the new candidate\'s own default on candidate switch, even when the carried-over key string also happens to exist in the new candidate\'s solution list (W8 review ⚠️, bug: solution_key space is candidate-independent)', async () => {
    const user = userEvent.setup()
    const candidateA = makeCandidate({
      candidate_key: 'candidate-a',
      pallet: { ...makeCandidate().pallet, solution_key: 'H|pinwheel|column' },
    })
    const candidateB = makeCandidate({
      candidate_key: 'candidate-b',
      pallet: { ...makeCandidate().pallet, solution_key: 'H|pinwheel|row' },
    })
    const sharedSolutions = [
      makeSolution({ solution_key: 'H|pinwheel|column', family: 'pinwheel', cases_per_layer: 17, layers: 6, cases_per_pallet: 102 }),
      makeSolution({ solution_key: 'H|column|column', family: 'column', cases_per_layer: 15, layers: 6, cases_per_pallet: 90 }),
      makeSolution({ solution_key: 'H|pinwheel|row', family: 'pinwheel', cases_per_layer: 20, layers: 5, cases_per_pallet: 100 }),
    ]
    vi.mocked(api.solveRequest).mockResolvedValue(makeResult(sharedSolutions))

    const { rerender } = renderViewer(candidateA)
    await user.click(screen.getByRole('button', { name: 'On pallet' }))
    const select = await screen.findByRole('combobox', { name: 'Pallet pattern' })
    await vi.waitFor(() => expect((select as HTMLSelectElement).value).toBe('H|pinwheel|column'))

    // Non-default pick on A: a key that also happens to exist in B's solution list.
    await user.selectOptions(select, 'H|column|column')
    expect(useCaseStore.getState().palletSolutionKey).toBe('H|column|column')

    rerender(<CaseViewer3D candidate={candidateB} product={PRODUCT} caseSpec={CASE_SPEC} />)

    // Must reset to B's OWN default ('H|pinwheel|row'), not keep 'H|column|column' just
    // because that string happens to still be valid for B's result too.
    await vi.waitFor(() => expect(useCaseStore.getState().palletSolutionKey).toBe('H|pinwheel|row'))
  })

  it('disables the select while not current or while loading', async () => {
    const user = userEvent.setup()
    renderViewer(makeCandidate())

    await user.click(screen.getByRole('button', { name: 'On pallet' }))
    const select = await screen.findByRole('combobox', { name: 'Pallet pattern' })
    expect(select).not.toBeDisabled()

    cleanup()
    const client = new QueryClient()
    render(<CaseViewer3D candidate={makeCandidate()} product={PRODUCT} caseSpec={CASE_SPEC} isCurrent={false} />, { wrapper: wrapperFor(client) })
    await user.click(screen.getByRole('button', { name: 'On pallet' }))
    await vi.waitFor(() => expect(screen.getByRole('combobox', { name: 'Pallet pattern' })).toBeDisabled())
  })
})
