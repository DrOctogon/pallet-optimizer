import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MixedTool } from './MixedTool.tsx'
import { useMixedStore } from '../../state/mixedStore.ts'
import { useAppStore } from '../../state/store.ts'
import { MIXED_FIXTURE_RESULT } from '../../test/mixedFixtures.ts'
import { ApiError } from '../../lib/api.ts'
import * as mixedApi from '../../lib/mixedApi.ts'
import REAL_CONTRACT_RESULT from '../../../../docs/contract/mixed-pallet-result.v4.example.json'
import type { MixedPalletResult } from '../../lib/mixedSchema.ts'

vi.mock('../../lib/mixedApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/mixedApi.ts')>()
  return { ...actual, postMixedPallet: vi.fn(), postMixedReport: vi.fn() }
})

function renderMixedTool() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MixedTool />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useMixedStore.setState(useMixedStore.getInitialState(), true)
  vi.mocked(mixedApi.postMixedPallet).mockReset().mockResolvedValue(MIXED_FIXTURE_RESULT)
  vi.mocked(mixedApi.postMixedReport).mockReset()
  vi.useFakeTimers()
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

async function settle() {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(300)
  })
}

describe('MixedTool composition (task W6)', () => {
  it('renders the order grid and the pallet/limits panel', () => {
    renderMixedTool()
    expect(screen.getByTestId('order-grid-panel')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /add row/i })).toBeInTheDocument()
    expect(screen.getByLabelText('Pallet length')).toBeInTheDocument()
    expect(screen.getByLabelText('Max load height')).toBeInTheDocument()
  })

  it('shows the empty-order message and no summary line when the grid has no rows', () => {
    useMixedStore.getState().setRows([])
    renderMixedTool()
    expect(screen.getByTestId('mixed-summary-empty')).toBeInTheDocument()
    expect(screen.queryByTestId('mixed-summary-line')).not.toBeInTheDocument()
  })

  it('"Paste rows" in the empty state opens the import dialog (exactly one button, R19/W6-F1)', () => {
    useMixedStore.getState().setRows([])
    renderMixedTool()
    fireEvent.click(screen.getByRole('button', { name: 'Paste rows' }))
    expect(screen.getByRole('dialog', { name: 'Paste and import rows' })).toBeInTheDocument()
  })

  it('a read-only shared view\'s empty-state buttons are not rendered at all, not just inert (R19/R20)', () => {
    useMixedStore.setState({ readOnly: true })
    useMixedStore.getState().setRows([])
    renderMixedTool()
    const emptyState = within(screen.getByTestId('mixed-summary-empty'))
    expect(emptyState.queryByRole('button', { name: 'Paste rows' })).not.toBeInTheDocument()
    expect(emptyState.queryByRole('button', { name: 'Download template' })).not.toBeInTheDocument()
  })

  it('a read-only shared view disables the order grid (no Add row, inputs disabled) via mixedStore.readOnly', () => {
    useMixedStore.setState({ readOnly: true })
    renderMixedTool()
    expect(screen.queryByRole('button', { name: 'Add row' })).not.toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Row 1 SKU' })).toBeDisabled()
  })

  it('shows the summary line, build table, viewer and build list once a result loads', async () => {
    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('mixed-summary-line')).toBeInTheDocument())

    expect(screen.getByTestId('mixed-summary-line')).toHaveTextContent('1 pallet (1 build)')
    expect(screen.getByTestId('build-table')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Select build B1' })).toBeInTheDocument()
    expect(screen.getByTestId('build-list-B1')).toBeInTheDocument()
    expect(screen.getByTestId('build-list-copies')).toHaveTextContent('Build B1 × 1 pallet')
  })

  it('auto-selects the first build and the legend lists its SKUs', async () => {
    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('mixed-legend-X')).toBeInTheDocument())
    expect(screen.getByTestId('mixed-legend-Y')).toBeInTheDocument()
    expect(screen.getByTestId('mixed-legend-T')).toBeInTheDocument()
  })

  it('renders the unplaceable banner when the result has unplaceable entries', async () => {
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue({
      ...MIXED_FIXTURE_RESULT,
      unplaceable: [{ sku_id: 'X', qty: 4, reason: 'TOO_HEAVY', detail: 'detail' }],
    })
    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('unplaceable-banner')).toBeInTheDocument())
    expect(screen.getByTestId('unplaceable-banner')).toHaveTextContent('4 cases not placed.')
  })

  it('renders MixedNotices on a generic (non-422) error', async () => {
    vi.mocked(mixedApi.postMixedPallet).mockRejectedValue(new ApiError(500, null, 'server exploded'))
    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent("Couldn't calculate: server exploded"))
  })

  it('selecting a build row in the table updates the selected build in the store', async () => {
    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('build-table')).toBeInTheDocument())
    fireEvent.click(screen.getByRole('button', { name: 'Select build B1' }))
    expect(useMixedStore.getState().selectedBuildId).toBe('B1')
  })

  it('"PDF of this build" downloads a per-build report via postMixedReport', async () => {
    vi.mocked(mixedApi.postMixedReport).mockResolvedValue(new Blob(['%PDF-'], { type: 'application/pdf' }))
    vi.stubGlobal('URL', { ...URL, createObjectURL: vi.fn(() => 'blob:fake'), revokeObjectURL: vi.fn() })
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('build-table')).toBeInTheDocument())
    fireEvent.click(screen.getByRole('button', { name: 'PDF of this build (B1)' }))

    await vi.waitFor(() => expect(mixedApi.postMixedReport).toHaveBeenCalledTimes(1))
    const [, , buildIds] = vi.mocked(mixedApi.postMixedReport).mock.calls[0]!
    expect(buildIds).toEqual(['B1'])
    expect(clickSpy).toHaveBeenCalledTimes(1)
    clickSpy.mockRestore()
    vi.unstubAllGlobals()
  })

  it('editing the pallet length writes a custom pallet to mixedStore', () => {
    renderMixedTool()
    const input = screen.getByLabelText('Pallet length') as HTMLInputElement
    fireEvent.change(input, { target: { value: '50' } })
    expect(useMixedStore.getState().pallet.name).toBe('Custom')
    expect(useMixedStore.getState().pallet.length_mm).toBeCloseTo(50 * 25.4, 1)
  })

  it('editing "Max load height" writes to mixedStore.constraints', () => {
    renderMixedTool()
    const input = screen.getByLabelText('Max load height') as HTMLInputElement
    fireEvent.change(input, { target: { value: '70' } })
    expect(useMixedStore.getState().constraints.max_load_height_mm).toBeCloseTo(70 * 25.4, 1)
  })
})

