import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import App from '../App.tsx'
import { useAppStore } from '../state/store.ts'
import { useCaseStore } from '../state/caseStore.ts'
import { encodeShare } from '../lib/share.ts'
import { makeCaseDesignResultV3, makeResult, makeSolution } from '../test/factories.ts'
import { makeCandidateV3 } from '../test/caseFactories.ts'
import { newCaseDesignInputs } from '../lib/caseDefaults.ts'
import * as api from '../lib/api.ts'
import * as caseApi from '../lib/caseApi.ts'

vi.mock('../lib/api.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/api.ts')>()
  return { ...actual, solveRequest: vi.fn(), createProject: vi.fn() }
})

vi.mock('../lib/caseApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/caseApi.ts')>()
  return { ...actual, designCases: vi.fn() }
})

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  vi.mocked(api.solveRequest).mockReset()
  vi.mocked(api.createProject).mockReset()
  vi.mocked(caseApi.designCases).mockReset()
  vi.useFakeTimers()
})

afterEach(() => {
  cleanup()
  window.location.hash = ''
  vi.useRealTimers()
})

describe('Share link fallbacks (§8)', () => {
  it('a malformed hash shows a banner and falls back to a fresh project', async () => {
    vi.mocked(api.solveRequest).mockResolvedValue(makeResult())
    window.location.hash = '#s=not-a-valid-payload'

    render(<App />)

    expect(screen.getByRole('alert')).toHaveTextContent("This share link couldn't be read, so a new project was opened.")
    const s = useAppStore.getState()
    expect(s.readOnly).toBe(false)
    expect(s.shared).toBeNull()
    expect(s.projectName).toBe('Untitled project')
  })

  it('re-shows the banner for a second malformed link after New clears the first (round-2 regression)', async () => {
    // Round-1 fix mirrored App's shareDecodeError boolean into TopBar local state; a
    // second distinct malformed link set the same `true` value again, so React bailed
    // out of the no-op setState and the fresh error never rendered. App must now drive
    // this off a value that changes on every distinct error (a seq), not a boolean.
    vi.mocked(api.solveRequest).mockResolvedValue(makeResult())
    window.location.hash = '#s=bad-link-one'

    render(<App />)
    expect(screen.getByRole('alert')).toHaveTextContent("This share link couldn't be read, so a new project was opened.")

    fireEvent.click(screen.getByRole('button', { name: 'New' }))
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()

    window.location.hash = '#s=bad-link-two'
    fireEvent(window, new Event('hashchange'))

    expect(screen.getByRole('alert')).toHaveTextContent("This share link couldn't be read, so a new project was opened.")
  })

  it('a valid hash enters read-only shared mode', () => {
    const inputs = useAppStore.getState().inputs
    window.location.hash = encodeShare({
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs,
      sel: 'H|column|column',
    })

    render(<App />)

    const s = useAppStore.getState()
    expect(s.readOnly).toBe(true)
    expect(s.selectedKey).toBe('H|column|column')
    expect(screen.getByText('Shared view — Duplicate to edit')).toBeInTheDocument()
  })

  it('notices a solver_version mismatch once the first result arrives', async () => {
    const solution = makeSolution({ solution_key: 'H|column|column' })
    vi.mocked(api.solveRequest).mockResolvedValue(makeResult([solution]))
    const inputs = useAppStore.getState().inputs
    window.location.hash = encodeShare({
      schema_version: 1,
      solver_version: '0.0.9',
      unit_system: 'imperial',
      inputs,
      sel: 'H|column|column',
    })

    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() =>
      expect(screen.getByText('This link was made with solver v0.0.9; results may differ slightly.')).toBeInTheDocument(),
    )
    // the requested sel is still honoured — this is purely a version notice.
    expect(useAppStore.getState().selectedKey).toBe('H|column|column')
  })

  it('selects the top solution and notices when the requested sel is no longer available', async () => {
    const top = makeSolution({ solution_key: 'top-key' })
    const other = makeSolution({ solution_key: 'other-key' })
    vi.mocked(api.solveRequest).mockResolvedValue(makeResult([top, other]))
    const inputs = useAppStore.getState().inputs
    window.location.hash = encodeShare({
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs,
      sel: 'gone-key',
    })

    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() =>
      expect(
        screen.getByText('The shared arrangement is no longer available, so the best arrangement is shown.'),
      ).toBeInTheDocument(),
    )
    expect(useAppStore.getState().selectedKey).toBe('top-key')
  })
})

