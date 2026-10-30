import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { CaseActions } from './CaseActions.tsx'
import { CandidateTable } from './CandidateTable.tsx'
import { useCaseStore } from '../../state/caseStore.ts'
import { useAppStore } from '../../state/store.ts'
import { useShippingStore } from '../../state/shippingStore.ts'
import { makeCandidateV3, makeCaseResultV3 } from '../../test/caseFactories.ts'
import * as api from '../../lib/api.ts'
import { ApiError } from '../../lib/api.ts'
import * as caseApi from '../../lib/caseApi.ts'
import * as casesApi from '../../lib/casesApi.ts'
import * as share from '../../lib/share.ts'
import { decodeShare } from '../../lib/share.ts'
import type { Project } from '../../lib/api.ts'

vi.mock('../../lib/api.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/api.ts')>()
  return { ...actual, createProject: vi.fn(), updateProject: vi.fn(), getProject: vi.fn(), listProjects: vi.fn() }
})

vi.mock('../../lib/caseApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/caseApi.ts')>()
  return { ...actual, caseReportPdf: vi.fn() }
})

vi.mock('../../lib/casesApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/casesApi.ts')>()
  return { ...actual, listCases: vi.fn() }
})

vi.mock('../../lib/share.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/share.ts')>()
  return { ...actual, shareTooLong: vi.fn(actual.shareTooLong) }
})

function fakeCaseProject(overrides?: Partial<Project>): Project {
  return {
    id: 'cp1',
    name: 'Untitled project',
    unit_system: 'imperial',
    inputs: useCaseStore.getState().inputs,
    selected_solution_key: null,
    version: 1,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

/** `CaseActions` can open `MyCasesDialog`, which needs a `QueryClientProvider`. */
function renderActions(props: { isCurrent?: boolean } = {}) {
  const client = new QueryClient()
  function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
  return render(<CaseActions {...props} />, { wrapper: Wrapper })
}

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  vi.mocked(api.createProject).mockReset()
  vi.mocked(api.updateProject).mockReset()
  vi.mocked(api.getProject).mockReset()
  vi.mocked(api.listProjects).mockReset().mockResolvedValue([])
  vi.mocked(caseApi.caseReportPdf).mockReset()
  vi.mocked(casesApi.listCases).mockReset().mockResolvedValue([])
  vi.mocked(share.shareTooLong).mockReset()
  Object.defineProperty(navigator, 'clipboard', { value: { writeText: vi.fn().mockResolvedValue(undefined) }, configurable: true })
})

afterEach(() => {
  cleanup()
  window.location.hash = ''
})