// --- Max off-centre field (task W13, B8, acceptance criterion 6: field validation) -----------

describe('MixedTool — "Max off-centre" limit field (B8/criterion 6)', () => {
  it('renders blank on the fresh starter state (no limit)', () => {
    renderMixedTool()
    expect(screen.getByLabelText('Max off-centre')).toHaveValue('')
  })

  it('editing it to a positive value writes the canonical mm to mixedStore.constraints', () => {
    renderMixedTool()
    const input = screen.getByLabelText('Max off-centre') as HTMLInputElement
    fireEvent.change(input, { target: { value: '50' } }) // default unit is imperial (store's own default)
    expect(useMixedStore.getState().constraints.max_cog_offset_mm).toBeCloseTo(50 * 25.4, 1)
  })

  it('accepts 0 (a limit of exactly centred) without an error', () => {
    renderMixedTool()
    const input = screen.getByLabelText('Max off-centre') as HTMLInputElement
    fireEvent.change(input, { target: { value: '0' } })
    expect(useMixedStore.getState().constraints.max_cog_offset_mm).toBe(0)
    expect(input).not.toHaveAttribute('aria-invalid', 'true')
  })

  it('clearing it back to blank sets max_cog_offset_mm to null, with no error', () => {
    renderMixedTool()
    const input = screen.getByLabelText('Max off-centre') as HTMLInputElement
    fireEvent.change(input, { target: { value: '50' } })
    fireEvent.change(input, { target: { value: '' } })
    expect(useMixedStore.getState().constraints.max_cog_offset_mm).toBeNull()
    expect(input).not.toHaveAttribute('aria-invalid', 'true')
  })

  it('shows an inline error for a negative value and does not write to the store', () => {
    renderMixedTool()
    const input = screen.getByLabelText('Max off-centre') as HTMLInputElement
    fireEvent.change(input, { target: { value: '-5' } })
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByRole('alert')).toHaveTextContent('Enter 0 or more, or leave blank for no limit.')
    expect(useMixedStore.getState().constraints.max_cog_offset_mm).toBeNull()
  })

  it('reformats the displayed value on a unit toggle without changing the canonical mm', () => {
    renderMixedTool()
    act(() => {
      useAppStore.getState().setUnitSystem('metric')
    })
    const input = screen.getByLabelText('Max off-centre') as HTMLInputElement
    fireEvent.change(input, { target: { value: '50' } }) // 50 mm
    expect(useMixedStore.getState().constraints.max_cog_offset_mm).toBe(50)

    act(() => {
      useAppStore.getState().setUnitSystem('imperial')
    })
    // 50 mm / 25.4 = 1.9685... -> "1.97" (formatInputLength, 2dp)
    expect(screen.getByLabelText('Max off-centre')).toHaveValue('1.97')
    expect(useMixedStore.getState().constraints.max_cog_offset_mm).toBe(50)
  })

  it('a read-only shared view disables the field', () => {
    useMixedStore.setState({ readOnly: true })
    renderMixedTool()
    expect(screen.getByLabelText('Max off-centre')).toBeDisabled()
  })
})

