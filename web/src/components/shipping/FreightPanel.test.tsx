import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { FreightPanel } from './FreightPanel.tsx'
import { shipDateWindow } from './LaneForm.tsx'
import { useShippingStore } from '../../state/shippingStore.ts'
import { useAppStore } from '../../state/store.ts'
import { CARRIERS_LIST, F1_HANDLING_UNIT, FREIGHT_QUOTE_RESULT } from '../../test/shippingFixtures.ts'
import { ApiError } from '../../lib/api.ts'
import * as shippingApi from '../../lib/shippingApi.ts'
import type { EstimateResult, FreightHandlingUnitIn, OrderParcelPackageIn, QuoteFreightResult } from '../../lib/shippingSchema.ts'

vi.mock('../../lib/shippingApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/shippingApi.ts')>()
  return { ...actual, useCarriers: vi.fn(), useLanes: vi.fn(), useFreightQuote: vi.fn(), useEstimate: vi.fn() }
})

function mockCarriers(carriers = CARRIERS_LIST) {
  vi.mocked(shippingApi.useCarriers).mockReturnValue({
    data: carriers,
    isLoading: false,
    error: null,
    put: vi.fn(),
    remove: vi.fn(),
    test: vi.fn(),
    isPutPending: false,
    isRemovePending: false,
    isTestPending: false,
  })
}

function mockLanes() {
  vi.mocked(shippingApi.useLanes).mockReturnValue({ data: [], isLoading: false, error: null, save: vi.fn(), remove: vi.fn() })
}

const HANDLING_ESTIMATE: EstimateResult = {
  schema_version: 1,
  rules_effective_from: '2026-07-12',
  packages: [],
  handling_units: [F1_HANDLING_UNIT],
  shipment: FREIGHT_QUOTE_RESULT.estimate.shipment,
}

function mockEstimate(result: EstimateResult | undefined = HANDLING_ESTIMATE) {
  vi.mocked(shippingApi.useEstimate).mockReturnValue({ data: result, isLoading: false, error: null, fingerprint: 'fp' })
}

function mockFreightQuote(mutateAsync: ReturnType<typeof vi.fn>) {
  vi.mocked(shippingApi.useFreightQuote).mockReturnValue({
    mutateAsync,
    mutate: vi.fn(),
    isPending: false,
    isError: false,
    error: null,
    data: undefined,
    reset: vi.fn(),
  } as unknown as ReturnType<typeof shippingApi.useFreightQuote>)
}

const HU: FreightHandlingUnitIn[] = [{ ref: 's1', length_mm: 1219.2, width_mm: 1016, height_mm: 1500, weight_kg: 600, count: 5, stackable: false }]

async function fillLane(user: ReturnType<typeof userEvent.setup>) {
  await user.clear(screen.getByLabelText('Ship from ZIP'))
  await user.type(screen.getByLabelText('Ship from ZIP'), '93101')
  await user.clear(screen.getByLabelText('Ship to ZIP'))
  await user.type(screen.getByLabelText('Ship to ZIP'), '10001')
  fireEvent.change(screen.getByLabelText('Pickup date'), { target: { value: shipDateWindow().min } })
}

beforeEach(() => {
  useShippingStore.setState(useShippingStore.getInitialState(), true)
  useAppStore.setState(useAppStore.getInitialState(), true)
  mockCarriers()
  mockLanes()
  mockEstimate()
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('FreightPanel — handling units and shipment summary (spec §2.3)', () => {
  it('shows dims, density, linear ft and trucks (basis label) from the estimate', () => {
    mockFreightQuote(vi.fn())
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    expect(screen.getByTestId('handling-unit-table')).toHaveTextContent('100') // NMFC class
    expect(screen.getByTestId('shipment-summary')).toHaveTextContent('26.7 ft')
    expect(screen.getByTestId('shipment-summary')).toHaveTextContent('1 truck')
  })

  it('shows the "Truckload may be cheaper" suggestion when ftl_suggested', () => {
    mockFreightQuote(vi.fn())
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    expect(screen.getByText('Truckload may be cheaper')).toBeInTheDocument()
  })
})

describe('FreightPanel — no automatic quoting', () => {
  it('never calls useFreightQuote on render or an input change', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(FREIGHT_QUOTE_RESULT)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    expect(mutateAsync).not.toHaveBeenCalled()
    await fillLane(user)
    expect(mutateAsync).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(mutateAsync).toHaveBeenCalledTimes(1))
  })
})

