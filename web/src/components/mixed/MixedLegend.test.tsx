import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MixedLegend } from './MixedLegend.tsx'
import { MIXED_FIXTURE_REQUEST, MIXED_FIXTURE_RESULT } from '../../test/mixedFixtures.ts'
import type { MixedSku, PalletBuild } from '../../lib/mixedSchema.ts'

const build = MIXED_FIXTURE_RESULT.builds[0]!
const skus = MIXED_FIXTURE_REQUEST.skus // X (no name), Y (no name), T (no name), in that order

afterEach(cleanup)

describe('MixedLegend — empty states', () => {
  it('renders nothing when there is no selected build', () => {
    render(<MixedLegend build={undefined} skus={skus} highlightedSku={null} onHighlightChange={() => {}} />)
    expect(screen.queryByRole('group', { name: 'Legend' })).not.toBeInTheDocument()
  })

  it('renders nothing for a build with no SKUs', () => {
    const empty: PalletBuild = { ...build, sku_counts: [] }
    render(<MixedLegend build={empty} skus={skus} highlightedSku={null} onHighlightChange={() => {}} />)
    expect(screen.queryByRole('group')).not.toBeInTheDocument()
  })
})

describe('MixedLegend — W1 fixture (X, Y, T)', () => {
  it('lists each SKU as SKU · N cases (no name) in input order, with accessible roles', () => {
    render(<MixedLegend build={build} skus={skus} highlightedSku={null} onHighlightChange={() => {}} />)
    const group = screen.getByRole('group', { name: 'Legend' })
    expect(group).toBeInTheDocument()
    const items = screen.getAllByRole('listitem')
    expect(items).toHaveLength(3)
    expect(screen.getByTestId('mixed-legend-X')).toHaveTextContent('X · 4 cases')
    expect(screen.getByTestId('mixed-legend-Y')).toHaveTextContent('Y · 4 cases')
    expect(screen.getByTestId('mixed-legend-T')).toHaveTextContent('T · 2 cases')
    expect(screen.getByTestId('mixed-legend-T')).toHaveTextContent('2 cases') // plural kept for 2
  })

  it('shows a SKU name when present, and singular "case" for a count of 1', () => {
    const named: MixedSku[] = [{ ...skus[0]!, name: 'Widget' }, skus[1]!, skus[2]!]
    const oneCase: PalletBuild = { ...build, sku_counts: [{ sku_id: 'X', cases: 1 }, ...build.sku_counts.slice(1)] }
    render(<MixedLegend build={oneCase} skus={named} highlightedSku={null} onHighlightChange={() => {}} />)
    expect(screen.getByTestId('mixed-legend-X')).toHaveTextContent('X · Widget · 1 case')
  })

  it('does not show the repeat note at 3 SKUs', () => {
    render(<MixedLegend build={build} skus={skus} highlightedSku={null} onHighlightChange={() => {}} />)
    expect(screen.queryByTestId('mixed-legend-repeat-note')).not.toBeInTheDocument()
  })

  it('selecting an entry calls onHighlightChange with its SKU id; selecting the already-highlighted one clears it', async () => {
    const onHighlightChange = vi.fn()
    const { rerender } = render(<MixedLegend build={build} skus={skus} highlightedSku={null} onHighlightChange={onHighlightChange} />)
    await userEvent.click(screen.getByTestId('mixed-legend-Y'))
    expect(onHighlightChange).toHaveBeenLastCalledWith('Y')

    rerender(<MixedLegend build={build} skus={skus} highlightedSku="Y" onHighlightChange={onHighlightChange} />)
    expect(screen.getByTestId('mixed-legend-Y')).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByTestId('mixed-legend-X').closest('li')).toHaveClass('mixed-legend-row--dimmed')

    await userEvent.click(screen.getByTestId('mixed-legend-Y'))
    expect(onHighlightChange).toHaveBeenLastCalledWith(null)
  })
})

function buildWithNSkus(n: number): { build: PalletBuild; skus: MixedSku[] } {
  const ids = Array.from({ length: n }, (_, i) => `S${i}`)
  return {
    build: { build_id: 'B1', copies: 1, load_height_mm: 10, gross_weight_kg: 1, sku_counts: ids.map((id) => ({ sku_id: id, cases: 1 })), layers: [], cog_offset_mm: 0, cog_within_limit: null },
    skus: ids.map((id) => ({ sku_id: id, name: null, length_mm: 10, width_mm: 10, height_mm: 10, weight_kg: 1, qty: 1, allowed_upright: ['H'], max_load_on_top_kg: null, top_only: false })),
  }
}

describe('MixedLegend — repeat note and scrolling (>12 SKUs)', () => {
  it('shows the repeat note verbatim above 12 SKUs, not at exactly 12', () => {
    const twelve = buildWithNSkus(12)
    render(<MixedLegend build={twelve.build} skus={twelve.skus} highlightedSku={null} onHighlightChange={() => {}} />)
    expect(screen.queryByTestId('mixed-legend-repeat-note')).not.toBeInTheDocument()
    cleanup()

    const thirteen = buildWithNSkus(13)
    render(<MixedLegend build={thirteen.build} skus={thirteen.skus} highlightedSku={null} onHighlightChange={() => {}} />)
    expect(screen.getByTestId('mixed-legend-repeat-note')).toHaveTextContent('Colours repeat after 12 SKUs — use the labels or hover')
    expect(screen.getAllByRole('listitem')).toHaveLength(13)
  })

  it('applies a scrolling style to the list above 12 SKUs', () => {
    const thirteen = buildWithNSkus(13)
    render(<MixedLegend build={thirteen.build} skus={thirteen.skus} highlightedSku={null} onHighlightChange={() => {}} />)
    expect(screen.getByRole('list')).toHaveStyle({ overflowY: 'auto' })
  })
})
