import { describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import { HandlingUnitTable } from './HandlingUnitTable.tsx'
import type { HandlingUnitEstimate, ShipmentEstimate } from '../../lib/shippingSchema.ts'

const F1: HandlingUnitEstimate = { ref: 'B1', count: 1, dims_in: [48, 40, 22], cube_ft3: 24.4444, weight_lb: 218.258, density_lb_ft3: 8.9287, nmfc_class: '100' }

const SHIPMENT_EXACT: ShipmentEstimate = {
  pallets: 8,
  weight_lb: 1746.1,
  linear_ft: 26.7,
  volume_ltl_advisory: true,
  trucks_53ft: 1,
  trucks_basis: 'exact',
  ftl_suggested: true,
}

describe('HandlingUnitTable — handling-unit rows (spec §2.3)', () => {
  it('shows dims, weight, density and NMFC class for F1 in imperial', () => {
    render(
      <HandlingUnitTable
        units={[F1]}
        shipment={null}
        unitSystem="imperial"
        stackable={{}}
        onStackableChange={vi.fn()}
      />,
    )
    const row = screen.getByTestId('handling-unit-row-B1')
    expect(row).toHaveTextContent('48 × 40 × 22 in')
    expect(row).toHaveTextContent('218.3 lb')
    expect(row).toHaveTextContent('8.93 lb/ft³')
    expect(row).toHaveTextContent('100')
  })

  it('converts dims and weight to metric when unitSystem is metric', () => {
    render(
      <HandlingUnitTable units={[F1]} shipment={null} unitSystem="metric" stackable={{}} onStackableChange={vi.fn()} />,
    )
    const row = screen.getByTestId('handling-unit-row-B1')
    // 48 in = 1219.2mm, 40 in = 1016mm, 22 in = 558.8mm
    expect(row).toHaveTextContent('1219.2 × 1016 × 558.8 mm')
    // 218.258 lb = 99.0 kg
    expect(row).toHaveTextContent('99.0 kg')
    // density stays lb/ft3 (industry convention, spec §2.3 literal units)
    expect(row).toHaveTextContent('8.93 lb/ft³')
  })

  it('shows the NMFC estimate caveat as a title on the class cell', () => {
    render(<HandlingUnitTable units={[F1]} shipment={null} unitSystem="imperial" stackable={{}} onStackableChange={vi.fn()} />)
    const classCell = screen.getByTestId('handling-unit-row-B1-class')
    expect(classCell).toHaveAttribute('title', expect.stringContaining('density-based class (estimate)'))
  })

  it('a per-line Stackable toggle defaults to off and calls onStackableChange', async () => {
    const onStackableChange = vi.fn()
    render(<HandlingUnitTable units={[F1]} shipment={null} unitSystem="imperial" stackable={{}} onStackableChange={onStackableChange} />)
    const row = screen.getByTestId('handling-unit-row-B1')
    const toggle = within(row).getByLabelText('Stackable')
    expect(toggle).not.toBeChecked()
    toggle.click()
    expect(onStackableChange).toHaveBeenCalledWith('B1', true)
  })

  it('reflects a stackable=true value passed in', () => {
    render(<HandlingUnitTable units={[F1]} shipment={null} unitSystem="imperial" stackable={{ B1: true }} onStackableChange={vi.fn()} />)
    expect(within(screen.getByTestId('handling-unit-row-B1')).getByLabelText('Stackable')).toBeChecked()
  })
})

describe('HandlingUnitTable — shipment summary (spec §2.3)', () => {
  it('shows total pallets, weight, linear ft and trucks with no basis label when exact', () => {
    render(<HandlingUnitTable units={[F1]} shipment={SHIPMENT_EXACT} unitSystem="imperial" stackable={{}} onStackableChange={vi.fn()} />)
    const summary = screen.getByTestId('shipment-summary')
    expect(summary).toHaveTextContent('8')
    expect(summary).toHaveTextContent('1,746.1 lb')
    expect(summary).toHaveTextContent('26.7 ft')
    expect(summary).toHaveTextContent('1 truck')
    expect(summary).not.toHaveTextContent('approximate')
    expect(summary).not.toHaveTextContent('rough')
  })

  it('shows "(approximate)" for an approximate trucks basis', () => {
    render(
      <HandlingUnitTable
        units={[F1]}
        shipment={{ ...SHIPMENT_EXACT, trucks_basis: 'approximate', trucks_53ft: 2 }}
        unitSystem="imperial"
        stackable={{}}
        onStackableChange={vi.fn()}
      />,
    )
    expect(screen.getByTestId('shipment-summary')).toHaveTextContent('2 trucks (approximate)')
  })

  it('shows "(rough estimate)" for a rough trucks basis', () => {
    render(
      <HandlingUnitTable
        units={[F1]}
        shipment={{ ...SHIPMENT_EXACT, trucks_basis: 'rough', trucks_53ft: 3 }}
        unitSystem="imperial"
        stackable={{}}
        onStackableChange={vi.fn()}
      />,
    )
    expect(screen.getByTestId('shipment-summary')).toHaveTextContent('3 trucks (rough estimate)')
  })

  it('shows "May be rated as volume LTL" when volume_ltl_advisory is set', () => {
    render(<HandlingUnitTable units={[F1]} shipment={SHIPMENT_EXACT} unitSystem="imperial" stackable={{}} onStackableChange={vi.fn()} />)
    expect(screen.getByText('May be rated as volume LTL')).toBeInTheDocument()
  })

  it('omits the volume LTL note when not advisory', () => {
    render(
      <HandlingUnitTable units={[F1]} shipment={{ ...SHIPMENT_EXACT, volume_ltl_advisory: false }} unitSystem="imperial" stackable={{}} onStackableChange={vi.fn()} />,
    )
    expect(screen.queryByText('May be rated as volume LTL')).not.toBeInTheDocument()
  })

  it('renders no summary when shipment is null', () => {
    render(<HandlingUnitTable units={[F1]} shipment={null} unitSystem="imperial" stackable={{}} onStackableChange={vi.fn()} />)
    expect(screen.queryByTestId('shipment-summary')).not.toBeInTheDocument()
  })
})