/** Sets a single valid row (default SKU X dims) with the given qty, for a R23 large-order test
 * without fighting the three-row starter default's low case count. */
function setSingleRowWithQty(qty: number) {
  const base = useMixedStore.getState().rows[0]!
  useMixedStore.getState().setRows([{ ...base, qty: { raw: String(qty), value: qty } }])
}

// --- Appended by task W8 (controller ruling R23: criterion 8 Build-pallets button fallback) ---

describe('MixedTool — large order (R23)', () => {
  it('shows the "Build pallets" button and sentence, and does not auto-build, above 4,000 cases', async () => {
    setSingleRowWithQty(4001)
    renderMixedTool()
    await settle()
    expect(mixedApi.postMixedPallet).not.toHaveBeenCalled()
    expect(screen.getByTestId('mixed-summary-large-order')).toBeInTheDocument()
    expect(screen.getByText('Large order (4,001 cases) — press Build pallets after editing.')).toBeInTheDocument()
  })

  it('clicking "Build pallets" runs exactly one build', async () => {
    setSingleRowWithQty(4001)
    renderMixedTool()
    await settle()
    expect(mixedApi.postMixedPallet).not.toHaveBeenCalled()

    fireEvent.click(screen.getByRole('button', { name: 'Build pallets' }))
    await settle()
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1))
    await vi.waitFor(() => expect(screen.getByTestId('mixed-summary-line')).toBeInTheDocument())
  })

  it('does not show the button and keeps auto-building at or below 4,000 cases', async () => {
    setSingleRowWithQty(4000)
    renderMixedTool()
    await settle()
    expect(screen.queryByTestId('mixed-summary-large-order')).not.toBeInTheDocument()
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1))
  })

  it('a large shared view builds once on open, with no button press', async () => {
    setSingleRowWithQty(4001)
    useMixedStore.setState({ shared: { requestedBuildId: null }, readOnly: true })
    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1))
  })

  // W8-M1 (review finding, fixed under W9/R27.5): the "build once on open" effect keys off
  // `project ?? shared` symmetrically (`MixedTool.tsx`'s load-identity effect), and
  // `mixedStore.loadProject` sets a fresh `project` object every call exactly like
  // `loadFromShare` does for `shared` — but no existing test called `loadProject` with a
  // large order to prove that branch actually fires, only the shared-view one.
  it('a large loaded project builds once on open, with no button press (W8-M1)', async () => {
    renderMixedTool()
    const candidate = useMixedStore.getState().toInputs()
    if ('errors' in candidate) throw new Error('expected valid starter inputs')
    const bigSkus = [{ ...candidate.skus[0]!, qty: 4001 }]

    act(() => {
      useMixedStore.getState().loadProject(
        { id: 'p1', name: 'Big project', version: 1, inputs: { ...candidate, skus: bigSkus }, selected_solution_key: null },
        'metric',
      )
    })
    await settle()
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1))
  })
})