describe('FreightPanel — not connected', () => {
  it('shows "Not connected" and opens the Carriers dialog', async () => {
    mockCarriers([])
    mockFreightQuote(vi.fn())
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    expect(screen.getByTestId('freight-not-connected')).toHaveTextContent('Not connected')
    await user.click(screen.getByRole('button', { name: 'Open Carriers' }))
    expect(useShippingStore.getState().carriersOpen).toBe(true)
  })
})

describe('FreightPanel — FTL request rule (spec §1.3, §2.3)', () => {
  it('does not request ftl below 6 pallets and below 10,000 lb', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(FREIGHT_QUOTE_RESULT)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    // count 5, weight_kg 600 -> ~6,614 lb total, 5 pallets: below both thresholds.
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(mutateAsync).toHaveBeenCalled())
    expect(mutateAsync.mock.calls[0]![0].modes).toEqual(['ltl'])
  })

  it('requests ftl at exactly 6 pallets', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(FREIGHT_QUOTE_RESULT)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    const sixPallets: FreightHandlingUnitIn[] = [{ ...HU[0]!, count: 6 }]
    render(<FreightPanel tool="pallet" handlingUnits={sixPallets} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(mutateAsync).toHaveBeenCalled())
    expect(mutateAsync.mock.calls[0]![0].modes).toEqual(['ltl', 'ftl'])
  })

  it('requests ftl at or over 10,000 lb even under 6 pallets', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(FREIGHT_QUOTE_RESULT)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    const heavy: FreightHandlingUnitIn[] = [{ ...HU[0]!, count: 5, weight_kg: 1000 }] // 5*2204.6 = 11,023 lb
    render(<FreightPanel tool="pallet" handlingUnits={heavy} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(mutateAsync).toHaveBeenCalled())
    expect(mutateAsync.mock.calls[0]![0].modes).toEqual(['ltl', 'ftl'])
  })

  it('"Also quote truckload" forces ftl below both thresholds', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(FREIGHT_QUOTE_RESULT)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    await user.click(screen.getByLabelText('Also quote truckload'))
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(mutateAsync).toHaveBeenCalled())
    expect(mutateAsync.mock.calls[0]![0].modes).toEqual(['ltl', 'ftl'])
  })
})

