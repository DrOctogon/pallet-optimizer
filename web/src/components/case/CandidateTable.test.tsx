import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { CandidateTable } from './CandidateTable.tsx'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { makeCandidateV3, makeCandidateV3WithInner, makeCaseResultV3 } from '../../test/caseFactories.ts'
import * as casesApi from '../../lib/casesApi.ts'
import * as shippingApi from '../../lib/shippingApi.ts'
import { E1_ESTIMATE, E5_ESTIMATE, E6_ESTIMATE } from '../../test/shippingFixtures.ts'

vi.mock('../../lib/casesApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/casesApi.ts')>()
  return { ...actual, createCase: vi.fn() }
})

// `useEstimate` is a real TanStack Query hook (spec §1.2's one call per result set) — most
// of this file's tests don't care about the Billable wt / Parcel flags columns, so it's
// mocked to "no estimate yet" by default (no QueryClientProvider needed anywhere in this
// file); the Phase 6 column tests below override it per-test with a real EstimateResult.
vi.mock('../../lib/shippingApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/shippingApi.ts')>()
  return { ...actual, useEstimate: vi.fn() }
})

function mockNoEstimate() {
  vi.mocked(shippingApi.useEstimate).mockReturnValue({ data: undefined, isLoading: false, error: null, fingerprint: null })
}

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  vi.mocked(casesApi.createCase).mockReset()
  mockNoEstimate()
})

describe('CandidateTable — row rendering', () => {
  it('shows arrangement, units/pallet (grouped) and outside size in metric', () => {
    useAppStore.setState({ unitSystem: 'metric' })
    const c = makeCandidateV3()
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    expect(row).toHaveTextContent('4 × 3 × 1')
    expect(row).toHaveTextContent('1,224')
    expect(row).toHaveTextContent('408 × 158 × 216 mm')
  })
})

