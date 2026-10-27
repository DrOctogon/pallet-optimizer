import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { OrderGrid } from './OrderGrid.tsx'
import { useMixedStore } from '../../state/mixedStore.ts'
import { useAppStore } from '../../state/store.ts'

beforeEach(() => {
  useMixedStore.setState(useMixedStore.getInitialState(), true)
  useAppStore.setState(useAppStore.getInitialState(), true)
})

describe('OrderGrid — structure and roles', () => {
  it('renders a real table with a sticky-header row and one row per store row', () => {
    render(<OrderGrid />)
    const table = screen.getByRole('table')
    expect(table).toBeInTheDocument()
    expect(screen.getAllByRole('row')).toHaveLength(useMixedStore.getState().rows.length + 1) // + header row
  })

  it('shows the Max weight on top header with the tooltip text verbatim', () => {
    render(<OrderGrid />)
    const header = screen.getByText('Max weight on top')
    expect(header.closest('th')).toHaveAttribute(
      'title',
      "The heaviest total weight this SKU's cases can safely carry stacked above them. Leave blank if there is no limit.",
    )
  })

  it('labels every cell input with the row number and column (e.g. "Row 1 Length (in)")', () => {
    render(<OrderGrid />)
    expect(screen.getByRole('textbox', { name: 'Row 1 SKU' })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Row 1 Name' })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Row 1 Length (in)' })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Row 1 Width (in)' })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Row 1 Height (in)' })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Row 1 Weight (lb)' })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Row 1 Qty' })).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Row 1 Orientation' })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Row 1 Max weight on top (lb)' })).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Row 1 Top only' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Duplicate row 1' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Delete row 1' })).toBeInTheDocument()
  })

  it('uses mm/kg labels in the metric unit system', () => {
    useAppStore.setState({ unitSystem: 'metric' })
    render(<OrderGrid />)
    expect(screen.getByRole('textbox', { name: 'Row 1 Length (mm)' })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Row 1 Weight (kg)' })).toBeInTheDocument()
  })

  it('shows the "N of 150 SKUs" count', () => {
    render(<OrderGrid />)
    expect(screen.getByText('3 of 150 SKUs')).toBeInTheDocument()
  })
})

describe('OrderGrid — add/delete/duplicate', () => {
  it('Add row appends a blank row via a real button (keyboard-activatable)', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    const before = useMixedStore.getState().rows.length
    await user.click(screen.getByRole('button', { name: 'Add row' }))
    expect(useMixedStore.getState().rows).toHaveLength(before + 1)
  })

  it('Add row can be activated with the keyboard (Tab then Enter)', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    const before = useMixedStore.getState().rows.length
    const addButton = screen.getByRole('button', { name: 'Add row' })
    addButton.focus()
    await user.keyboard('{Enter}')
    expect(useMixedStore.getState().rows).toHaveLength(before + 1)
  })

  it('Delete row removes that row via the keyboard', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    const firstId = useMixedStore.getState().rows[0]!.id
    const deleteButton = screen.getByRole('button', { name: 'Delete row 1' })
    deleteButton.focus()
    await user.keyboard('{Enter}')
    expect(useMixedStore.getState().rows.map((r) => r.id)).not.toContain(firstId)
  })

  it('Duplicate row inserts a clone right after the original', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    const firstId = useMixedStore.getState().rows[0]!.id
    await user.click(screen.getByRole('button', { name: 'Duplicate row 1' }))
    const rows = useMixedStore.getState().rows
    expect(rows).toHaveLength(4)
    expect(rows[0]!.id).toBe(firstId)
    expect(rows[1]!.sku_id).toBe(rows[0]!.sku_id)
    expect(rows[1]!.id).not.toBe(firstId)
  })

  it('disables Add row at the 150-row cap, with the reason in the count text', () => {
    const original = useMixedStore.getState().rows[0]!
    useMixedStore.getState().setRows(Array.from({ length: 150 }, () => ({ ...original, id: crypto.randomUUID() })))
    render(<OrderGrid />)
    const addButton = screen.getByRole('button', { name: 'Add row' })
    expect(addButton).toBeDisabled()
    expect(screen.getByText('150 of 150 SKUs')).toBeInTheDocument()
    expect(addButton).toHaveAccessibleDescription(/150 of 150 SKUs/)
  })
})

