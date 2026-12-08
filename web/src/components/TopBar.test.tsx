import { useState } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { TopBar } from './TopBar.tsx'
import { useAppStore } from '../state/store.ts'
import { useMixedStore } from '../state/mixedStore.ts'
import { useShippingStore } from '../state/shippingStore.ts'
import { makeResult, makeSolution } from '../test/factories.ts'
import * as api from '../lib/api.ts'
import { ApiError } from '../lib/api.ts'
import { decodeShare } from '../lib/share.ts'
import * as mixedApi from '../lib/mixedApi.ts'

vi.mock('../lib/mixedApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/mixedApi.ts')>()
  return { ...actual, postMixedReport: vi.fn() }
})

vi.mock('../lib/api.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/api.ts')>()
  return {
    ...actual,
    createProject: vi.fn(),
    updateProject: vi.fn(),
    getProject: vi.fn(),
    listProjects: vi.fn(),
    downloadReport: vi.fn(),
  }
})

vi.mock('./Viewer3D.tsx', () => ({
  captureCanvasPng: vi.fn(() => 'data:image/png;base64,AAAA'),
}))

function fakeProject(overrides?: Partial<api.Project>): api.Project {
  return {
    id: 'p1',
    name: 'Untitled project',
    unit_system: 'imperial',
    inputs: useAppStore.getState().inputs,
    selected_solution_key: null,
    version: 1,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useMixedStore.setState(useMixedStore.getInitialState(), true)
  useShippingStore.setState(useShippingStore.getInitialState(), true)
  vi.mocked(api.createProject).mockReset()
  vi.mocked(api.updateProject).mockReset()
  vi.mocked(api.getProject).mockReset()
  vi.mocked(api.listProjects).mockReset()
  vi.mocked(api.downloadReport).mockReset()
  vi.mocked(mixedApi.postMixedReport).mockReset()
  Object.defineProperty(navigator, 'clipboard', {
    value: { writeText: vi.fn().mockResolvedValue(undefined) },
    configurable: true,
  })
})

afterEach(() => {
  cleanup()
})

