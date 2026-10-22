import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { MyCasesDialog } from './MyCasesDialog.tsx'
import * as casesApi from '../../lib/casesApi.ts'
import { ApiError } from '../../lib/casesApi.ts'
import type { CustomCase } from '../../lib/caseSchema.ts'
import { useCaseStore } from '../../state/caseStore.ts'

vi.mock('../../lib/casesApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/casesApi.ts')>()
  return { ...actual, listCases: vi.fn(), createCase: vi.fn(), updateCase: vi.fn(), deleteCase: vi.fn() }
})

function sampleCase(overrides?: Partial<CustomCase>): CustomCase {
  return {
    id: 'case-1',
    name: 'My case',
    basis: 'inside',
    dims_mm: { length: 400, width: 150, height: 200 },
    style: 'rsc',
    board: { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
    allowances: null,
    blank: { joint_mm: 35, flap_gap_mm: 3 },
    dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
    rounding_mm: 1,
    version: 1,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

function renderDialog(client = new QueryClient()) {
  function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
  return render(<MyCasesDialog onClose={vi.fn()} />, { wrapper: Wrapper })
}

beforeEach(() => {
  vi.mocked(casesApi.listCases).mockReset().mockResolvedValue([])
  vi.mocked(casesApi.createCase).mockReset()
  vi.mocked(casesApi.updateCase).mockReset()
  vi.mocked(casesApi.deleteCase).mockReset()
  useCaseStore.setState(useCaseStore.getInitialState(), true)
})

afterEach(() => {
  cleanup()
})

describe('MyCasesDialog — list', () => {
  it('lists saved cases by name and basis', async () => {
    vi.mocked(casesApi.listCases).mockResolvedValue([sampleCase(), sampleCase({ id: 'case-2', name: 'Other case', basis: 'outside' })])
    renderDialog()

    expect(await screen.findByText('My case (inside)')).toBeInTheDocument()
    expect(screen.getByText('Other case (outside)')).toBeInTheDocument()
  })

  it('shows an empty state with none saved', async () => {
    renderDialog()
    expect(await screen.findByText("You haven't saved any cases yet.")).toBeInTheDocument()
  })
})

describe('MyCasesDialog — add', () => {
  it('adds a case with name, basis and dims, then refreshes the list', async () => {
    const user = userEvent.setup()
    vi.mocked(casesApi.createCase).mockResolvedValue(sampleCase({ id: 'new-1', name: 'New case' }))
    renderDialog()
    await screen.findByText("You haven't saved any cases yet.")

    await user.click(screen.getByRole('button', { name: 'Add case' }))
    await user.type(screen.getByLabelText('Name'), 'New case')
    await user.clear(screen.getByLabelText('Length (mm)'))
    await user.type(screen.getByLabelText('Length (mm)'), '300')
    await user.clear(screen.getByLabelText('Width (mm)'))
    await user.type(screen.getByLabelText('Width (mm)'), '200')
    await user.clear(screen.getByLabelText('Height (mm)'))
    await user.type(screen.getByLabelText('Height (mm)'), '150')

    vi.mocked(casesApi.listCases).mockResolvedValue([sampleCase({ id: 'new-1', name: 'New case' })])
    await user.click(screen.getByRole('button', { name: 'Save case' }))

    await waitFor(() => expect(casesApi.createCase).toHaveBeenCalledTimes(1))
    const body = vi.mocked(casesApi.createCase).mock.calls[0]![0]
    expect(body.name).toBe('New case')
    expect(body.dims_mm).toEqual({ length: 300, width: 200, height: 150 })
    await waitFor(() => expect(screen.getByText('New case (inside)')).toBeInTheDocument())
  })
})

describe('MyCasesDialog — edit', () => {
  it('edits a case and PUTs the fields plus version', async () => {
    const user = userEvent.setup()
    vi.mocked(casesApi.listCases).mockResolvedValue([sampleCase()])
    vi.mocked(casesApi.updateCase).mockResolvedValue(sampleCase({ name: 'Renamed', version: 2 }))
    renderDialog()
    await screen.findByText('My case (inside)')

    await user.click(screen.getByRole('button', { name: 'Edit' }))
    const nameInput = screen.getByLabelText('Name')
    await user.clear(nameInput)
    await user.type(nameInput, 'Renamed')
    await user.click(screen.getByRole('button', { name: 'Save case' }))

    await waitFor(() => expect(casesApi.updateCase).toHaveBeenCalledWith('case-1', expect.objectContaining({ name: 'Renamed', version: 1 })))
  })

  it('on a 409 conflict, shows "This case changed elsewhere; reloaded" and refreshes the list', async () => {
    const user = userEvent.setup()
    vi.mocked(casesApi.listCases).mockResolvedValueOnce([sampleCase()])
    vi.mocked(casesApi.updateCase).mockRejectedValue(new ApiError(409, { error: 'version_conflict', current_version: 2 }, 'conflict'))
    renderDialog()
    await screen.findByText('My case (inside)')

    await user.click(screen.getByRole('button', { name: 'Edit' }))
    vi.mocked(casesApi.listCases).mockResolvedValue([sampleCase({ name: 'My case (reloaded)', version: 2 })])
    await user.click(screen.getByRole('button', { name: 'Save case' }))

    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('This case changed elsewhere; reloaded'))
    await waitFor(() => expect(screen.getByText('My case (reloaded) (inside)')).toBeInTheDocument())
  })

  /**
   * Fix round 1, Important #2 (task-W7-review.md): editing a saved case previously
   * clobbered its own style/board/allowances/blank/dividers/rounding_mm with whatever was
   * currently live in the Case Designer panel. Masked before because the review's own
   * fixture happened to match the panel's defaults; this test uses FOL/BC (both differing
   * from `newCaseDesignInputs`'s RSC/C-board default) specifically to rule that out, and
   * sets the live panel to the unrelated default explicitly so the two can't coincide.
   */
  it("preserves the saved case's own style/board/allowances/blank/dividers/rounding_mm on edit, even when the live Case Designer panel differs", async () => {
    const user = userEvent.setup()
    const saved = sampleCase({
      style: 'fol',
      board: { key: 'bc', name: 'BC double wall', caliper_mm: 7.0, grammage_gsm: 770.0 },
      allowances: { length_t: 2, width_t: 2, height_t: 6 },
      blank: { joint_mm: 40, flap_gap_mm: 4 },
      dividers: { enabled: true, thickness_mm: 3, grammage_gsm: 450 },
      rounding_mm: 2,
    })
    useCaseStore.getState().reset('imperial')
    expect(useCaseStore.getState().inputs.case.style).toBe('rsc') // unrelated live panel default
    expect(useCaseStore.getState().inputs.case.board.key).toBe('c')

    vi.mocked(casesApi.listCases).mockResolvedValue([saved])
    vi.mocked(casesApi.updateCase).mockResolvedValue({ ...saved, name: 'Renamed FOL', version: 2 })
    renderDialog()
    await screen.findByText('My case (inside)')

    await user.click(screen.getByRole('button', { name: 'Edit' }))
    const nameInput = screen.getByLabelText('Name')
    await user.clear(nameInput)
    await user.type(nameInput, 'Renamed FOL')
    await user.click(screen.getByRole('button', { name: 'Save case' }))

    await waitFor(() => expect(casesApi.updateCase).toHaveBeenCalledTimes(1))
    const body = vi.mocked(casesApi.updateCase).mock.calls[0]![1]
    expect(body.style).toBe('fol')
    expect(body.board).toEqual(saved.board)
    expect(body.allowances).toEqual(saved.allowances)
    expect(body.blank).toEqual(saved.blank)
    expect(body.dividers).toEqual(saved.dividers)
    expect(body.rounding_mm).toBe(2)
  })
})

describe('MyCasesDialog — delete', () => {
  it('deletes a case and refreshes the list', async () => {
    const user = userEvent.setup()
    vi.mocked(casesApi.listCases).mockResolvedValueOnce([sampleCase()])
    vi.mocked(casesApi.deleteCase).mockResolvedValue(undefined)
    renderDialog()
    await screen.findByText('My case (inside)')

    vi.mocked(casesApi.listCases).mockResolvedValue([])
    await user.click(screen.getByRole('button', { name: 'Delete' }))

    await waitFor(() => expect(casesApi.deleteCase).toHaveBeenCalledWith('case-1'))
    await waitFor(() => expect(screen.getByText("You haven't saved any cases yet.")).toBeInTheDocument())
  })
})

describe('MyCasesDialog — focus trap and restore (mirrors ProjectsDialog)', () => {
  it('focuses the dialog on open, traps Tab, and restores focus to the opener on close', async () => {
    vi.mocked(casesApi.listCases).mockResolvedValue([sampleCase()])
    const opener = document.createElement('button')
    opener.textContent = 'My cases'
    document.body.appendChild(opener)
    opener.focus()

    const onClose = vi.fn(() => opener.focus())
    const client = new QueryClient()
    function Wrapper({ children }: { children: ReactNode }) {
      return <QueryClientProvider client={client}>{children}</QueryClientProvider>
    }
    render(<MyCasesDialog onClose={onClose} />, { wrapper: Wrapper })
    await screen.findByText('My case (inside)')

    const dialog = screen.getByRole('dialog')
    expect(dialog).toHaveFocus()

    fireEvent.keyDown(document, { key: 'Escape' })
    expect(onClose).toHaveBeenCalledTimes(1)
    act(() => opener.focus())
    expect(document.activeElement).toBe(opener)
    opener.remove()
  })

  it('wraps Tab from the last focusable element to the first', async () => {
    vi.mocked(casesApi.listCases).mockResolvedValue([sampleCase()])
    renderDialog()
    const dialog = await screen.findByText('My case (inside)').then(() => screen.getByRole('dialog'))
    const closeButton = within(dialog).getByRole('button', { name: 'Close' })
    const lastButton = within(dialog).getAllByRole('button').at(-1)!
    lastButton.focus()
    fireEvent.keyDown(document, { key: 'Tab' })
    expect(document.activeElement).toBe(closeButton)
  })
})
