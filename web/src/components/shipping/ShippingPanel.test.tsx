import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ShippingPanel } from './ShippingPanel.tsx'
import { shipDateWindow } from './LaneForm.tsx'
import { useShippingStore } from '../../state/shippingStore.ts'
import { makeCandidateV3 } from '../../test/caseFactories.ts'
import { CARRIERS_LIST, E1_ESTIMATE, PARCEL_QUOTE_RESULT } from '../../test/shippingFixtures.ts'
import { ApiError } from '../../lib/api.ts'
import * as shippingApi from '../../lib/shippingApi.ts'
import type { QuoteParcelResult } from '../../lib/shippingSchema.ts'

vi.mock('../../lib/shippingApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/shippingApi.ts')>()
  return { ...actual, useCarriers: vi.fn(), useLanes: vi.fn(), useParcelQuote: vi.fn(), useEstimate: vi.fn() }
})

const CONNECTED_CARRIERS = CARRIERS_LIST // easypost and fedex are connected, parcel mode on both

function mockCarriers(carriers = CONNECTED_CARRIERS) {
  vi.mocked(shippingApi.useCarriers).mockReturnValue({
    data: carriers,
    isLoading: false,
    error: null,
    put: vi.fn(),
    remove: vi.fn(),
    test: vi.fn(),
    isPutPending: false,
    isRemovePending: false,
    isTestPending: false,
  })
}

function mockLanes() {
  vi.mocked(shippingApi.useLanes).mockReturnValue({ data: [], isLoading: false, error: null, save: vi.fn(), remove: vi.fn() })
}

function mockEstimate() {
  vi.mocked(shippingApi.useEstimate).mockReturnValue({ data: E1_ESTIMATE, isLoading: false, error: null, fingerprint: 'fp' })
}

function mockParcelQuote(mutateAsync: ReturnType<typeof vi.fn>) {
  vi.mocked(shippingApi.useParcelQuote).mockReturnValue({
    mutateAsync,
    mutate: vi.fn(),
    isPending: false,
    isError: false,
    error: null,
    data: undefined,
    reset: vi.fn(),
  } as unknown as ReturnType<typeof shippingApi.useParcelQuote>)
}

const CANDIDATE = makeCandidateV3({ candidate_key: 'c1', units_per_case: 24 })

beforeEach(() => {
  useShippingStore.setState(useShippingStore.getInitialState(), true)
  mockCarriers()
  mockLanes()
  mockEstimate()
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('ShippingPanel — no automatic quoting', () => {
  it('never calls useParcelQuote on render or when an input changes — only on a button press', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(PARCEL_QUOTE_RESULT)
    mockParcelQuote(mutateAsync)
    const user = userEvent.setup()
    render(<ShippingPanel candidate={CANDIDATE} topCandidates={[CANDIDATE]} sortLabel="Rank" />)

    expect(mutateAsync).not.toHaveBeenCalled()

    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })
    expect(mutateAsync).not.toHaveBeenCalled()

    await user.click(screen.getByRole('button', { name: 'Get parcel quotes' }))
    await waitFor(() => expect(mutateAsync).toHaveBeenCalledTimes(1))
  })
})

describe('ShippingPanel — not connected', () => {
  it('shows "Not connected" and opens the Carriers dialog from its button', async () => {
    mockCarriers([])
    mockParcelQuote(vi.fn())
    const user = userEvent.setup()
    render(<ShippingPanel candidate={CANDIDATE} topCandidates={[]} sortLabel="Rank" />)

    expect(screen.getByTestId('shipping-not-connected')).toHaveTextContent('Not connected')
    await user.click(screen.getByRole('button', { name: 'Open Carriers' }))
    expect(useShippingStore.getState().carriersOpen).toBe(true)
  })
})