describe('Save — create then update then 409 conflict', () => {
  it('creates a project on first save (no project yet)', async () => {
    const user = userEvent.setup()
    const created = fakeProject({ id: 'new-1', version: 1 })
    vi.mocked(api.createProject).mockResolvedValue(created)

    render(<TopBar result={makeResult()} />)
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(api.createProject).toHaveBeenCalledTimes(1))
    expect(api.createProject).toHaveBeenCalledWith(
      expect.objectContaining({ name: 'Untitled project', unit_system: 'imperial' }),
    )
    await waitFor(() => expect(useAppStore.getState().project).toEqual({ id: 'new-1', name: 'Untitled project', version: 1 }))
    expect(screen.getByRole('status')).toHaveTextContent('Saved')
  })

  it('updates an existing project with its version on subsequent saves', async () => {
    const user = userEvent.setup()
    const project = fakeProject({ id: 'p1', version: 2 })
    useAppStore.getState().loadProject(project)
    const updated = fakeProject({ id: 'p1', version: 3 })
    vi.mocked(api.updateProject).mockResolvedValue(updated)

    render(<TopBar result={makeResult()} />)
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(api.updateProject).toHaveBeenCalledTimes(1))
    expect(api.updateProject).toHaveBeenCalledWith('p1', expect.objectContaining({ version: 2 }))
    await waitFor(() => expect(useAppStore.getState().project?.version).toBe(3))
  })

  it('shows a conflict banner with Reload/Save as copy on a 409', async () => {
    const user = userEvent.setup()
    const project = fakeProject({ id: 'p1', version: 2 })
    useAppStore.getState().loadProject(project)
    vi.mocked(api.updateProject).mockRejectedValue(new ApiError(409, { error: 'version_conflict', current_version: 5 }, 'conflict'))

    render(<TopBar result={makeResult()} />)
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('This project was changed elsewhere (now version 5).'))
    expect(screen.getByRole('button', { name: 'Reload' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Save as copy' })).toBeInTheDocument()
  })

  it('Reload refetches the project via getProject', async () => {
    const user = userEvent.setup()
    const project = fakeProject({ id: 'p1', version: 2 })
    useAppStore.getState().loadProject(project)
    vi.mocked(api.updateProject).mockRejectedValue(new ApiError(409, { error: 'version_conflict', current_version: 5 }, 'conflict'))
    const reloaded = fakeProject({ id: 'p1', version: 5, name: 'Reloaded' })
    vi.mocked(api.getProject).mockResolvedValue(reloaded)

    render(<TopBar result={makeResult()} />)
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => screen.getByRole('button', { name: 'Reload' }))
    await user.click(screen.getByRole('button', { name: 'Reload' }))

    await waitFor(() => expect(api.getProject).toHaveBeenCalledWith('p1'))
    await waitFor(() => expect(useAppStore.getState().project?.version).toBe(5))
  })

  it('Save as copy creates a new project named "<name> (copy)"', async () => {
    const user = userEvent.setup()
    const project = fakeProject({ id: 'p1', version: 2, name: 'My project' })
    useAppStore.getState().loadProject(project)
    useAppStore.getState().setProjectName('My project')
    vi.mocked(api.updateProject).mockRejectedValue(new ApiError(409, { error: 'version_conflict', current_version: 5 }, 'conflict'))
    const copy = fakeProject({ id: 'p2', version: 1, name: 'My project (copy)' })
    vi.mocked(api.createProject).mockResolvedValue(copy)

    render(<TopBar result={makeResult()} />)
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => screen.getByRole('button', { name: 'Save as copy' }))
    await user.click(screen.getByRole('button', { name: 'Save as copy' }))

    await waitFor(() => expect(api.createProject).toHaveBeenCalledWith(expect.objectContaining({ name: 'My project (copy)' })))
    await waitFor(() => expect(useAppStore.getState().project?.id).toBe('p2'))
  })

  it('disables Save in read-only (shared) mode', () => {
    useAppStore.getState().enterShared({
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs: useAppStore.getState().inputs,
      sel: null,
    })
    render(<TopBar result={makeResult()} />)
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()
  })

  it('Reload: shows an alert and keeps the conflict banner up on failure', async () => {
    const user = userEvent.setup()
    const project = fakeProject({ id: 'p1', version: 2 })
    useAppStore.getState().loadProject(project)
    vi.mocked(api.updateProject).mockRejectedValue(new ApiError(409, { error: 'version_conflict', current_version: 5 }, 'conflict'))
    vi.mocked(api.getProject).mockRejectedValue(new Error('timeout'))

    render(<TopBar result={makeResult()} />)
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => screen.getByRole('button', { name: 'Reload' }))
    await user.click(screen.getByRole('button', { name: 'Reload' }))

    await waitFor(() => {
      const alerts = screen.getAllByRole('alert')
      expect(alerts.some((a) => a.textContent?.includes("Couldn't reload project. (timeout)"))).toBe(true)
    })
    expect(screen.getByRole('button', { name: 'Reload' })).toBeInTheDocument()
    expect(useAppStore.getState().project?.version).toBe(2)
  })

  it('Save as copy: shows an alert and keeps the conflict banner up on failure', async () => {
    const user = userEvent.setup()
    const project = fakeProject({ id: 'p1', version: 2, name: 'My project' })
    useAppStore.getState().loadProject(project)
    useAppStore.getState().setProjectName('My project')
    vi.mocked(api.updateProject).mockRejectedValue(new ApiError(409, { error: 'version_conflict', current_version: 5 }, 'conflict'))

    render(<TopBar result={makeResult()} />)
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => screen.getByRole('button', { name: 'Save as copy' }))
    vi.mocked(api.createProject).mockRejectedValue(new Error('server error'))
    await user.click(screen.getByRole('button', { name: 'Save as copy' }))

    await waitFor(() => {
      const alerts = screen.getAllByRole('alert')
      expect(alerts.some((a) => a.textContent?.includes("Couldn't save a copy. (server error)"))).toBe(true)
    })
    expect(screen.getByRole('button', { name: 'Save as copy' })).toBeInTheDocument()
    expect(useAppStore.getState().project?.id).toBe('p1')
  })
})

