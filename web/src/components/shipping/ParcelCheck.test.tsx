import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { ParcelCheck } from './ParcelCheck.tsx'
import { E1_ESTIMATE, E5_ESTIMATE } from '../../test/shippingFixtures.ts'
import type { ByCarrier } from '../../lib/shippingSchema.ts'

const E1 = E1_ESTIMATE.packages[0]!.by_carrier
const E5 = E5_ESTIMATE.packages[0]!.by_carrier

// E4 from the spec §2.2 worked-examples table: 300x200x150mm, 2kg -> 12,8,6 in, cube 576
// in3 (<= 1728), USPS DIM "not applied", billable 5/5/5 lb on every carrier, no flags.
const E4: ByCarrier = {
  fedex: { dims_in: [12, 8, 6], cube_in3: 576, actual_lb: 4.409, actual_lb_up: 5, dim_lb: 5, billable_lb: 5, flags: [], notes: [] },
  ups: { dims_in: [12, 8, 6], cube_in3: 576, actual_lb: 4.409, actual_lb_up: 5, dim_lb: 5, billable_lb: 5, flags: [], notes: ['UPS DIM assumes daily/account rates (÷139)'] },
  usps: { dims_in: [12, 8, 6], cube_in3: 576, actual_lb: 4.409, actual_lb_up: 5, dim_lb: null, billable_lb: 5, flags: [], notes: [] },
}

describe('ParcelCheck', () => {
  it('shows dimensions in inches and actual/billable weight per carrier (E1)', () => {
    render(<ParcelCheck estimate={E1} />)
    expect(screen.getByText('Dimensions: 16 × 12 × 10 in')).toBeInTheDocument()
    expect(screen.getByText('Actual weight: 26.455 lb')).toBeInTheDocument()
    const table = screen.getByTestId('parcel-check')
    expect(table).toHaveTextContent('FedEx')
    expect(table).toHaveTextContent('27 lb')
  })

  it('shows "not applied" for USPS DIM when the cube is at or under 1 ft³ (E4)', () => {
    render(<ParcelCheck estimate={E4} />)
    expect(screen.getByTestId('usps-dim-note')).toHaveTextContent('not applied')
  })

  it('shows the USPS DIM weight value when it applies (E1)', () => {
    render(<ParcelCheck estimate={E1} />)
    expect(screen.getByTestId('usps-dim-note')).toHaveTextContent('USPS DIM weight: 14 lb')
  })

  it('explains every flag as a sentence (E5, including the usps_dim_capped note)', () => {
    render(<ParcelCheck estimate={E5} />)
    const list = screen.getByTestId('parcel-check-flag-sentences')
    expect(list).toHaveTextContent('FedEx AH: length + girth 118 in exceeds 105 in.')
    expect(list).toHaveTextContent('USPS USPS DIM cap: DIM weight 91 lb is billed at the 70 lb USPS cap.')
  })

  it('shows a no-flags message when a candidate has no flags (E1)', () => {
    render(<ParcelCheck estimate={E1} />)
    expect(screen.getByText('No carrier flags for this case.')).toBeInTheDocument()
  })
})