describe('FreightPanel — LTL/FTL result tables and gated placeholders (spec §3.1a, §1.4)', () => {
  it('shows the RateTable for LTL lines returned', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(FREIGHT_QUOTE_RESULT)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(screen.getByTestId('freight-result')).toBeInTheDocument())
    expect(screen.getByText('FedEx Freight Priority')).toBeInTheDocument()
  })

  it('shows the exact gated placeholder text when the LTL/FTL table is empty and a connected provider is gated', async () => {
    const gatedResult: QuoteFreightResult = { ...FREIGHT_QUOTE_RESULT, ltl: [], ftl: [], errors: [] }
    const mutateAsync = vi.fn().mockResolvedValue(gatedResult)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    // 8 pallets from the fixture's own estimate -> ftl is requested too.
    render(<FreightPanel tool="pallet" handlingUnits={[{ ...HU[0]!, count: 8 }]} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(screen.getByTestId('freight-result')).toBeInTheDocument())
    expect(screen.getByText('FedEx Freight: available after connection setup')).toBeInTheDocument()
    expect(screen.getByText('Live truckload quotes: available after Loadsmart API access')).toBeInTheDocument()
  })

  // R30b: the gated placeholder above is the ONLY place `provider_not_available` shows —
  // it must not also render as a red error bullet, duplicating the same information with
  // alarming styling for a state that isn't actually an error (spec §3.1a: "the row still
  // saves credentials ... quote requests return provider_not_available").
  it('does not duplicate provider_not_available as a red error bullet alongside the gated placeholder (R30b)', async () => {
    const gatedResult: QuoteFreightResult = {
      ...FREIGHT_QUOTE_RESULT,
      ltl: [],
      ftl: [],
      errors: [
        { provider: 'fedex', code: 'provider_not_available', message: 'FedEx Freight: available after connection setup', mode: 'ltl', package_ref: null, retry_after_s: null },
        { provider: 'loadsmart', code: 'provider_not_available', message: 'Live truckload quotes: available after Loadsmart API access', mode: 'ftl', package_ref: null, retry_after_s: null },
      ],
    }
    const mutateAsync = vi.fn().mockResolvedValue(gatedResult)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={[{ ...HU[0]!, count: 8 }]} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(screen.getByTestId('freight-result')).toBeInTheDocument())
    expect(screen.queryByTestId('freight-errors')).not.toBeInTheDocument()
    // The neutral placeholder text is still shown exactly once, via the gated-provider path.
    expect(screen.getAllByText('FedEx Freight: available after connection setup')).toHaveLength(1)
    expect(screen.getAllByText('Live truckload quotes: available after Loadsmart API access')).toHaveLength(1)
  })

  // A real (non-gated) error must still render as an error bullet.
  it('still shows a real (non-gated) error as a red error bullet', async () => {
    const mixedResult: QuoteFreightResult = {
      ...FREIGHT_QUOTE_RESULT,
      errors: [{ provider: 'fedex', code: 'auth_failed', message: 'FedEx credentials rejected', mode: 'ltl', package_ref: null, retry_after_s: null }],
    }
    const mutateAsync = vi.fn().mockResolvedValue(mixedResult)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(screen.getByTestId('freight-errors')).toHaveTextContent('fedex — auth_failed: FedEx credentials rejected'))
  })
})

describe('FreightPanel — parcel mode availability (spec §1.3)', () => {
  const PALLET_PARCEL: OrderParcelPackageIn[] = [{ ref: 'case', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 12, units_per_case: 1, count: 40 }]

  it('shows "Parcel: not available for this order (<reason>)" with more than 10 distinct sizes', () => {
    mockFreightQuote(vi.fn())
    const tooMany: OrderParcelPackageIn[] = Array.from({ length: 11 }, (_, i) => ({
      ref: `s${i}`,
      length_mm: 100,
      width_mm: 100,
      height_mm: 100,
      weight_kg: 1,
      units_per_case: 1,
      count: 1,
    }))
    render(<FreightPanel tool="mixed" handlingUnits={HU} parcelPackages={tooMany} />)
    expect(screen.getByText('Parcel: not available for this order (more than 10 distinct case sizes).')).toBeInTheDocument()
  })

  it('includes parcel_packages in the request when available', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(FREIGHT_QUOTE_RESULT)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={HU} parcelPackages={PALLET_PARCEL} totalUnits={40} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(mutateAsync).toHaveBeenCalled())
    expect(mutateAsync.mock.calls[0]![0].parcel_packages).toEqual(PALLET_PARCEL)
    expect(mutateAsync.mock.calls[0]![0].total_units).toBe(40)
  })
})

describe('FreightPanel — compare modes', () => {
  it('shows the CompareModes strip from the result', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(FREIGHT_QUOTE_RESULT)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={[{ ...HU[0]!, count: 8 }]} totalUnits={8} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(screen.getByTestId('compare-modes')).toBeInTheDocument())
    expect(within(screen.getByTestId('compare-chip-parcel')).getByText(/Parcel — \$8\.20\/unit \(estimate, 8 × single-case rate\)/)).toBeInTheDocument()
  })
})

