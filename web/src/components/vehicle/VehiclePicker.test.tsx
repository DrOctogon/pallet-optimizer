import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, within, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { VehiclePicker } from './VehiclePicker.tsx'
import { VEHICLE_PRESETS } from '../../lib/vehicleDefaults.ts'
import type { VehicleSettings } from '../../lib/vehicleSchema.ts'
import * as vehicleApi from '../../lib/vehicleApi.ts'

vi.mock('../../lib/vehicleApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/vehicleApi.ts')>()
  return { ...actual, listVehicles: vi.fn(), createVehicle: vi.fn(), deleteVehicle: vi.fn() }
})

function wrapperFor(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
}

function renderPicker(props: Partial<React.ComponentProps<typeof VehiclePicker>> = {}) {
  const onChange = vi.fn()
  const client = new QueryClient()
  const defaults = { value: null as VehicleSettings | null, onChange, unitSystem: 'metric' as const }
  const utils = render(<VehiclePicker {...defaults} {...props} />, { wrapper: wrapperFor(client) })
  return { onChange, client, ...utils }
}

const custom53 = { ...VEHICLE_PRESETS.find((v) => v.key === 'us-53-van')!, key: 'custom-key-1', source: '', id: 'custom-1' }

beforeEach(() => {
  vi.mocked(vehicleApi.listVehicles).mockReset().mockResolvedValue({ presets: VEHICLE_PRESETS, custom: [] })
  vi.mocked(vehicleApi.createVehicle).mockReset()
  vi.mocked(vehicleApi.deleteVehicle).mockReset()
})

afterEach(() => {
  cleanup()
})

describe('VehiclePicker — dropdown', () => {
  it('is a native select with optgroups Containers / US trailers / EU trailers / My vehicles, plus "New vehicle…"', async () => {
    vi.mocked(vehicleApi.listVehicles).mockResolvedValue({ presets: VEHICLE_PRESETS, custom: [custom53] })
    renderPicker()
    const select = (await screen.findByLabelText('Vehicle')) as HTMLSelectElement
    expect(select.tagName).toBe('SELECT')
    await within(select).findByText("53' dry van", { selector: 'option' })
    const groupLabels = Array.from(select.querySelectorAll('optgroup')).map((g) => g.getAttribute('label'))
    expect(groupLabels).toEqual(['Containers', 'US trailers', 'EU trailers', 'My vehicles'])
    expect(within(select).getByText('New vehicle…')).toBeInTheDocument()
    expect(within(select).getByText("20' container")).toBeInTheDocument()
    expect(within(select).getAllByText("53' dry van").length).toBeGreaterThan(0)
    expect(within(select).getByText('13.6 m curtainsider')).toBeInTheDocument()
  })

  it('shows the group note "Typical; check your equipment\'s spec plate"', () => {
    renderPicker()
    expect(screen.getByText("Typical; check your equipment's spec plate")).toBeInTheDocument()
  })

  it('selecting a preset calls onChange with that vehicle and default gap/rotation', async () => {
    const user = userEvent.setup()
    const { onChange } = renderPicker()
    const select = await screen.findByLabelText('Vehicle')

    await user.selectOptions(select, 'iso-20')

    expect(onChange).toHaveBeenCalledWith({
      vehicle: VEHICLE_PRESETS.find((v) => v.key === 'iso-20'),
      gap_mm: 0,
      allow_rotation: true,
      rank_by_vehicle: false,
    })
  })

  it('shows the preset\'s source note when selected and unedited', () => {
    const iso20 = VEHICLE_PRESETS.find((v) => v.key === 'iso-20')!
    renderPicker({ value: { vehicle: iso20, gap_mm: 0, allow_rotation: true, rank_by_vehicle: false } })
    expect(screen.getByText(iso20.source)).toBeInTheDocument()
  })

  it('lists custom vehicles under "My vehicles"', async () => {
    vi.mocked(vehicleApi.listVehicles).mockResolvedValue({ presets: VEHICLE_PRESETS, custom: [custom53] })
    renderPicker()
    const select = await screen.findByLabelText('Vehicle')
    await waitFor(() => expect(within(select).getAllByText("53' dry van", { selector: 'option' })).toHaveLength(2))
    const group = select.querySelector('optgroup[label="My vehicles"]')!
    expect(within(group as HTMLElement).getByText("53' dry van")).toBeInTheDocument()
  })
})