describe('OrderGrid — blur-only validation', () => {
  it('announces nothing while typing an invalid value, only on blur', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    const lengthInput = screen.getByRole('textbox', { name: 'Row 1 Length (in)' })
    await user.clear(lengthInput)
    await user.type(lengthInput, 'abc')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    await user.tab()
    expect(screen.getByRole('alert')).toHaveTextContent(/Row 1 Length/)
  })

  it('clears a previous error and reformats the cell once a valid value is blurred', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    const lengthInput = screen.getByRole('textbox', { name: 'Row 1 Length (in)' })
    await user.clear(lengthInput)
    await user.type(lengthInput, 'abc')
    await user.tab()
    expect(screen.getByRole('alert')).toBeInTheDocument()

    await user.click(lengthInput)
    await user.clear(lengthInput)
    await user.type(lengthInput, '10')
    await user.tab()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('rejects a length outside 1-20,000 mm', async () => {
    const user = userEvent.setup()
    useAppStore.setState({ unitSystem: 'metric' })
    render(<OrderGrid />)
    const lengthInput = screen.getByRole('textbox', { name: 'Row 1 Length (mm)' })
    await user.clear(lengthInput)
    await user.type(lengthInput, '30000')
    await user.tab()
    expect(screen.getByRole('alert')).toHaveTextContent(/between 1 and 20,000 mm/)
  })

  it('requires SKU on blur', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    const skuInput = screen.getByRole('textbox', { name: 'Row 1 SKU' })
    await user.clear(skuInput)
    await user.tab()
    expect(screen.getByRole('alert')).toHaveTextContent(/SKU is required/)
  })

  it('shows one polite live region summarising row error counts, with a working "Go to first"', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    const liveRegion = screen.getByRole('status')
    expect(liveRegion).toHaveAttribute('aria-live', 'polite')
    // R37a: no errors yet — the live region stays mounted (assistive tech always has a
    // status landmark to poll) but shows no "0 rows have errors" noise.
    expect(liveRegion).toBeEmptyDOMElement()

    const qtyInput = screen.getByRole('textbox', { name: 'Row 1 Qty' })
    await user.clear(qtyInput)
    await user.tab()
    expect(screen.getByRole('status')).toHaveTextContent('1 row has errors')

    await user.click(within(liveRegion).getByRole('button', { name: 'Go to first' }))
    expect(document.activeElement).toBe(screen.getByRole('textbox', { name: 'Row 1 Qty' }))
  })
})

describe('OrderGrid — orientation', () => {
  it('selecting "This side up" sets allowed_upright to [H] and hides the custom checkboxes', async () => {
    const user = userEvent.setup()
    const rowId = useMixedStore.getState().rows[0]!.id
    useMixedStore.getState().updateRow(rowId, { allowed_upright: ['H', 'W'] })
    render(<OrderGrid />)
    await user.selectOptions(screen.getByRole('combobox', { name: 'Row 1 Orientation' }), 'this')
    expect(useMixedStore.getState().rows[0]!.allowed_upright).toEqual(['H'])
    expect(screen.queryByRole('checkbox', { name: /Height vertical/ })).not.toBeInTheDocument()
  })

  it('selecting "Any side up" sets allowed_upright to [H, W, L]', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    await user.selectOptions(screen.getByRole('combobox', { name: 'Row 1 Orientation' }), 'any')
    expect(useMixedStore.getState().rows[0]!.allowed_upright).toEqual(['H', 'W', 'L'])
  })

  it('selecting "Custom…" reveals three checkboxes that toggle allowed_upright, never down to zero', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    await user.selectOptions(screen.getByRole('combobox', { name: 'Row 1 Orientation' }), 'custom')
    const heightBox = screen.getByRole('checkbox', { name: /Row 1 Height vertical/ })
    expect(heightBox).toBeChecked() // started as ['H']

    await user.click(heightBox)
    // only one was checked; unchecking it must not drop to an empty array
    expect(useMixedStore.getState().rows[0]!.allowed_upright).toEqual(['H'])

    const widthBox = screen.getByRole('checkbox', { name: /Row 1 Width vertical/ })
    await user.click(widthBox)
    expect(useMixedStore.getState().rows[0]!.allowed_upright.sort()).toEqual(['H', 'W'])
  })
})

