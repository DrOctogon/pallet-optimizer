import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { LaneForm, validateLane, shipDateWindow } from './LaneForm.tsx'
import type { LaneDraft } from '../../state/shippingStore.ts'
import type { SavedLane } from '../../lib/shippingSchema.ts'

const TODAY = new Date(2026, 9, 29) // 2026-10-29 local

function baseLane(overrides?: Partial<LaneDraft>): LaneDraft {
  return { from_zip: '93101', to_zip: '10001', residential: false, ship_date: '2026-11-02', ...overrides }
}

const SAVED_LANES: SavedLane[] = [
  { id: 'lane-1', name: 'SB to NYC', from_zip: '93101', to_zip: '10001', residential: false, accessorials: [], created_at: '2026-10-28T00:00:00Z' },
]

function renderForm(overrides?: Partial<Parameters<typeof LaneForm>[0]>) {
  const onChange = vi.fn()
  const onHazmatChange = vi.fn()
  const onPickSavedLane = vi.fn()
  const onSaveLane = vi.fn()
  const props = {
    lane: baseLane({ ship_date: shipDateWindow().min }),
    onChange,
    hazmat: false,
    onHazmatChange,
    savedLanes: SAVED_LANES,
    onPickSavedLane,
    onSaveLane,
    ...overrides,
  }
  render(<LaneForm {...props} />)
  return { onChange, onHazmatChange, onPickSavedLane, onSaveLane }
}

describe('validateLane', () => {
  it('rejects a malformed ZIP', () => {
    const errors = validateLane(baseLane({ from_zip: '931' }), TODAY)
    expect(errors.from_zip).toBeDefined()
  })

  it('accepts a valid 5-digit ZIP and a ZIP+4', () => {
    expect(validateLane(baseLane({ to_zip: '10001-1234' }), TODAY).to_zip).toBeUndefined()
    expect(validateLane(baseLane(), TODAY).to_zip).toBeUndefined()
  })

  it('rejects a ship date before today', () => {
    const errors = validateLane(baseLane({ ship_date: '2026-10-28' }), TODAY)
    expect(errors.ship_date).toBeDefined()
  })

  it('rejects a ship date more than 30 days out', () => {
    const errors = validateLane(baseLane({ ship_date: '2026-12-15' }), TODAY)
    expect(errors.ship_date).toBeDefined()
  })

  it('accepts today and today + 30 days', () => {
    const { min, max } = shipDateWindow(TODAY)
    expect(validateLane(baseLane({ ship_date: min }), TODAY).ship_date).toBeUndefined()
    expect(validateLane(baseLane({ ship_date: max }), TODAY).ship_date).toBeUndefined()
  })

  it('passes with no errors for a fully valid lane', () => {
    expect(validateLane(baseLane(), TODAY)).toEqual({})
  })
})