describe('VehiclePicker — editable fields and "edited" labelling', () => {
  function settingsFor(vehicle: VehicleSettings['vehicle']): VehicleSettings {
    return { vehicle, gap_mm: 0, allow_rotation: true, rank_by_vehicle: false }
  }

  it('editing inside length updates the project copy and shows "(edited)" plus "edited from <source>"', async () => {
    const iso20 = VEHICLE_PRESETS.find((v) => v.key === 'iso-20')!
    const user = userEvent.setup()
    const { onChange, rerender } = renderPicker({ value: settingsFor(iso20) })
    const section = screen.getByTestId('vehicle-section')
    const lengthInput = within(section).getByLabelText('Inside length') as HTMLInputElement

    await user.clear(lengthInput)
    await user.type(lengthInput, '6000')

    expect(onChange).toHaveBeenCalled()
    const next = onChange.mock.calls.at(-1)![0] as VehicleSettings
    expect(next.vehicle.inside_mm.length).toBe(6000)
    expect(next.vehicle.name).toBe(iso20.name) // name unchanged, unlike PalletPicker's auto-rename

    rerender(<VehiclePicker value={next} onChange={onChange} unitSystem="metric" />)
    const select = screen.getByLabelText('Vehicle') as HTMLSelectElement
    expect(within(select).getByText(`${iso20.name} (edited)`)).toBeInTheDocument()
    expect(screen.getByText(`edited from ${iso20.source}`)).toBeInTheDocument()
  })

  it('editing door width/height, payload all flow through onChange unchanged in shape', async () => {
    const iso20 = VEHICLE_PRESETS.find((v) => v.key === 'iso-20')!
    const user = userEvent.setup()
    const { onChange } = renderPicker({ value: settingsFor(iso20) })
    const section = screen.getByTestId('vehicle-section')

    const doorWidth = within(section).getByLabelText('Door width') as HTMLInputElement
    await user.clear(doorWidth)
    await user.type(doorWidth, '2000')
    expect((onChange.mock.calls.at(-1)![0] as VehicleSettings).vehicle.door_mm.width).toBe(2000)

    const payload = within(section).getByLabelText('Payload') as HTMLInputElement
    await user.clear(payload)
    await user.type(payload, '15000')
    expect((onChange.mock.calls.at(-1)![0] as VehicleSettings).vehicle.max_payload_kg).toBe(15000)
  })

  it('no editable fields when no vehicle is selected (value null)', () => {
    renderPicker({ value: null })
    expect(screen.queryByLabelText('Inside length')).not.toBeInTheDocument()
  })
})

