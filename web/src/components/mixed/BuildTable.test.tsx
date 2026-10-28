import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { BuildTable } from './BuildTable.tsx'
import { MIXED_FIXTURE_RESULT } from '../../test/mixedFixtures.ts'
import type { PalletBuild } from '../../lib/mixedSchema.ts'

afterEach(cleanup)

const build = MIXED_FIXTURE_RESULT.builds[0]!

describe('BuildTable — empty', () => {
  it('renders no rows for an empty build list', () => {
    render(<BuildTable builds={[]} selectedBuildId={null} onSelectBuild={() => {}} unitSystem="metric" />)
    expect(screen.queryAllByRole('row')).toHaveLength(1) // header row only
  })
})

describe('BuildTable — W1 fixture (1 build, 3 SKUs)', () => {
  it('shows Build, Copies, Layers, Height, Gross, SKUs columns for the build', () => {
    render(<BuildTable builds={[build]} selectedBuildId={null} onSelectBuild={() => {}} unitSystem="metric" />)
    const row = screen.getByTestId('build-row-B1')
    expect(row).toHaveTextContent('B1')
    expect(row).toHaveTextContent('1') // copies
    expect(row).toHaveTextContent('2') // layers
    expect(row).toHaveTextContent('550.0 mm') // load_height_mm (R23/W7-M1: 250+150mm layers on 150mm deck, R13-consistent)
    expect(row).toHaveTextContent('99.0 kg') // gross_weight_kg
    expect(row).toHaveTextContent('X, Y, T') // 3 SKUs, no "+N" at exactly 3
  })

  it('marks the selected build row', () => {
    render(<BuildTable builds={[build]} selectedBuildId="B1" onSelectBuild={() => {}} unitSystem="metric" />)
    expect(screen.getByRole('button', { name: /select build B1/i })).toHaveAttribute('aria-pressed', 'true')
  })

  it('selecting a build row calls onSelectBuild with its id', async () => {
    const user = userEvent.setup()
    const onSelectBuild = vi.fn()
    render(<BuildTable builds={[build]} selectedBuildId={null} onSelectBuild={onSelectBuild} unitSystem="metric" />)
    await user.click(screen.getByRole('button', { name: /select build B1/i }))
    expect(onSelectBuild).toHaveBeenCalledWith('B1')
  })

  it('a "PDF of this build" action calls onPdfBuild with the build id, when provided', async () => {
    const user = userEvent.setup()
    const onPdfBuild = vi.fn()
    render(<BuildTable builds={[build]} selectedBuildId={null} onSelectBuild={() => {}} onPdfBuild={onPdfBuild} unitSystem="metric" />)
    await user.click(screen.getByRole('button', { name: /pdf of this build/i }))
    expect(onPdfBuild).toHaveBeenCalledWith('B1')
  })

  // R35/W-I1: the per-build PDF button must disable the same way the top-bar PDF/Share/PNG
  // buttons already do while the results on screen aren't current (large-order stale state) —
  // previously it stayed clickable and silently did nothing.
  it('disables the "PDF of this build" button while isCurrent is false', () => {
    render(<BuildTable builds={[build]} selectedBuildId={null} onSelectBuild={() => {}} onPdfBuild={vi.fn()} unitSystem="metric" isCurrent={false} />)
    expect(screen.getByRole('button', { name: /pdf of this build/i })).toBeDisabled()
  })

  it('keeps the "PDF of this build" button enabled when isCurrent is true (explicit or defaulted)', () => {
    render(<BuildTable builds={[build]} selectedBuildId={null} onSelectBuild={() => {}} onPdfBuild={vi.fn()} unitSystem="metric" isCurrent={true} />)
    expect(screen.getByRole('button', { name: /pdf of this build/i })).not.toBeDisabled()
  })
})