describe('ShippingPanel — get parcel quotes', () => {
  it('fills in a valid lane, quotes and shows the RateTable with cost per unit, surcharges and the TEST badge', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(PARCEL_QUOTE_RESULT)
    mockParcelQuote(mutateAsync)
    const user = userEvent.setup()
    render(<ShippingPanel candidate={CANDIDATE} topCandidates={[CANDIDATE]} sortLabel="Rank" />)

    await user.clear(screen.getByLabelText('Ship from ZIP'))
    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })

    await user.click(screen.getByRole('button', { name: 'Get parcel quotes' }))

    await waitFor(() => expect(screen.getByTestId('rate-table')).toBeInTheDocument())
    expect(screen.getByTestId('rate-line-0-cost-per-unit')).toHaveTextContent('$0.35/unit')
    expect(screen.getByText('List $18.40')).toBeInTheDocument()
    expect(screen.getByText('Test rates are not real prices')).toBeInTheDocument()
  })

  it('shows the exact footer text on every quote table', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(PARCEL_QUOTE_RESULT)
    mockParcelQuote(mutateAsync)
    const user = userEvent.setup()
    render(<ShippingPanel candidate={CANDIDATE} topCandidates={[CANDIDATE]} sortLabel="Rank" />)
    await user.clear(screen.getByLabelText('Ship from ZIP'))
    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })
    await user.click(screen.getByRole('button', { name: 'Get parcel quotes' }))

    await waitFor(() => expect(screen.getByTestId('shipping-result')).toBeInTheDocument())
    const footer = screen.getByText(/^Quotes are estimates from your carrier accounts at/)
    expect(footer.textContent).toMatch(
      /^Quotes are estimates from your carrier accounts at .+\. They exclude insurance, signature and other options not shown\. Final charges are set by the carrier\.$/,
    )
  })

  it('shows one row per provider error (partial failure)', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(PARCEL_QUOTE_RESULT)
    mockParcelQuote(mutateAsync)
    const user = userEvent.setup()
    render(<ShippingPanel candidate={CANDIDATE} topCandidates={[CANDIDATE]} sortLabel="Rank" />)
    await user.clear(screen.getByLabelText('Ship from ZIP'))
    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })
    await user.click(screen.getByRole('button', { name: 'Get parcel quotes' }))

    await waitFor(() => expect(screen.getByTestId('shipping-error-0')).toHaveTextContent('usps — auth_failed: USPS credentials rejected'))
  })

  it('shows the hazmat refusal message and no rate table when hazmat is checked', async () => {
    const hazmatResult: QuoteParcelResult = {
      ...PARCEL_QUOTE_RESULT,
      packages: [{ ...PARCEL_QUOTE_RESULT.packages[0]!, lines: [], cheapest: null }],
      errors: [{ provider: null, code: 'hazmat_unsupported', message: "Hazmat shipments aren't supported yet — get a quote directly from the carrier.", mode: null, package_ref: null, retry_after_s: null }],
    }
    const mutateAsync = vi.fn().mockResolvedValue(hazmatResult)
    mockParcelQuote(mutateAsync)
    const user = userEvent.setup()
    render(<ShippingPanel candidate={CANDIDATE} topCandidates={[CANDIDATE]} sortLabel="Rank" />)
    await user.clear(screen.getByLabelText('Ship from ZIP'))
    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })
    await user.click(screen.getByLabelText('Hazmat contents'))
    await user.click(screen.getByRole('button', { name: 'Get parcel quotes' }))

    await waitFor(() => expect(screen.getByText(/Hazmat shipments aren't supported yet/)).toBeInTheDocument())
    expect(screen.queryByTestId('rate-table')).not.toBeInTheDocument()
  })

  it('maps a 429 quotes_busy response to the friendly busy message', async () => {
    const mutateAsync = vi.fn().mockRejectedValue(new ApiError(429, { error: 'quotes_busy' }, 'quotes_busy'))
    mockParcelQuote(mutateAsync)
    const user = userEvent.setup()
    render(<ShippingPanel candidate={CANDIDATE} topCandidates={[CANDIDATE]} sortLabel="Rank" />)
    await user.clear(screen.getByLabelText('Ship from ZIP'))
    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })
    await user.click(screen.getByRole('button', { name: 'Get parcel quotes' }))

    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Too many quote requests at once — try again in a moment.'))
  })

  it('dims the result and shows "Inputs changed — quote again" after editing an input', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(PARCEL_QUOTE_RESULT)
    mockParcelQuote(mutateAsync)
    const user = userEvent.setup()
    render(<ShippingPanel candidate={CANDIDATE} topCandidates={[CANDIDATE]} sortLabel="Rank" />)
    await user.clear(screen.getByLabelText('Ship from ZIP'))
    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })
    await user.click(screen.getByRole('button', { name: 'Get parcel quotes' }))
    await waitFor(() => expect(screen.getByTestId('shipping-result')).toBeInTheDocument())

    expect(screen.queryByText('Inputs changed — quote again')).not.toBeInTheDocument()

    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '94105')

    expect(screen.getByText('Inputs changed — quote again')).toBeInTheDocument()
  })
})

