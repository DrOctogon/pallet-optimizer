import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { CandidateTable } from './CandidateTable.tsx'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { makeCandidate, makeCaseResult } from '../../test/caseFactories.ts'
import * as casesApi from '../../lib/casesApi.ts'

vi.mock('../../lib/casesApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/casesApi.ts')>()
  return { ...actual, createCase: vi.fn() }
})

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  vi.mocked(casesApi.createCase).mockReset()
})

describe('CandidateTable — row rendering', () => {
  it('shows arrangement, units/pallet (grouped) and outside size in metric', () => {
    useAppStore.setState({ unitSystem: 'metric' })
    const c = makeCandidate()
    render(<CandidateTable result={makeCaseResult([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    expect(row).toHaveTextContent('4 × 3 × 1')
    expect(row).toHaveTextContent('1,224')
    expect(row).toHaveTextContent('408 × 158 × 216 mm')
  })
})

describe('CandidateTable — column order', () => {
  it('orders units/pallet before units/case per spec §8', () => {
    const c = makeCandidate()
    render(<CandidateTable result={makeCaseResult([c])} />)

    const headers = screen.getAllByRole('columnheader').map((th) => th.textContent)
    const palletIdx = headers.findIndex((h) => h === 'Units/pallet')
    const caseIdx = headers.findIndex((h) => h === 'Units/case')
    expect(palletIdx).toBeGreaterThan(-1)
    expect(caseIdx).toBeGreaterThan(-1)
    expect(palletIdx).toBeLessThan(caseIdx)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    const cells = within(row).getAllByRole('cell')
    const palletCellIdx = cells.findIndex((td) => td.dataset.testid === 'cell-units_per_pallet')
    const caseCellIdx = cells.findIndex((td) => td.dataset.testid === 'cell-units_per_case')
    expect(palletCellIdx).toBeGreaterThan(-1)
    expect(palletCellIdx).toBeLessThan(caseCellIdx)
  })
})

describe('CandidateTable — badges', () => {
  it('shows the best-trade-off star on the Pareto row and no note when rank 1 has it', () => {
    const c = makeCandidate({ rank: 1, best_tradeoff: true })
    render(<CandidateTable result={makeCaseResult([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    expect(within(row).getByTestId('cell-badges')).toHaveTextContent('★')
    expect(screen.queryByText(/Sorted by units per pallet/)).not.toBeInTheDocument()
  })

  it('shows the note when rank 1 does not carry the best-trade-off badge', () => {
    const rank1 = makeCandidate({ candidate_key: 'rank1', rank: 1, best_tradeoff: false })
    const rank2 = makeCandidate({ candidate_key: 'rank2', rank: 2, best_tradeoff: true })
    render(<CandidateTable result={makeCaseResult([rank1, rank2])} />)

    expect(screen.getByText('Sorted by units per pallet; the best trade-offs are marked')).toBeInTheDocument()
  })

  it('gives the Not-proven badge the §8 tooltip text', () => {
    const c = makeCandidate({ pallet: { ...makeCandidate().pallet, proven_optimal: false } })
    render(<CandidateTable result={makeCaseResult([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    const badge = within(row).getByText('Not proven')
    expect(badge).toHaveAttribute('title', 'The pallet count shown may not be the maximum. Open on pallet to run the full search for this case.')
  })

  it('shows a Heavy badge when the HEAVY_CASE warning is present', () => {
    const c = makeCandidate({ warnings: ['HEAVY_CASE'] })
    render(<CandidateTable result={makeCaseResult([c])} />)
    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    expect(within(row).getByTestId('cell-badges')).toHaveTextContent('Heavy')
  })
})

describe('CandidateTable — keyboard and roving tabindex', () => {
  it('ArrowDown moves selection and DOM focus to the next row', () => {
    const a = makeCandidate({ candidate_key: 'a', rank: 1 })
    const b = makeCandidate({ candidate_key: 'b', rank: 2 })
    render(<CandidateTable result={makeCaseResult([a, b])} />)

    const rowA = screen.getByTestId('candidate-row-a')
    rowA.focus()
    fireEvent.keyDown(rowA, { key: 'ArrowDown' })

    const rowB = screen.getByTestId('candidate-row-b')
    expect(document.activeElement).toBe(rowB)
    expect(useCaseStore.getState().selectedKey).toBe('b')
  })

  it('Space on a focused compare checkbox toggles compare without changing selection (slice 1 regression)', async () => {
    const user = userEvent.setup()
    const a = makeCandidate({ candidate_key: 'a', rank: 1 })
    const b = makeCandidate({ candidate_key: 'b', rank: 2 })
    render(<CandidateTable result={makeCaseResult([a, b])} />)

    expect(useCaseStore.getState().selectedKey).toBe('a')

    const checkboxB = screen.getByTestId('compare-b')
    checkboxB.focus()
    await user.keyboard(' ')

    expect(useCaseStore.getState().compareKeys).toEqual(['b'])
    expect(useCaseStore.getState().selectedKey).toBe('a')
  })
})

describe('CandidateTable — isCurrent gating', () => {
  it('blocks selection when isCurrent is false', () => {
    const a = makeCandidate({ candidate_key: 'a', rank: 1 })
    const b = makeCandidate({ candidate_key: 'b', rank: 2 })
    useCaseStore.setState({ selectedKey: 'a' })
    render(<CandidateTable result={makeCaseResult([a, b])} isCurrent={false} />)

    fireEvent.click(screen.getByTestId('candidate-row-b'))
    expect(useCaseStore.getState().selectedKey).toBe('a')
  })
})

describe('CandidateTable — zero candidates', () => {
  it('renders nothing', () => {
    const { container } = render(<CandidateTable result={makeCaseResult([])} />)
    expect(container).toBeEmptyDOMElement()
  })
})

describe('CandidateTable — Save this case', () => {
  it('calls createCase with the candidate outside dims and the current case spec', async () => {
    const user = userEvent.setup()
    const c = makeCandidate()
    useCaseStore.setState({ inputs: { ...useCaseStore.getState().inputs, product: { ...useCaseStore.getState().inputs.product, name: 'Widget' } } })
    vi.mocked(casesApi.createCase).mockResolvedValue({
      id: 'new-id',
      name: 'Widget case',
      basis: 'outside',
      dims_mm: c.outside_mm,
      style: 'rsc',
      board: useCaseStore.getState().inputs.case.board,
      allowances: null,
      blank: { joint_mm: 35, flap_gap_mm: 3 },
      dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
      rounding_mm: 1,
      version: 1,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    })

    render(<CandidateTable result={makeCaseResult([c])} />)
    await user.click(screen.getByRole('button', { name: 'Save this case' }))

    expect(casesApi.createCase).toHaveBeenCalledTimes(1)
    const [payload] = vi.mocked(casesApi.createCase).mock.calls[0]!
    expect(payload.basis).toBe('outside')
    expect(payload.dims_mm).toEqual(c.outside_mm)
    expect(payload.style).toBe(useCaseStore.getState().inputs.case.style)
  })
})
