import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MixedSummary } from './MixedSummary.tsx'
import { MIXED_FIXTURE_RESULT } from '../../test/mixedFixtures.ts'

afterEach(cleanup)

describe('MixedSummary — empty order (§8.1)', () => {
  it('shows the empty-order sentence and Paste/Template buttons, calling the provided callbacks', async () => {
    const user = userEvent.setup()
    const onPasteRows = vi.fn()
    const onDownloadTemplate = vi.fn()
    render(<MixedSummary summary={undefined} skuCount={0} topOnlySkuIds={[]} unitSystem="metric" onPasteRows={onPasteRows} onDownloadTemplate={onDownloadTemplate} />)

    expect(screen.getByText('Add SKUs or paste rows from a spreadsheet to build pallets')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Paste rows' }))
    expect(onPasteRows).toHaveBeenCalledTimes(1)
    await user.click(screen.getByRole('button', { name: 'Download template' }))
    expect(onDownloadTemplate).toHaveBeenCalledTimes(1)
  })

  it('shows the empty state even when summary is present, if skuCount is 0', () => {
    render(<MixedSummary summary={MIXED_FIXTURE_RESULT.summary} skuCount={0} topOnlySkuIds={[]} unitSystem="metric" />)
    expect(screen.getByTestId('mixed-summary-empty')).toBeInTheDocument()
  })
})

describe('MixedSummary — read-only empty state (R20)', () => {
  it('does not render the Paste rows / Download template buttons at all when readOnly', () => {
    const onPasteRows = vi.fn()
    const onDownloadTemplate = vi.fn()
    render(<MixedSummary summary={undefined} skuCount={0} topOnlySkuIds={[]} unitSystem="metric" readOnly onPasteRows={onPasteRows} onDownloadTemplate={onDownloadTemplate} />)

    expect(screen.getByText('Add SKUs or paste rows from a spreadsheet to build pallets')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Paste rows' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Download template' })).not.toBeInTheDocument()
  })

  it('still renders both buttons when readOnly is false (default)', () => {
    render(<MixedSummary summary={undefined} skuCount={0} topOnlySkuIds={[]} unitSystem="metric" onPasteRows={vi.fn()} onDownloadTemplate={vi.fn()} />)
    expect(screen.getByRole('button', { name: 'Paste rows' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Download template' })).toBeInTheDocument()
  })
})

describe('MixedSummary — no result yet', () => {
  it('renders nothing when summary is undefined and the order is non-empty', () => {
    const { container } = render(<MixedSummary summary={undefined} skuCount={3} topOnlySkuIds={[]} unitSystem="metric" />)
    expect(container).toBeEmptyDOMElement()
  })
})

describe('MixedSummary — W1 fixture result', () => {
  it('shows the summary line built from the result', () => {
    render(<MixedSummary summary={MIXED_FIXTURE_RESULT.summary} skuCount={3} topOnlySkuIds={[]} unitSystem="metric" />)
    // 1 pallet, 1 build, 10 cases, lower_bound.value 1, volume_used_frac 0.1517 -> 15%, mixed_layers 1
    expect(screen.getByTestId('mixed-summary-line')).toHaveTextContent('1 pallet (1 build) · 10 cases · at least 1 pallet · 15% of usable volume · 1 mixed layer')
  })

  it('does not show the separate-strategy note for a mixed-strategy result', () => {
    render(<MixedSummary summary={MIXED_FIXTURE_RESULT.summary} skuCount={3} topOnlySkuIds={[]} unitSystem="metric" />)
    expect(screen.queryByTestId('mixed-summary-separate-note')).not.toBeInTheDocument()
  })

  it('shows the separate-strategy note when strategy is separate and there is more than one SKU', () => {
    const summary = { ...MIXED_FIXTURE_RESULT.summary, strategy: 'separate' as const }
    render(<MixedSummary summary={summary} skuCount={2} topOnlySkuIds={[]} unitSystem="metric" />)
    expect(screen.getByTestId('mixed-summary-separate-note')).toHaveTextContent("Each SKU on its own pallets — mixing didn't save a pallet.")
  })

  it('does not show the separate-strategy note for a single-SKU order', () => {
    const summary = { ...MIXED_FIXTURE_RESULT.summary, strategy: 'separate' as const }
    render(<MixedSummary summary={summary} skuCount={1} topOnlySkuIds={[]} unitSystem="metric" />)
    expect(screen.queryByTestId('mixed-summary-separate-note')).not.toBeInTheDocument()
  })

  it('shows the top-only-pallets note when top_only_pallets > 0, naming the SKUs', () => {
    const summary = { ...MIXED_FIXTURE_RESULT.summary, top_only_pallets: 2 }
    render(<MixedSummary summary={summary} skuCount={3} topOnlySkuIds={['T']} unitSystem="metric" />)
    expect(screen.getByTestId('mixed-summary-top-only-note')).toHaveTextContent('2 pallets carry only top-only items (SKUs T). Unmark Top only to let them go lower.')
  })

  it('does not show the top-only-pallets note when top_only_pallets is 0', () => {
    render(<MixedSummary summary={MIXED_FIXTURE_RESULT.summary} skuCount={3} topOnlySkuIds={[]} unitSystem="metric" />)
    expect(screen.queryByTestId('mixed-summary-top-only-note')).not.toBeInTheDocument()
  })
})

// --- Appended by task W8 (controller ruling R23: criterion 8 Build-pallets button fallback) ---

describe('MixedSummary — large order (R23)', () => {
  it('shows the "Build pallets" button and case-count sentence above 4,000 total cases, even with no result yet', () => {
    render(<MixedSummary summary={undefined} skuCount={1} topOnlySkuIds={[]} unitSystem="metric" totalCases={4001} onBuildPallets={vi.fn()} />)
    expect(screen.getByTestId('mixed-summary-large-order')).toBeInTheDocument()
    expect(screen.getByText('Large order (4,001 cases) — press Build pallets after editing.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Build pallets' })).toBeInTheDocument()
  })

  it('clicking "Build pallets" calls onBuildPallets', async () => {
    const user = userEvent.setup()
    const onBuildPallets = vi.fn()
    render(<MixedSummary summary={undefined} skuCount={1} topOnlySkuIds={[]} unitSystem="metric" totalCases={4001} onBuildPallets={onBuildPallets} />)
    await user.click(screen.getByRole('button', { name: 'Build pallets' }))
    expect(onBuildPallets).toHaveBeenCalledTimes(1)
  })

  it('shows the normal summary alongside the large-order button once a result exists', () => {
    render(<MixedSummary summary={MIXED_FIXTURE_RESULT.summary} skuCount={3} topOnlySkuIds={[]} unitSystem="metric" totalCases={4001} onBuildPallets={vi.fn()} />)
    expect(screen.getByTestId('mixed-summary-large-order')).toBeInTheDocument()
    expect(screen.getByTestId('mixed-summary-line')).toBeInTheDocument()
  })

  it('does not show the large-order button/sentence at exactly 4,000 total cases', () => {
    render(<MixedSummary summary={MIXED_FIXTURE_RESULT.summary} skuCount={3} topOnlySkuIds={[]} unitSystem="metric" totalCases={4000} />)
    expect(screen.queryByTestId('mixed-summary-large-order')).not.toBeInTheDocument()
  })

  it('does not show the large-order button/sentence when totalCases is omitted (default, existing callers)', () => {
    render(<MixedSummary summary={MIXED_FIXTURE_RESULT.summary} skuCount={3} topOnlySkuIds={[]} unitSystem="metric" />)
    expect(screen.queryByTestId('mixed-summary-large-order')).not.toBeInTheDocument()
  })
})
