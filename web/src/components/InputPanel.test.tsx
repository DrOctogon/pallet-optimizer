import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, renderHook, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { InputPanel } from './InputPanel.tsx'
import { useSolve } from '../lib/useSolve.ts'
import { useAppStore } from '../state/store.ts'
import { formatInputLength } from '../lib/units.ts'
import * as api from '../lib/api.ts'
import * as casesApi from '../lib/casesApi.ts'

vi.mock('../lib/api.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/api.ts')>()
  return {
    ...actual,
    getPallets: vi.fn(),
    createPallet: vi.fn(),
    deletePallet: vi.fn(),
    solveRequest: vi.fn(),
  }
})

vi.mock('../lib/casesApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/casesApi.ts')>()
  return { ...actual, listCases: vi.fn() }
})

function wrapperFor(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
}

function renderPanel() {
  const client = new QueryClient()
  return { client, ...render(<InputPanel />, { wrapper: wrapperFor(client) }) }
}

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  vi.mocked(api.getPallets).mockReset().mockResolvedValue({ presets: [], custom: [] })
  vi.mocked(api.createPallet).mockReset()
  vi.mocked(api.deletePallet).mockReset()
  vi.mocked(api.solveRequest).mockReset()
  vi.mocked(casesApi.listCases).mockReset().mockResolvedValue([])
})

afterEach(() => {
  cleanup()
})

describe('InputPanel — case length field', () => {
  it('parses a mixed fraction, canonicalizes mm, and keeps the raw text until blur', async () => {
    const user = userEvent.setup()
    renderPanel()
    const input = within(screen.getByTestId('case-section')).getByLabelText('Length') as HTMLInputElement
    await user.clear(input)
    await user.type(input, '16 1/4')

    expect(useAppStore.getState().inputs.case.length_mm).toBe(412.75)
    expect(input.value).toBe('16 1/4')

    fireEvent.blur(input)
    expect(input.value).toBe('16.25')
  })

  it('shows an error for unparsable text and disables useSolve', async () => {
    const user = userEvent.setup()
    renderPanel()
    const input = within(screen.getByTestId('case-section')).getByLabelText('Length') as HTMLInputElement
    await user.clear(input)
    await user.type(input, 'abc')

    expect(input).toHaveAttribute('aria-invalid', 'true')
    const describedBy = input.getAttribute('aria-describedby')
    expect(describedBy).toBeTruthy()
    expect(document.getElementById(describedBy!)).toHaveTextContent(/.+/)

    const client = new QueryClient()
    const { result } = renderHook(() => useSolve(), { wrapper: wrapperFor(client) })
    expect(result.current.enabled).toBe(false)
  })
})

describe('InputPanel — cross-field validation', () => {
  it('flags max load height when it no longer exceeds the pallet height', async () => {
    const user = userEvent.setup()
    renderPanel()
    const input = screen.getByLabelText('Max load height') as HTMLInputElement
    // Starter pallet (GMA) height is 152.4mm (~6in); 5in load height is below it.
    await user.clear(input)
    await user.type(input, '5')

    const describedBy = input.getAttribute('aria-describedby')
    expect(describedBy).toBeTruthy()
    expect(document.getElementById(describedBy!)).toHaveTextContent(/exceed/i)
  })

  it('keeps the max-load-height cross-field error visible after a unit-system toggle', async () => {
    const user = userEvent.setup()
    renderPanel()
    const input = screen.getByLabelText('Max load height') as HTMLInputElement
    // Starter pallet (GMA) height is 152.4mm (~6in); 5in load height is below it.
    await user.clear(input)
    await user.type(input, '5')

    const describedBy = input.getAttribute('aria-describedby')
    expect(describedBy).toBeTruthy()
    expect(document.getElementById(describedBy!)).toHaveTextContent(/exceed/i)

    // Toggling units does not change the canonical max_load_height_mm (unit-independent
    // storage) or the still-active violation — the error must stay visible.
    act(() => {
      useAppStore.getState().setUnitSystem('metric')
    })

    const describedByAfter = input.getAttribute('aria-describedby')
    expect(describedByAfter).toBeTruthy()
    expect(document.getElementById(describedByAfter!)).toHaveTextContent(/exceed/i)
  })

  it('clears the max-load-height cross-field error once the violation is fixed, even after a unit toggle', async () => {
    const user = userEvent.setup()
    renderPanel()
    const input = screen.getByLabelText('Max load height') as HTMLInputElement
    await user.clear(input)
    await user.type(input, '5')
    expect(document.getElementById(input.getAttribute('aria-describedby')!)).toHaveTextContent(/exceed/i)

    act(() => {
      useAppStore.getState().setUnitSystem('metric')
    })
    expect(input.getAttribute('aria-describedby')).toBeTruthy()

    await user.clear(input)
    await user.type(input, '2000')

    expect(input.getAttribute('aria-invalid')).not.toBe('true')
    expect(input.getAttribute('aria-describedby')).toBeFalsy()
  })
})

