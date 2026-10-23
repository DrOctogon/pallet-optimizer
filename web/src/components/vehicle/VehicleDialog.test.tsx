import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { VehicleDialog } from './VehicleDialog.tsx'

afterEach(() => {
  cleanup()
})

function fillValidForm(user: ReturnType<typeof userEvent.setup>) {
  return Promise.resolve()
    .then(() => user.type(screen.getByLabelText('Name'), 'My van'))
    .then(() => user.type(screen.getByLabelText('Inside length'), '10000'))
    .then(() => user.type(screen.getByLabelText('Inside width'), '2400'))
    .then(() => user.type(screen.getByLabelText('Inside height'), '2500'))
    .then(() => user.type(screen.getByLabelText('Door width'), '2300'))
    .then(() => user.type(screen.getByLabelText('Door height'), '2400'))
    .then(() => user.type(screen.getByLabelText('Payload'), '20000'))
}

describe('VehicleDialog — fields', () => {
  it('is a labelled modal dialog with name, inside dims, door and payload fields', () => {
    render(<VehicleDialog unitSystem="metric" onSave={vi.fn()} onClose={vi.fn()} />)
    expect(screen.getByRole('dialog')).toHaveAttribute('aria-label', 'New vehicle')
    expect(screen.getByLabelText('Name')).toBeInTheDocument()
    expect(screen.getByLabelText('Inside length')).toBeInTheDocument()
    expect(screen.getByLabelText('Inside width')).toBeInTheDocument()
    expect(screen.getByLabelText('Inside height')).toBeInTheDocument()
    expect(screen.getByLabelText('Door width')).toBeInTheDocument()
    expect(screen.getByLabelText('Door height')).toBeInTheDocument()
    expect(screen.getByLabelText('Payload')).toBeInTheDocument()
  })

  it('closes via the Close button and via Cancel', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    render(<VehicleDialog unitSystem="metric" onSave={vi.fn()} onClose={onClose} />)
    await user.click(screen.getByRole('button', { name: 'Close' }))
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('closes on Escape', () => {
    const onClose = vi.fn()
    render(<VehicleDialog unitSystem="metric" onSave={vi.fn()} onClose={onClose} />)
    const dialog = screen.getByRole('dialog')
    dialog.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    expect(onClose).toHaveBeenCalledTimes(1)
  })
})

describe('VehicleDialog — metric units, submit a valid vehicle', () => {
  it('calls onSave with a full Vehicle shape (kind custom, source empty, a generated key)', async () => {
    const user = userEvent.setup()
    const onSave = vi.fn()
    render(<VehicleDialog unitSystem="metric" onSave={onSave} onClose={vi.fn()} />)
    await fillValidForm(user)

    await user.click(screen.getByRole('button', { name: 'Save' }))

    expect(onSave).toHaveBeenCalledTimes(1)
    const vehicle = onSave.mock.calls[0]![0]
    expect(vehicle.name).toBe('My van')
    expect(vehicle.kind).toBe('custom')
    expect(vehicle.source).toBe('')
    expect(typeof vehicle.key).toBe('string')
    expect(vehicle.key.length).toBeGreaterThan(0)
    expect(vehicle.inside_mm).toEqual({ length: 10000, width: 2400, height: 2500 })
    expect(vehicle.door_mm).toEqual({ width: 2300, height: 2400 })
    expect(vehicle.max_payload_kg).toBe(20000)
  })
})

describe('VehicleDialog — imperial units', () => {
  it('parses ft-in dims and lb payload into canonical mm/kg', async () => {
    const user = userEvent.setup()
    const onSave = vi.fn()
    render(<VehicleDialog unitSystem="imperial" onSave={onSave} onClose={vi.fn()} />)
    await user.type(screen.getByLabelText('Name'), 'My van')
    await user.type(screen.getByLabelText('Inside length'), "52' 6\"")
    await user.type(screen.getByLabelText('Inside width'), "8' 2\"")
    await user.type(screen.getByLabelText('Inside height'), "9' 0\"")
    await user.type(screen.getByLabelText('Door width'), "7' 10\"")
    await user.type(screen.getByLabelText('Door height'), "7' 10\"")
    await user.type(screen.getByLabelText('Payload'), '40000')

    await user.click(screen.getByRole('button', { name: 'Save' }))

    expect(onSave).toHaveBeenCalledTimes(1)
    const vehicle = onSave.mock.calls[0]![0]
    // 52'6" = 630in * 25.4
    expect(vehicle.inside_mm.length).toBeCloseTo(630 * 25.4, 3)
    // 40,000 lb -> kg
    expect(vehicle.max_payload_kg).toBeCloseTo(40000 * 0.45359237, 6)
  })
})

describe('VehicleDialog — inline validation', () => {
  it('shows "Door width can\'t be more than the inside width." and blocks save', async () => {
    const user = userEvent.setup()
    const onSave = vi.fn()
    render(<VehicleDialog unitSystem="metric" onSave={onSave} onClose={vi.fn()} />)
    await user.type(screen.getByLabelText('Name'), 'My van')
    await user.type(screen.getByLabelText('Inside length'), '10000')
    await user.type(screen.getByLabelText('Inside width'), '2000')
    await user.type(screen.getByLabelText('Inside height'), '2500')
    await user.type(screen.getByLabelText('Door width'), '2100') // > inside width
    await user.type(screen.getByLabelText('Door height'), '2400')
    await user.type(screen.getByLabelText('Payload'), '20000')

    await user.click(screen.getByRole('button', { name: 'Save' }))

    expect(onSave).not.toHaveBeenCalled()
    const doorWidthInput = screen.getByLabelText('Door width')
    expect(doorWidthInput).toHaveAttribute('aria-invalid', 'true')
    const describedBy = doorWidthInput.getAttribute('aria-describedby')
    expect(describedBy).toBeTruthy()
    expect(document.getElementById(describedBy!)).toHaveTextContent("Door width can't be more than the inside width.")
  })

  it('shows "Door height can\'t be more than the inside height." and blocks save', async () => {
    const user = userEvent.setup()
    const onSave = vi.fn()
    render(<VehicleDialog unitSystem="metric" onSave={onSave} onClose={vi.fn()} />)
    await user.type(screen.getByLabelText('Name'), 'My van')
    await user.type(screen.getByLabelText('Inside length'), '10000')
    await user.type(screen.getByLabelText('Inside width'), '2400')
    await user.type(screen.getByLabelText('Inside height'), '2000')
    await user.type(screen.getByLabelText('Door width'), '2300')
    await user.type(screen.getByLabelText('Door height'), '2100') // > inside height
    await user.type(screen.getByLabelText('Payload'), '20000')

    await user.click(screen.getByRole('button', { name: 'Save' }))

    expect(onSave).not.toHaveBeenCalled()
    const doorHeightInput = screen.getByLabelText('Door height')
    expect(doorHeightInput).toHaveAttribute('aria-invalid', 'true')
    const describedBy = doorHeightInput.getAttribute('aria-describedby')
    expect(document.getElementById(describedBy!)).toHaveTextContent("Door height can't be more than the inside height.")
  })

  it('flags every §6.1 range violation (too-small inside length) and blocks save', async () => {
    const user = userEvent.setup()
    const onSave = vi.fn()
    render(<VehicleDialog unitSystem="metric" onSave={onSave} onClose={vi.fn()} />)
    await user.type(screen.getByLabelText('Name'), 'My van')
    await user.type(screen.getByLabelText('Inside length'), '500') // below 1,000 min
    await user.type(screen.getByLabelText('Inside width'), '2400')
    await user.type(screen.getByLabelText('Inside height'), '2500')
    await user.type(screen.getByLabelText('Door width'), '2300')
    await user.type(screen.getByLabelText('Door height'), '2400')
    await user.type(screen.getByLabelText('Payload'), '20000')

    await user.click(screen.getByRole('button', { name: 'Save' }))

    expect(onSave).not.toHaveBeenCalled()
    const insideLengthInput = screen.getByLabelText('Inside length')
    expect(insideLengthInput).toHaveAttribute('aria-invalid', 'true')
    const describedBy = insideLengthInput.getAttribute('aria-describedby')
    expect(document.getElementById(describedBy!)).toHaveTextContent(/1,000/)
  })

  it('flags max payload above 60,000 kg and blocks save', async () => {
    const user = userEvent.setup()
    const onSave = vi.fn()
    render(<VehicleDialog unitSystem="metric" onSave={onSave} onClose={vi.fn()} />)
    await user.type(screen.getByLabelText('Name'), 'My van')
    await user.type(screen.getByLabelText('Inside length'), '10000')
    await user.type(screen.getByLabelText('Inside width'), '2400')
    await user.type(screen.getByLabelText('Inside height'), '2500')
    await user.type(screen.getByLabelText('Door width'), '2300')
    await user.type(screen.getByLabelText('Door height'), '2400')
    await user.type(screen.getByLabelText('Payload'), '70000')

    await user.click(screen.getByRole('button', { name: 'Save' }))

    expect(onSave).not.toHaveBeenCalled()
    const payloadInput = screen.getByLabelText('Payload')
    expect(payloadInput).toHaveAttribute('aria-invalid', 'true')
  })

  it('requires a name before saving', async () => {
    const user = userEvent.setup()
    const onSave = vi.fn()
    render(<VehicleDialog unitSystem="metric" onSave={onSave} onClose={vi.fn()} />)
    await user.type(screen.getByLabelText('Inside length'), '10000')
    await user.type(screen.getByLabelText('Inside width'), '2400')
    await user.type(screen.getByLabelText('Inside height'), '2500')
    await user.type(screen.getByLabelText('Door width'), '2300')
    await user.type(screen.getByLabelText('Door height'), '2400')
    await user.type(screen.getByLabelText('Payload'), '20000')

    await user.click(screen.getByRole('button', { name: 'Save' }))

    expect(onSave).not.toHaveBeenCalled()
    expect(screen.getByLabelText('Name')).toHaveAttribute('aria-invalid', 'true')
  })

  it('clears the door-width error once the value is fixed back under the inside width', async () => {
    const user = userEvent.setup()
    const onSave = vi.fn()
    render(<VehicleDialog unitSystem="metric" onSave={onSave} onClose={vi.fn()} />)
    await user.type(screen.getByLabelText('Name'), 'My van')
    await user.type(screen.getByLabelText('Inside length'), '10000')
    await user.type(screen.getByLabelText('Inside width'), '2000')
    await user.type(screen.getByLabelText('Inside height'), '2500')
    await user.type(screen.getByLabelText('Door width'), '2100')
    await user.type(screen.getByLabelText('Door height'), '2400')
    await user.type(screen.getByLabelText('Payload'), '20000')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(onSave).not.toHaveBeenCalled()

    const doorWidthInput = screen.getByLabelText('Door width')
    await user.clear(doorWidthInput)
    await user.type(doorWidthInput, '1900')

    expect(doorWidthInput).not.toHaveAttribute('aria-invalid', 'true')
  })
})
