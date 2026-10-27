import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { CaseInputPanel } from './CaseInputPanel.tsx'
import { CaseNotices } from './CaseNotices.tsx'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { makeCaseResultV3 } from '../../test/caseFactories.ts'
import * as caseApi from '../../lib/caseApi.ts'
import * as casesApi from '../../lib/casesApi.ts'

vi.mock('../../lib/caseApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/caseApi.ts')>()
  return { ...actual, getBoards: vi.fn(), getCasePresets: vi.fn() }
})

vi.mock('../../lib/casesApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/casesApi.ts')>()
  return { ...actual, listCases: vi.fn() }
})

function wrapperFor(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
}

/** Renders `CaseInputPanel` (left panel) and `CaseNotices` (centre panel) side by side, the
 * way `App.tsx` mounts them concurrently, so the §9.1 cap-422 message's full on-screen
 * footprint can be asserted in one place. */
function renderCaseDesigner() {
  const client = new QueryClient()
  return render(
    <>
      <CaseInputPanel />
      <CaseNotices result={makeCaseResultV3()} error={null} mode="search" />
    </>,
    { wrapper: wrapperFor(client) },
  )
}

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  vi.mocked(caseApi.getBoards).mockReset().mockRejectedValue(new Error('offline'))
  vi.mocked(caseApi.getCasePresets).mockReset().mockRejectedValue(new Error('offline'))
  vi.mocked(casesApi.listCases).mockReset().mockResolvedValue([])
})

afterEach(() => {
  cleanup()
})

describe('Case Designer — §9.1 cap-422 message appears exactly twice, not as a third centre banner', () => {
  it('shows the cap message under both count fields and renders no CaseNotices banner for it', async () => {
    const user = userEvent.setup()
    renderCaseDesigner()
    await user.click(screen.getByLabelText('Use an inner carton'))

    act(() => {
      useCaseStore
        .getState()
        .setFieldError('inner.sizing', 'This would check up to 40,000 inner and case combinations (limit 30,000); narrow the ranges.')
    })

    // Both real fields render it inline, each linked by its own aria-describedby.
    expect(screen.getByLabelText('Inners per case')).toHaveAccessibleDescription(/40,000 inner and case combinations/)
    expect(screen.getByLabelText('Units per inner')).toHaveAccessibleDescription(/40,000 inner and case combinations/)

    // The message text appears exactly twice on screen (once per field) — not a third time
    // in a centre-panel banner.
    const occurrences = screen.getAllByText(/40,000 inner and case combinations/)
    expect(occurrences).toHaveLength(2)

    // CaseNotices itself renders nothing for this state.
    expect(screen.queryByTestId('notice-inner-sizing-cap')).not.toBeInTheDocument()
  })

  it('attributes the two occurrences to the two real fields, each in their own panel section', async () => {
    const user = userEvent.setup()
    renderCaseDesigner()
    await user.click(screen.getByLabelText('Use an inner carton'))

    act(() => {
      useCaseStore
        .getState()
        .setFieldError('inner.sizing', 'This would check up to 40,000 inner and case combinations (limit 30,000); narrow the ranges.')
    })

    const sizingField = within(screen.getByTestId('sizing-search'))
    const innerField = within(screen.getByTestId('inner-sizing-designed'))
    expect(sizingField.getByText(/40,000 inner and case combinations/)).toBeInTheDocument()
    expect(innerField.getByText(/40,000 inner and case combinations/)).toBeInTheDocument()
  })
})
