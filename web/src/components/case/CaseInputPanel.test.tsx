import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { CaseInputPanel } from './CaseInputPanel.tsx'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { ApiError } from '../../lib/api.ts'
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

function renderPanel(props: Partial<React.ComponentProps<typeof CaseInputPanel>> = {}) {
  const client = new QueryClient()
  return { client, ...render(<CaseInputPanel {...props} />, { wrapper: wrapperFor(client) }) }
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

describe('CaseInputPanel — structure', () => {
  it('renders Product, Case, Sizing, Pallet and constraints sections', () => {
    renderPanel()
    expect(screen.getByTestId('case-product-section')).toBeInTheDocument()
    expect(screen.getByTestId('case-spec-section')).toBeInTheDocument()
    expect(screen.getByTestId('case-sizing-section')).toBeInTheDocument()
    expect(screen.getByTestId('case-pallet-section')).toBeInTheDocument()
  })
})

describe('CaseInputPanel — Advanced and Limits disclosures', () => {
  it('are collapsed by default and reveal their fields when expanded', async () => {
    const user = userEvent.setup()
    renderPanel()

    expect(screen.queryByLabelText('Joint')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Max case gross weight')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Advanced' }))
    expect(screen.getByLabelText('Joint')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Limits' }))
    expect(screen.getByLabelText('Max case gross weight')).toBeInTheDocument()
  })
})

describe('CaseInputPanel — Rounding control (Advanced)', () => {
  it('defaults from newCaseDesignInputs, in inches (imperial)', async () => {
    const user = userEvent.setup()
    renderPanel()
    await user.click(screen.getByRole('button', { name: 'Advanced' }))

    // newCaseDesignInputs('imperial').case.rounding_mm === 1.5875 mm === 0.0625 in → 0.063 (3dp display).
    expect(useCaseStore.getState().inputs.case.rounding_mm).toBe(1.5875)
    expect(screen.getByLabelText('Rounding')).toHaveValue('0.063')
  })

  it('accepts a valid mm value in metric, 0 meaning none, and rejects values above 25.4 mm', async () => {
    act(() => {
      useAppStore.getState().setUnitSystem('metric')
    })
    const user = userEvent.setup()
    renderPanel()
    await user.click(screen.getByRole('button', { name: 'Advanced' }))

    const input = screen.getByLabelText('Rounding')
    await user.clear(input)
    await user.type(input, '2')
    expect(useCaseStore.getState().inputs.case.rounding_mm).toBe(2)

    await user.clear(input)
    await user.type(input, '0')
    expect(useCaseStore.getState().inputs.case.rounding_mm).toBe(0)

    await user.clear(input)
    await user.type(input, '30')
    expect(screen.getByRole('alert')).toHaveTextContent(/0 to 25.4/)
  })
})

describe('CaseInputPanel — Search sizing count field', () => {
  it('renders a client-side inline error for an unparsable count', async () => {
    const user = userEvent.setup()
    renderPanel()
    const input = screen.getByLabelText('Counts')
    await user.clear(input)
    await user.type(input, 'abc')

    expect(screen.getByRole('alert')).toHaveTextContent(/not a valid count/i)
  })

  it('writes parsed counts to the case store on valid input', async () => {
    const user = userEvent.setup()
    renderPanel()
    const input = screen.getByLabelText('Counts')
    await user.clear(input)
    await user.type(input, '6, 12, 24')

    const sizing = useCaseStore.getState().inputs.sizing
    expect(sizing).toEqual({ kind: 'search', counts: [6, 12, 24] })
  })

  it('renders a 422 sizing error from the API inline on the count field', () => {
    const error = new ApiError(
      422,
      { detail: [{ loc: ['body', 'sizing'], msg: 'This search would check over 20,000 case shapes; narrow the counts', type: 'value_error' }] },
      'This search would check over 20,000 case shapes; narrow the counts',
    )
    renderPanel({ designError: error })

    const input = screen.getByLabelText('Counts')
    const describedBy = input.getAttribute('aria-describedby')
    expect(describedBy).toBeTruthy()
    expect(document.getElementById(describedBy!)).toHaveTextContent(/narrow the counts/i)
  })
})

describe('CaseInputPanel — Sizing tabs', () => {
  it('switches to Fixed and shows dimension fields and the standard-size picker', async () => {
    const user = userEvent.setup()
    renderPanel()
    await user.click(screen.getByRole('tab', { name: 'Fixed' }))

    expect(screen.getByLabelText('Standard case size')).toBeInTheDocument()
    expect(useCaseStore.getState().inputs.sizing.kind).toBe('fixed')
  })

  it('switches to My cases and lists standard sizes', async () => {
    const user = userEvent.setup()
    renderPanel()
    await user.click(screen.getByRole('tab', { name: 'My cases' }))

    expect(useCaseStore.getState().inputs.sizing.kind).toBe('library')
    expect(within(screen.getByTestId('sizing-library')).getAllByRole('checkbox').length).toBeGreaterThan(0)
  })
})

