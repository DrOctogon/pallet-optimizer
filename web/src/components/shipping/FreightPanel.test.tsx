import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { FreightPanel } from './FreightPanel.tsx'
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
  fireEvent.change(screen.getByLabelText('Pickup date'), { target: { value: '2026-11-02' } })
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