describe('VehiclePicker — inline validation (R7)', () => {
  function settingsFor(vehicle: VehicleSettings['vehicle']): VehicleSettings {
    return { vehicle, gap_mm: 0, allow_rotation: true, rank_by_vehicle: false }
  }

  it('editing door width past the inside width shows the inline error, linked by aria-describedby, and does not call onChange', async () => {
    const iso20 = VEHICLE_PRESETS.find((v) => v.key === 'iso-20')! // inside width 2352
    const user = userEvent.setup()
    const { onChange } = renderPicker({ value: settingsFor(iso20) })
    const section = screen.getByTestId('vehicle-section')
    const doorWidth = within(section).getByLabelText('Door width') as HTMLInputElement

    onChange.mockClear()
    await user.clear(doorWidth)
    await user.type(doorWidth, '2400') // > inside width 2352

    expect(doorWidth).toHaveAttribute('aria-invalid', 'true')
    const describedBy = doorWidth.getAttribute('aria-describedby')
    expect(describedBy).toBeTruthy()
    expect(document.getElementById(describedBy!)).toHaveTextContent("Door width can't be more than the inside width.")
    expect(onChange).not.toHaveBeenCalled()
  })

  it('a §6.1 out-of-range edit (payload over 60,000 kg) shows the inline error and does not call onChange', () => {
    const iso20 = VEHICLE_PRESETS.find((v) => v.key === 'iso-20')!
    const { onChange } = renderPicker({ value: settingsFor(iso20) })
    const section = screen.getByTestId('vehicle-section')
    const payload = within(section).getByLabelText('Payload') as HTMLInputElement

    onChange.mockClear()
    // One `fireEvent.change` (not per-keystroke `userEvent.type`) so this exercises the
    // final out-of-range value directly, not any in-range digit prefix typed along the way.
    fireEvent.change(payload, { target: { value: '70000' } })

    expect(payload).toHaveAttribute('aria-invalid', 'true')
    const describedBy = payload.getAttribute('aria-describedby')
    expect(document.getElementById(describedBy!)).toHaveTextContent(/60,000/)
    expect(onChange).not.toHaveBeenCalled()
  })

  it('fixing the value back under the inside width clears the error and calls onChange', async () => {
    const iso20 = VEHICLE_PRESETS.find((v) => v.key === 'iso-20')!
    const user = userEvent.setup()
    const { onChange, rerender } = renderPicker({ value: settingsFor(iso20) })
    const section = screen.getByTestId('vehicle-section')
    const doorWidth = within(section).getByLabelText('Door width') as HTMLInputElement

    await user.clear(doorWidth)
    await user.type(doorWidth, '2400') // invalid: > inside width 2352
    expect(doorWidth).toHaveAttribute('aria-invalid', 'true')
    onChange.mockClear()

    await user.clear(doorWidth)
    await user.type(doorWidth, '2000') // valid again

    expect(doorWidth).not.toHaveAttribute('aria-invalid', 'true')
    expect(onChange).toHaveBeenCalled()
    const next = onChange.mock.calls.at(-1)![0] as VehicleSettings
    expect(next.vehicle.door_mm.width).toBe(2000)

    rerender(<VehiclePicker value={next} onChange={onChange} unitSystem="metric" />)
    expect(within(section).getByLabelText('Door width')).not.toHaveAttribute('aria-invalid', 'true')
  })
})

describe('VehiclePicker — imperial units', () => {
  it('shows ft-in for dims and lb for payload', () => {
    const van = VEHICLE_PRESETS.find((v) => v.key === 'us-53-van')!
    renderPicker({ value: { vehicle: van, gap_mm: 0, allow_rotation: true, rank_by_vehicle: false }, unitSystem: 'imperial' })
    const section = screen.getByTestId('vehicle-section')
    const lengthInput = within(section).getByLabelText('Inside length') as HTMLInputElement
    expect(lengthInput.value).toBe(`52' 6"`)
    const payloadInput = within(section).getByLabelText('Payload') as HTMLInputElement
    expect(payloadInput.value).toBe('40000')
  })
})

describe('VehiclePicker — controls', () => {
  it('has a gap field and an "Allow turned pallets" checkbox', () => {
    const iso20 = VEHICLE_PRESETS.find((v) => v.key === 'iso-20')!
    const { onChange } = renderPicker({ value: { vehicle: iso20, gap_mm: 0, allow_rotation: true, rank_by_vehicle: false } })
    expect(screen.getByLabelText('Gap between pallets')).toBeInTheDocument()
    const checkbox = screen.getByRole('checkbox', { name: 'Allow turned pallets' }) as HTMLInputElement
    expect(checkbox.checked).toBe(true)
    checkbox.click()
    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ allow_rotation: false }))
  })

  it('"Save as my vehicle" POSTs a fresh custom-<slug>-<id> key, kind "custom", source "", and re-selects the saved vehicle (not "edited")', async () => {
    const iso20 = VEHICLE_PRESETS.find((v) => v.key === 'iso-20')!
    const user = userEvent.setup()
    const { onChange } = renderPicker({ value: { vehicle: iso20, gap_mm: 0, allow_rotation: true, rank_by_vehicle: false } })

    await user.click(screen.getByRole('button', { name: 'Save as my vehicle' }))

    const posted = vi.mocked(vehicleApi.createVehicle).mock.calls[0]![0]
    expect(posted.key).not.toBe(iso20.key)
    expect(posted.key).toMatch(/^custom-20-container-[0-9a-f]+$/)
    expect(posted.kind).toBe('custom')
    expect(posted.source).toBe('')
    expect(posted.inside_mm).toEqual(iso20.inside_mm) // dims/name carried over unchanged
    expect(posted.name).toBe(iso20.name)

    // R7: the picker re-selects what it just saved — the fresh key means it's a plain
    // custom vehicle, never "<preset> (edited)".
    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ vehicle: posted }))
  })
})

