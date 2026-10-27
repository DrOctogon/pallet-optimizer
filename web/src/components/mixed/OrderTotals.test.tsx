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

  it('singularizes "SKU" at exactly 1 (R27.4: was always plural "1 SKUs")', () => {
    const rows: OrderRow[] = [row({ weight: cell(10), qty: cell(4) })]
    render(<OrderTotals rows={rows} unitSystem="imperial" />)
    expect(screen.getByText(`1 SKU · 4 cases · ${formatWeight(40, 'imperial')} total weight`)).toBeInTheDocument()
    expect(screen.queryByText(/1 SKUs/)).not.toBeInTheDocument()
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

  // --- Appended by task W9 (controller ruling R27.4: thousands separators) -------------------
  it('adds thousands separators to the case count and the weight, consistent with the R23 large-order banner', () => {
    const rows: OrderRow[] = [row({ weight: cell(5), qty: cell(4001) })] // 20005 kg total
    render(<OrderTotals rows={rows} unitSystem="metric" />)
    expect(screen.getByText('1 SKU · 4,001 cases · 20,005.0 kg total weight')).toBeInTheDocument()
  })

  it('adds a thousands separator to the SKU count too, at 1000+ rows', () => {
    const rows: OrderRow[] = Array.from({ length: 1000 }, () => row({ weight: cell(1), qty: cell(1) }))
    render(<OrderTotals rows={rows} unitSystem="metric" />)
    expect(screen.getByText('1,000 SKUs · 1,000 cases · 1,000.0 kg total weight')).toBeInTheDocument()
  })

  it("formats a comma'd imperial weight the same way (lb)", () => {
    const rows: OrderRow[] = [row({ weight: cell(4.53592), qty: cell(2205) })] // 2205 * 10 lb = 22,050 lb
    render(<OrderTotals rows={rows} unitSystem="imperial" />)
    expect(screen.getByText('1 SKU · 2,205 cases · 22,050.0 lb total weight')).toBeInTheDocument()
  })
})