describe('Duplicate (§8)', () => {
  it('posts the shared inputs as a new project, exits read-only and clears the hash', async () => {
    vi.useRealTimers()
    const user = userEvent.setup()
    const solution = makeSolution({ solution_key: 'H|column|column' })
    vi.mocked(api.solveRequest).mockResolvedValue(makeResult([solution]))
    const inputs = useAppStore.getState().inputs
    window.location.hash = encodeShare({
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs,
      sel: 'H|column|column',
    })
    const created: api.Project = {
      id: 'dup-1',
      name: 'Copy of shared view',
      unit_system: 'imperial',
      inputs,
      selected_solution_key: 'H|column|column',
      version: 1,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    }
    vi.mocked(api.createProject).mockResolvedValue(created)

    render(<App />)
    await user.click(screen.getByRole('button', { name: 'Duplicate' }))

    await waitFor(() =>
      expect(api.createProject).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'Copy of shared view', unit_system: 'imperial', inputs }),
      ),
    )
    await waitFor(() => expect(useAppStore.getState().readOnly).toBe(false))
    expect(useAppStore.getState().shared).toBeNull()
    expect(useAppStore.getState().project?.id).toBe('dup-1')
    expect(window.location.hash).toBe('')
  })
})

describe('enterShared mid-session — isCurrent gating (regression: isCurrent true during debounce reopens Critical #1)', () => {
  it('shows no notice while the shown result is placeholder data, and notices only once the real result (without the requested sel) arrives', async () => {
    const onscreen = makeSolution({ solution_key: 'onscreen-key' })
    vi.mocked(api.solveRequest).mockResolvedValueOnce(makeResult([onscreen]))

    render(<App />)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300)
    })
    await vi.waitFor(() => expect(useAppStore.getState().selectedKey).toBe('onscreen-key'))

    const afterShare = makeSolution({ solution_key: 'top-after-share' })
    vi.mocked(api.solveRequest).mockResolvedValueOnce(makeResult([afterShare]))

    const inputs = useAppStore.getState().inputs
    window.location.hash = encodeShare({
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs: { ...inputs, case: { ...inputs.case, weight_kg: inputs.case.weight_kg + 5 } },
      sel: 'gone-key',
    })
    act(() => {
      fireEvent(window, new Event('hashchange'))
    })

    // enterShared sets selectedKey='gone-key' directly; the stale on-screen result
    // ('onscreen-key') is still shown via keepPreviousData for the full debounce
    // window. The shared-mode notice effect must not evaluate "sel missing" against
    // that stale result (isCurrent=false): no notice yet, and no overwrite of the
    // requested selection.
    expect(useAppStore.getState().selectedKey).toBe('gone-key')
    expect(
      screen.queryByText('The shared arrangement is no longer available, so the best arrangement is shown.'),
    ).not.toBeInTheDocument()

    await act(async () => {
      await vi.advanceTimersByTimeAsync(150)
    })
    expect(useAppStore.getState().selectedKey).toBe('gone-key')
    expect(
      screen.queryByText('The shared arrangement is no longer available, so the best arrangement is shown.'),
    ).not.toBeInTheDocument()

    await act(async () => {
      await vi.advanceTimersByTimeAsync(150)
    })
    await vi.waitFor(() => expect(api.solveRequest).toHaveBeenCalledTimes(2))
    await vi.waitFor(() =>
      expect(
        screen.getByText('The shared arrangement is no longer available, so the best arrangement is shown.'),
      ).toBeInTheDocument(),
    )
    expect(useAppStore.getState().selectedKey).toBe('top-after-share')
  })
})

/**
 * Share link — v2 (case design) payload (task W7, controller addition §2): App load must
 * recognize a v2 share hash, switch to Case mode and call `caseStore.loadFromShare` — the
 * W2 review's ⚠️ ("App.tsx enterShared ignores v2 → a v2 hash was a silent no-op") was that
 * App only ever called `useAppStore.enterShared`, which defensively no-ops for v2.
 */