describe('VehiclePicker — New vehicle…', () => {
  it('opens the VehicleDialog and applies the saved vehicle as the current selection', async () => {
    const user = userEvent.setup()
    const { onChange } = renderPicker()
    const select = await screen.findByLabelText('Vehicle')

    await user.selectOptions(select, '__new__')

    expect(await screen.findByRole('dialog', { name: 'New vehicle' })).toBeInTheDocument()

    await user.type(screen.getByLabelText('Name'), 'My van')
    await user.type(screen.getByLabelText('Inside length'), '10000')
    await user.type(screen.getByLabelText('Inside width'), '2400')
    await user.type(screen.getByLabelText('Inside height'), '2500')
    await user.type(screen.getByLabelText('Door width'), '2300')
    await user.type(screen.getByLabelText('Door height'), '2400')
    await user.type(screen.getByLabelText('Payload'), '20000')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    expect(onChange).toHaveBeenCalled()
    const applied = onChange.mock.calls.at(-1)![0] as VehicleSettings
    expect(applied.vehicle.name).toBe('My van')
    expect(applied.vehicle.kind).toBe('custom')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})

describe('VehiclePicker — deleting a selected custom vehicle', () => {
  it('sets the value to null (Delete is enabled only for a custom selection)', async () => {
    vi.mocked(vehicleApi.listVehicles).mockResolvedValue({ presets: VEHICLE_PRESETS, custom: [custom53] })
    vi.mocked(vehicleApi.deleteVehicle).mockResolvedValue(undefined)
    const user = userEvent.setup()
    const { id: customId, ...rest } = custom53
    const value: VehicleSettings = { vehicle: { ...rest }, gap_mm: 0, allow_rotation: true, rank_by_vehicle: false }
    const { onChange } = renderPicker({ value })
    const select = (await screen.findByLabelText('Vehicle')) as HTMLSelectElement
    await waitFor(() => expect(within(select).getAllByText("53' dry van", { selector: 'option' })).toHaveLength(2))

    const deleteButton = screen.getByRole('button', { name: 'Delete' })
    expect(deleteButton).not.toBeDisabled()
    await user.click(deleteButton)

    await waitFor(() => expect(vehicleApi.deleteVehicle).toHaveBeenCalled())
    expect(vi.mocked(vehicleApi.deleteVehicle).mock.calls[0]![0]).toBe(customId)
    expect(onChange).toHaveBeenCalledWith(null)
  })

  it('disables Delete when the selection is a preset (not custom)', () => {
    const iso20 = VEHICLE_PRESETS.find((v) => v.key === 'iso-20')!
    renderPicker({ value: { vehicle: iso20, gap_mm: 0, allow_rotation: true, rank_by_vehicle: false } })
    expect(screen.getByRole('button', { name: 'Delete' })).toBeDisabled()
  })
})

describe('VehiclePicker — disabled (read-only/shared)', () => {
  it('disables the select and controls when disabled', () => {
    const iso20 = VEHICLE_PRESETS.find((v) => v.key === 'iso-20')!
    renderPicker({ value: { vehicle: iso20, gap_mm: 0, allow_rotation: true, rank_by_vehicle: false }, disabled: true })
    expect(screen.getByLabelText('Vehicle')).toBeDisabled()
    expect(screen.getByLabelText('Gap between pallets')).toBeDisabled()
    expect(screen.getByRole('checkbox', { name: 'Allow turned pallets' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Save as my vehicle' })).toBeDisabled()
  })
})