describe('FreightPanel — hazmat, 429, stale, footer', () => {
  it('shows the hazmat refusal message and no carrier call is made for the hazmat flag', async () => {
    const hazmatResult: QuoteFreightResult = {
      ...FREIGHT_QUOTE_RESULT,
      ltl: [],
      ftl: [],
      parcel: null,
      errors: [{ provider: null, code: 'hazmat_unsupported', message: "Hazmat shipments aren't supported yet — get a quote directly from the carrier.", mode: null, package_ref: null, retry_after_s: null }],
    }
    const mutateAsync = vi.fn().mockResolvedValue(hazmatResult)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    await fillLane(user)
    await user.click(screen.getByLabelText('Hazmat contents'))
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(screen.getByText(/Hazmat shipments aren't supported yet/)).toBeInTheDocument())
  })

  it('maps a 429 response to the friendly busy message', async () => {
    const mutateAsync = vi.fn().mockRejectedValue(new ApiError(429, { error: 'quotes_busy' }, 'quotes_busy'))
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Too many quote requests at once — try again in a moment.'))
  })

  it('dims the result and shows "Inputs changed — quote again" after editing an input', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(FREIGHT_QUOTE_RESULT)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(screen.getByTestId('freight-result')).toBeInTheDocument())
    expect(screen.queryByText('Inputs changed — quote again')).not.toBeInTheDocument()
    await user.clear(screen.getByLabelText('Ship to ZIP'))
    await user.type(screen.getByLabelText('Ship to ZIP'), '94105')
    expect(screen.getByText('Inputs changed — quote again')).toBeInTheDocument()
  })

  it('shows the exact footer text', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(FREIGHT_QUOTE_RESULT)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(screen.getByTestId('freight-result')).toBeInTheDocument())
    const footer = screen.getByText(/^Quotes are estimates from your carrier accounts at/)
    expect(footer.textContent).toMatch(
      /^Quotes are estimates from your carrier accounts at .+\. They exclude insurance, signature and other options not shown\. Final charges are set by the carrier\.$/,
    )
  })
})

describe('FreightPanel — as-quoted request, not the live form (R29, T15 concern)', () => {
  it('keeps showing the Truckload section after unticking "Also quote truckload" post-quote (marks stale instead of hiding it)', async () => {
    const mutateAsync = vi.fn().mockResolvedValue(FREIGHT_QUOTE_RESULT)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    // Below both FTL thresholds on its own — only "Also quote truckload" requests it.
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    await user.click(screen.getByLabelText('Also quote truckload'))
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(mutateAsync).toHaveBeenCalled())
    expect(mutateAsync.mock.calls[0]![0].modes).toEqual(['ltl', 'ftl'])
    await waitFor(() => expect(screen.getByText('Full truckload, dry van')).toBeInTheDocument())

    // Untick it now that the quote already included FTL.
    await user.click(screen.getByLabelText('Also quote truckload'))

    // The section stays visible — the result still has real FTL lines from the as-quoted
    // request — and the input change is reflected as staleness, not as a vanished section.
    expect(screen.getByText('Full truckload, dry van')).toBeInTheDocument()
    expect(screen.getByText('Inputs changed — quote again')).toBeInTheDocument()
  })

  it('does not show a Truckload section for a quote that never requested ftl, even if the checkbox is later ticked', async () => {
    const ltlOnlyResult: QuoteFreightResult = { ...FREIGHT_QUOTE_RESULT, ftl: [], compare: FREIGHT_QUOTE_RESULT.compare.filter((c) => c.mode !== 'ftl') }
    const mutateAsync = vi.fn().mockResolvedValue(ltlOnlyResult)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(mutateAsync).toHaveBeenCalled())
    expect(mutateAsync.mock.calls[0]![0].modes).toEqual(['ltl'])
    await waitFor(() => expect(screen.getByTestId('freight-result')).toBeInTheDocument())
    expect(screen.queryByText('Truckload')).not.toBeInTheDocument()

    // Ticking it now only affects the *next* request — the current (as-quoted) result
    // genuinely never asked for FTL, so there's nothing to show; staleness still fires.
    await user.click(screen.getByLabelText('Also quote truckload'))
    expect(screen.queryByText('Truckload')).not.toBeInTheDocument()
    expect(screen.getByText('Inputs changed — quote again')).toBeInTheDocument()
  })
})