describe('OrderGrid — max weight on top (R14)', () => {
  it('accepts 0 with no error and keeps the row value at 0 (not null)', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    const input = screen.getByRole('textbox', { name: 'Row 1 Max weight on top (lb)' })
    await user.clear(input)
    await user.type(input, '0')
    await user.tab()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(useMixedStore.getState().rows[0]!.max_load_on_top.value).toBe(0)
  })

  it('leaves blank as null (no limit), with no error', async () => {
    const user = userEvent.setup()
    const rowId = useMixedStore.getState().rows[0]!.id
    useMixedStore.getState().updateRow(rowId, { max_load_on_top: { raw: '5', value: 5 } })
    render(<OrderGrid />)
    const input = screen.getByRole('textbox', { name: 'Row 1 Max weight on top (lb)' })
    await user.clear(input)
    await user.tab()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(useMixedStore.getState().rows[0]!.max_load_on_top.value).toBeNull()
  })

  it('rejects a negative value with the R14 message, leaving the row value null', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    const input = screen.getByRole('textbox', { name: 'Row 1 Max weight on top (lb)' })
    await user.clear(input)
    await user.type(input, '-3')
    await user.tab()
    expect(screen.getByRole('alert')).toHaveTextContent('Enter 0 or more, or leave blank for no limit')
    expect(useMixedStore.getState().rows[0]!.max_load_on_top.value).toBeNull()
  })

  it('re-blurring an imported max_load_on_top of 0 (imperial) keeps it at 0', async () => {
    const user = userEvent.setup()
    useAppStore.setState({ unitSystem: 'imperial' })
    const rowId = useMixedStore.getState().rows[0]!.id
    useMixedStore.getState().updateRow(rowId, { max_load_on_top: { raw: '0', value: 0 } })
    render(<OrderGrid />)
    const input = screen.getByRole('textbox', { name: 'Row 1 Max weight on top (lb)' })
    expect(input).toHaveValue('0')
    await user.click(input)
    await user.tab()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(useMixedStore.getState().rows[0]!.max_load_on_top.value).toBe(0)
  })
})

describe('OrderGrid — top only', () => {
  it('toggles top_only', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    const box = screen.getByRole('checkbox', { name: 'Row 1 Top only' })
    expect(box).not.toBeChecked()
    await user.click(box)
    expect(useMixedStore.getState().rows[0]!.top_only).toBe(true)
  })
})

