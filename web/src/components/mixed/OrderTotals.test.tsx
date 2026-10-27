import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { OrderTotals } from './OrderTotals.tsx'
import type { OrderRow } from '../../state/mixedStore.ts'
import { formatWeight } from '../../lib/units.ts'

function cell(value: number | null): { raw: string; value: number | null } {
  return { raw: value === null ? '' : String(value), value }
}

function row(overrides: Partial<Pick<OrderRow, 'weight' | 'qty'>> = {}): OrderRow {
  return {
    id: crypto.randomUUID(),
    sku_id: 'X',
    name: '',
    length: cell(400),
    width: cell(300),
    height: cell(250),
    weight: cell(10),
    qty: cell(4),
    allowed_upright: ['H'],
    max_load_on_top: cell(null),
    top_only: false,
    ...overrides,
  }
}

describe('OrderTotals', () => {
  it('renders SKU count, total cases and total weight (metric)', () => {
    const rows: OrderRow[] = [
      row({ weight: cell(10), qty: cell(4) }), // 40 kg
      row({ weight: cell(8), qty: cell(4) }), // 32 kg
      row({ weight: cell(1), qty: cell(2) }), // 2 kg
    ]
    render(<OrderTotals rows={rows} unitSystem="metric" />)
    expect(screen.getByText(`3 SKUs · 10 cases · ${formatWeight(74, 'metric')} total weight`)).toBeInTheDocument()
  })

  it('renders the imperial weight unit when unitSystem is imperial', () => {
    const rows: OrderRow[] = [row({ weight: cell(10), qty: cell(4) })]
    render(<OrderTotals rows={rows} unitSystem="imperial" />)
    expect(screen.getByText(`1 SKUs · 4 cases · ${formatWeight(40, 'imperial')} total weight`)).toBeInTheDocument()
  })

  it('treats a blank/invalid qty or weight cell as zero rather than NaN', () => {
    const rows: OrderRow[] = [row({ weight: cell(null), qty: cell(null) }), row({ weight: cell(5), qty: cell(2) })]
    render(<OrderTotals rows={rows} unitSystem="metric" />)
    expect(screen.getByText(`2 SKUs · 2 cases · ${formatWeight(10, 'metric')} total weight`)).toBeInTheDocument()
  })

  it('renders zeroes for an empty grid', () => {
    render(<OrderTotals rows={[]} unitSystem="metric" />)
    expect(screen.getByText(`0 SKUs · 0 cases · ${formatWeight(0, 'metric')} total weight`)).toBeInTheDocument()
  })
})
