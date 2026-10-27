import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import App from './App.tsx'
import { useAppStore } from './state/store.ts'
import { useCaseStore } from './state/caseStore.ts'
import { useMixedStore } from './state/mixedStore.ts'
import { makeResult, makeSolution } from './test/factories.ts'
import { makeCaseDesignResultV3 } from './test/factories.ts'
import { encodeShare } from './lib/share.ts'
import type { SharePayload, SharePayloadV4 } from './lib/share.ts'
import { newMixedPalletInputs } from './lib/mixedDefaults.ts'
import { newCaseDesignInputs } from './lib/caseDefaults.ts'
import { MIXED_FIXTURE_RESULT } from './test/mixedFixtures.ts'
import type { MixedPalletResult, MixedSku } from './lib/mixedSchema.ts'
import * as api from './lib/api.ts'
import * as caseApi from './lib/caseApi.ts'
import * as casesApi from './lib/casesApi.ts'
import * as mixedApi from './lib/mixedApi.ts'

vi.mock('./lib/api.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/api.ts')>()
  return { ...actual, solveRequest: vi.fn(), createProject: vi.fn(), updateProject: vi.fn(), getProject: vi.fn(), listProjects: vi.fn() }
})

vi.mock('./lib/caseApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/caseApi.ts')>()
  return { ...actual, getBoards: vi.fn(), getCasePresets: vi.fn(), designCases: vi.fn() }
})

vi.mock('./lib/casesApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/casesApi.ts')>()
  return { ...actual, listCases: vi.fn() }
})

vi.mock('./lib/mixedApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/mixedApi.ts')>()
  return { ...actual, postMixedPallet: vi.fn(), postMixedReport: vi.fn() }
})

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  useMixedStore.setState(useMixedStore.getInitialState(), true)
  vi.mocked(api.solveRequest).mockReset().mockResolvedValue(makeResult([makeSolution()]))
  vi.mocked(api.createProject).mockReset()
  vi.mocked(api.updateProject).mockReset()
  vi.mocked(api.getProject).mockReset()
  vi.mocked(api.listProjects).mockReset()
  vi.mocked(caseApi.getBoards).mockReset().mockRejectedValue(new Error('offline'))
  vi.mocked(caseApi.getCasePresets).mockReset().mockRejectedValue(new Error('offline'))
  vi.mocked(caseApi.designCases).mockReset().mockResolvedValue(makeCaseDesignResultV3())
  vi.mocked(casesApi.listCases).mockReset().mockResolvedValue([])
  vi.mocked(mixedApi.postMixedPallet).mockReset().mockResolvedValue(MIXED_FIXTURE_RESULT)
  vi.mocked(mixedApi.postMixedReport).mockReset()
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: vi.fn().mockResolvedValue(undefined) } })
  vi.useFakeTimers()
})

afterEach(() => {
  cleanup()
  window.location.hash = ''
  vi.useRealTimers()
})

function openHash(payload: SharePayload | Record<string, unknown>) {
  window.location.hash = encodeShare(payload as SharePayload)
  fireEvent(window, new Event('hashchange'))
}

/**
 * Dispatch-point 1 (spec §8, A-C2) end to end: `AppBody.handleHash`'s exhaustive
 * `schema_version -> mode` map, exercised through the real `App` for every share version
 * (v1-v4) plus an unsupported one. Mirrors the W2 review finding this fixes ("App.tsx
 * enterShared ignores v2") so a regression on any one version is caught at the App level,
 * not just inside `share.test.ts`'s unit tests.
 */