// --- Appended by task W9 (controller ruling R27.2: stale-result treatment) -----------------
//
// Scope note (matches R27.2's own two named cases — "large order not yet built" and "edited
// since the last build" — both only reachable through the R23 Build-pallets gate): the
// `is-stale` dimming/`aria-busy`/stale-notice treatment only ever applies to a *large* order
// that already has a previous result on screen; a below-threshold order's brief, auto-
// recovering `isCurrent=false` during its own debounce window is untouched (same as W8 left
// it — no new dimming noise on every ordinary keystroke).
describe('MixedTool — stale-result treatment for not-current large-order results (R27.2)', () => {
  it('shows only the Build banner, no stale notice text, when no result exists yet for a large order', () => {
    setSingleRowWithQty(4001)
    renderMixedTool()
    expect(screen.getByTestId('mixed-summary-large-order')).toBeInTheDocument()
    // Fix round 1 (SwiftShader/headless WebGL-context-loss finding, see report): the stale
    // notice paragraph is always mounted (never conditionally added/removed — that's exactly
    // what triggered a canvas resize that lost the WebGL context on a large build), just with
    // empty text while not stale.
    expect(screen.getByTestId('mixed-stale-notice')).toHaveTextContent('')
  })

  it('shows the stale notice and dims the summary/viewer/legend/build areas once a large order is edited after a build', async () => {
    setSingleRowWithQty(4001)
    renderMixedTool()
    await settle()
    fireEvent.click(screen.getByRole('button', { name: 'Build pallets' }))
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('mixed-summary-line')).toBeInTheDocument())
    expect(screen.getByTestId('mixed-stale-notice')).toHaveTextContent('')

    const qtyInput = screen.getByRole('textbox', { name: 'Row 1 Qty' })
    fireEvent.change(qtyInput, { target: { value: '4002' } })

    expect(screen.getByTestId('mixed-stale-notice')).toHaveTextContent('These results are for the previous order. Press Build pallets to update.')
    const summaryWrap = screen.getByTestId('mixed-summary-line').closest('.is-stale')
    expect(summaryWrap).not.toBeNull()
    expect(summaryWrap).toHaveAttribute('aria-busy', 'false')

    const buildTableWrap = screen.getByTestId('build-table').closest('.is-stale')
    expect(buildTableWrap).not.toBeNull()

    // R35/W-I1: the per-build PDF button is disabled while the build table itself is stale,
    // not just visually dimmed — previously it stayed clickable and silently did nothing.
    expect(screen.getByRole('button', { name: 'PDF of this build (B1)' })).toBeDisabled()
  })

  it('removes the stale notice and dimming once "Build pallets" is pressed again', async () => {
    setSingleRowWithQty(4001)
    renderMixedTool()
    await settle()
    fireEvent.click(screen.getByRole('button', { name: 'Build pallets' }))
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('mixed-summary-line')).toBeInTheDocument())

    fireEvent.change(screen.getByRole('textbox', { name: 'Row 1 Qty' }), { target: { value: '4002' } })
    expect(screen.getByTestId('mixed-stale-notice')).toHaveTextContent('These results are for the previous order. Press Build pallets to update.')

    fireEvent.click(screen.getByRole('button', { name: 'Build pallets' }))
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('mixed-stale-notice')).toHaveTextContent(''))
    expect(screen.getByTestId('mixed-summary-line').closest('.is-stale')).toBeNull()
  })

  it('does not apply the stale treatment to a below-threshold order mid-debounce (R23 behaviour unchanged)', async () => {
    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('mixed-summary-line')).toBeInTheDocument())

    fireEvent.change(screen.getByRole('textbox', { name: 'Row 1 Qty' }), { target: { value: '5' } })
    expect(screen.getByTestId('mixed-stale-notice')).toHaveTextContent('')
    expect(screen.getByTestId('mixed-summary-line').closest('.is-stale')).toBeNull()
  })
})