describe('InputPanel — unit system', () => {
  it('reformats the case length when the unit system toggles to metric', () => {
    renderPanel()
    const input = within(screen.getByTestId('case-section')).getByLabelText('Length') as HTMLInputElement
    expect(input.value).toBe('16')

    act(() => {
      useAppStore.getState().setUnitSystem('metric')
    })

    expect(input.value).toBe('406.4')
  })
})

describe('InputPanel — overhang blank semantics (§4.2: overhang is not nullable)', () => {
  it('maps a cleared overhang field to 0, reformats to "0" on blur, and avoids "no limit" copy', async () => {
    const user = userEvent.setup()
    renderPanel()
    const input = screen.getByLabelText('Overhang (length)') as HTMLInputElement
    await user.clear(input)

    expect(useAppStore.getState().inputs.constraints.max_overhang_mm.length).toBe(0)

    fireEvent.blur(input)
    expect(input.value).toBe('0')

    const describedBy = input.getAttribute('aria-describedby')
    if (describedBy) {
      expect(document.getElementById(describedBy)).not.toHaveTextContent(/no limit/i)
    }
    expect(screen.queryByText(/no limit/i)).not.toBeInTheDocument()
  })
})

describe('InputPanel — read-only mode', () => {
  it('disables every input when readOnly is true', () => {
    useAppStore.setState({ readOnly: true })
    renderPanel()
    expect(within(screen.getByTestId('case-section')).getByLabelText('Length')).toBeDisabled()
    expect(screen.getByLabelText('Max load height')).toBeDisabled()
  })

  it('disables the case preset picker when readOnly is true (same guard as PalletPicker)', () => {
    useAppStore.setState({ readOnly: true })
    renderPanel()
    expect(screen.getByLabelText('Standard case size')).toBeDisabled()
  })
})

describe('InputPanel — case preset note', () => {
  it('clears the preset note once a manual edit reverts the selection to "Custom"', async () => {
    vi.mocked(casesApi.listCases).mockResolvedValue([])
    const user = userEvent.setup()
    renderPanel()
    const select = screen.getByLabelText('Standard case size') as HTMLSelectElement

    await user.selectOptions(select, 'iso-600x400')
    expect(screen.getByText('ISO sizes set length and width only; height kept')).toBeInTheDocument()

    const lengthInput = within(screen.getByTestId('case-section')).getByLabelText('Length') as HTMLInputElement
    await user.clear(lengthInput)
    await user.type(lengthInput, '999')
    fireEvent.blur(lengthInput)

    expect(screen.queryByText('ISO sizes set length and width only; height kept')).not.toBeInTheDocument()
  })
})