describe('App — opening a share link dispatches to the right mode for every schema_version (task W6, A-C2)', () => {
  it('opens a v1 (pallet) hash into Pallet mode', () => {
    render(<App />)
    const payload: SharePayload = {
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs: useAppStore.getState().inputs,
      sel: 'H|column|column',
    }
    openHash(payload)
    expect(useAppStore.getState().mode).toBe('pallet')
    expect(useAppStore.getState().shared).not.toBeNull()
    expect(useAppStore.getState().selectedKey).toBe('H|column|column')
  })

  it('opens a v2 (case design) hash into Case mode', () => {
    render(<App />)
    const payload: SharePayload = {
      schema_version: 2,
      unit_system: 'metric',
      inputs: newCaseDesignInputs('metric'),
      candidate_key: null,
      view: 'case',
      pallet_solution_key: null,
    }
    openHash(payload)
    expect(useAppStore.getState().mode).toBe('case')
    expect(useAppStore.getState().unitSystem).toBe('metric')
  })

  it('opens a v3 (case design) hash into Case mode', () => {
    render(<App />)
    const payload: SharePayload = {
      schema_version: 3,
      unit_system: 'metric',
      inputs: useCaseStore.getState().inputs,
      candidate_key: null,
      view: 'case',
      pallet_solution_key: null,
      vehicle_load: null,
    }
    openHash(payload)
    expect(useAppStore.getState().mode).toBe('case')
  })

  it('opens a v4 (mixed pallet) hash into Mixed mode and loads useMixedStore', () => {
    render(<App />)
    const inputs = newMixedPalletInputs('metric')
    const payload: SharePayloadV4 = {
      schema_version: 4,
      unit_system: 'metric',
      inputs,
      view: { selected_build: 'B1', visible_layers: 2 },
    }
    openHash(payload)

    expect(useAppStore.getState().mode).toBe('mixed')
    expect(useAppStore.getState().unitSystem).toBe('metric')
    expect(useMixedStore.getState().readOnly).toBe(true)
    expect(useMixedStore.getState().shared).toEqual({ requestedBuildId: 'B1' })
    expect(useMixedStore.getState().selectedBuildId).toBe('B1')
    expect(useMixedStore.getState().visibleLayers).toBe(2)
    expect(useMixedStore.getState().rows.map((r) => r.sku_id)).toEqual(inputs.skus.map((s) => s.sku_id))
    expect(screen.getByText('Shared view — Duplicate to edit')).toBeInTheDocument()
  })

  /** R19/W6-F1: a shared v4 view's order grid must be genuinely read-only, not just the
   * TopBar banner — every cell disabled and no Add/Paste/Import/Duplicate-row/Delete-row
   * actions, since "Duplicate" (the TopBar project action) is the only way to edit it. */
  it('a v4 share opens the order grid read-only: inputs disabled, no Add/Paste/Import row actions', () => {
    render(<App />)
    const inputs = newMixedPalletInputs('metric')
    const payload: SharePayloadV4 = {
      schema_version: 4,
      unit_system: 'metric',
      inputs,
      view: { selected_build: 'B1', visible_layers: 2 },
    }
    openHash(payload)

    expect(screen.getByRole('textbox', { name: 'Row 1 SKU' })).toBeDisabled()
    expect(screen.queryByRole('button', { name: 'Add row' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Duplicate row 1' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Delete row 1' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Import CSV' })).not.toBeInTheDocument()
  })

  it('an unknown schema_version shows the malformed-link banner and falls back to Pallet mode (never into the pallet branch silently)', () => {
    useAppStore.getState().setMode('mixed')
    render(<App />)
    const bad = {
      schema_version: 99,
      unit_system: 'imperial',
      inputs: useAppStore.getState().inputs,
      sel: null,
    }
    openHash(bad)

    expect(useAppStore.getState().mode).toBe('pallet')
    expect(screen.getByRole('alert')).toHaveTextContent("This share link couldn't be read, so a new project was opened.")
  })
})

/**
 * isCurrent through the parent (Phase 2 lesson, Fix round 1 Critical #1 precedent): the
 * mixed-mode Share/PDF/Save buttons must reflect the real `useMixedPallet().isCurrent` the
 * App computed, not a `MixedActions` default of `true` — exercised through the real
 * `App -> TopBar -> MixedActions` composition, the only render path that exists in the
 * running app (same reasoning as the Case-mode regression test this mirrors).
 */
describe('App — Mixed mode Share/PDF/Save are disabled while the result is not current (task W6)', () => {
  it('disables Share link, PDF and Save during the debounce window after an input change, then re-enables once current again', async () => {
    useAppStore.getState().setMode('mixed')
    render(<App />)

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(useMixedStore.getState().toInputs).toBeDefined())
    await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Share link' })).not.toBeDisabled())
    expect(screen.getByRole('button', { name: 'PDF' })).not.toBeDisabled()
    expect(screen.getByRole('button', { name: 'Save' })).not.toBeDisabled()

    act(() => {
      useMixedStore.getState().setPallet({ ...useMixedStore.getState().pallet, weight_kg: useMixedStore.getState().pallet.weight_kg + 5 })
    })
    expect(screen.getByRole('button', { name: 'Share link' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PDF' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Share link' })).not.toBeDisabled())
    expect(screen.getByRole('button', { name: 'PDF' })).not.toBeDisabled()
    expect(screen.getByRole('button', { name: 'Save' })).not.toBeDisabled()
  })
})

/**
 * Share v4 round trip at the App level (task W6, spec §7): Share link copies a hash that
 * decodes back to a v4 payload carrying the exact current mixed inputs and view. The
 * 150-row share-length measurement itself lives in `share.test.ts` (pure, no DOM) and is
 * recorded in `task-W6-report.md`; this proves the same `encodeShare`/`decodeShare` path is
 * reachable end to end from the real UI.
 */
describe('App — Mixed mode Share link round trip (task W6, §7)', () => {
  it('copies a URL whose hash decodes back to the current mixed inputs, unit system and view', async () => {
    useAppStore.getState().setMode('mixed')
    useMixedStore.getState().setVisibleLayers(2)
    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    // `MixedTool`'s auto-select effect settles on the mocked result's only build (B1) once
    // it loads — asserted here so the share payload below names the build that's actually
    // selected, not a stale id this test chose before any result existed.
    await vi.waitFor(() => expect(useMixedStore.getState().selectedBuildId).toBe('B1'))
    await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Share link' })).not.toBeDisabled())

    fireEvent.click(screen.getByRole('button', { name: 'Share link' }))
    await vi.waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalledTimes(1))

    const copiedUrl = vi.mocked(navigator.clipboard.writeText).mock.calls[0]![0] as string
    const hash = copiedUrl.slice(copiedUrl.indexOf('#'))
    const candidate = useMixedStore.getState().toInputs()
    if ('errors' in candidate) throw new Error('expected valid starter mixed inputs')

    const encoded: SharePayloadV4 = { schema_version: 4, unit_system: 'imperial', inputs: candidate, view: { selected_build: 'B1', visible_layers: 2 } }
    expect(hash).toBe(encodeShare(encoded))
  })
})

