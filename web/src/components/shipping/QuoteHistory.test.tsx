import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { QuoteHistory, formatCents } from './QuoteHistory.tsx'
import type { HistorySummary } from '../../lib/shippingSchema.ts'

type MockResponseOptions = { status?: number; body?: unknown }

function mockResponse({ status = 200, body = null }: MockResponseOptions) {
  return { ok: status >= 200 && status < 300, status, statusText: 'Error', json: async () => body }
}

function makeWrapper() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return function wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
}

afterEach(() => {
  vi.unstubAllGlobals()
  cleanup()
})

describe('formatCents (spec C8: integer cents, never float)', () => {
  it('formats whole dollars, cents, zero and negative amounts without a float rounding bug', () => {
    expect(formatCents(48500)).toBe('$485.00')
    expect(formatCents(101)).toBe('$1.01')
    expect(formatCents(0)).toBe('$0.00')
    expect(formatCents(5)).toBe('$0.05')
    expect(formatCents(-150)).toBe('-$1.50')
  })

  // R30e: en-US thousands grouping on the dollar part, everywhere formatCents is used
  // (RateTable, CompareModes, QuoteHistory all import this one function).
  it('groups thousands in the dollar part (en-US), never the cents', () => {
    expect(formatCents(185000)).toBe('$1,850.00')
    expect(formatCents(100000)).toBe('$1,000.00')
    expect(formatCents(123456789)).toBe('$1,234,567.89')
    expect(formatCents(-185000)).toBe('-$1,850.00')
    expect(formatCents(99900)).toBe('$999.00') // below 1,000 — no separator needed
  })
})

