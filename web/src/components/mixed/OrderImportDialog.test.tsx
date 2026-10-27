import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { OrderImportDialog } from './OrderImportDialog.tsx'
import { useMixedStore } from '../../state/mixedStore.ts'
import { useAppStore } from '../../state/store.ts'

const VALID_METRIC_CSV =
  'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,orientation,max_weight_on_top_kg,top_only\n' +
  'A-1,Case A,300,200,150,12.5,48,H,,no\n' +
  'A-2,Case B,250,250,100,5,24,HWL,25,yes\n'

beforeEach(() => {
  useMixedStore.setState(useMixedStore.getInitialState(), true)
  useAppStore.setState(useAppStore.getInitialState(), true)
})

function renderDialog(onClose = vi.fn()) {
  return { ...render(<OrderImportDialog onClose={onClose} />), onClose }
}

describe('OrderImportDialog — roles', () => {
  it('has a dialog role, a paste textarea, a file input and a Replace/Append radio group', () => {
    renderDialog()
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Paste rows' })).toBeInTheDocument()
    expect(screen.getByLabelText('Import CSV file')).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: /Replace/ })).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: /Append/ })).toBeInTheDocument()
  })

  it('focuses the dialog on open and traps Tab', async () => {
    const user = userEvent.setup()
    renderDialog()
    const dialog = screen.getByRole('dialog')
    expect(dialog).toHaveFocus()
    const buttons = within(dialog).getAllByRole('button')
    buttons.at(-1)!.focus()
    await user.tab()
    expect(document.activeElement).toBe(within(dialog).getByRole('button', { name: 'Close' }))
  })

  it('calls onClose on Escape', async () => {
    const user = userEvent.setup()
    const { onClose } = renderDialog()
    await user.keyboard('{Escape}')
    expect(onClose).toHaveBeenCalledTimes(1)
  })
})

