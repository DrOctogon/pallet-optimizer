import { describe, expect, it } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import { RateTable, costPerUnitCents } from './RateTable.tsx'
import { PARCEL_QUOTE_RESULT } from '../../test/shippingFixtures.ts'
import type { RateLine } from '../../lib/shippingSchema.ts'

const LINES = PARCEL_QUOTE_RESULT.packages[0]!.lines
const UNITS_PER_CASE = PARCEL_QUOTE_RESULT.packages[0]!.units_per_case // 24

describe('costPerUnitCents', () => {
  it('ceils 820 cents / 24 units to 35 cents ($0.35/unit)', () => {
    expect(costPerUnitCents(820, 24)).toBe(35)
  })

  it('does not ceil when it divides evenly', () => {
    expect(costPerUnitCents(2400, 24)).toBe(100)
  })
})

describe('RateTable', () => {
  it('renders carrier, service, price, transit days, rate kind and cost per unit', () => {
    render(<RateTable lines={LINES} unitsPerCase={UNITS_PER_CASE} />)
    const row0 = screen.getByTestId('rate-line-0')
    expect(row0).toHaveTextContent('USPS')
    expect(row0).toHaveTextContent('USPS Ground Advantage')
    expect(row0).toHaveTextContent('$8.20')
    expect(row0).toHaveTextContent('3')
    expect(row0).toHaveTextContent('account')
    expect(screen.getByTestId('rate-line-0-cost-per-unit')).toHaveTextContent('$0.35/unit')
  })

  it('shows itemised surcharges in the notes column', () => {
    render(<RateTable lines={LINES} unitsPerCase={UNITS_PER_CASE} />)
    const row1 = screen.getByTestId('rate-line-1')
    expect(row1).toHaveTextContent('List $18.40')
  })

  it('shows a TEST badge on a test-environment line, and the header line when any row is TEST', () => {
    render(<RateTable lines={LINES} unitsPerCase={UNITS_PER_CASE} />)
    expect(screen.getByText('Test rates are not real prices')).toBeInTheDocument()
    const row0 = screen.getByTestId('rate-line-0')
    expect(within(row0).getByText('TEST')).toBeInTheDocument()
  })

  it('shows no TEST badge or header when every line is production', () => {
    const prodLines: RateLine[] = LINES.map((l) => ({ ...l, environment: 'production' as const }))
    render(<RateTable lines={prodLines} unitsPerCase={UNITS_PER_CASE} />)
    expect(screen.queryByText('Test rates are not real prices')).not.toBeInTheDocument()
    expect(screen.queryByText('TEST')).not.toBeInTheDocument()
  })

  it('renders nothing for an empty line list', () => {
    const { container } = render(<RateTable lines={[]} unitsPerCase={UNITS_PER_CASE} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('shows no quote-meta columns by default (unchanged case-designer behaviour)', () => {
    render(<RateTable lines={LINES} unitsPerCase={UNITS_PER_CASE} />)
    expect(screen.queryByRole('columnheader', { name: 'Quote #' })).not.toBeInTheDocument()
  })

  it('adds Quote # and Expires columns when showQuoteMeta is true (spec §1.3 freight reuse)', () => {
    render(<RateTable lines={LINES} unitsPerCase={UNITS_PER_CASE} showQuoteMeta />)
    expect(screen.getByTestId('rate-line-1-quote-id')).toHaveTextContent('q-fedex-1')
    expect(screen.getByTestId('rate-line-1-expires-at')).toHaveTextContent('2026-10-30T18:00:00Z')
    expect(screen.getByTestId('rate-line-0-quote-id')).toHaveTextContent('—')
  })
})