describe('QuoteHistory list/expand/empty/clear/CSV (spec §1.5)', () => {
  const PARCEL_ITEM: HistorySummary = {
    id: 'h1',
    created_at: '2026-10-29T18:00:00Z',
    tool: 'case',
    kind: 'parcel',
    from_zip: '93101',
    to_zip: '10001',
    cheapest_cents: 820,
    providers: ['easypost', 'fedex'],
  }

  function installServer(history: HistorySummary[]) {
    let items = [...history]
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET'
      if (url.startsWith('/api/quotes/history?') && method === 'GET') {
        return Promise.resolve(mockResponse({ body: { items, total: items.length } }))
      }
      if (url === '/api/quotes/history' && method === 'DELETE') {
        items = []
        return Promise.resolve(mockResponse({ status: 204 }))
      }
      const entryMatch = /^\/api\/quotes\/history\/([^/]+)$/.exec(url)
      if (entryMatch && method === 'GET') {
        const found = items.find((h) => h.id === entryMatch[1])
        if (!found) return Promise.resolve(mockResponse({ status: 404, body: { error: 'not_found' } }))
        return Promise.resolve(
          mockResponse({
            body: {
              id: found.id,
              created_at: found.created_at,
              tool: found.tool,
              kind: found.kind,
              request: {},
              response: {
                schema_version: 1,
                quoted_at: found.created_at,
                lane: { from_zip: found.from_zip, to_zip: found.to_zip, residential: false },
                packages: [
                  {
                    ref: 'c1',
                    units_per_case: 24,
                    estimate: {
                      fedex: { dims_in: [16, 12, 10], cube_in3: 1920, actual_lb: 26.455, actual_lb_up: 27, dim_lb: 14, billable_lb: 27, flags: [], notes: [] },
                      ups: { dims_in: [16, 12, 10], cube_in3: 1920, actual_lb: 26.455, actual_lb_up: 27, dim_lb: 14, billable_lb: 27, flags: [], notes: [] },
                      usps: { dims_in: [16, 12, 10], cube_in3: 1920, actual_lb: 26.455, actual_lb_up: 27, dim_lb: 14, billable_lb: 27, flags: [], notes: [] },
                    },
                    lines: [
                      {
                        provider: 'easypost',
                        carrier: 'USPS',
                        service_code: 'GroundAdvantage',
                        service_name: 'USPS Ground Advantage',
                        amount_cents: 820,
                        currency: 'USD',
                        transit_days: 3,
                        rate_kind: 'account',
                        environment: 'test',
                        notes: [],
                        basis: 'quoted',
                      },
                    ],
                    cheapest: { line_index: 0, cost_per_unit_cents: 35 },
                  },
                ],
                errors: [],
                meta: { timings_ms: {} },
              },
            },
          }),
        )
      }
      return Promise.resolve(mockResponse({ status: 404, body: { error: 'not_found' } }))
    })
    vi.stubGlobal('fetch', fetchMock)
    return fetchMock
  }

  it('shows "No quotes yet." when there is no history', async () => {
    installServer([])
    render(<QuoteHistory />, { wrapper: makeWrapper() })
    expect(await screen.findByText('No quotes yet.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Clear history' })).toBeDisabled()
  })

  it('lists a row with time/tool/lane/cheapest/providers, and expands it to the full lines table', async () => {
    const user = userEvent.setup()
    installServer([PARCEL_ITEM])
    render(<QuoteHistory />, { wrapper: makeWrapper() })

    await screen.findByText('93101 → 10001')
    expect(screen.getByText('$8.20')).toBeInTheDocument()
    expect(screen.getByText('easypost, fedex')).toBeInTheDocument()
    expect(screen.getByText('2026-10-29T18:00:00Z')).toBeInTheDocument()

    const row = screen.getByRole('button', { name: /93101/ })
    expect(row).toHaveAttribute('aria-expanded', 'false')
    await user.click(row)

    expect(row).toHaveAttribute('aria-expanded', 'true')
    await waitFor(() => expect(screen.getByText('USPS Ground Advantage')).toBeInTheDocument())
    expect(screen.getByText('TEST')).toBeInTheDocument()
    // R28: the expanded-entry TEST badge also carries the sr-only explanation.
    expect(screen.getByText('rate (not a real price)', { exact: false })).toBeInTheDocument()

    await user.click(row)
    expect(row).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByText('USPS Ground Advantage')).not.toBeInTheDocument()
  })

  it('shows a dash for a null cheapest_cents', async () => {
    installServer([{ ...PARCEL_ITEM, cheapest_cents: null }])
    render(<QuoteHistory />, { wrapper: makeWrapper() })
    await screen.findByText('93101 → 10001')
    expect(screen.getByText('—')).toBeInTheDocument()
  })

  it('exposes the CSV export link as a plain download href, not a fetch call', async () => {
    installServer([PARCEL_ITEM])
    render(<QuoteHistory />, { wrapper: makeWrapper() })
    await screen.findByText('93101 → 10001')
    const link = screen.getByRole('link', { name: 'Export CSV' })
    expect(link).toHaveAttribute('href', '/api/quotes/history.csv')
    expect(link).toHaveAttribute('download')
  })

  it('Clear history asks for confirmation before deleting', async () => {
    const user = userEvent.setup()
    installServer([PARCEL_ITEM])
    render(<QuoteHistory />, { wrapper: makeWrapper() })
    await screen.findByText('93101 → 10001')

    await user.click(screen.getByRole('button', { name: 'Clear history' }))
    expect(screen.getByText('Clear all quote history?')).toBeInTheDocument()
    expect(screen.getByText('93101 → 10001')).toBeInTheDocument() // not cleared yet

    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByText('Clear all quote history?')).not.toBeInTheDocument()
    expect(screen.getByText('93101 → 10001')).toBeInTheDocument()
  })

  it('Confirm clear empties the list', async () => {
    const user = userEvent.setup()
    installServer([PARCEL_ITEM])
    render(<QuoteHistory />, { wrapper: makeWrapper() })
    await screen.findByText('93101 → 10001')

    await user.click(screen.getByRole('button', { name: 'Clear history' }))
    await user.click(screen.getByRole('button', { name: 'Confirm clear' }))

    await waitFor(() => expect(screen.getByText('No quotes yet.')).toBeInTheDocument())
  })
})