describe('InputPanel — pallet picker', () => {
  it('lists presets from getPallets and updates pallet dims+name on selection', async () => {
    vi.mocked(api.getPallets).mockResolvedValue({
      presets: [
        { key: 'gma-48x40', name: 'GMA 48×40 in', length_mm: 1219.2, width_mm: 1016, height_mm: 152.4, weight_kg: 21.8 },
        { key: 'eur-1', name: 'EUR 1 (EPAL) 1200×800', length_mm: 1200, width_mm: 800, height_mm: 144, weight_kg: 25 },
      ],
      custom: [],
    })
    const user = userEvent.setup()
    renderPanel()
    const select = (await screen.findByLabelText('Pallet')) as HTMLSelectElement
    await screen.findByText('EUR 1 (EPAL) 1200×800')
    await user.selectOptions(select, 'eur-1')

    const pallet = useAppStore.getState().inputs.pallet
    expect(pallet.name).toBe('EUR 1 (EPAL) 1200×800')
    expect(pallet.length_mm).toBe(1200)
    expect(pallet.width_mm).toBe(800)
    expect(pallet.height_mm).toBe(144)
    expect(pallet.weight_kg).toBe(25)
  })

  it('renames the pallet to "Custom" when a dimension is edited', async () => {
    const user = userEvent.setup()
    renderPanel()
    const lengthInput = within(screen.getByTestId('pallet-section')).getByLabelText('Length') as HTMLInputElement
    await user.clear(lengthInput)
    await user.type(lengthInput, '50')

    expect(useAppStore.getState().inputs.pallet.name).toBe('Custom')
  })

  it('POSTs a custom pallet named "Custom LxW" when saving an edited (unnamed) pallet', async () => {
    vi.mocked(api.createPallet).mockResolvedValue({
      id: 'new-id',
      name: 'Custom 50×40',
      length_mm: 1270,
      width_mm: 1016,
      height_mm: 152.4,
      weight_kg: 21.8,
      created_at: '2026-01-01T00:00:00Z',
    })
    const user = userEvent.setup()
    renderPanel()
    const lengthInput = within(screen.getByTestId('pallet-section')).getByLabelText('Length') as HTMLInputElement
    await user.clear(lengthInput)
    await user.type(lengthInput, '50')
    fireEvent.blur(lengthInput)

    await user.click(screen.getByRole('button', { name: 'Save as custom pallet' }))

    const call = vi.mocked(api.createPallet).mock.calls[0]?.[0]
    expect(call).toEqual({
      name: 'Custom 50×40',
      length_mm: 1270,
      width_mm: 1016,
      height_mm: 152.4,
      weight_kg: 21.8,
    })
  })

  it('clears a stale pallet-length error when a preset switch resyncs the field', async () => {
    vi.mocked(api.getPallets).mockResolvedValue({
      presets: [
        { key: 'gma-48x40', name: 'GMA 48×40 in', length_mm: 1219.2, width_mm: 1016, height_mm: 152.4, weight_kg: 21.8 },
        { key: 'eur-1', name: 'EUR 1 (EPAL) 1200×800', length_mm: 1200, width_mm: 800, height_mm: 144, weight_kg: 25 },
      ],
      custom: [],
    })
    const user = userEvent.setup()
    renderPanel()
    const select = (await screen.findByLabelText('Pallet')) as HTMLSelectElement
    await screen.findByText('EUR 1 (EPAL) 1200×800')

    const lengthInput = within(screen.getByTestId('pallet-section')).getByLabelText('Length') as HTMLInputElement
    await user.clear(lengthInput)
    await user.type(lengthInput, 'abc')
    expect(useAppStore.getState().fieldErrors['pallet-length']).toBeTruthy()

    await user.selectOptions(select, 'eur-1')

    expect(useAppStore.getState().fieldErrors['pallet-length']).toBeUndefined()
    expect(useAppStore.getState().fieldErrors).toEqual({})
    expect(lengthInput.value).toBe(formatInputLength(1200, useAppStore.getState().unitSystem))
    expect(useAppStore.getState().inputs.pallet.length_mm).toBe(1200)

    const client = new QueryClient()
    const { result } = renderHook(() => useSolve(), { wrapper: wrapperFor(client) })
    expect(result.current.enabled).toBe(true)
  })

  it('deletes the selected custom pallet', async () => {
    vi.mocked(api.getPallets).mockResolvedValue({
      presets: [],
      custom: [
        { id: 'custom-1', name: 'My Custom', length_mm: 1000, width_mm: 800, height_mm: 140, weight_kg: 20, created_at: '2026-01-01T00:00:00Z' },
      ],
    })
    const user = userEvent.setup()
    renderPanel()
    const select = (await screen.findByLabelText('Pallet')) as HTMLSelectElement
    await screen.findByText('My Custom')
    await user.selectOptions(select, 'custom-custom-1')

    await user.click(screen.getByRole('button', { name: 'Delete' }))

    const call = vi.mocked(api.deletePallet).mock.calls[0]?.[0]
    expect(call).toBe('custom-1')
  })
})