describe('FreightPanel — Parcel table per-SKU cost-per-unit (R30a)', () => {
  it('divides each Parcel line by its own as-quoted package count x units_per_case, not a flat divisor', async () => {
    const twoSkuParcel: OrderParcelPackageIn[] = [
      { ref: 'sku-a', length_mm: 300, width_mm: 200, height_mm: 150, weight_kg: 5, units_per_case: 1, count: 10 },
      { ref: 'sku-b', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 12, units_per_case: 1, count: 5 },
    ]
    const twoSkuResult: QuoteFreightResult = {
      ...FREIGHT_QUOTE_RESULT,
      parcel: {
        lines: [
          { ...FREIGHT_QUOTE_RESULT.parcel!.lines[0]!, package_ref: 'sku-a', amount_cents: 2000 },
          { ...FREIGHT_QUOTE_RESULT.parcel!.lines[0]!, package_ref: 'sku-b', amount_cents: 1500 },
        ],
        total_cents: 3500,
        count_note: '15 x single-parcel rate (estimate)',
      },
    }
    const mutateAsync = vi.fn().mockResolvedValue(twoSkuResult)
    mockFreightQuote(mutateAsync)
    const user = userEvent.setup()
    render(<FreightPanel tool="mixed" handlingUnits={HU} parcelPackages={twoSkuParcel} totalUnits={15} />)
    await fillLane(user)
    await user.click(screen.getByRole('button', { name: 'Get freight quotes' }))
    await waitFor(() => expect(screen.getByTestId('freight-result')).toBeInTheDocument())

    const rows = screen.getAllByTestId(/^rate-line-\d+$/)
    const parcelRows = rows.filter((r) => within(r).queryByText(/sku-a|sku-b/))
    expect(parcelRows).toHaveLength(2)
    const skuARow = parcelRows.find((r) => within(r).queryByText('sku-a'))!
    const skuBRow = parcelRows.find((r) => within(r).queryByText('sku-b'))!
    expect(within(skuARow).getByText(/\/unit$/)).toHaveTextContent('$2.00/unit') // 2000 / (10*1)
    expect(within(skuBRow).getByText(/\/unit$/)).toHaveTextContent('$3.00/unit') // 1500 / (5*1)

    // R30c: the count note is the table's caption, not a stray paragraph above it.
    expect(screen.queryByText('15 x single-parcel rate (estimate)', { selector: 'p' })).not.toBeInTheDocument()
    expect(screen.getByText('15 x single-parcel rate (estimate)').tagName).toBe('CAPTION')
  })
})

describe('FreightPanel — accessible names on every input (self-check)', () => {
  it('every lane/accessorial/hazmat/truckload input has an accessible name', () => {
    mockFreightQuote(vi.fn())
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    for (const name of ['Ship from ZIP', 'Ship to ZIP', 'Pickup date', 'Hazmat contents', 'Also quote truckload', 'Liftgate pickup', 'Appointment']) {
      expect(screen.getByLabelText(name)).toBeInTheDocument()
    }
  })

  it('Tab order reaches the "Get freight quotes" button', async () => {
    mockFreightQuote(vi.fn())
    const user = userEvent.setup()
    render(<FreightPanel tool="pallet" handlingUnits={HU} />)
    await fillLane(user) // a disabled button is skipped from the Tab sequence entirely
    screen.getByLabelText('Ship from ZIP').focus()
    for (let i = 0; i < 25 && document.activeElement?.textContent !== 'Get freight quotes'; i++) {
      await user.tab()
    }
    expect(screen.getByRole('button', { name: 'Get freight quotes' })).toHaveFocus()
  })
})