describe('ShippingPanel — top 5', () => {
  const C1 = makeCandidateV3({ candidate_key: 'c1', units_per_case: 24 })
  const C2 = makeCandidateV3({ candidate_key: 'c2', units_per_case: 10 })
  const TOP5_RESULT: QuoteParcelResult = {
    schema_version: 1,
    quoted_at: '2026-10-29T18:00:00Z',
    lane: { from_zip: '93101', to_zip: '10001', residential: false },
    packages: [
      {
        ref: 'c1',
        units_per_case: 24,
        estimate: PARCEL_QUOTE_RESULT.packages[0]!.estimate,
        lines: [{ ...PARCEL_QUOTE_RESULT.packages[0]!.lines[0]!, amount_cents: 820, package_ref: 'c1' }],
        cheapest: { line_index: 0, cost_per_unit_cents: 35 },
      },
      {
        ref: 'c2',
        units_per_case: 10,
        estimate: PARCEL_QUOTE_RESULT.packages[0]!.estimate,
        lines: [{ ...PARCEL_QUOTE_RESULT.packages[0]!.lines[0]!, amount_cents: 100, package_ref: 'c2' }],
        cheapest: { line_index: 0, cost_per_unit_cents: 10 },
      },
    ],
    errors: [],
    meta: { timings_ms: { easypost: 100 } },
  }

  it('shows the active-sort line text', () => {
    mockParcelQuote(vi.fn())
    render(<ShippingPanel candidate={C1} topCandidates={[C1, C2]} sortLabel="Units/pallet" />)
    expect(screen.getByText('Quotes the 5 rows at the top of the table (sorted by Units/pallet). Re-sort, then quote again, to check others.')).toBeInTheDocument()
  })

  it('quotes the top 5, sorts the result by cost per unit, and badges the cheapest', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(TOP5_RESULT)
    mockParcelQuote(mutateAsync)
    const user = userEvent.setup()
    render(<ShippingPanel candidate={C1} topCandidates={[C1, C2]} sortLabel="Rank" />)
    await user.clear(screen.getByLabelText('Ship from ZIP'))
    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })

    await user.click(screen.getByRole('button', { name: 'Quote shipping for top 5' }))

    await waitFor(() => expect(screen.getByTestId('shipping-top5-results')).toBeInTheDocument())
    const row0 = screen.getByTestId('top5-row-0')
    const row1 = screen.getByTestId('top5-row-1')
    expect(row0).toHaveTextContent('10 units') // c2, units_per_case 10, cheapest
    expect(row0).toHaveTextContent('Cheapest of these 5')
    expect(row1).toHaveTextContent('24 units') // c1, units_per_case 24
    expect(row1).not.toHaveTextContent('Cheapest of these 5')
  })

  it('shows a human label — Rank, outside dims, units per case — instead of the raw candidate_key (task 15 follow-up)', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(TOP5_RESULT)
    mockParcelQuote(mutateAsync)
    const user = userEvent.setup()
    render(<ShippingPanel candidate={C1} topCandidates={[C1, C2]} sortLabel="Rank" unitSystem="metric" />)
    await user.clear(screen.getByLabelText('Ship from ZIP'))
    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })
    await user.click(screen.getByRole('button', { name: 'Quote shipping for top 5' }))

    await waitFor(() => expect(screen.getByTestId('shipping-top5-results')).toBeInTheDocument())
    const row0 = screen.getByTestId('top5-row-0') // c2, units_per_case 10
    expect(row0).not.toHaveTextContent('c2|')
    expect(row0).toHaveTextContent('Rank #1')
    expect(row0).toHaveTextContent('408.0 × 158.0 × 216.0 mm')
    expect(row0).toHaveTextContent('10 units')
  })

  it('falls back to the raw ref when no candidate in topCandidates matches', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(TOP5_RESULT)
    mockParcelQuote(mutateAsync)
    const user = userEvent.setup()
    render(<ShippingPanel candidate={C1} topCandidates={[C1]} sortLabel="Rank" />) // C2 missing
    await user.clear(screen.getByLabelText('Ship from ZIP'))
    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })
    await user.click(screen.getByRole('button', { name: 'Quote shipping for top 5' }))

    await waitFor(() => expect(screen.getByTestId('shipping-top5-results')).toBeInTheDocument())
    expect(screen.getByTestId('top5-row-0')).toHaveTextContent('c2')
  })

  // R28 (W2-I1): the top-5 TEST badge gets the same sr-only text as RateTable's own badge
  // (review-wave2-web.md I1) — without it, a screen-reader user hears only "TEST" with no
  // context in this view, unlike the single-package rate table.
  it('gives the top-5 TEST badge the same sr-only text as RateTable (R28, W2-I1)', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(TOP5_RESULT)
    mockParcelQuote(mutateAsync)
    const user = userEvent.setup()
    render(<ShippingPanel candidate={C1} topCandidates={[C1, C2]} sortLabel="Rank" />)
    await user.clear(screen.getByLabelText('Ship from ZIP'))
    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })
    await user.click(screen.getByRole('button', { name: 'Quote shipping for top 5' }))

    await waitFor(() => expect(screen.getByTestId('shipping-top5-results')).toBeInTheDocument())
    const row0 = screen.getByTestId('top5-row-0')
    expect(row0).toHaveTextContent('TEST')
    expect(within(row0).getByText('rate (not a real price)', { exact: false })).toBeInTheDocument()
  })

  // M1 (review-wave2-web.md M1): re-sorting the candidate table — even when the same five
  // candidates remain on top, just reordered — changes `top5Fingerprint` (it's built from
  // `topCandidates.slice(0, 5)` in display order via `stableKey`, which sorts object keys
  // but preserves array order) and immediately marks a just-shown top-5 result stale. This
  // documents that behaviour as intended, not accidental, so a future refactor of
  // `stableKey`/`buildParcelPackage` that silently drops array-order sensitivity is caught.
  it('marks a top-5 result stale on a pure re-sort of the same five candidates (M1)', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(TOP5_RESULT)
    mockParcelQuote(mutateAsync)
    const user = userEvent.setup()
    const { rerender } = render(<ShippingPanel candidate={C1} topCandidates={[C1, C2]} sortLabel="Rank" />)
    await user.clear(screen.getByLabelText('Ship from ZIP'))
    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })
    await user.click(screen.getByRole('button', { name: 'Quote shipping for top 5' }))
    await waitFor(() => expect(screen.getByTestId('shipping-top5-results')).toBeInTheDocument())
    expect(screen.queryByText('Inputs changed — quote again')).not.toBeInTheDocument()

    // Same two candidates, same selected candidate, reversed display order only.
    rerender(<ShippingPanel candidate={C1} topCandidates={[C2, C1]} sortLabel="Rank" />)

    expect(screen.getByText('Inputs changed — quote again')).toBeInTheDocument()
  })
})