describe('LaneForm', () => {
  it('shows a validation error for an invalid from-ZIP as the user types', async () => {
    renderForm({ lane: baseLane({ from_zip: '9' }) })
    expect(screen.getByText(/5-digit ZIP/)).toBeInTheDocument()
  })

  it('does not shout errors at an untouched empty form (no alerts on first render)', () => {
    renderForm({ lane: baseLane({ from_zip: '', to_zip: '', ship_date: shipDateWindow().min }) })
    expect(screen.queryByText(/5-digit ZIP/)).not.toBeInTheDocument()
    expect(screen.queryAllByRole('alert')).toHaveLength(0)
    expect(screen.getByLabelText('Ship from ZIP')).not.toHaveAttribute('aria-invalid', 'true')
  })

  it('shows the error for an empty ZIP once the user leaves the field, linked via aria-describedby', async () => {
    const user = userEvent.setup()
    renderForm({ lane: baseLane({ from_zip: '', to_zip: '' }) })
    await user.click(screen.getByLabelText('Ship from ZIP'))
    await user.tab()
    const input = screen.getByLabelText('Ship from ZIP')
    expect(input).toHaveAttribute('aria-invalid', 'true')
    const msg = screen.getByText('Enter a 5-digit ZIP code (e.g. 93101)')
    expect(input.getAttribute('aria-describedby')).toBe(msg.id)
    expect(screen.queryByText('Enter a 5-digit ZIP code (e.g. 10001)')).not.toBeInTheDocument()
  })

  it('calls onChange with the updated draft when a field changes', async () => {
    const user = userEvent.setup()
    const { onChange } = renderForm()
    await user.type(screen.getByLabelText('Ship from ZIP'), '5')
    expect(onChange).toHaveBeenCalled()
  })

  it('toggles hazmat via its own callback', async () => {
    const user = userEvent.setup()
    const { onHazmatChange } = renderForm()
    await user.click(screen.getByLabelText('Hazmat contents'))
    expect(onHazmatChange).toHaveBeenCalledWith(true)
  })

  it('picking a saved lane calls onPickSavedLane with the full saved lane', async () => {
    const user = userEvent.setup()
    const { onPickSavedLane } = renderForm()
    await user.selectOptions(screen.getByLabelText('Saved lane'), 'lane-1')
    expect(onPickSavedLane).toHaveBeenCalledWith(SAVED_LANES[0])
  })

  it('saving a lane opens a name field and calls onSaveLane with the current lane', async () => {
    const user = userEvent.setup()
    const { onSaveLane } = renderForm()
    await user.click(screen.getByRole('button', { name: 'Save lane' }))
    await user.type(screen.getByLabelText('Lane name'), 'My lane')
    await user.click(screen.getByRole('button', { name: 'Confirm save' }))
    expect(onSaveLane).toHaveBeenCalledWith({ name: 'My lane', from_zip: '93101', to_zip: '10001', residential: false, accessorials: [] })
  })
})

describe('LaneForm — freight variant (spec §1.3)', () => {
  function freightLane(overrides?: Partial<LaneDraft>): LaneDraft {
    return { from_zip: '93101', to_zip: '10001', pickup_date: shipDateWindow().min, accessorials: [], ...overrides }
  }

  it('shows a Pickup date field (not Ship date) and no Residential checkbox', () => {
    renderForm({ lane: freightLane(), variant: 'freight' })
    expect(screen.getByLabelText('Pickup date')).toBeInTheDocument()
    expect(screen.queryByLabelText('Ship date')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Residential destination')).not.toBeInTheDocument()
  })

  it('shows all 7 accessorial checkboxes, unchecked by default', () => {
    renderForm({ lane: freightLane(), variant: 'freight' })
    for (const label of [
      'Liftgate pickup',
      'Liftgate delivery',
      'Residential delivery',
      'Limited-access pickup',
      'Limited-access delivery',
      'Inside delivery',
      'Appointment',
    ]) {
      expect(screen.getByLabelText(label)).not.toBeChecked()
    }
  })

  it('toggling an accessorial calls onChange with it added to the lane', async () => {
    const user = userEvent.setup()
    const { onChange } = renderForm({ lane: freightLane(), variant: 'freight' })
    await user.click(screen.getByLabelText('Liftgate delivery'))
    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ accessorials: ['liftgate_delivery'] }))
  })

  it('rejects a pickup date outside today..+30 (freight uses the same window rule)', () => {
    const errors = validateLane(freightLane({ pickup_date: '2026-12-15' }), TODAY, 'freight')
    expect(errors.ship_date).toBeDefined()
  })

  it('freight variant: an untouched empty form shows no errors either', () => {
    renderForm({ lane: freightLane({ from_zip: '', to_zip: '' }), variant: 'freight' })
    expect(screen.queryAllByRole('alert')).toHaveLength(0)
  })

  it('still validates ZIPs the same way in the freight variant', () => {
    renderForm({ lane: freightLane({ from_zip: '9' }), variant: 'freight' })
    expect(screen.getByText(/5-digit ZIP/)).toBeInTheDocument()
  })
})
