import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { CompareModes } from './CompareModes.tsx'
import type { CompareEntry } from '../../lib/shippingSchema.ts'

const LTL: CompareEntry = { mode: 'ltl', total_cents: 48500, cost_per_unit_cents: 6063, provider: 'fedex', service_name: 'FedEx Freight Priority', basis: 'quoted' }
const FTL: CompareEntry = { mode: 'ftl', total_cents: 185000, cost_per_unit_cents: 23125, provider: 'loadsmart', service_name: 'Full truckload, dry van', basis: 'quoted' }
const PARCEL: CompareEntry = { mode: 'parcel', total_cents: 6560, cost_per_unit_cents: 820, provider: 'easypost', service_name: 'USPS Ground Advantage', basis: 'scaled_estimate' }

describe('CompareModes (spec §1.3 "Compare modes")', () => {
  it('renders nothing for an empty entry list', () => {
    const { container } = render(<CompareModes entries={[]} totalUnits={8} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('renders one chip per mode with total and cost per unit', () => {
    render(<CompareModes entries={[LTL, FTL, PARCEL]} totalUnits={8} />)
    expect(screen.getByTestId('compare-chip-ltl')).toHaveTextContent('$485.00')
    expect(screen.getByTestId('compare-chip-ltl')).toHaveTextContent('$60.63/unit')
    expect(screen.getByTestId('compare-chip-ftl')).toHaveTextContent('$1,850.00') // R30e: thousands grouping
    expect(screen.getByTestId('compare-chip-ftl')).toHaveTextContent('$231.25/unit')
  })

  it('formats the parcel chip exactly as spec P-C2: "Parcel — $X.XX/unit (estimate, N × single-case rate)"', () => {
    render(<CompareModes entries={[LTL, FTL, PARCEL]} totalUnits={8} />)
    expect(screen.getByTestId('compare-chip-parcel')).toHaveTextContent('Parcel — $8.20/unit (estimate, 8 × single-case rate)')
  })

  it('highlights the cheapest-per-unit chip', () => {
    render(<CompareModes entries={[LTL, FTL, PARCEL]} totalUnits={8} />)
    expect(screen.getByTestId('compare-chip-parcel')).toHaveClass('compare-chip-cheapest')
    expect(screen.getByTestId('compare-chip-ltl')).not.toHaveClass('compare-chip-cheapest')
    expect(screen.getByTestId('compare-chip-ftl')).not.toHaveClass('compare-chip-cheapest')
  })

  it('falls back to total when cost_per_unit_cents is null for the cheapest comparison', () => {
    const noUnit: CompareEntry = { ...LTL, cost_per_unit_cents: null, total_cents: 100 }
    const other: CompareEntry = { ...FTL, cost_per_unit_cents: null, total_cents: 200 }
    render(<CompareModes entries={[noUnit, other]} totalUnits={null} />)
    expect(screen.getByTestId('compare-chip-ltl')).toHaveClass('compare-chip-cheapest')
  })

  // R30d: the chip showed the raw lowercase provider id next to a Title-Case service name
  // (e.g. "fake Fake LTL") — fixed to show one formatted carrier label, never the raw id.
  it('shows a formatted provider label, never the raw lowercase provider id (R30d)', () => {
    const fake: CompareEntry = { mode: 'ltl', total_cents: 1000, cost_per_unit_cents: 100, provider: 'fake', service_name: 'Fake LTL', basis: 'quoted' }
    render(<CompareModes entries={[fake]} totalUnits={10} />)
    const chip = screen.getByTestId('compare-chip-ltl')
    expect(chip).toHaveTextContent('FAKE Fake LTL')
    expect(chip.textContent).not.toMatch(/\bfake\b/) // the raw lowercase id never appears
  })

  it('falls back to an uppercased provider id for an unrecognized future provider', () => {
    const future: CompareEntry = { mode: 'ltl', total_cents: 1000, cost_per_unit_cents: 100, provider: 'newcarrier', service_name: 'Ground', basis: 'quoted' }
    render(<CompareModes entries={[future]} totalUnits={10} />)
    expect(screen.getByTestId('compare-chip-ltl')).toHaveTextContent('NEWCARRIER Ground')
  })
})