describe('ShippingPanel — accessible names and keyboard reach (self-check)', () => {
  it('every lane/hazmat input has an accessible name', () => {
    mockParcelQuote(vi.fn())
    render(<ShippingPanel candidate={CANDIDATE} topCandidates={[CANDIDATE]} sortLabel="Rank" />)
    for (const name of ['Ship from ZIP', 'Ship to ZIP', 'Ship date', 'Hazmat contents']) {
      expect(screen.getByLabelText(name)).toBeInTheDocument()
    }
  })

  it('Tab order reaches the "Quote shipping for top 5" button', async () => {
    mockParcelQuote(vi.fn())
    const user = userEvent.setup()
    render(<ShippingPanel candidate={CANDIDATE} topCandidates={[CANDIDATE]} sortLabel="Rank" />)
    await user.clear(screen.getByLabelText('Ship from ZIP'))
    await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
    fireEvent.change(screen.getByLabelText('Ship date'), { target: { value: shipDateWindow().min } })
    screen.getByLabelText('Ship from ZIP').focus()
    for (let i = 0; i < 25 && document.activeElement?.textContent !== 'Quote shipping for top 5'; i++) {
      await user.tab()
    }
    expect(screen.getByRole('button', { name: 'Quote shipping for top 5' })).toHaveFocus()
  })
})