// --- Appended by task W9-F1 (controller ruling R29.1: un-dim the Build-pallets CTA) --------
//
// Controller finding from the W9 after2 shots: the large-order banner (sentence + "Build
// pallets" button) sat inside the dimmed `.mixed-summary-wrap.is-stale`, so it rendered at
// 0.55 opacity and looked disabled even though it was the one action the user needed to take.
// `MixedBuildBanner` (split out of `MixedSummary`, see MixedSummary.tsx/.test.tsx) is now
// rendered by `MixedTool` as a sibling BEFORE the dimmed wrap, never inside it.
describe('MixedTool — large-order Build-pallets banner stays full contrast outside the dimmed wrap (R29.1)', () => {
  it('is not nested under `.is-stale` or `.mixed-summary-wrap` while stale', async () => {
    setSingleRowWithQty(4001)
    renderMixedTool()
    await settle()
    fireEvent.click(screen.getByRole('button', { name: 'Build pallets' }))
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('mixed-summary-line')).toBeInTheDocument())

    fireEvent.change(screen.getByRole('textbox', { name: 'Row 1 Qty' }), { target: { value: '4002' } })
    expect(screen.getByTestId('mixed-stale-notice')).toHaveTextContent('These results are for the previous order. Press Build pallets to update.')

    const banner = screen.getByTestId('mixed-summary-large-order')
    expect(banner.closest('.is-stale')).toBeNull()
    expect(banner.closest('.mixed-summary-wrap')).toBeNull()
    expect(screen.getByRole('button', { name: 'Build pallets' }).closest('.is-stale')).toBeNull()
  })

  it('is not nested under `.mixed-summary-wrap` in the not-yet-built large-order state either', () => {
    setSingleRowWithQty(4001)
    renderMixedTool()
    const banner = screen.getByTestId('mixed-summary-large-order')
    expect(banner.closest('.mixed-summary-wrap')).toBeNull()
  })
})

describe('MixedTool against the real v4 contract example result (task W7, criterion 10)', () => {
  // Renders with the solver-generated `docs/contract/mixed-pallet-result.v4.example.json`
  // (same scenario as the W1 hand fixture) instead of `MIXED_FIXTURE_RESULT`, to catch field
  // mismatches between the hand-written fixture and the real solver's output shape/values.
  it('renders the summary line, build table row B1, build list lines and legend entries from the real result', async () => {
    useAppStore.setState({ unitSystem: 'metric' })
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue(REAL_CONTRACT_RESULT as unknown as MixedPalletResult)
    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('mixed-summary-line')).toBeInTheDocument())

    expect(screen.getByTestId('mixed-summary-line')).toHaveTextContent('1 pallet (1 build) · 10 cases · at least 1 pallet · 15% of usable volume · 1 mixed layer')

    expect(screen.getByTestId('build-row-B1')).toBeInTheDocument()
    const row = screen.getByTestId('build-row-B1')
    expect(row).toHaveTextContent('550.0 mm')
    expect(row).toHaveTextContent('99.0 kg')
    expect(row).toHaveTextContent('X, Y, T')

    const buildList = screen.getByTestId('build-list-B1')
    expect(buildList).toHaveTextContent('Layer 1 · Mixed · 4 × X, 4 × Y')
    expect(buildList).toHaveTextContent('Layer 2 · Top only · 2 × T')

    expect(screen.getByTestId('mixed-legend-X')).toBeInTheDocument()
    expect(screen.getByTestId('mixed-legend-Y')).toBeInTheDocument()
    expect(screen.getByTestId('mixed-legend-T')).toBeInTheDocument()
  })
})

