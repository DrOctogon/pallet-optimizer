import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { CaseNotices } from './CaseNotices.tsx'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { ApiError } from '../../lib/api.ts'
import { newInnerSpec } from '../../lib/paperboardDefaults.ts'
import { makeCaseResultV3, makeExcludedEntry } from '../../test/caseFactories.ts'
import * as casesApi from '../../lib/casesApi.ts'

vi.mock('../../lib/casesApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/casesApi.ts')>()
  return { ...actual, listCases: vi.fn() }
})

function wrapperFor(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>
  }
}

function renderNotices(props: React.ComponentProps<typeof CaseNotices>) {
  const client = new QueryClient()
  return render(<CaseNotices {...props} />, { wrapper: wrapperFor(client) })
}

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  vi.mocked(casesApi.listCases).mockReset().mockResolvedValue([{ id: 'c1' } as never])
})

afterEach(() => {
  cleanup()
})

describe('CaseNotices — Fixed, PRODUCT_DOES_NOT_FIT', () => {
  it('shows the fit message with a Switch to Search button', async () => {
    const user = userEvent.setup()
    const onSwitchToSearch = vi.fn()
    const result = makeCaseResultV3([], { meta: { ...makeCaseResultV3().meta, reason: 'PRODUCT_DOES_NOT_FIT' } })
    renderNotices({ result, error: null, mode: 'fixed', onSwitchToSearch })

    expect(screen.getByText(/doesn't fit inside the case you entered/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Switch to Search' }))
    expect(onSwitchToSearch).toHaveBeenCalledTimes(1)
  })

  it('shows the case inside dims unchanged when the entered basis is inside', () => {
    useCaseStore.setState({
      inputs: {
        ...useCaseStore.getState().inputs,
        sizing: { kind: 'fixed', basis: 'inside', dims_mm: { length: 150, width: 80, height: 90 } },
      },
    })
    const result = makeCaseResultV3([], { meta: { ...makeCaseResultV3().meta, reason: 'PRODUCT_DOES_NOT_FIT' } })
    renderNotices({ result, error: null, mode: 'fixed' })

    expect(screen.getByText(/Case inside dims: 150 × 80 × 90 mm/)).toBeInTheDocument()
  })

  it('computes the case inside dims from outside dims minus allowance × caliper', () => {
    // Default case spec: style rsc (default allowances length_t=2, width_t=2, height_t=4),
    // board C (caliper 4.0 mm), allowances null → style default. Outside 208×108×216 →
    // inside 208-2*4=200, 108-2*4=100, 216-4*4=200.
    useCaseStore.setState({
      inputs: {
        ...useCaseStore.getState().inputs,
        sizing: { kind: 'fixed', basis: 'outside', dims_mm: { length: 208, width: 108, height: 216 } },
      },
    })
    const result = makeCaseResultV3([], { meta: { ...makeCaseResultV3().meta, reason: 'PRODUCT_DOES_NOT_FIT' } })
    renderNotices({ result, error: null, mode: 'fixed' })

    expect(screen.getByText(/Case inside dims: 200 × 100 × 200 mm/)).toBeInTheDocument()
  })
})