describe('CandidateTable — column order', () => {
  it('orders units/pallet before units/case per spec §8 (no inner)', () => {
    const c = makeCandidateV3()
    render(<CandidateTable result={makeCaseResultV3([c])} />)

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

  it('places units/pallet, then units/case, then the inner columns, when a candidate has an inner (brief §W5)', () => {
    const c = makeCandidateV3WithInner()
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const headers = screen.getAllByRole('columnheader').map((th) => th.textContent)
    const idx = (label: string) => headers.findIndex((h) => h === label)
    expect(idx('Units/pallet')).toBeGreaterThan(-1)
    expect(idx('Units/case')).toBeGreaterThan(-1)
    expect(idx('Units/inner')).toBeGreaterThan(-1)
    expect(idx('Inner arrangement')).toBeGreaterThan(-1)
    expect(idx('Inner size')).toBeGreaterThan(-1)
    expect(idx('Paperboard/unit')).toBeGreaterThan(-1)

    expect(idx('Units/pallet')).toBeLessThan(idx('Units/case'))
    expect(idx('Units/case')).toBeLessThan(idx('Units/inner'))
    expect(idx('Units/inner')).toBeLessThan(idx('Inner arrangement'))
    expect(idx('Inner arrangement')).toBeLessThan(idx('Inner size'))
    expect(idx('Inner size')).toBeLessThan(idx('Paperboard/unit'))
  })

  it('does not show the inner columns when no candidate has an inner', () => {
    const c = makeCandidateV3()
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const headers = screen.getAllByRole('columnheader').map((th) => th.textContent)
    expect(headers.includes('Units/inner')).toBe(false)
    expect(headers.includes('Inner arrangement')).toBe(false)
    expect(headers.includes('Inner size')).toBe(false)
    expect(headers.includes('Paperboard/unit')).toBe(false)
    expect(headers.includes('Total board/unit')).toBe(false)
  })

  it('places total board/unit after the other inner columns when a candidate has an inner', () => {
    const c = makeCandidateV3WithInner()
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const headers = screen.getAllByRole('columnheader').map((th) => th.textContent)
    const idx = (label: string) => headers.findIndex((h) => h === label)
    expect(idx('Total board/unit')).toBeGreaterThan(-1)
    expect(idx('Paperboard/unit')).toBeLessThan(idx('Total board/unit'))
  })
})

describe('CandidateTable — renamed board columns', () => {
  it('renames Board/unit to Case board/unit, keeping its (corrugated-only) meaning regardless of an inner', () => {
    const noInner = makeCandidateV3()
    const { unmount } = render(<CandidateTable result={makeCaseResultV3([noInner])} />)
    let headers = screen.getAllByRole('columnheader').map((th) => th.textContent)
    expect(headers.includes('Board/unit')).toBe(false)
    expect(headers.includes('Case board/unit')).toBe(true)
    unmount()

    const withInner = makeCandidateV3WithInner()
    render(<CandidateTable result={makeCaseResultV3([withInner])} />)
    headers = screen.getAllByRole('columnheader').map((th) => th.textContent)
    expect(headers.includes('Board/unit')).toBe(false)
    expect(headers.includes('Case board/unit')).toBe(true)
  })

  it('shows Total board/unit (renamed from Board weight/unit) only as an inner-only extra column, not for no-inner candidates', () => {
    const noInner = makeCandidateV3()
    const { unmount } = render(<CandidateTable result={makeCaseResultV3([noInner])} />)
    let headers = screen.getAllByRole('columnheader').map((th) => th.textContent)
    expect(headers.includes('Board weight/unit')).toBe(false)
    expect(headers.includes('Total board/unit')).toBe(false)
    unmount()

    const withInner = makeCandidateV3WithInner()
    render(<CandidateTable result={makeCaseResultV3([withInner])} />)
    headers = screen.getAllByRole('columnheader').map((th) => th.textContent)
    expect(headers.includes('Board weight/unit')).toBe(false)
    expect(headers.includes('Total board/unit')).toBe(true)
  })
})

describe('CandidateTable — inner columns, row rendering', () => {
  it('shows units/inner, inner arrangement, inner size and paperboard/unit for an inner candidate', () => {
    useAppStore.setState({ unitSystem: 'metric' })
    const c = makeCandidateV3WithInner()
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    expect(within(row).getByTestId('cell-units_per_inner')).toHaveTextContent('6')
    expect(within(row).getByTestId('cell-inner_arrangement')).toHaveTextContent('3 × 2 × 1')
    expect(within(row).getByTestId('cell-inner_size')).toHaveTextContent('301.9 × 101.9 × 201.9 mm')
    expect(within(row).getByTestId('cell-paperboard_per_unit')).toHaveTextContent('23.5 g')
  })

  it('shows the total board/unit as the sum of paperboard and corrugated weight per unit', () => {
    useAppStore.setState({ unitSystem: 'metric' })
    const c = makeCandidateV3WithInner()
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    expect(within(row).getByTestId('cell-board_weight_per_unit')).toHaveTextContent('39.9 g')
  })
})

describe('CandidateTable — derived badge', () => {
  it('shows a Derived badge naming DERIVED_INNER_BLANK in its tooltip', () => {
    const c = makeCandidateV3WithInner({ warnings: ['DERIVED_INNER_BLANK'] })
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    const badge = within(row).getByText('Derived')
    expect(badge.getAttribute('title')).toMatch(/blank/i)
  })

  it('shows a Derived badge naming DERIVED_PAPERBOARD in its tooltip, distinct from DERIVED_INNER_BLANK', () => {
    const c = makeCandidateV3WithInner({ warnings: ['DERIVED_PAPERBOARD'] })
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    const badge = within(row).getByText('Derived')
    expect(badge.getAttribute('title')).toMatch(/paperboard/i)
  })

  it('shows one Derived badge naming both warnings when a v3 candidate carries both (R8)', () => {
    const c = makeCandidateV3WithInner({ warnings: ['DERIVED_INNER_BLANK', 'DERIVED_PAPERBOARD'] })
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    const badges = within(row).getAllByText('Derived')
    expect(badges).toHaveLength(1)
    expect(badges[0]!.getAttribute('title')).toMatch(/blank/i)
    expect(badges[0]!.getAttribute('title')).toMatch(/paperboard/i)
  })

  it('shows no Derived badge when neither derived warning is present', () => {
    const c = makeCandidateV3WithInner({ warnings: [] })
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    expect(within(row).queryByText('Derived')).not.toBeInTheDocument()
  })
})

describe('CandidateTable — best trade-off tooltip', () => {
  it("names units per pallet, case fill and total board weight per unit", () => {
    const c = makeCandidateV3({ rank: 1, best_tradeoff: true })
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    const badge = within(row).getByText('★ Best trade-off')
    expect(badge).toHaveAttribute('title', expect.stringContaining('units per pallet'))
    expect(badge).toHaveAttribute('title', expect.stringContaining('case fill'))
    expect(badge).toHaveAttribute('title', expect.stringContaining('total board weight per unit'))
  })
})

describe('CandidateTable — badges (existing, v3 types)', () => {
  it('shows the best-trade-off star on the Pareto row and no note when rank 1 has it', () => {
    const c = makeCandidateV3({ rank: 1, best_tradeoff: true })
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    expect(within(row).getByTestId('cell-badges')).toHaveTextContent('★')
    expect(screen.queryByText(/Sorted by units per pallet/)).not.toBeInTheDocument()
  })

  it('shows the note when rank 1 does not carry the best-trade-off badge', () => {
    const rank1 = makeCandidateV3({ candidate_key: 'rank1', rank: 1, best_tradeoff: false })
    const rank2 = makeCandidateV3({ candidate_key: 'rank2', rank: 2, best_tradeoff: true })
    render(<CandidateTable result={makeCaseResultV3([rank1, rank2])} />)

    expect(screen.getByText('Sorted by units per pallet; the best trade-offs are marked')).toBeInTheDocument()
  })

  it('gives the Not-proven badge the §8 tooltip text', () => {
    const c = makeCandidateV3({ pallet: { ...makeCandidateV3().pallet, proven_optimal: false } })
    render(<CandidateTable result={makeCaseResultV3([c])} />)

    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    const badge = within(row).getByText('Not proven')
    expect(badge).toHaveAttribute('title', 'The pallet count shown may not be the maximum. Open on pallet to run the full search for this case.')
  })

  it('shows a Heavy badge when the HEAVY_CASE warning is present', () => {
    const c = makeCandidateV3({ warnings: ['HEAVY_CASE'] })
    render(<CandidateTable result={makeCaseResultV3([c])} />)
    const row = screen.getByTestId(`candidate-row-${c.candidate_key}`)
    expect(within(row).getByTestId('cell-badges')).toHaveTextContent('Heavy')
  })
})

describe('CandidateTable — keyboard and roving tabindex', () => {
  it('ArrowDown moves selection and DOM focus to the next row', () => {
    const a = makeCandidateV3({ candidate_key: 'a', rank: 1 })
    const b = makeCandidateV3({ candidate_key: 'b', rank: 2 })
    render(<CandidateTable result={makeCaseResultV3([a, b])} />)

    const rowA = screen.getByTestId('candidate-row-a')
    rowA.focus()
    fireEvent.keyDown(rowA, { key: 'ArrowDown' })

    const rowB = screen.getByTestId('candidate-row-b')
    expect(document.activeElement).toBe(rowB)
    expect(useCaseStore.getState().selectedKey).toBe('b')
  })

  it('Space on a focused compare checkbox toggles compare without changing selection (slice 1 regression)', async () => {
    const user = userEvent.setup()
    const a = makeCandidateV3({ candidate_key: 'a', rank: 1 })
    const b = makeCandidateV3({ candidate_key: 'b', rank: 2 })
    render(<CandidateTable result={makeCaseResultV3([a, b])} />)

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
    const a = makeCandidateV3({ candidate_key: 'a', rank: 1 })
    const b = makeCandidateV3({ candidate_key: 'b', rank: 2 })
    useCaseStore.setState({ selectedKey: 'a' })
    render(<CandidateTable result={makeCaseResultV3([a, b])} isCurrent={false} />)

    fireEvent.click(screen.getByTestId('candidate-row-b'))
    expect(useCaseStore.getState().selectedKey).toBe('a')
  })
})

describe('CandidateTable — zero candidates', () => {
  it('renders nothing', () => {
    const { container } = render(<CandidateTable result={makeCaseResultV3([])} />)
    expect(container).toBeEmptyDOMElement()
  })
})

describe('CandidateTable — Save this case', () => {
  it('calls createCase with the candidate outside dims and the current case spec', async () => {
    const user = userEvent.setup()
    const c = makeCandidateV3()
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

    render(<CandidateTable result={makeCaseResultV3([c])} />)
    await user.click(screen.getByRole('button', { name: 'Save this case' }))

    expect(casesApi.createCase).toHaveBeenCalledTimes(1)
    const [payload] = vi.mocked(casesApi.createCase).mock.calls[0]!
    expect(payload.basis).toBe('outside')
    expect(payload.dims_mm).toEqual(c.outside_mm)
    expect(payload.style).toBe(useCaseStore.getState().inputs.case.style)
  })
})

describe('CandidateTable — Phase 6: Billable wt / Parcel flags columns', () => {
  it('shows "—" for both columns while the estimate is still loading', () => {
    const c = makeCandidateV3({ candidate_key: 'E1' })
    render(<CandidateTable result={makeCaseResultV3([c])} />)
    const row = screen.getByTestId('candidate-row-E1')
    expect(within(row).getByTestId('cell-billable_wt')).toHaveTextContent('—')
    expect(within(row).getByTestId('cell-parcel_flags')).toHaveTextContent('—')
  })

  it('shows a single billable weight in lb (imperial) when FedEx and UPS agree (E1, no flags)', () => {
    useAppStore.setState({ unitSystem: 'imperial' })
    vi.mocked(shippingApi.useEstimate).mockReturnValue({ data: E1_ESTIMATE, isLoading: false, error: null, fingerprint: 'fp' })
    const c = makeCandidateV3({ candidate_key: 'E1' })
    render(<CandidateTable result={makeCaseResultV3([c])} />)
    const row = screen.getByTestId('candidate-row-E1')
    expect(within(row).getByTestId('cell-billable_wt')).toHaveTextContent('27 lb')
    expect(within(row).getByTestId('cell-parcel_flags')).toHaveTextContent('—')
  })

  it('shows kg with the lb value in the tooltip (metric) when FedEx and UPS agree (E1)', () => {
    useAppStore.setState({ unitSystem: 'metric' })
    vi.mocked(shippingApi.useEstimate).mockReturnValue({ data: E1_ESTIMATE, isLoading: false, error: null, fingerprint: 'fp' })
    const c = makeCandidateV3({ candidate_key: 'E1' })
    render(<CandidateTable result={makeCaseResultV3([c])} />)
    const cell = within(screen.getByTestId('candidate-row-E1')).getByTestId('cell-billable_wt')
    expect(cell).toHaveTextContent('kg')
    expect(cell).toHaveAttribute('title', '27 lb')
  })

  it('shows both carriers\' values when FedEx and UPS disagree (E6: FedEx 58, UPS 90)', () => {
    useAppStore.setState({ unitSystem: 'imperial' })
    vi.mocked(shippingApi.useEstimate).mockReturnValue({ data: E6_ESTIMATE, isLoading: false, error: null, fingerprint: 'fp' })
    const c = makeCandidateV3({ candidate_key: 'E6' })
    render(<CandidateTable result={makeCaseResultV3([c])} />)
    const cell = within(screen.getByTestId('candidate-row-E6')).getByTestId('cell-billable_wt')
    expect(cell).toHaveTextContent('FX 58 / UPS 90 lb')
  })

  it('renders flag badges with tooltips for E5 (AH, USPS nonstd, USPS DIM cap, USPS oversize)', () => {
    vi.mocked(shippingApi.useEstimate).mockReturnValue({ data: E5_ESTIMATE, isLoading: false, error: null, fingerprint: 'fp' })
    const c = makeCandidateV3({ candidate_key: 'E5' })
    render(<CandidateTable result={makeCaseResultV3([c])} />)
    const cell = within(screen.getByTestId('candidate-row-E5')).getByTestId('cell-parcel_flags')
    const ahBadge = within(cell).getByText('AH')
    expect(ahBadge).toHaveAttribute('title')
    expect(within(cell).getByText('USPS DIM cap')).toBeInTheDocument()
    expect(within(cell).getByText('USPS oversize')).toBeInTheDocument()
    expect(within(cell).getByText('USPS nonstd')).toBeInTheDocument()
  })

  it('renders E6\'s flags: Large, USPS over max, USPS nonstd', () => {
    vi.mocked(shippingApi.useEstimate).mockReturnValue({ data: E6_ESTIMATE, isLoading: false, error: null, fingerprint: 'fp' })
    const c = makeCandidateV3({ candidate_key: 'E6' })
    render(<CandidateTable result={makeCaseResultV3([c])} />)
    const cell = within(screen.getByTestId('candidate-row-E6')).getByTestId('cell-parcel_flags')
    expect(within(cell).getByText('Large')).toBeInTheDocument()
    expect(within(cell).getByText('USPS over max')).toBeInTheDocument()
    expect(within(cell).getByText('USPS nonstd')).toBeInTheDocument()
  })

  it('calls onVisibleChange with the current top candidates and a default sort label of "Rank"', () => {
    const c1 = makeCandidateV3({ candidate_key: 'c1', rank: 1 })
    const onVisibleChange = vi.fn()
    render(<CandidateTable result={makeCaseResultV3([c1])} onVisibleChange={onVisibleChange} />)
    expect(onVisibleChange).toHaveBeenCalledWith([c1], 'Rank')
  })

  it('reports the clicked column\'s label as the active-sort label', async () => {
    const user = userEvent.setup()
    const c1 = makeCandidateV3({ candidate_key: 'c1', rank: 1 })
    const c2 = makeCandidateV3({ candidate_key: 'c2', rank: 2, units_per_pallet: 1 })
    const onVisibleChange = vi.fn()
    render(<CandidateTable result={makeCaseResultV3([c1, c2])} onVisibleChange={onVisibleChange} />)
    onVisibleChange.mockClear()
    await user.click(screen.getByRole('button', { name: 'Units/pallet' }))
    expect(onVisibleChange).toHaveBeenLastCalledWith(expect.anything(), 'Units/pallet')
  })
})