describe('OrderImportDialog — parsing feedback', () => {
  it('lists unknown columns in a note', async () => {
    const user = userEvent.setup()
    renderDialog()
    const textarea = screen.getByRole('textbox', { name: 'Paste rows' })
    await user.click(textarea)
    await user.paste(
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,extra_col\nA-1,Case,300,200,150,12.5,48,xyz\n',
    )
    expect(screen.getByText(/Unknown columns \(ignored\)/)).toHaveTextContent('extra_col')
  })

  it('shows the metric bare-units banner verbatim', async () => {
    const user = userEvent.setup()
    useAppStore.setState({ unitSystem: 'metric' })
    renderDialog()
    const textarea = screen.getByRole('textbox', { name: 'Paste rows' })
    await user.click(textarea)
    await user.paste('sku,name,length,width,height,weight,qty\nA-1,Case,300,200,150,12.5,48\n')
    expect(
      screen.getByText('No units in the header — read as millimetres and kilograms. Add _mm / _in and _kg / _lb to be explicit.'),
    ).toBeInTheDocument()
  })

  it('shows the imperial bare-units banner verbatim', async () => {
    const user = userEvent.setup()
    useAppStore.setState({ unitSystem: 'imperial' })
    renderDialog()
    const textarea = screen.getByRole('textbox', { name: 'Paste rows' })
    await user.click(textarea)
    await user.paste('sku,name,length,width,height,weight,qty\nA-1,Case,12,8,6,10,48\n')
    expect(
      screen.getByText('No units in the header — read as inches and pounds. Add _mm / _in and _kg / _lb to be explicit.'),
    ).toBeInTheDocument()
  })

  it('stops the import and names a missing required column', async () => {
    const user = userEvent.setup()
    renderDialog()
    const textarea = screen.getByRole('textbox', { name: 'Paste rows' })
    await user.click(textarea)
    await user.paste('sku,name,length_mm,width_mm,height_mm,weight_kg\nA-1,Case,300,200,150,12.5\n')
    expect(screen.getByText(/qty/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Import' })).toBeDisabled()
  })

  it('stops the import and shows "Column qty appears twice." for a duplicate header (R8)', async () => {
    const user = userEvent.setup()
    renderDialog()
    const textarea = screen.getByRole('textbox', { name: 'Paste rows' })
    await user.click(textarea)
    await user.paste(
      'sku,name,length_mm,width_mm,height_mm,weight_kg,qty,qty\nA-1,Case,300,200,150,12.5,1,48\n',
    )
    expect(screen.getByText('Column qty appears twice.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Import' })).toBeDisabled()
  })

  it('renders a row-count-mismatch cell error as "Row N: <message>" (R3)', async () => {
    const user = userEvent.setup()
    renderDialog()
    const textarea = screen.getByRole('textbox', { name: 'Paste rows' })
    await user.click(textarea)
    await user.paste('sku,name,length_mm,width_mm,height_mm,weight_kg,qty\nA-1,Case,12,5,200,150,12.5,48\n')
    expect(screen.getByText(/^Row 1: /)).toBeInTheDocument()
  })

  it('renders a per-cell error as "Row N <Column>: <message>"', async () => {
    const user = userEvent.setup()
    renderDialog()
    const textarea = screen.getByRole('textbox', { name: 'Paste rows' })
    await user.click(textarea)
    await user.paste('sku,name,length_mm,width_mm,height_mm,weight_kg,qty\nA-1,Case,abc,200,150,12.5,48\n')
    expect(screen.getByText(/^Row 1 Length: /)).toBeInTheDocument()
  })
})

describe('OrderImportDialog — replace vs append', () => {
  it('append adds the parsed rows to the existing grid without a confirm step', async () => {
    const user = userEvent.setup()
    const before = useMixedStore.getState().rows.length
    renderDialog()
    const textarea = screen.getByRole('textbox', { name: 'Paste rows' })
    await user.click(textarea)
    await user.paste(VALID_METRIC_CSV)
    await user.click(screen.getByRole('radio', { name: /Append/ }))
    await user.click(screen.getByRole('button', { name: 'Import' }))
    expect(useMixedStore.getState().rows).toHaveLength(before + 2)
    expect(useMixedStore.getState().rows.slice(-2).map((r) => r.sku_id)).toEqual(['A-1', 'A-2'])
  })

  it('replace on a non-empty grid asks "Replace N existing rows with M rows from this file?" verbatim', async () => {
    const user = userEvent.setup()
    const before = useMixedStore.getState().rows.length
    renderDialog()
    const textarea = screen.getByRole('textbox', { name: 'Paste rows' })
    await user.click(textarea)
    await user.paste(VALID_METRIC_CSV)
    await user.click(screen.getByRole('radio', { name: /Replace/ }))
    await user.click(screen.getByRole('button', { name: 'Import' }))
    expect(screen.getByText(`Replace ${before} existing rows with 2 rows from this file?`)).toBeInTheDocument()
  })

  it('cancelling the replace confirm leaves the grid untouched', async () => {
    const user = userEvent.setup()
    const before = useMixedStore.getState().rows
    renderDialog()
    const textarea = screen.getByRole('textbox', { name: 'Paste rows' })
    await user.click(textarea)
    await user.paste(VALID_METRIC_CSV)
    await user.click(screen.getByRole('radio', { name: /Replace/ }))
    await user.click(screen.getByRole('button', { name: 'Import' }))
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(useMixedStore.getState().rows).toEqual(before)
  })

  it('confirming the replace swaps the grid to exactly the parsed rows', async () => {
    const user = userEvent.setup()
    renderDialog()
    const textarea = screen.getByRole('textbox', { name: 'Paste rows' })
    await user.click(textarea)
    await user.paste(VALID_METRIC_CSV)
    await user.click(screen.getByRole('radio', { name: /Replace/ }))
    await user.click(screen.getByRole('button', { name: 'Import' }))
    await user.click(screen.getByRole('button', { name: 'Confirm' }))
    expect(useMixedStore.getState().rows.map((r) => r.sku_id)).toEqual(['A-1', 'A-2'])
  })

  it('replace on an empty grid imports immediately without a confirm step', async () => {
    const user = userEvent.setup()
    useMixedStore.getState().setRows([])
    renderDialog()
    const textarea = screen.getByRole('textbox', { name: 'Paste rows' })
    await user.click(textarea)
    await user.paste(VALID_METRIC_CSV)
    await user.click(screen.getByRole('radio', { name: /Replace/ }))
    await user.click(screen.getByRole('button', { name: 'Import' }))
    expect(useMixedStore.getState().rows.map((r) => r.sku_id)).toEqual(['A-1', 'A-2'])
  })
})