describe('CaseNotices — Fixed inner, INNER_DOES_NOT_FIT (§9.1)', () => {
  it('shows the inner fit message with the product and inner inside dims, and a Let the tool design the inner button', async () => {
    const user = userEvent.setup()
    const inner = { ...newInnerSpec(), sizing: { kind: 'fixed' as const, basis: 'inside' as const, dims_mm: { length: 50, width: 40, height: 30 }, units: 1 } }
    useCaseStore.setState({
      inputs: { ...useCaseStore.getState().inputs, inner, product: { ...useCaseStore.getState().inputs.product, length_mm: 100, width_mm: 80, height_mm: 60 } },
    })
    const result = makeCaseResultV3([], { meta: { ...makeCaseResultV3().meta, reason: 'INNER_DOES_NOT_FIT' } })
    renderNotices({ result, error: null, mode: 'search' })

    expect(screen.getByText(/doesn't fit inside the inner carton you entered/i)).toBeInTheDocument()
    expect(screen.getByText(/Product: 100 × 80 × 60 mm/)).toBeInTheDocument()
    expect(screen.getByText(/Inner inside dims: 50 × 40 × 30 mm/)).toBeInTheDocument()

    const button = screen.getByRole('button', { name: 'Let the tool design the inner' })
    await user.click(button)
    expect(useCaseStore.getState().inputs.inner?.sizing.kind).toBe('designed')
  })

  it('computes the inner inside dims from an outside-basis entry minus 2×caliper', () => {
    const inner = {
      ...newInnerSpec(),
      board: { ...newInnerSpec().board, caliper_mm: 1 },
      sizing: { kind: 'fixed' as const, basis: 'outside' as const, dims_mm: { length: 52, width: 42, height: 32 }, units: 1 },
    }
    useCaseStore.setState({ inputs: { ...useCaseStore.getState().inputs, inner } })
    const result = makeCaseResultV3([], { meta: { ...makeCaseResultV3().meta, reason: 'INNER_DOES_NOT_FIT' } })
    renderNotices({ result, error: null, mode: 'search' })

    expect(screen.getByText(/Inner inside dims: 50 × 40 × 30 mm/)).toBeInTheDocument()
  })

  it('calls a provided onDesignInner callback instead of patching the store directly', async () => {
    const user = userEvent.setup()
    const onDesignInner = vi.fn()
    const inner = { ...newInnerSpec(), sizing: { kind: 'fixed' as const, basis: 'inside' as const, dims_mm: { length: 50, width: 40, height: 30 }, units: 1 } }
    useCaseStore.setState({ inputs: { ...useCaseStore.getState().inputs, inner } })
    const result = makeCaseResultV3([], { meta: { ...makeCaseResultV3().meta, reason: 'INNER_DOES_NOT_FIT' } })
    renderNotices({ result, error: null, mode: 'search', onDesignInner })

    await user.click(screen.getByRole('button', { name: 'Let the tool design the inner' }))
    expect(onDesignInner).toHaveBeenCalledTimes(1)
    expect(useCaseStore.getState().inputs.inner?.sizing.kind).toBe('fixed')
  })
})

describe('CaseNotices — nothing ranked', () => {
  it('reports the candidate count and plain-words reasons, with an Open Limits button', async () => {
    const user = userEvent.setup()
    const onOpenLimits = vi.fn()
    const result = makeCaseResultV3([], {
      excluded: [makeExcludedEntry({ reason: 'PALLET_PROBLEM_TOO_LARGE' })],
      meta: { ...makeCaseResultV3().meta, distinct_candidates: 3 },
    })
    renderNotices({ result, error: null, mode: 'search', onOpenLimits })

    expect(screen.getByText(/3 candidates/)).toBeInTheDocument()
    expect(screen.getByText(/too large for the selected pallet/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Open Limits' }))
    expect(onOpenLimits).toHaveBeenCalledTimes(1)
  })

  it('translates the NO_PALLET_FIT excluded reason even before it is in the schema enum', () => {
    const result = makeCaseResultV3([], {
      excluded: [makeExcludedEntry({ reason: 'NO_PALLET_FIT' })],
      meta: { ...makeCaseResultV3().meta, distinct_candidates: 1 },
    })
    renderNotices({ result, error: null, mode: 'search' })

    expect(screen.getByText(/doesn't fit on the selected pallet/)).toBeInTheDocument()
  })

  it('shows the same nothing-ranked state for a Designed inner (§9.1)', () => {
    useCaseStore.setState({ inputs: { ...useCaseStore.getState().inputs, inner: newInnerSpec() } })
    const result = makeCaseResultV3([], {
      excluded: [makeExcludedEntry({ reason: 'PALLET_PROBLEM_TOO_LARGE' })],
      meta: { ...makeCaseResultV3().meta, distinct_candidates: 5 },
    })
    renderNotices({ result, error: null, mode: 'search' })

    expect(screen.getByText(/5 candidates/)).toBeInTheDocument()
  })
})

describe('CaseNotices — search too large (422 on sizing)', () => {
  it('shows the plain-words count-too-large message, not a raw API error', () => {
    const error = new ApiError(422, { detail: [{ loc: ['body', 'sizing'], msg: 'too many' }] }, 'too many')
    renderNotices({ result: null, error, mode: 'search' })

    expect(screen.getByText(/This search would check over 20,000 case shapes/)).toBeInTheDocument()
  })
})

describe('CaseNotices — Designed inner over the cap (§9.1, 422 on ["inner","sizing"])', () => {
  it('renders no standalone cap notice — the two real fields own that message, not CaseNotices', () => {
    useCaseStore.getState().setFieldError('inner.sizing', 'This would check up to 40,000 inner and case combinations (limit 30,000); narrow the ranges.')
    const result = makeCaseResultV3()
    const { container } = renderNotices({ result, error: null, mode: 'search' })

    expect(screen.queryByTestId('notice-inner-sizing-cap')).not.toBeInTheDocument()
    expect(container).toBeEmptyDOMElement()
  })

  it('does not show the case "search too large" notice for the inner-cap 422 error', () => {
    const error = new ApiError(
      422,
      { detail: [{ loc: ['body', 3, 'inner', 'sizing'], msg: 'over the limit of 30,000' }] },
      'over the limit of 30,000',
    )
    renderNotices({ result: null, error, mode: 'search' })

    expect(screen.queryByTestId('notice-search-too-large')).not.toBeInTheDocument()
    expect(screen.queryByText(/20,000 case shapes/)).not.toBeInTheDocument()
  })
})

describe('CaseNotices — My cases, empty library', () => {
  it('shows the empty-library message with Search and Fixed links', async () => {
    const user = userEvent.setup()
    vi.mocked(casesApi.listCases).mockReset().mockResolvedValue([])
    const onSwitchToSearch = vi.fn()
    const onSwitchToFixed = vi.fn()
    renderNotices({ result: null, error: null, mode: 'library', onSwitchToSearch, onSwitchToFixed })

    expect(await screen.findByText("You haven't saved any cases yet.")).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Search' }))
    expect(onSwitchToSearch).toHaveBeenCalledTimes(1)
    await user.click(screen.getByRole('button', { name: 'Fixed' }))
    expect(onSwitchToFixed).toHaveBeenCalledTimes(1)
  })
})

describe('CaseNotices — nothing to show', () => {
  it('renders nothing when candidates are present', () => {
    const result = makeCaseResultV3()
    const { container } = renderNotices({ result, error: null, mode: 'search' })
    expect(container).toBeEmptyDOMElement()
  })
})
