import { beforeEach, describe, expect, it, vi } from 'vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { CasePresetPicker } from './CasePresetPicker.tsx'
import * as casesApi from '../lib/casesApi.ts'
import type { CustomCase } from '../lib/caseSchema.ts'

vi.mock('../lib/casesApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/casesApi.ts')>()
  return { ...actual, listCases: vi.fn() }
})

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>
}

function renderPicker(props: Partial<React.ComponentProps<typeof CasePresetPicker>> = {}) {
  const onApply = vi.fn()
  const defaults = {
    target: 'outside' as const,
    onApply,
    currentDims: { length_mm: 100, width_mm: 50, height_mm: 200 },
    unitSystem: 'imperial' as const,
  }
  const utils = render(<CasePresetPicker {...defaults} {...props} />, { wrapper })
  return { onApply, ...utils }
}

beforeEach(() => {
  vi.mocked(casesApi.listCases).mockReset().mockResolvedValue([])
})

describe('CasePresetPicker', () => {
  it('is a native <select> with an accessible label', () => {
    renderPicker()
    const select = screen.getByLabelText('Standard case size')
    expect(select.tagName).toBe('SELECT')
  })

  it('disables the select when disabled (read-only/shared mode, like PalletPicker)', () => {
    renderPicker({ disabled: true })
    const select = screen.getByLabelText('Standard case size') as HTMLSelectElement
    expect(select).toBeDisabled()
  })

  it('is not disabled by default', () => {
    renderPicker()
    const select = screen.getByLabelText('Standard case size') as HTMLSelectElement
    expect(select).not.toBeDisabled()
  })

  it('picking "16×12×12 in" fills outside dims exactly (RSC C: +8, +8, +16mm)', async () => {
    const user = userEvent.setup()
    const { onApply } = renderPicker()
    const select = screen.getByLabelText('Standard case size')

    await user.selectOptions(select, 'us-16x12x12')

    expect(onApply).toHaveBeenCalledWith(
      { length_mm: 414.4, width_mm: 312.8, height_mm: 320.8 },
      'Outside estimated from the nominal inside size (RSC, C flute); edit to match your box',
    )
  })

  it('picking ISO 600×400 keeps the height (null signals "don\'t touch height") and shows the note', async () => {
    const user = userEvent.setup()
    const { onApply } = renderPicker()
    const select = screen.getByLabelText('Standard case size')

    await user.selectOptions(select, 'iso-600x400')

    expect(onApply).toHaveBeenCalledWith(
      { length_mm: 600, width_mm: 400, height_mm: null },
      'ISO sizes set length and width only; height kept',
    )
  })

  it('shows "Custom" when currentDims does not match any preset', () => {
    renderPicker({ currentDims: { length_mm: 123, width_mm: 45, height_mm: 67 } })
    const select = screen.getByLabelText('Standard case size') as HTMLSelectElement
    expect(select.value).toBe('__custom__')
    expect(within(select).getByText('Custom')).toBeInTheDocument()
  })

  it('selects the matching preset when currentDims already equals it (e.g. after applying)', () => {
    renderPicker({ currentDims: { length_mm: 414.4, width_mm: 312.8, height_mm: 320.8 } })
    const select = screen.getByLabelText('Standard case size') as HTMLSelectElement
    expect(select.value).toBe('us-16x12x12')
  })

  it('shows "Custom" again after a manual edit moves currentDims off the selected preset', () => {
    const { rerender } = render(
      <CasePresetPicker
        target="outside"
        onApply={vi.fn()}
        currentDims={{ length_mm: 414.4, width_mm: 312.8, height_mm: 320.8 }}
        unitSystem="imperial"
      />,
      { wrapper },
    )
    let select = screen.getByLabelText('Standard case size') as HTMLSelectElement
    expect(select.value).toBe('us-16x12x12')

    rerender(
      <CasePresetPicker
        target="outside"
        onApply={vi.fn()}
        currentDims={{ length_mm: 420, width_mm: 312.8, height_mm: 320.8 }}
        unitSystem="imperial"
      />,
    )
    select = screen.getByLabelText('Standard case size') as HTMLSelectElement
    expect(select.value).toBe('__custom__')
  })

  it('lists "My cases" entries from listCases(), labelled with their basis', async () => {
    const myCase: CustomCase = {
      id: 'case-1',
      name: 'Widget box',
      basis: 'outside',
      dims_mm: { length: 300, width: 200, height: 100 },
      style: 'rsc',
      board: { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
      allowances: null,
      blank: { joint_mm: 35, flap_gap_mm: 3 },
      dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
      rounding_mm: 1,
      version: 1,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    }
    vi.mocked(casesApi.listCases).mockResolvedValue([myCase])

    renderPicker()

    expect(await screen.findByText('Widget box (outside)')).toBeInTheDocument()
  })

  it('target="inside": picking an inside-basis US preset fills dims unconverted', async () => {
    const user = userEvent.setup()
    const { onApply } = renderPicker({ target: 'inside', currentDims: { length_mm: 1, width_mm: 1, height_mm: 1 } })
    const select = screen.getByLabelText('Standard case size')

    await user.selectOptions(select, 'us-16x12x12')

    expect(onApply).toHaveBeenCalledWith({ length_mm: 406.4, width_mm: 304.8, height_mm: 304.8 }, null)
  })

  it('target="inside": picking an outside-basis ISO preset converts length/width down by RSC C, keeps height null', async () => {
    const user = userEvent.setup()
    const { onApply } = renderPicker({ target: 'inside', currentDims: { length_mm: 1, width_mm: 1, height_mm: 1 } })
    const select = screen.getByLabelText('Standard case size')

    await user.selectOptions(select, 'iso-600x400')

    expect(onApply).toHaveBeenCalledWith(
      { length_mm: 592, width_mm: 392, height_mm: null },
      'ISO sizes set length and width only; height kept',
    )
  })

  it('applies a "My cases" inside-basis entry converted with the same RSC C defaults', async () => {
    const myCase: CustomCase = {
      id: 'case-2',
      name: 'Inside box',
      basis: 'inside',
      dims_mm: { length: 100, width: 100, height: 100 },
      style: 'rsc',
      board: { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
      allowances: null,
      blank: { joint_mm: 35, flap_gap_mm: 3 },
      dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
      rounding_mm: 1,
      version: 1,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    }
    vi.mocked(casesApi.listCases).mockResolvedValue([myCase])
    const user = userEvent.setup()
    const { onApply } = renderPicker()

    await screen.findByText('Inside box (inside)')
    const select = screen.getByLabelText('Standard case size')
    await user.selectOptions(select, 'case-case-2')

    expect(onApply).toHaveBeenCalledWith(
      { length_mm: 108, width_mm: 108, height_mm: 116 },
      'Outside estimated from the nominal inside size (RSC, C flute); edit to match your box',
    )
  })
})
