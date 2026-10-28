import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { BuildList } from './BuildList.tsx'
import { useMixedStore } from '../../state/mixedStore.ts'
import { MIXED_FIXTURE_REQUEST, MIXED_FIXTURE_RESULT } from '../../test/mixedFixtures.ts'

const build = MIXED_FIXTURE_RESULT.builds[0]! // layer 0 mixed (X×4, Y×4), layer 1 top (T×2)
const skus = MIXED_FIXTURE_REQUEST.skus

beforeEach(() => {
  useMixedStore.setState(useMixedStore.getInitialState(), true)
})

afterEach(cleanup)

describe('BuildList — no build selected', () => {
  it('renders nothing', () => {
    const { container } = render(<BuildList build={undefined} skus={skus} unitSystem="metric" />)
    expect(container).toBeEmptyDOMElement()
  })
})

describe('BuildList — W1 fixture build (mixed + top)', () => {
  it('shows the build copies header', () => {
    render(<BuildList build={build} skus={skus} unitSystem="metric" />)
    expect(screen.getByText('Build B1 × 1 pallet')).toBeInTheDocument()
  })

  // B8 (task W13): the build-list header's load-centre line, right after the copies note.
  it('shows the load centre line formatted from cog_offset_mm', () => {
    render(<BuildList build={build} skus={skus} unitSystem="metric" />)
    // MIXED_FIXTURE_RESULT.builds[0].cog_offset_mm is 143.5 -> rounds to 144 mm (comma convention)
    expect(screen.getByTestId('build-list-load-centre')).toHaveTextContent('Load centre: 144 mm off centre')
  })

  it('shows the load centre line in inches under imperial units', () => {
    render(<BuildList build={build} skus={skus} unitSystem="imperial" />)
    // 143.5 / 25.4 = 5.6496... -> 6 in
    expect(screen.getByTestId('build-list-load-centre')).toHaveTextContent('Load centre: 6 in off centre')
  })

  // B5 (W13-C1): over-limit one-layer build carries the single-layer sentence under the load-centre line.
  it('shows the single-layer note for an over-limit one-layer build', () => {
    const single = { ...build, layers: [build.layers[0]!], cog_offset_mm: 111.8, cog_within_limit: false }
    render(<BuildList build={single} skus={skus} unitSystem="metric" />)
    expect(screen.getByTestId('build-list-load-centre')).toHaveTextContent(
      "Load centre: 112 mm off centre — over limit. Single layer — can't be rebalanced by stacking",
    )
  })

  it('shows no over-limit note when cog_within_limit is null', () => {
    render(<BuildList build={build} skus={skus} unitSystem="metric" />)
    expect(screen.getByTestId('build-list-load-centre')).not.toHaveTextContent('over limit')
  })

  it('lists layers bottom-up with the mixed and top-only lines verbatim', () => {
    render(<BuildList build={build} skus={skus} unitSystem="metric" />)
    const lines = screen.getAllByRole('button', { name: /^Layer /i })
    expect(lines).toHaveLength(2)
    expect(lines[0]).toHaveTextContent('Layer 1 · Mixed · 4 × X, 4 × Y')
    expect(lines[1]).toHaveTextContent('Layer 2 · Top only · 2 × T')
  })

  it('clicking a layer line calls the store\'s selectLayerTopView with that layer\'s index', async () => {
    const user = userEvent.setup()
    render(<BuildList build={build} skus={skus} unitSystem="metric" />)
    await user.click(screen.getByRole('button', { name: /Layer 2/i }))
    expect(useMixedStore.getState().visibleLayers).toBe(2)
    expect(useMixedStore.getState().topView).toBe(true)
  })
})

describe('BuildList — full/partial layer dims (hand variant)', () => {
  it('shows a single-SKU full layer with its dims', () => {
    const fullLayerBuild = {
      ...build,
      layers: [{ index: 0, kind: 'full' as const, z_mm: 0, height_mm: 250, weight_kg: 120, placements: Array.from({ length: 10 }, (_, i) => ({ sku_id: 'X', x_mm: 0, y_mm: 0, z_mm: 0, dx_mm: 400, dy_mm: 300, dz_mm: 250, upright: 'H' as const, build_order: i + 1 })) }],
    }
    render(<BuildList build={fullLayerBuild} skus={skus} unitSystem="metric" />)
    expect(screen.getByRole('button', { name: /Layer 1/i })).toHaveTextContent('Layer 1 · Full · 10 × X (400 × 300 × 250 mm)')
  })
})