describe('OrderGrid — export buttons', () => {
  it('renders Download template, Export CSV, Paste rows and Import CSV buttons', () => {
    render(<OrderGrid />)
    expect(screen.getByRole('button', { name: 'Download template' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Export CSV' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Paste rows' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Import CSV' })).toBeInTheDocument()
  })

  it('Download template triggers a download via a Blob URL', async () => {
    const user = userEvent.setup()
    const createObjectURL = () => 'blob:fake'
    const revokeObjectURL = () => undefined
    vi.stubGlobal('URL', { ...URL, createObjectURL, revokeObjectURL })
    render(<OrderGrid />)
    await user.click(screen.getByRole('button', { name: 'Download template' }))
    // no throw; the real assertion is the absence of an uncaught error
  })
})

describe('OrderGrid — import dialog wiring', () => {
  it('opens OrderImportDialog from Paste rows and returns focus to it on close', async () => {
    const user = userEvent.setup()
    render(<OrderGrid />)
    const pasteButton = screen.getByRole('button', { name: 'Paste rows' })
    await user.click(pasteButton)
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(document.activeElement).toBe(pasteButton)
  })
})

describe('OrderGrid — read-only (R19, W6-F1)', () => {
  it('disables every cell input, select and checkbox when mixedStore.readOnly is true', () => {
    useMixedStore.setState({ readOnly: true })
    render(<OrderGrid />)
    expect(screen.getByRole('textbox', { name: 'Row 1 SKU' })).toBeDisabled()
    expect(screen.getByRole('textbox', { name: 'Row 1 Name' })).toBeDisabled()
    expect(screen.getByRole('textbox', { name: 'Row 1 Length (in)' })).toBeDisabled()
    expect(screen.getByRole('textbox', { name: 'Row 1 Width (in)' })).toBeDisabled()
    expect(screen.getByRole('textbox', { name: 'Row 1 Height (in)' })).toBeDisabled()
    expect(screen.getByRole('textbox', { name: 'Row 1 Weight (lb)' })).toBeDisabled()
    expect(screen.getByRole('textbox', { name: 'Row 1 Qty' })).toBeDisabled()
    expect(screen.getByRole('combobox', { name: 'Row 1 Orientation' })).toBeDisabled()
    expect(screen.getByRole('textbox', { name: 'Row 1 Max weight on top (lb)' })).toBeDisabled()
    expect(screen.getByRole('checkbox', { name: 'Row 1 Top only' })).toBeDisabled()
  })

  it('disables the custom-orientation checkboxes when readOnly is true', () => {
    const rowId = useMixedStore.getState().rows[0]!.id
    useMixedStore.getState().updateRow(rowId, { allowed_upright: ['H', 'W'] })
    useMixedStore.setState({ readOnly: true })
    render(<OrderGrid />)
    expect(screen.getByRole('checkbox', { name: /Row 1 Height vertical/ })).toBeDisabled()
    expect(screen.getByRole('checkbox', { name: /Row 1 Width vertical/ })).toBeDisabled()
  })

  it('hides Add row, Paste rows, Import CSV and every per-row Duplicate/Delete button when readOnly is true', () => {
    useMixedStore.setState({ readOnly: true })
    render(<OrderGrid />)
    expect(screen.queryByRole('button', { name: 'Add row' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Paste rows' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Import CSV' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Duplicate row 1' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Delete row 1' })).not.toBeInTheDocument()
  })

  it('still allows Download template and Export CSV when readOnly is true (non-mutating actions)', () => {
    useMixedStore.setState({ readOnly: true })
    render(<OrderGrid />)
    expect(screen.getByRole('button', { name: 'Download template' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Export CSV' })).toBeInTheDocument()
  })
})

describe('OrderGrid — duplicate "Paste rows" button in the empty state (R19, W6-F1)', () => {
  it('does not render its own Paste rows button when the order has no rows (MixedSummary owns the empty-state one)', () => {
    useMixedStore.getState().setRows([])
    render(<OrderGrid />)
    expect(screen.queryByRole('button', { name: 'Paste rows' })).not.toBeInTheDocument()
    // Import CSV, Download template and Export CSV are unaffected by the empty-order case.
    expect(screen.getByRole('button', { name: 'Import CSV' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Download template' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Export CSV' })).toBeInTheDocument()
  })

  it('renders its own Paste rows button once the order has at least one row', () => {
    render(<OrderGrid />)
    expect(screen.getByRole('button', { name: 'Paste rows' })).toBeInTheDocument()
  })
})

// --- Appended by task W9 (controller ruling R27.1: order-grid units bug) --------------------
//
// `freshMixedState('imperial')` is the store's module-creation default (`mixedStore.ts`), so
// whenever the app's own `unitSystem` is already Metric by the time Mixed mode is opened for
// the first time (toggled in Pallet/Case mode first — the exact D1 repro), the grid must
// self-correct on mount, not just on a later in-place toggle while already mounted.
describe('OrderGrid — units (R27.1: the grid always matches the app\'s current unit)', () => {
  it('shows metric mm/kg values on first mount when the app is already Metric, even though the store was never explicitly reformatted', () => {
    useAppStore.setState({ unitSystem: 'metric' })
    render(<OrderGrid />)
    expect(screen.getByRole('textbox', { name: 'Row 1 Length (mm)' })).toHaveValue('400')
    expect(screen.getByRole('textbox', { name: 'Row 1 Width (mm)' })).toHaveValue('300')
    expect(useMixedStore.getState().displayUnit).toBe('metric')
  })

  it('reformats every row\'s displayed strings when the unit toggles live, without changing canonical values', () => {
    render(<OrderGrid />)
    expect(screen.getByRole('textbox', { name: 'Row 1 Length (in)' })).toHaveValue('15.75') // 400mm starter X
    const canonicalBefore = useMixedStore.getState().rows.map((r) => r.length.value)

    act(() => useAppStore.setState({ unitSystem: 'metric' }))
    expect(screen.getByRole('textbox', { name: 'Row 1 Length (mm)' })).toHaveValue('400')
    expect(useMixedStore.getState().rows.map((r) => r.length.value)).toEqual(canonicalBefore)

    act(() => useAppStore.setState({ unitSystem: 'imperial' }))
    expect(screen.getByRole('textbox', { name: 'Row 1 Length (in)' })).toHaveValue('15.75')
    expect(useMixedStore.getState().rows.map((r) => r.length.value)).toEqual(canonicalBefore)
  })

  it('leaves an unparsed/invalid raw string alone across a unit toggle', () => {
    const rowId = useMixedStore.getState().rows[0]!.id
    useMixedStore.getState().updateRow(rowId, { length: { raw: 'abc', value: null } })
    render(<OrderGrid />)
    act(() => useAppStore.setState({ unitSystem: 'metric' }))
    expect(screen.getByRole('textbox', { name: 'Row 1 Length (mm)' })).toHaveValue('abc')
  })

  it('an edit typed under metric sends the right canonical mm, and under imperial after toggling back', async () => {
    const user = userEvent.setup()
    useAppStore.setState({ unitSystem: 'metric' })
    render(<OrderGrid />)
    const metricInput = screen.getByRole('textbox', { name: 'Row 1 Length (mm)' })
    await user.clear(metricInput)
    await user.type(metricInput, '500')
    await user.tab()
    expect(useMixedStore.getState().rows[0]!.length.value).toBe(500)

    act(() => useAppStore.setState({ unitSystem: 'imperial' }))
    const imperialInput = screen.getByRole('textbox', { name: 'Row 1 Length (in)' })
    await user.clear(imperialInput)
    await user.type(imperialInput, '20')
    await user.tab()
    expect(useMixedStore.getState().rows[0]!.length.value).toBeCloseTo(20 * 25.4, 1)
  })
})