describe('BuildTable — SKUs cell, top 3 + "+N" (hand variant)', () => {
  it('shows the first 3 SKUs and a "+N" suffix for a build with more than 3', () => {
    const manySku: PalletBuild = {
      ...build,
      build_id: 'B2',
      sku_counts: [
        { sku_id: 'A', cases: 1 },
        { sku_id: 'B', cases: 1 },
        { sku_id: 'C', cases: 1 },
        { sku_id: 'D', cases: 1 },
        { sku_id: 'E', cases: 1 },
      ],
    }
    render(<BuildTable builds={[manySku]} selectedBuildId={null} onSelectBuild={() => {}} unitSystem="metric" />)
    expect(screen.getByTestId('build-row-B2')).toHaveTextContent('A, B, C +2')
  })

  it('shows exactly the SKUs with no "+N" at exactly 3', () => {
    render(<BuildTable builds={[build]} selectedBuildId={null} onSelectBuild={() => {}} unitSystem="metric" />)
    expect(screen.getByTestId('build-row-B1')).not.toHaveTextContent('+')
  })
})

describe('BuildTable — imperial units', () => {
  it('formats height and gross weight in inches/pounds', () => {
    render(<BuildTable builds={[build]} selectedBuildId={null} onSelectBuild={() => {}} unitSystem="imperial" />)
    // 550 mm / 25.4 = 21.6535... -> 21.65 in (R23/W7-M1); 99 kg / 0.45359237 = 218.258... -> 218.3 lb
    expect(screen.getByTestId('build-row-B1')).toHaveTextContent('21.65 in')
    expect(screen.getByTestId('build-row-B1')).toHaveTextContent('218.3 lb')
  })
})

// --- Off-centre column (task W13, B8) -----------------------------------------------------

describe('BuildTable — Off-centre column (B8)', () => {
  it('shows the formatted cog_offset_mm with no "over limit" wording when cog_within_limit is null (no limit set)', () => {
    render(<BuildTable builds={[build]} selectedBuildId={null} onSelectBuild={() => {}} unitSystem="metric" />)
    const row = screen.getByTestId('build-row-B1')
    expect(row).toHaveTextContent('143.5 mm')
    expect(row).not.toHaveTextContent('over limit')
  })

  it('shows no "over limit" wording when cog_within_limit is true (within the configured limit)', () => {
    const withinLimit: PalletBuild = { ...build, cog_within_limit: true }
    render(<BuildTable builds={[withinLimit]} selectedBuildId={null} onSelectBuild={() => {}} unitSystem="metric" />)
    expect(screen.getByTestId('build-row-B1')).not.toHaveTextContent('over limit')
  })

  it('shows a warning style and "over limit" text when cog_within_limit is false', () => {
    const overLimit: PalletBuild = { ...build, cog_offset_mm: 200, cog_within_limit: false }
    render(<BuildTable builds={[overLimit]} selectedBuildId={null} onSelectBuild={() => {}} unitSystem="metric" />)
    const row = screen.getByTestId('build-row-B1')
    expect(row).toHaveTextContent('200.0 mm')
    expect(row).toHaveTextContent('over limit')
    expect(screen.getByTestId('build-off-centre-B1')).toHaveClass('over-limit')
  })

  // B5 (W13-C1): a one-layer build can't be rebalanced by stacking, so the over-limit cell says so.
  it('adds the single-layer sentence when an over-limit build has exactly one layer', () => {
    const single: PalletBuild = { ...build, layers: [build.layers[0]!], cog_offset_mm: 111.8, cog_within_limit: false }
    render(<BuildTable builds={[single]} selectedBuildId={null} onSelectBuild={() => {}} unitSystem="metric" />)
    const cell = screen.getByTestId('build-off-centre-B1')
    expect(cell).toHaveTextContent('over limit')
    expect(cell).toHaveTextContent("Single layer — can't be rebalanced by stacking")
  })

  it('does not add the single-layer sentence to a within-limit one-layer build', () => {
    const single: PalletBuild = { ...build, layers: [build.layers[0]!], cog_within_limit: true }
    render(<BuildTable builds={[single]} selectedBuildId={null} onSelectBuild={() => {}} unitSystem="metric" />)
    expect(screen.getByTestId('build-off-centre-B1')).not.toHaveTextContent('Single layer')
  })

  it('formats the off-centre value in inches under imperial units', () => {
    // 143.5 mm / 25.4 = 5.65 in
    render(<BuildTable builds={[build]} selectedBuildId={null} onSelectBuild={() => {}} unitSystem="imperial" />)
    expect(screen.getByTestId('build-row-B1')).toHaveTextContent('5.65 in')
  })
})