describe('Open', () => {
  it('lists projects newest first and loads the clicked one', async () => {
    const user = userEvent.setup()
    vi.mocked(api.listProjects).mockResolvedValue([
      { id: 'old', name: 'Old project', updated_at: '2026-01-01T00:00:00Z' },
      { id: 'new', name: 'New project', updated_at: '2026-02-01T00:00:00Z' },
    ])
    const opened = fakeProject({ id: 'new', name: 'New project', version: 4 })
    vi.mocked(api.getProject).mockResolvedValue(opened)

    render(<TopBar result={undefined} />)
    await user.click(screen.getByRole('button', { name: 'Open' }))

    const dialog = await screen.findByRole('dialog')
    await waitFor(() => expect(within(dialog).getAllByRole('button')).toHaveLength(3)) // close + 2 projects
    const buttons = within(dialog).getAllByRole('button', { name: /project$/ })
    expect(buttons.map((b) => b.textContent)).toEqual(['New project', 'Old project'])

    await user.click(screen.getByRole('button', { name: 'New project' }))
    await waitFor(() => expect(api.getProject).toHaveBeenCalledWith('new'))
    await waitFor(() => expect(useAppStore.getState().project?.id).toBe('new'))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('closes on Escape', async () => {
    vi.mocked(api.listProjects).mockResolvedValue([])
    render(<TopBar result={undefined} />)
    fireEvent.click(screen.getByRole('button', { name: 'Open' }))
    await screen.findByRole('dialog')
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('shows an alert and leaves the project unchanged if opening fails', async () => {
    const user = userEvent.setup()
    vi.mocked(api.listProjects).mockResolvedValue([{ id: 'p1', name: 'Project one', updated_at: '2026-01-01T00:00:00Z' }])
    vi.mocked(api.getProject).mockRejectedValue(new Error('network down'))

    render(<TopBar result={undefined} />)
    await user.click(screen.getByRole('button', { name: 'Open' }))
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Project one' }))

    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent("Couldn't open project. (network down)"))
    expect(useAppStore.getState().project).toBeNull()
  })
})

describe('Open — focus restoration', () => {
  it('returns focus to the Open button after Escape', async () => {
    vi.mocked(api.listProjects).mockResolvedValue([])
    render(<TopBar result={undefined} />)
    const openButton = screen.getByRole('button', { name: 'Open' })
    fireEvent.click(openButton)
    await screen.findByRole('dialog')

    fireEvent.keyDown(document, { key: 'Escape' })

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(document.activeElement).toBe(openButton)
  })

  it('returns focus to the Open button after clicking ×', async () => {
    const user = userEvent.setup()
    vi.mocked(api.listProjects).mockResolvedValue([])
    render(<TopBar result={undefined} />)
    const openButton = screen.getByRole('button', { name: 'Open' })
    await user.click(openButton)
    await screen.findByRole('dialog')

    await user.click(screen.getByRole('button', { name: 'Close' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(document.activeElement).toBe(openButton)
  })

  it('returns focus to the Open button after selecting a project', async () => {
    const user = userEvent.setup()
    vi.mocked(api.listProjects).mockResolvedValue([{ id: 'p1', name: 'Project one', updated_at: '2026-01-01T00:00:00Z' }])
    vi.mocked(api.getProject).mockResolvedValue(fakeProject({ id: 'p1', name: 'Project one' }))

    render(<TopBar result={undefined} />)
    const openButton = screen.getByRole('button', { name: 'Open' })
    await user.click(openButton)
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Project one' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(document.activeElement).toBe(openButton)
  })
})

describe('Open — focus trap (regression: Tab/Shift+Tab could leave the dialog, Important #5)', () => {
  it('Tab from the last focusable element wraps to the first', async () => {
    vi.mocked(api.listProjects).mockResolvedValue([{ id: 'p1', name: 'Project one', updated_at: '2026-01-01T00:00:00Z' }])
    render(<TopBar result={undefined} />)
    fireEvent.click(screen.getByRole('button', { name: 'Open' }))
    const dialog = await screen.findByRole('dialog')
    const closeButton = within(dialog).getByRole('button', { name: 'Close' })
    const projectButton = await within(dialog).findByRole('button', { name: 'Project one' })

    projectButton.focus()
    expect(document.activeElement).toBe(projectButton)
    fireEvent.keyDown(document, { key: 'Tab' })

    expect(document.activeElement).toBe(closeButton)
  })

  it('Shift+Tab from the first focusable element wraps to the last', async () => {
    vi.mocked(api.listProjects).mockResolvedValue([{ id: 'p1', name: 'Project one', updated_at: '2026-01-01T00:00:00Z' }])
    render(<TopBar result={undefined} />)
    fireEvent.click(screen.getByRole('button', { name: 'Open' }))
    const dialog = await screen.findByRole('dialog')
    const closeButton = within(dialog).getByRole('button', { name: 'Close' })
    const projectButton = await within(dialog).findByRole('button', { name: 'Project one' })

    closeButton.focus()
    expect(document.activeElement).toBe(closeButton)
    fireEvent.keyDown(document, { key: 'Tab', shiftKey: true })

    expect(document.activeElement).toBe(projectButton)
  })

  it('Escape still closes the dialog and restores focus (existing behaviour unaffected)', async () => {
    vi.mocked(api.listProjects).mockResolvedValue([])
    render(<TopBar result={undefined} />)
    const openButton = screen.getByRole('button', { name: 'Open' })
    fireEvent.click(openButton)
    await screen.findByRole('dialog')

    fireEvent.keyDown(document, { key: 'Escape' })

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(document.activeElement).toBe(openButton)
  })
})

describe('Share link', () => {
  it('copies a URL whose hash decodes back to the current state', async () => {
    // fireEvent, not userEvent: userEvent.setup() installs its own clipboard
    // polyfill on click, clobbering the vi.fn() stub set up in beforeEach.
    useAppStore.getState().select('H|column|column')
    const result = makeResult([makeSolution()])

    render(<TopBar result={result} />)
    fireEvent.click(screen.getByRole('button', { name: 'Share link' }))

    await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalledTimes(1))
    const copiedUrl = vi.mocked(navigator.clipboard.writeText).mock.calls[0]![0] as string
    const hash = copiedUrl.slice(copiedUrl.indexOf('#'))
    const decoded = decodeShare(hash)
    expect(decoded.ok).toBe(true)
    if (decoded.ok && decoded.payload.schema_version === 1) {
      expect(decoded.payload.solver_version).toBe(result.solver_version)
      expect(decoded.payload.unit_system).toBe(useAppStore.getState().unitSystem)
      expect(decoded.payload.inputs).toEqual(useAppStore.getState().inputs)
      expect(decoded.payload.sel).toBe('H|column|column')
    }
    expect(screen.getByRole('status')).toHaveTextContent('Link copied')
  })

  it('is disabled with no selected solution', () => {
    render(<TopBar result={makeResult()} />)
    expect(screen.getByRole('button', { name: 'Share link' })).toBeDisabled()
  })
})

describe('PDF export', () => {
  it('calls downloadReport with the selected solution key', async () => {
    const user = userEvent.setup()
    useAppStore.getState().select('H|column|column')
    vi.mocked(api.downloadReport).mockResolvedValue(new Blob(['%PDF-'], { type: 'application/pdf' }))
    vi.stubGlobal('URL', { ...URL, createObjectURL: vi.fn(() => 'blob:fake'), revokeObjectURL: vi.fn() })
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    render(<TopBar result={makeResult()} />)
    await user.click(screen.getByRole('button', { name: 'PDF' }))

    await waitFor(() => expect(api.downloadReport).toHaveBeenCalledTimes(1))
    expect(api.downloadReport).toHaveBeenCalledWith(expect.objectContaining({ solution_key: 'H|column|column' }))
    expect(clickSpy).toHaveBeenCalledTimes(1)
    clickSpy.mockRestore()
    vi.unstubAllGlobals()
  })

  it('is disabled with no selected solution', () => {
    render(<TopBar result={makeResult()} />)
    expect(screen.getByRole('button', { name: 'PDF' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PNG' })).toBeDisabled()
  })
})

describe('PNG export', () => {
  it('downloads the captured canvas data URL as pallet.png', async () => {
    const user = userEvent.setup()
    useAppStore.getState().select('H|column|column')
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    render(<TopBar result={makeResult()} />)
    await user.click(screen.getByRole('button', { name: 'PNG' }))

    expect(clickSpy).toHaveBeenCalledTimes(1)
    clickSpy.mockRestore()
  })
})

describe('Carriers button — Pallet mode (Phase 6 task 12, spec §1.1)', () => {
  it('opens the Carriers dialog via the shipping store', async () => {
    const user = userEvent.setup()
    render(<TopBar result={makeResult()} />)
    await user.click(screen.getByRole('button', { name: 'Carriers' }))
    expect(useShippingStore.getState().carriersOpen).toBe(true)
  })
})

describe('Unit toggle', () => {
  it('is a segmented control with aria-pressed reflecting the store', async () => {
    const user = userEvent.setup()
    render(<TopBar result={undefined} />)
    expect(screen.getByRole('button', { name: 'Imperial' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Metric' })).toHaveAttribute('aria-pressed', 'false')

    await user.click(screen.getByRole('button', { name: 'Metric' }))
    expect(useAppStore.getState().unitSystem).toBe('metric')
    expect(screen.getByRole('button', { name: 'Metric' })).toHaveAttribute('aria-pressed', 'true')
  })
})

describe('New', () => {
  it('resets to a fresh project and clears the hash', () => {
    window.history.replaceState(null, '', '/#s=something')
    useAppStore.getState().setProjectName('Changed')
    render(<TopBar result={undefined} />)
    fireEvent.click(screen.getByRole('button', { name: 'New' }))
    expect(useAppStore.getState().projectName).toBe('Untitled project')
    expect(window.location.hash).toBe('')
  })

  it('clears a malformed-share banner via onDismissShareError (App-owned state)', () => {
    // TopBar no longer mirrors shareDecodeError into local state — it's a controlled
    // prop. New calls onDismissShareError(); this wrapper simulates the parent (App)
    // clearing its own state and passing the updated prop back down.
    function Wrapper() {
      const [shareDecodeError, setShareDecodeError] = useState<{ message: string; seq: number } | null>({
        message: "This share link couldn't be read, so a new project was opened.",
        seq: 1,
      })
      return (
        <TopBar
          result={undefined}
          shareDecodeError={shareDecodeError}
          onDismissShareError={() => setShareDecodeError(null)}
        />
      )
    }
    render(<Wrapper />)
    expect(screen.getByRole('alert')).toHaveTextContent("This share link couldn't be read")

    fireEvent.click(screen.getByRole('button', { name: 'New' }))

    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('shows the banner again for a new seq even though the message is unchanged', () => {
    // Regression for the round-1 defect: a boolean mirror bails out of a same-value
    // setState on a repeat error. The seq-bearing object must always re-render.
    const { rerender } = render(
      <TopBar result={undefined} shareDecodeError={{ message: "This share link couldn't be read, so a new project was opened.", seq: 1 }} />,
    )
    expect(screen.getByRole('alert')).toHaveTextContent("This share link couldn't be read")

    rerender(<TopBar result={undefined} shareDecodeError={null} />)
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()

    rerender(
      <TopBar result={undefined} shareDecodeError={{ message: "This share link couldn't be read, so a new project was opened.", seq: 2 }} />,
    )
    expect(screen.getByRole('alert')).toHaveTextContent("This share link couldn't be read")
  })
})

describe('Duplicate', () => {
  function enterSharedState() {
    useAppStore.getState().enterShared({
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs: useAppStore.getState().inputs,
      sel: null,
    })
  }

  afterEach(() => {
    window.location.hash = ''
  })

  it('clears a malformed-share banner on success', async () => {
    const user = userEvent.setup()
    enterSharedState()
    vi.mocked(api.createProject).mockResolvedValue(fakeProject({ id: 'dup-1', name: 'Copy of shared view' }))

    function Wrapper() {
      const [shareDecodeError, setShareDecodeError] = useState<{ message: string; seq: number } | null>({
        message: "This share link couldn't be read, so a new project was opened.",
        seq: 1,
      })
      return (
        <TopBar
          result={makeResult()}
          shareDecodeError={shareDecodeError}
          onDismissShareError={() => setShareDecodeError(null)}
        />
      )
    }
    render(<Wrapper />)
    expect(screen.getByRole('alert')).toHaveTextContent("This share link couldn't be read")

    await user.click(screen.getByRole('button', { name: 'Duplicate' }))

    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
  })

  it('shows an alert and stays shared/read-only on failure', async () => {
    const user = userEvent.setup()
    enterSharedState()
    window.history.replaceState(null, '', '/#s=something')
    vi.mocked(api.createProject).mockRejectedValue(new Error('server error'))

    render(<TopBar result={makeResult()} />)
    await user.click(screen.getByRole('button', { name: 'Duplicate' }))

    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent("Couldn't duplicate the shared view. (server error)"))
    expect(useAppStore.getState().readOnly).toBe(true)
    expect(useAppStore.getState().shared).not.toBeNull()
    expect(window.location.hash).toBe('#s=something')
  })
})

describe('Shared mode notices — isCurrent gating (regression: stale placeholder data, Critical #1)', () => {
  function enterSharedWithSel(sel: string) {
    useAppStore.getState().enterShared({
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs: useAppStore.getState().inputs,
      sel,
    })
  }

  afterEach(() => {
    window.location.hash = ''
  })

  it('does not evaluate notices while the shown result is placeholder data, and keeps the requested selection', () => {
    enterSharedWithSel('X')
    // The shown result is a stale (keepPreviousData) response that doesn't include 'X' —
    // isCurrent=false means this must not be evaluated as "sel missing" yet.
    const stale = makeSolution({ solution_key: 'stale-other' })
    render(<TopBar result={makeResult([stale])} isCurrent={false} />)

    expect(screen.queryByText('The shared arrangement is no longer available, so the best arrangement is shown.')).not.toBeInTheDocument()
    expect(useAppStore.getState().selectedKey).toBe('X')
  })

  it('evaluates with no notice once the current result arrives containing the requested sel', () => {
    enterSharedWithSel('X')
    const stale = makeSolution({ solution_key: 'stale-other' })
    const current = makeSolution({ solution_key: 'X' })
    const { rerender } = render(<TopBar result={makeResult([stale])} isCurrent={false} />)

    rerender(<TopBar result={makeResult([current])} isCurrent={true} />)

    expect(screen.queryByText('The shared arrangement is no longer available, so the best arrangement is shown.')).not.toBeInTheDocument()
    expect(useAppStore.getState().selectedKey).toBe('X')
  })

  it('shows the notice and selects the top solution once the current result arrives without the requested sel', () => {
    enterSharedWithSel('X')
    const stale = makeSolution({ solution_key: 'stale-other' })
    const top = makeSolution({ solution_key: 'top-key' })
    const { rerender } = render(<TopBar result={makeResult([stale])} isCurrent={false} />)

    rerender(<TopBar result={makeResult([top])} isCurrent={true} />)

    expect(screen.getByText('The shared arrangement is no longer available, so the best arrangement is shown.')).toBeInTheDocument()
    expect(useAppStore.getState().selectedKey).toBe('top-key')
  })
})

describe('Toast auto-dismiss (finding D3: role="status" toasts must not persist indefinitely)', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('dismisses the toast 4000ms after it appears', async () => {
    useAppStore.getState().select('H|column|column')
    render(<TopBar result={makeResult([makeSolution()])} />)

    fireEvent.click(screen.getByRole('button', { name: 'Share link' }))
    await act(async () => {
      await Promise.resolve()
      await Promise.resolve()
    })
    expect(screen.getByRole('status')).toHaveTextContent('Link copied')

    act(() => {
      vi.advanceTimersByTime(3999)
    })
    expect(screen.getByRole('status')).toHaveTextContent('Link copied')

    act(() => {
      vi.advanceTimersByTime(1)
    })
    expect(screen.queryByText('Link copied')).not.toBeInTheDocument()
  })

  it('a second toast within the window resets the 4s timer instead of stacking', async () => {
    const created = fakeProject({ id: 'new-1', version: 1 })
    vi.mocked(api.createProject).mockResolvedValue(created)
    useAppStore.getState().select('H|column|column')
    render(<TopBar result={makeResult([makeSolution()])} />)

    fireEvent.click(screen.getByRole('button', { name: 'Share link' }))
    await act(async () => {
      await Promise.resolve()
      await Promise.resolve()
    })
    expect(screen.getByRole('status')).toHaveTextContent('Link copied')

    act(() => {
      vi.advanceTimersByTime(3000)
    })
    expect(screen.getByRole('status')).toHaveTextContent('Link copied')

    // A second toast ('Saved') fires before the first one's 4s window elapses.
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    await act(async () => {
      await Promise.resolve()
      await Promise.resolve()
    })
    expect(screen.getByRole('status')).toHaveTextContent('Saved')

    // Without a reset, the original timer would fire here (3000 + 1000 = 4000ms
    // after the first toast) and wrongly clear the second toast early.
    act(() => {
      vi.advanceTimersByTime(1000)
    })
    expect(screen.getByRole('status')).toHaveTextContent('Saved')

    // The reset timer (started when 'Saved' appeared) completes its own 4s.
    act(() => {
      vi.advanceTimersByTime(3000)
    })
    expect(screen.queryByText('Saved')).not.toBeInTheDocument()
  })
})

// --- Mixed-pallet top-bar actions (task W6, §7/§8: TopBar's third dispatch arm) -----------

function fakeMixedProject(overrides?: Partial<api.Project>): api.Project {
  const candidate = useMixedStore.getState().toInputs()
  if ('errors' in candidate) throw new Error('expected valid starter mixed inputs')
  return {
    id: 'mp1',
    name: 'Untitled project',
    unit_system: 'imperial',
    inputs: candidate,
    selected_solution_key: null,
    version: 1,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

describe('TopBar dispatches to MixedActions in mixed mode (task W6)', () => {
  beforeEach(() => {
    useAppStore.getState().setMode('mixed')
  })

  it('renders the mixed-mode action row, not the pallet-mode one', () => {
    render(<TopBar result={undefined} />)
    expect(screen.getByRole('button', { name: 'New' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Save' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Share link' })).toBeInTheDocument()
    // Pallet-only state (vehicle view toggle) must not leak into the mixed action row.
    expect(screen.queryByRole('group', { name: 'Pallet view' })).not.toBeInTheDocument()
  })

  it('Save creates a project on first save, with the current mixed inputs and selected build', async () => {
    const user = userEvent.setup()
    useMixedStore.getState().setSelectedBuildId('B1')
    const created = fakeMixedProject({ id: 'new-mp', version: 1, selected_solution_key: 'B1' })
    vi.mocked(api.createProject).mockResolvedValue(created)

    render(<TopBar result={undefined} isCurrent={true} />)
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(api.createProject).toHaveBeenCalledTimes(1))
    expect(api.createProject).toHaveBeenCalledWith(
      expect.objectContaining({ name: 'Untitled project', unit_system: 'imperial', selected_solution_key: 'B1' }),
    )
    await waitFor(() => expect(useMixedStore.getState().project).toEqual({ id: 'new-mp', name: 'Untitled project', version: 1 }))
    expect(screen.getByRole('status')).toHaveTextContent('Saved')
  })

  it('Save is disabled while the mixed result is not current', () => {
    render(<TopBar result={undefined} isCurrent={false} />)
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Share link' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PDF' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PNG' })).toBeDisabled()
  })

  it('Share link copies a URL whose hash decodes back to a v4 payload with the current build/layer view', async () => {
    useMixedStore.getState().setSelectedBuildId('B2')
    useMixedStore.getState().setVisibleLayers(3)
    render(<TopBar result={undefined} isCurrent={true} />)
    fireEvent.click(screen.getByRole('button', { name: 'Share link' }))

    await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalledTimes(1))
    const copiedUrl = vi.mocked(navigator.clipboard.writeText).mock.calls[0]![0] as string
    const hash = copiedUrl.slice(copiedUrl.indexOf('#'))
    const decoded = decodeShare(hash)
    expect(decoded.ok).toBe(true)
    if (decoded.ok && decoded.payload.schema_version === 4) {
      expect(decoded.payload.view).toEqual({ selected_build: 'B2', visible_layers: 3 })
      expect(decoded.payload.unit_system).toBe(useAppStore.getState().unitSystem)
    }
    expect(screen.getByRole('status')).toHaveTextContent('Link copied')
  })

  it('PDF export downloads the whole-order report via postMixedReport', async () => {
    const user = userEvent.setup()
    vi.mocked(mixedApi.postMixedReport).mockResolvedValue(new Blob(['%PDF-'], { type: 'application/pdf' }))
    vi.stubGlobal('URL', { ...URL, createObjectURL: vi.fn(() => 'blob:fake'), revokeObjectURL: vi.fn() })
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    render(<TopBar result={undefined} isCurrent={true} />)
    await user.click(screen.getByRole('button', { name: 'PDF' }))

    await waitFor(() => expect(mixedApi.postMixedReport).toHaveBeenCalledTimes(1))
    const [, , buildIds] = vi.mocked(mixedApi.postMixedReport).mock.calls[0]!
    expect(buildIds).toBeNull() // whole-order report, not a per-build one
    expect(clickSpy).toHaveBeenCalledTimes(1)
    clickSpy.mockRestore()
    vi.unstubAllGlobals()
  })

  it('PNG export downloads the captured canvas data URL', async () => {
    const user = userEvent.setup()
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    render(<TopBar result={undefined} isCurrent={true} />)
    await user.click(screen.getByRole('button', { name: 'PNG' }))
    expect(clickSpy).toHaveBeenCalledTimes(1)
    clickSpy.mockRestore()
  })

  // R35/W-I2: Share/PDF/PNG also need "there is at least one build", the same way the
  // Pallet tool's equivalent buttons require `hasSelection` — a structurally valid result
  // with zero builds (every SKU unplaceable) must not leave these looking clickable while
  // doing nothing (PNG finds no canvas; Share/PDF would "work" but are gated for consistency,
  // per the finding). Save is NOT gated by this: an order with only unplaceable SKUs is still
  // a valid project worth saving.
  it('disables Share link/PDF/PNG (but not Save) when the order has zero builds, even while isCurrent is true', () => {
    render(<TopBar result={undefined} isCurrent={true} hasBuild={false} />)
    expect(screen.getByRole('button', { name: 'Share link' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PDF' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PNG' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Save' })).not.toBeDisabled()
  })

  it('keeps Share link/PDF/PNG enabled when the order has at least one build and isCurrent is true', () => {
    render(<TopBar result={undefined} isCurrent={true} hasBuild={true} />)
    expect(screen.getByRole('button', { name: 'Share link' })).not.toBeDisabled()
    expect(screen.getByRole('button', { name: 'PDF' })).not.toBeDisabled()
    expect(screen.getByRole('button', { name: 'PNG' })).not.toBeDisabled()
  })

  it('New resets to a fresh mixed order and clears the hash', () => {
    window.history.replaceState(null, '', '/#s=something')
    useMixedStore.getState().setProjectName('Changed')
    render(<TopBar result={undefined} />)
    fireEvent.click(screen.getByRole('button', { name: 'New' }))
    expect(useMixedStore.getState().projectName).toBe('Untitled project')
    expect(window.location.hash).toBe('')
  })

  it('Open loads the clicked v4 project via dispatchProjectLoad', async () => {
    const user = userEvent.setup()
    vi.mocked(api.listProjects).mockResolvedValue([{ id: 'mp1', name: 'Mixed one', updated_at: '2026-01-01T00:00:00Z' }])
    const opened = fakeMixedProject({ id: 'mp1', name: 'Mixed one', version: 2 })
    vi.mocked(api.getProject).mockResolvedValue(opened)

    render(<TopBar result={undefined} />)
    await user.click(screen.getByRole('button', { name: 'Open' }))
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Mixed one' }))

    await waitFor(() => expect(useMixedStore.getState().project?.id).toBe('mp1'))
    expect(useAppStore.getState().mode).toBe('mixed')
  })

  describe('Carriers button (Phase 6 task 12, spec §1.1)', () => {
    it('opens the Carriers dialog via the shipping store', async () => {
      const user = userEvent.setup()
      render(<TopBar result={undefined} />)
      await user.click(screen.getByRole('button', { name: 'Carriers' }))
      expect(useShippingStore.getState().carriersOpen).toBe(true)
    })
  })

  describe('Duplicate (from a shared mixed view)', () => {
    it('creates a copy and exits shared/read-only mode', async () => {
      const user = userEvent.setup()
      const candidate = useMixedStore.getState().toInputs()
      if ('errors' in candidate) throw new Error('expected valid starter mixed inputs')
      useMixedStore.getState().loadFromShare({ schema_version: 4, unit_system: 'imperial', inputs: candidate, view: { selected_build: null, visible_layers: 1 } })
      expect(useMixedStore.getState().readOnly).toBe(true)
      vi.mocked(api.createProject).mockResolvedValue(fakeMixedProject({ id: 'dup-mp', name: 'Copy of shared mixed order' }))

      render(<TopBar result={undefined} isCurrent={true} />)
      await user.click(screen.getByRole('button', { name: 'Duplicate' }))

      await waitFor(() => expect(useMixedStore.getState().readOnly).toBe(false))
      expect(useMixedStore.getState().project?.id).toBe('dup-mp')
      expect(api.createProject).toHaveBeenCalledWith(expect.objectContaining({ inputs: candidate }))
    })
  })
})