/**
 * Duplicate keeps v4 inputs (task W6, §7, mirrors `TopBar.test.tsx`'s pallet-mode Duplicate
 * coverage): a shared mixed view, once duplicated, becomes an editable (not read-only)
 * project whose saved inputs are exactly the shared v4 inputs — never silently dropped or
 * reset to the fresh-starter defaults.
 */
describe('App — Mixed mode Duplicate keeps the shared v4 inputs (task W6)', () => {
  it('creates a copy with the exact shared SKUs/pallet/constraints and exits shared/read-only mode', async () => {
    render(<App />)
    const inputs = newMixedPalletInputs('metric')
    const customSkus: MixedSku[] = [{ ...inputs.skus[0]!, sku_id: 'SHARED-SKU', qty: 11 }]
    const payload: SharePayloadV4 = { schema_version: 4, unit_system: 'metric', inputs: { ...inputs, skus: customSkus }, view: { selected_build: null, visible_layers: 1 } }
    openHash(payload)
    expect(useMixedStore.getState().readOnly).toBe(true)

    vi.mocked(api.createProject).mockResolvedValue({
      id: 'dup-mixed-1',
      name: 'Copy of shared mixed order',
      unit_system: 'metric',
      inputs: { ...inputs, skus: customSkus },
      selected_solution_key: null,
      version: 1,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    })

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Duplicate' })).not.toBeDisabled())
    fireEvent.click(screen.getByRole('button', { name: 'Duplicate' }))

    await vi.waitFor(() => expect(useMixedStore.getState().readOnly).toBe(false))
    expect(useMixedStore.getState().project?.id).toBe('dup-mixed-1')
    expect(useMixedStore.getState().rows.map((r) => r.sku_id)).toEqual(['SHARED-SKU'])
    expect(api.createProject).toHaveBeenCalledWith(expect.objectContaining({ inputs: { ...inputs, skus: customSkus } }))
  })
})

/**
 * R23 (criterion 8 fallback) "shared-view auto-build": a shared v4 view whose order is above
 * `MIXED_AUTORUN_MAX_CASES` builds once on open with no button press needed — only *further*
 * edits (not possible here; the view is read-only) would need a press. Exercised through the
 * real `App` + `openHash` (the only real path a shared link's debounce/auto-build fires on).
 */