describe('Share link — v2 (§8)', () => {
  it('a v2 hash switches to Case mode and loads useCaseStore from the payload', () => {
    const inputs = newCaseDesignInputs('metric')
    window.location.hash = encodeShare({
      schema_version: 2,
      unit_system: 'metric',
      inputs,
      candidate_key: 'cand-1',
      view: 'case',
      pallet_solution_key: null,
    })

    render(<App />)

    expect(useAppStore.getState().mode).toBe('case')
    const s = useCaseStore.getState()
    // W2: `loadFromShare` now upgrades a v2 payload to v3 (`schema_version: 3, inner: null`)
    // instead of storing the v2 inputs verbatim — the Case Designer only ever holds v3 inputs.
    expect(s.inputs).toEqual({ ...inputs, schema_version: 3, inner: null })
    expect(s.selectedKey).toBe('cand-1')
    expect(s.view).toBe('case')
  })

  /**
   * Fix round 1, gap #3 (task brief point 3; spec §8's v2 payload includes `unit_system`):
   * opening a v2 share link must apply the payload's display units, exactly as v1's
   * `enterShared` already does (share-flow.test.tsx's "a valid hash enters read-only
   * shared mode" relies on the same mechanism for v1). `unitSystem` lives on
   * `useAppStore` for both modes — a freshly opened v2 link must not silently stay at
   * this tab's own default (imperial) regardless of the originating tab's units.
   */
  it('a v2 hash applies the payload\'s unit_system to useAppStore, same as a v1 share link', () => {
    expect(useAppStore.getState().unitSystem).toBe('imperial') // this tab's own default
    const inputs = newCaseDesignInputs('metric')
    window.location.hash = encodeShare({
      schema_version: 2,
      unit_system: 'metric',
      inputs,
      candidate_key: null,
      view: 'case',
      pallet_solution_key: null,
    })

    render(<App />)

    expect(useAppStore.getState().mode).toBe('case')
    expect(useAppStore.getState().unitSystem).toBe('metric')
  })

  it('a v1 hash while already in Case mode switches back to Pallet mode (enterShared)', () => {
    useAppStore.getState().setMode('case')
    const inputs = useAppStore.getState().inputs
    window.location.hash = encodeShare({
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs,
      sel: null,
    })

    render(<App />)

    expect(useAppStore.getState().mode).toBe('pallet')
    expect(useAppStore.getState().readOnly).toBe(true)
  })

  it(
    'a share load with view "pallet" and a pallet_solution_key re-runs /api/case-design, ' +
      'selects the candidate, then re-runs /api/solve and selects that pallet solution',
    async () => {
      const candidate = makeCandidateV3({ candidate_key: 'cand-1' })
      vi.mocked(caseApi.designCases).mockResolvedValue(makeCaseDesignResultV3({ candidates: [candidate] }))
      const solution = makeSolution({ solution_key: 'sol-1' })
      vi.mocked(api.solveRequest).mockResolvedValue(makeResult([solution]))

      const inputs = newCaseDesignInputs('imperial')
      window.location.hash = encodeShare({
        schema_version: 2,
        unit_system: 'imperial',
        inputs,
        candidate_key: 'cand-1',
        view: 'pallet',
        pallet_solution_key: 'sol-1',
      })

      render(<App />)

      expect(useAppStore.getState().mode).toBe('case')
      expect(useCaseStore.getState().selectedKey).toBe('cand-1')
      expect(useCaseStore.getState().view).toBe('pallet')

      await act(async () => {
        await vi.advanceTimersByTimeAsync(300)
      })
      await vi.waitFor(() => expect(caseApi.designCases).toHaveBeenCalledTimes(1))

      await vi.waitFor(() => expect(api.solveRequest).toHaveBeenCalledTimes(1))
      await act(async () => {
        await Promise.resolve()
      })

      await vi.waitFor(() => expect(useCaseStore.getState().palletSolutionKey).toBe('sol-1'))
    },
  )
})