describe('CaseActions — Share (v2)', () => {
  it('encodes and copies a v2 payload that decodes back to the current case-store state', async () => {
    vi.mocked(share.shareTooLong).mockReturnValue(false)
    useCaseStore.getState().select('cand-1')
    useCaseStore.getState().setView('pallet')
    useCaseStore.getState().setPalletSolutionKey('sol-1')

    renderActions({ isCurrent: true })
    fireEvent.click(screen.getByRole('button', { name: 'Share link' }))

    await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalledTimes(1))
    const copiedUrl = vi.mocked(navigator.clipboard.writeText).mock.calls[0]![0] as string
    const hash = copiedUrl.slice(copiedUrl.indexOf('#'))
    const decoded = decodeShare(hash)
    expect(decoded.ok).toBe(true)
    if (decoded.ok && decoded.payload.schema_version === 2) {
      expect(decoded.payload.unit_system).toBe('imperial')
      expect(decoded.payload.candidate_key).toBe('cand-1')
      expect(decoded.payload.view).toBe('pallet')
      expect(decoded.payload.pallet_solution_key).toBe('sol-1')
      expect(decoded.payload.inputs).toEqual(useCaseStore.getState().inputs)
    }
    expect(screen.getByRole('status')).toHaveTextContent('Link copied')
  })

  it('shows "Link too long; save the project instead" with a Save button when the encoded fragment exceeds 8,000 characters', async () => {
    vi.mocked(share.shareTooLong).mockReturnValue(true)
    useCaseStore.getState().select('cand-1')
    vi.mocked(api.createProject).mockResolvedValue(fakeCaseProject({ id: 'new-1' }))

    renderActions({ isCurrent: true })
    fireEvent.click(screen.getByRole('button', { name: 'Share link' }))

    expect(await screen.findByText('Link too long; save the project instead')).toBeInTheDocument()
    expect(navigator.clipboard.writeText).not.toHaveBeenCalled()

    const alert = screen.getByRole('alert')
    fireEvent.click(within(alert).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(api.createProject).toHaveBeenCalledTimes(1))
  })

  it('is disabled when there is no selected candidate', () => {
    renderActions({ isCurrent: true })
    expect(screen.getByRole('button', { name: 'Share link' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PDF' })).toBeDisabled()
  })

  it('is disabled when isCurrent is false, even with a selection', () => {
    useCaseStore.getState().select('cand-1')
    renderActions({ isCurrent: false })
    expect(screen.getByRole('button', { name: 'Share link' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PDF' })).toBeDisabled()
  })
})

describe('CaseActions — PDF', () => {
  it('calls caseReportPdf with the candidate and pallet solution key and downloads the blob', async () => {
    const user = userEvent.setup()
    useCaseStore.getState().select('cand-1')
    useCaseStore.getState().setPalletSolutionKey('sol-1')
    vi.mocked(caseApi.caseReportPdf).mockResolvedValue(new Blob(['%PDF-'], { type: 'application/pdf' }))
    vi.stubGlobal('URL', { ...URL, createObjectURL: vi.fn(() => 'blob:fake'), revokeObjectURL: vi.fn() })
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    renderActions({ isCurrent: true })
    await user.click(screen.getByRole('button', { name: 'PDF' }))

    await waitFor(() => expect(caseApi.caseReportPdf).toHaveBeenCalledTimes(1))
    expect(caseApi.caseReportPdf).toHaveBeenCalledWith(
      expect.objectContaining({ candidate_key: 'cand-1', pallet_solution_key: 'sol-1', unit_system: 'imperial' }),
    )
    expect(clickSpy).toHaveBeenCalledTimes(1)
    clickSpy.mockRestore()
    vi.unstubAllGlobals()
  })
})

describe('CaseActions — Save / Open (existing projects flow)', () => {
  it('creates a project on first save', async () => {
    const user = userEvent.setup()
    vi.mocked(api.createProject).mockResolvedValue(fakeCaseProject({ id: 'new-1', version: 1 }))

    renderActions()
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(api.createProject).toHaveBeenCalledTimes(1))
    expect(api.createProject).toHaveBeenCalledWith(expect.objectContaining({ name: 'Untitled project', unit_system: 'imperial' }))
    await waitFor(() => expect(useCaseStore.getState().project).toEqual({ id: 'new-1', name: 'Untitled project', version: 1 }))
  })

  it('updates with version on subsequent saves, and shows a conflict banner on 409', async () => {
    const user = userEvent.setup()
    useCaseStore.getState().loadProject({
      id: 'cp1',
      name: 'Case project',
      version: 2,
      inputs: useCaseStore.getState().inputs,
      selected_solution_key: null,
    })
    vi.mocked(api.updateProject).mockRejectedValue(new ApiError(409, { error: 'version_conflict', current_version: 5 }, 'conflict'))

    renderActions()
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(api.updateProject).toHaveBeenCalledWith('cp1', expect.objectContaining({ version: 2 })))
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('This project was changed elsewhere (now version 5).'))
  })

  it('opening a v2 project (via Open) loads it into useCaseStore and stays in case mode', async () => {
    const user = userEvent.setup()
    vi.mocked(api.listProjects).mockResolvedValue([{ id: 'p1', name: 'Saved case project', updated_at: '2026-01-01T00:00:00Z' }])
    vi.mocked(api.getProject).mockResolvedValue(fakeCaseProject({ id: 'p1', name: 'Saved case project', version: 4 }))

    renderActions()
    await user.click(screen.getByRole('button', { name: 'Open' }))
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Saved case project' }))

    await waitFor(() => expect(useCaseStore.getState().project?.id).toBe('p1'))
    expect(useAppStore.getState().mode).toBe('case')
  })

  it('opening a v1 project (via Open) switches back to pallet mode', async () => {
    const user = userEvent.setup()
    const v1Project: Project = {
      id: 'pallet-1',
      name: 'Pallet project',
      unit_system: 'imperial',
      inputs: useAppStore.getState().inputs,
      selected_solution_key: null,
      version: 1,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    }
    vi.mocked(api.listProjects).mockResolvedValue([{ id: 'pallet-1', name: 'Pallet project', updated_at: '2026-01-01T00:00:00Z' }])
    vi.mocked(api.getProject).mockResolvedValue(v1Project)

    renderActions()
    await user.click(screen.getByRole('button', { name: 'Open' }))
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Pallet project' }))

    await waitFor(() => expect(useAppStore.getState().mode).toBe('pallet'))
    expect(useAppStore.getState().project?.id).toBe('pallet-1')
  })
})

describe('CaseActions — New', () => {
  it('resets the case store to a fresh design and clears the hash', () => {
    window.history.replaceState(null, '', '/#s=something')
    useCaseStore.getState().setProjectName('Changed')
    renderActions()
    fireEvent.click(screen.getByRole('button', { name: 'New' }))

    expect(useCaseStore.getState().projectName).toBe('Untitled project')
    expect(window.location.hash).toBe('')
  })
})

describe('CaseActions — My cases', () => {
  it('opens MyCasesDialog and restores focus on close', async () => {
    const user = userEvent.setup()
    renderActions()
    const myCasesButton = screen.getByRole('button', { name: 'My cases' })
    await user.click(myCasesButton)

    const dialog = await screen.findByRole('dialog', { name: 'My cases' })
    expect(dialog).toBeInTheDocument()

    fireEvent.keyDown(document, { key: 'Escape' })
    await act(async () => {
      await Promise.resolve()
    })
    expect(screen.queryByRole('dialog', { name: 'My cases' })).not.toBeInTheDocument()
    expect(document.activeElement).toBe(myCasesButton)
  })
})

describe('CaseActions — Unit toggle (V1 fix round 2, controller finding 2: case mode had no unit toggle)', () => {
  it('renders the same segmented control as pallet mode, reflecting the global store', () => {
    renderActions()
    expect(screen.getByRole('button', { name: 'Imperial' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Metric' })).toHaveAttribute('aria-pressed', 'false')
  })

  it('toggling it updates useAppStore.unitSystem and the case designer\'s own displayed units follow (CandidateTable)', async () => {
    const user = userEvent.setup()
    const candidate = makeCandidateV3()
    const client = new QueryClient()
    function Wrapper({ children }: { children: ReactNode }) {
      return <QueryClientProvider client={client}>{children}</QueryClientProvider>
    }
    render(
      <>
        <CaseActions />
        <CandidateTable result={makeCaseResultV3([candidate])} />
      </>,
      { wrapper: Wrapper },
    )

    const row = screen.getByTestId(`candidate-row-${candidate.candidate_key}`)
    expect(row).toHaveTextContent('in') // imperial outside-size suffix, default store state

    await user.click(screen.getByRole('button', { name: 'Metric' }))

    expect(useAppStore.getState().unitSystem).toBe('metric')
    expect(screen.getByRole('button', { name: 'Metric' })).toHaveAttribute('aria-pressed', 'true')
    expect(row).toHaveTextContent('mm') // same row, same mount — no remount needed to pick up the new units
  })
})

describe('CaseActions — Carriers button (Phase 6 task 12, spec §1.1)', () => {
  it('opens the Carriers dialog via the shipping store', async () => {
    const user = userEvent.setup()
    useShippingStore.setState(useShippingStore.getInitialState(), true)
    renderActions()

    await user.click(screen.getByRole('button', { name: 'Carriers' }))

    expect(useShippingStore.getState().carriersOpen).toBe(true)
  })
})