describe('App — a large shared mixed view builds once on open (task W8, R23)', () => {
  it('calls postMixedPallet for a shared v4 view above the threshold, without any button press', async () => {
    render(<App />)
    const inputs = newMixedPalletInputs('metric')
    const bigSkus: MixedSku[] = [{ ...inputs.skus[0]!, qty: 4001 }]
    const payload: SharePayloadV4 = { schema_version: 4, unit_system: 'metric', inputs: { ...inputs, skus: bigSkus }, view: { selected_build: null, visible_layers: 1 } }
    openHash(payload)
    expect(useMixedStore.getState().readOnly).toBe(true)

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(mixedApi.postMixedPallet).toHaveBeenCalledTimes(1))
  })
})

/**
 * R29.2 (controller finding from the W9 after2 build-button shot): Save/Share/PDF/PNG must
 * carry `disabled` in BOTH large-order states — not yet built for the current (large) order,
 * and edited again after a large-order build — exactly like the dimmed/`is-stale` results
 * area next to them. Exercised through the real `App -> TopBar -> MixedActions` composition
 * (same precedent as the debounce-window test above), not by reading `isCurrent` in isolation,
 * because the after2 shot showed the *results area* correctly dimmed while these buttons sat
 * at full contrast — the bug (if real) is specifically in what reaches the top bar.
 */
describe('App — Mixed mode Save/Share/PDF/PNG stay disabled for a large order not yet built or edited after build (task W9-F1, R29.2)', () => {
  it('disables Save/Share/PDF/PNG once a built small order is edited into a large, not-yet-built order', async () => {
    useAppStore.getState().setMode('mixed')
    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Share link' })).not.toBeDisabled())

    // Push the current (already-built) order over the large-order threshold — mirrors the
    // after2 scenario (pasting a big bulk order over an existing small-order build).
    const base = useMixedStore.getState().rows[0]!
    act(() => {
      useMixedStore.getState().setRows([{ ...base, qty: { raw: '4001', value: 4001 } }])
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByTestId('mixed-summary-large-order')).toBeInTheDocument())

    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Share link' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PDF' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PNG' })).toBeDisabled()
  })

  it('disables Save/Share/PDF/PNG again once a large order is edited after its own Build-pallets press', async () => {
    useAppStore.getState().setMode('mixed')
    render(<App />)
    const base = useMixedStore.getState().rows[0]!
    act(() => {
      useMixedStore.getState().setRows([{ ...base, qty: { raw: '4001', value: 4001 } }])
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByTestId('mixed-summary-large-order')).toBeInTheDocument())

    fireEvent.click(screen.getByRole('button', { name: 'Build pallets' }))
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Share link' })).not.toBeDisabled())

    act(() => {
      useMixedStore.getState().setRows([{ ...base, qty: { raw: '4002', value: 4002 } }])
    })

    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Share link' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PDF' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PNG' })).toBeDisabled()
  })
})

/**
 * R35/W-I2 end to end: a structurally valid result with zero builds (every SKU unplaceable)
 * must gate Share/PDF/PNG the same way the Pallet tool's `hasSelection` gate does — through
 * the real `App -> useMixedPallet -> TopBar -> MixedActions` composition, not a prop read in
 * isolation, since the bug the controller found was specifically about what reaches the top
 * bar. Save stays enabled: an order with only unplaceable SKUs is still a valid project.
 */
describe('App — Mixed mode Share/PDF/PNG are disabled for a zero-build result (task W11, R35/W-I2)', () => {
  it('disables Share link, PDF and PNG (but not Save) once the built result has no builds', async () => {
    const zeroBuildResult: MixedPalletResult = {
      ...MIXED_FIXTURE_RESULT,
      summary: { ...MIXED_FIXTURE_RESULT.summary, pallets: 0, builds: 0 },
      builds: [],
      unplaceable: [{ sku_id: 'X', qty: 4, reason: 'TOO_HEAVY', detail: 'exceeds the max gross weight' }],
    }
    vi.mocked(mixedApi.postMixedPallet).mockResolvedValue(zeroBuildResult)
    useAppStore.getState().setMode('mixed')
    render(<App />)

    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Save' })).not.toBeDisabled())

    expect(screen.getByRole('button', { name: 'Share link' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PDF' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PNG' })).toBeDisabled()
  })
})