describe('CaseInputPanel — board and units (spec §8 imperial caliper/grammage)', () => {
  it('shows the default board C caliper as 0.157 in in imperial mode', () => {
    renderPanel()
    expect(useAppStore.getState().unitSystem).toBe('imperial')
    expect(screen.getByLabelText('Caliper')).toHaveValue('0.157')
  })

  it('labels the grammage field "Grammage (basis weight)"', () => {
    renderPanel()
    expect(screen.getByLabelText('Grammage (basis weight)')).toBeInTheDocument()
  })

  it('selecting the BC board fills caliper 7 mm and grammage 770 gsm (metric)', async () => {
    act(() => {
      useAppStore.getState().setUnitSystem('metric')
    })
    const user = userEvent.setup()
    renderPanel()
    const select = screen.getByLabelText('Board')
    await user.selectOptions(select, 'bc')

    expect(useCaseStore.getState().inputs.case.board.caliper_mm).toBe(7.0)
    expect(useCaseStore.getState().inputs.case.board.grammage_gsm).toBe(770.0)
    expect(screen.getByLabelText('Caliper')).toHaveValue('7')
    expect(screen.getByLabelText('Grammage (basis weight)')).toHaveValue('770')
  })
})

describe('CaseInputPanel — sabotage check (caliper imperial conversion)', () => {
  // Documents the oracle this formatting relies on: mmToIn3dp(4.0) === 0.157. If the
  // conversion constant regresses (e.g. a wrong mm-per-inch factor), this must fail.
  it('is sensitive to the mm-per-inch conversion used for caliper display', () => {
    renderPanel()
    const value = (screen.getByLabelText('Caliper') as HTMLInputElement).value
    expect(value).not.toBe((4.0 / 25).toFixed(3)) // a deliberately wrong divisor would read 0.160
    expect(value).toBe('0.157')
  })
})

describe('CaseInputPanel — Level stepper and section ids (task W3, spec §9)', () => {
  it('renders the stepper above the sections, and each section carries its case-section-<id>', () => {
    renderPanel()
    expect(document.getElementById('case-section-product')).toBeInTheDocument()
    expect(document.getElementById('case-section-inner')).toBeInTheDocument()
    expect(document.getElementById('case-section-case')).toBeInTheDocument()
    expect(document.getElementById('case-section-pallet')).toBeInTheDocument()
    // No case-section-vehicle yet: W4/W7 land it later; the stepper's Vehicle button
    // must be disabled rather than throw when clicked (covered in LevelStepper's own tests).
    expect(document.getElementById('case-section-vehicle')).not.toBeInTheDocument()
  })

  it('clicking the stepper\'s Case segment focuses the Case section', async () => {
    const user = userEvent.setup()
    renderPanel()
    await user.click(screen.getByRole('button', { name: /^Case section$/ }))
    expect(document.activeElement).toBe(document.getElementById('case-section-case'))
  })
})

describe('CaseInputPanel — Inner carton interplay with case sizing (task W3, spec §9)', () => {
  it('labels the Search count field "Inners per case" once an inner is switched on', async () => {
    const user = userEvent.setup()
    renderPanel()
    expect(screen.getByLabelText('Counts')).toBeInTheDocument()

    await user.click(screen.getByLabelText('Use an inner carton'))
    expect(screen.queryByLabelText('Counts')).not.toBeInTheDocument()
    expect(screen.getByLabelText('Inners per case')).toBeInTheDocument()
  })

  it('disables Fixed and My cases, with a note, while the inner is Designed', async () => {
    const user = userEvent.setup()
    renderPanel()

    // newInnerSpec() defaults to Designed sizing.
    await user.click(screen.getByLabelText('Use an inner carton'))

    expect(screen.getByRole('tab', { name: /^Fixed$/ })).toBeDisabled()
    expect(screen.getByRole('tab', { name: 'My cases' })).toBeDisabled()
    expect(screen.getByText(/fixed and my cases/i)).toBeInTheDocument()
    // Case sizing is forced to Search so the request stays valid (a Designed inner
    // requires case sizing.kind === "search", caseSchemaV3.ts's superRefine).
    expect(useCaseStore.getState().inputs.sizing.kind).toBe('search')
  })

  it('re-enables Fixed and My cases once the inner switches to Fixed sizing', async () => {
    const user = userEvent.setup()
    renderPanel()
    await user.click(screen.getByLabelText('Use an inner carton'))
    await user.click(screen.getByRole('tab', { name: 'Fixed inner' }))

    expect(screen.getByRole('tab', { name: /^Fixed$/ })).not.toBeDisabled()
    expect(screen.getByRole('tab', { name: 'My cases' })).not.toBeDisabled()
  })
})

describe('CaseInputPanel — Designed-inner-over-the-cap message (§9.1)', () => {
  it('shows caseStore.fieldErrors["inner.sizing"] inline under "Inners per case", linked by aria-describedby', async () => {
    const user = userEvent.setup()
    renderPanel()
    await user.click(screen.getByLabelText('Use an inner carton'))
    act(() => {
      useCaseStore.getState().setFieldError('inner.sizing', 'This would check up to 40,000 inner and case combinations (limit 30,000); narrow the ranges.')
    })

    const input = screen.getByLabelText('Inners per case')
    expect(input).toHaveAccessibleDescription(/40,000 inner and case combinations/)
  })

  it('does not show the cap message when fieldErrors["inner.sizing"] is unset', async () => {
    const user = userEvent.setup()
    renderPanel()
    await user.click(screen.getByLabelText('Use an inner carton'))

    expect(screen.queryByText(/inner and case combinations/)).not.toBeInTheDocument()
  })
})