// --- Appended by task W10 (controller ruling R32: layer slider defaults to all layers) ----
//
// Bug: after a build the layer slider stayed at mixedStore's fresh-state default of 1 (`1 /
// 9` for a 9-layer pallet), because nothing ever told it a real result had arrived. The fix
// (`MixedTool`'s own build-identity effect, mirroring `Viewer3D`'s `solution?.layers ?? 1` /
// `useEffect([solution?.solution_key, solution?.layers])` reset-on-new-solution convention)
// sets `visibleLayers` to the selected build's own layer count whenever a result arrives for
// a new request or the selected build changes — except for a one-shot grace that lets a
// freshly loaded share link's saved `view.visible_layers` survive exactly its own first
// result (lib/share.ts's v4 payload is the only wire shape that carries a real saved value
// to protect; a loaded project's `visibleLayers: 1`, set by `mixedStore.loadProject`, is just
// the same throwaway default a fresh session already starts with, so it is not protected —
// granting it the same grace would resurrect this very bug the first time a multi-layer-build
// project is opened).
//
// `hasWebGL()` is false under jsdom (Viewer3D.test.tsx's own `hasWebGL` describe block), so
// `MixedViewer3D` never renders the real slider here — these tests read `mixedStore.
// visibleLayers` directly, the same way `mixedStore.test.ts` tests `selectLayerTopView`.
describe('MixedTool — layer slider defaults to all layers of the selected build (R32/W10)', () => {
  it('a fresh order\'s first result shows every layer of its one build (N / N)', async () => {
    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('mixed-summary-line')).toBeInTheDocument())
    expect(useMixedStore.getState().visibleLayers).toBe(MIXED_FIXTURE_RESULT.builds[0]!.layers.length)
  })

  it('selecting a different build resets the slider to that build\'s own full layer count (M / M)', async () => {
    const build1 = MIXED_FIXTURE_RESULT.builds[0]! // 2 layers
    const build2 = {
      ...build1,
      build_id: 'B2',
      layers: [...build1.layers, { index: 2, kind: 'top' as const, z_mm: 400, height_mm: 50, weight_kg: 1, placements: [] }],
    } // 3 layers
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue({
      ...MIXED_FIXTURE_RESULT,
      summary: { ...MIXED_FIXTURE_RESULT.summary, builds: 2 },
      builds: [build1, build2],
    })

    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('build-table')).toBeInTheDocument())
    expect(useMixedStore.getState().visibleLayers).toBe(2)

    fireEvent.click(screen.getByRole('button', { name: 'Select build B2' }))
    expect(useMixedStore.getState().visibleLayers).toBe(3)
  })

  it('a new result after an edit resets the slider to all of the new build\'s layers, even if it had been narrowed', async () => {
    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('build-table')).toBeInTheDocument())
    expect(useMixedStore.getState().visibleLayers).toBe(2)

    act(() => {
      useMixedStore.getState().setVisibleLayers(1) // the user narrowed the view
    })
    expect(useMixedStore.getState().visibleLayers).toBe(1)

    const build1 = MIXED_FIXTURE_RESULT.builds[0]!
    const biggerBuild = {
      ...build1,
      layers: [...build1.layers, { index: 2, kind: 'top' as const, z_mm: 400, height_mm: 50, weight_kg: 1, placements: [] }],
    } // 3 layers
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue({ ...MIXED_FIXTURE_RESULT, builds: [biggerBuild] })

    const row = useMixedStore.getState().rows[0]!
    act(() => {
      useMixedStore.getState().updateRow(row.id, { qty: { raw: '5', value: 5 } })
    })
    await settle()
    await vi.waitFor(() => expect(useMixedStore.getState().visibleLayers).toBe(3))
  })

  it('a shared view keeps the share link\'s saved visible_layers for its first result only', async () => {
    const build1 = MIXED_FIXTURE_RESULT.builds[0]!
    const threeLayerBuild = {
      ...build1,
      layers: [...build1.layers, { index: 2, kind: 'top' as const, z_mm: 400, height_mm: 50, weight_kg: 1, placements: [] }],
    } // 3 layers, but the share link below asks for only 2 visible
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue({ ...MIXED_FIXTURE_RESULT, builds: [threeLayerBuild] })
    useMixedStore.setState({ shared: { requestedBuildId: 'B1' }, readOnly: true, selectedBuildId: 'B1', visibleLayers: 2 })

    renderMixedTool()
    await settle()
    await vi.waitFor(() => expect(screen.getByTestId('build-table')).toBeInTheDocument())
    expect(useMixedStore.getState().visibleLayers).toBe(2)

    // A later edit produces a genuinely new result (a fresh object, as a real HTTP response
    // would be, not the same mock reference reused) — the grace is one-shot, so this one
    // resets to the (same) build's own full count rather than keeping the share's "2".
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue({ ...MIXED_FIXTURE_RESULT, builds: [{ ...threeLayerBuild }] })
    act(() => {
      useMixedStore.getState().updateRow(useMixedStore.getState().rows[0]!.id, { qty: { raw: '5', value: 5 } })
    })
    await settle()
    await vi.waitFor(() => expect(useMixedStore.getState().visibleLayers).toBe(3))
  })
})
