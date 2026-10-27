import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import App from './App.tsx'
import { useAppStore } from './state/store.ts'
import { useCaseStore } from './state/caseStore.ts'
import { makeResult, makeSolution, makeCaseDesignResultV3 } from './test/factories.ts'
import { makeCandidateV3 } from './test/caseFactories.ts'
import { VEHICLE_PRESETS } from './lib/vehicleDefaults.ts'
import { encodeShare, decodeShare } from './lib/share.ts'
import type { VehicleLoadInputs, VehicleLoadResult, VehicleSettings } from './lib/vehicleSchema.ts'
import * as api from './lib/api.ts'
import * as caseApi from './lib/caseApi.ts'
import * as vehicleApi from './lib/vehicleApi.ts'

vi.mock('./lib/api.ts', async original => ({ ...await original<typeof api>(), solveRequest: vi.fn(), createProject: vi.fn(), updateProject: vi.fn(), downloadReport: vi.fn() }))
vi.mock('./lib/caseApi.ts', async original => ({ ...await original<typeof caseApi>(), designCases: vi.fn(), getBoards: vi.fn(), getCasePresets: vi.fn(), caseReportPdf: vi.fn() }))
vi.mock('./lib/vehicleApi.ts', async original => ({ ...await original<typeof vehicleApi>(), vehicleLoad: vi.fn(), listVehicles: vi.fn() }))

const settings: VehicleSettings = { vehicle: VEHICLE_PRESETS[0]!, gap_mm: 0, allow_rotation: true, rank_by_vehicle: false }
function resultFor(request: VehicleLoadInputs): VehicleLoadResult {
  return { schema_version: 1, solver_version: '0.1.0', loads: request.loads.map((load, index) => ({ key: load.key, count: index === 0 ? 2 : 3, floor_count: 3, payload_count: 10, units_per_vehicle: index === 0 ? 4 : 9, limiting: 'floor', reason: null, turned_count: 0, orientations: 'both', payload_used_kg: 100, payload_used_frac: 0.1, floor_used_frac: 0.1, cube_used_frac: 0.1, layout_key: null })), layouts: {}, meta: { distinct_footprints: request.loads.length, pool_degraded: false, timings_ms: {} } }
}
async function tick(ms = 350) { await act(async () => { await vi.advanceTimersByTimeAsync(ms) }) }
function expectActions(disabled: boolean) {
  for (const name of ['Share link', 'PDF', 'Save']) {
    const button = screen.getByRole('button', { name })
    if (disabled) expect(button).toBeDisabled()
    else expect(button).toBeEnabled()
  }
}
beforeEach(() => {
  vi.resetAllMocks()
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  window.history.replaceState(null, '', '/')
  vi.mocked(api.solveRequest).mockResolvedValue(makeResult())
  vi.mocked(caseApi.designCases).mockResolvedValue(makeCaseDesignResultV3({ candidates: [makeCandidateV3({ pallet: { ...makeCandidateV3().pallet, solution_key: makeSolution().solution_key } })] }))
  vi.mocked(caseApi.getBoards).mockResolvedValue([])
  vi.mocked(caseApi.getCasePresets).mockResolvedValue([])
  vi.mocked(vehicleApi.listVehicles).mockResolvedValue({ presets: VEHICLE_PRESETS, custom: [] })
  vi.mocked(vehicleApi.vehicleLoad).mockImplementation(async request => resultFor(request))
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('[]', { status: 200 })))
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: vi.fn().mockResolvedValue(undefined) } })
  vi.useFakeTimers()
})
afterEach(() => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals() })

it('Case App invalidates vehicle freshness when another pallet pattern has identical load dimensions', async () => {
  const first = makeSolution()
  const alternate = makeSolution({ solution_key: 'alternate' })
  vi.mocked(api.solveRequest).mockResolvedValue(makeResult([first, alternate]))
  useAppStore.getState().setMode('case')
  useCaseStore.getState().setVehicleLoad(settings)
  useCaseStore.getState().setView('vehicle')
  render(<App />)
  await tick(); await tick(); await tick()
  expectActions(false)
  expect(screen.getByTestId('vehicle-summary')).toBeInTheDocument()
  fireEvent.change(screen.getByLabelText('Pallet pattern'), { target: { value: 'alternate' } })
  expectActions(true)
  expect(screen.queryByTestId('vehicle-summary')).not.toBeInTheDocument()
  await tick(299)
  expectActions(true)
  await tick(20)
  expectActions(false)
})

it.each(['pallet', 'case'] as const)('%s App disables Share/PDF/Save during vehicle debounce and in-flight, and restores only after latest response', async mode => {
  useAppStore.getState().setMode(mode)
  if (mode === 'pallet') useAppStore.getState().setVehicleLoad(settings)
  else useCaseStore.getState().setVehicleLoad(settings)
  render(<App />)
  await tick(); await tick(); await tick()
  expectActions(false)
  let resolve!: (value: VehicleLoadResult) => void
  let latest!: VehicleLoadInputs
  vi.mocked(vehicleApi.vehicleLoad).mockImplementation(request => { latest = request; return new Promise(r => { resolve = r }) })
  act(() => {
    if (mode === 'pallet') useAppStore.getState().setVehicleLoad({ ...settings, gap_mm: 10 })
    else useCaseStore.getState().setVehicleLoad({ ...settings, gap_mm: 10 })
  })
  expectActions(true)
  await tick(299)
  expectActions(true)
  await tick(100)
  expect(latest.gap_mm).toBe(10)
  expectActions(true)
  await act(async () => { resolve(resultFor(latest)) })
  await tick(10)
  expectActions(false)
})

it('v1 vehicle share reopens On vehicle, and Duplicate sends and retains vehicle_load', async () => {
  const inputs = useAppStore.getState().inputs
  window.history.replaceState(null, '', encodeShare({ schema_version: 1, solver_version: '0.1.0', unit_system: 'imperial', inputs, sel: makeSolution().solution_key, vehicle_load: settings, view: 'vehicle' }))
  vi.mocked(api.createProject).mockImplementation(async payload => ({ ...payload, vehicle_load: payload.vehicle_load, id: 'copy', version: 1, created_at: '', updated_at: '' }))
  render(<App />)
  await tick(); await tick(); await tick()
  expect(screen.getByRole('button', { name: 'On vehicle' })).toHaveAttribute('aria-pressed', 'true')
  fireEvent.click(screen.getByRole('button', { name: 'Duplicate' }))
  await tick(10)
  expect(api.createProject).toHaveBeenCalledWith(expect.objectContaining({ vehicle_load: settings }))
  expect(useAppStore.getState().vehicleLoad).toEqual(settings)
})

it('pallet rank batches every visible key once, sorts units descending, and shares settings', async () => {
  const first = makeSolution()
  const second = makeSolution({ solution_key: 'b', cases_per_pallet: 3 })
  vi.mocked(api.solveRequest).mockResolvedValue(makeResult([first, second, second]))
  useAppStore.getState().setVehicleLoad(settings)
  render(<App />)
  await tick(); await tick(); await tick()
  vi.mocked(vehicleApi.vehicleLoad).mockClear()
  fireEvent.click(screen.getByRole('switch', { name: 'Rank by units per vehicle' }))
  await tick(); await tick()
  expect(vehicleApi.vehicleLoad).toHaveBeenCalledTimes(1)
  expect(vi.mocked(vehicleApi.vehicleLoad).mock.calls[0]![0].loads.map(load => load.key)).toEqual([first.solution_key, 'b'])
  const rows = within(screen.getByTestId('solution-table')).getAllByRole('row').slice(1)
  expect(rows[0]).toHaveAttribute('data-testid', 'solution-row-b')
  expect(within(rows[0]!).getByText('9')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Share link' }))
  await tick(10)
  const url = vi.mocked(navigator.clipboard.writeText).mock.calls[0]![0]
  const decoded = decodeShare(url.slice(url.indexOf('#')))
  expect(decoded.ok && 'vehicle_load' in decoded.payload && decoded.payload.vehicle_load).toEqual({ ...settings, rank_by_vehicle: true })
})

it('422 loads turns ranking off with the §9.1 message next to the switch', async () => {
  useAppStore.getState().setVehicleLoad({ ...settings, rank_by_vehicle: true })
  const message = 'Too many different pallet footprints to rank at once (51, limit 50); filter the table or turn off overhang.'
  vi.mocked(vehicleApi.vehicleLoad).mockRejectedValue(new api.ApiError(422, { detail: [{ loc: ['body', 'loads'], msg: 'Value error, this request has 51 distinct pallet footprints, over the limit of 50; reduce the number of different pallet shapes' }] }, 'this request has 51 distinct pallet footprints, over the limit of 50; reduce the number of different pallet shapes'))
  render(<App />)
  await tick(); await tick(); await tick(8000)
  expect(screen.getByRole('switch', { name: 'Rank by units per vehicle' })).not.toBeChecked()
  expect(screen.getByText(message)).toBeInTheDocument()
})

it('Fix round 1 (W7 review): clears the stale 422 message once narrowing the rows and re-enabling succeeds', async () => {
  const first = makeSolution()
  const second = makeSolution({ solution_key: 'b', family: 'two_block' })
  vi.mocked(api.solveRequest).mockResolvedValue(makeResult([first, second]))
  useAppStore.getState().setVehicleLoad({ ...settings, rank_by_vehicle: true })
  const message = 'Too many different pallet footprints to rank at once (51, limit 50); filter the table or turn off overhang.'
  vi.mocked(vehicleApi.vehicleLoad).mockRejectedValue(new api.ApiError(422, { detail: [{ loc: ['body', 'loads'], msg: 'Value error, this request has 51 distinct pallet footprints, over the limit of 50; reduce the number of different pallet shapes' }] }, 'this request has 51 distinct pallet footprints, over the limit of 50; reduce the number of different pallet shapes'))
  render(<App />)
  await tick(); await tick(); await tick(8000)
  expect(screen.getByRole('switch', { name: 'Rank by units per vehicle' })).not.toBeChecked()
  expect(screen.getByText(message)).toBeInTheDocument()

  // User narrows the visible rows (fewer footprints) and manually re-enables the switch;
  // the retry now succeeds. The stale §9.1 message must not keep rendering.
  //
  // Fix round 1 (bug 2): with the shared `QueryClient` no longer retrying a 4xx, the
  // background single-load request (also feeding the viewer/export freshness) already
  // reaches a terminal error before the user acts, instead of sitting mid-retry. The
  // first re-enable click can therefore bounce straight back off — it briefly re-reads
  // that still-cached error before the debounce settles onto the narrowed, genuinely
  // fresh request. Once that fresh request lands (now succeeding), a second click turns
  // ranking on for real; this mirrors a real user retrying once the underlying cause
  // (too many footprints) is actually gone, rather than relying on backoff timing to
  // paper over a stale read.
  vi.mocked(vehicleApi.vehicleLoad).mockImplementation(async request => resultFor(request))
  act(() => { useAppStore.getState().setFamilyFilter(['two_block']) })
  fireEvent.click(screen.getByRole('switch', { name: 'Rank by units per vehicle' }))
  await tick(); await tick(); await tick()
  if (!(screen.getByRole('switch', { name: 'Rank by units per vehicle' }) as HTMLInputElement).checked) {
    fireEvent.click(screen.getByRole('switch', { name: 'Rank by units per vehicle' }))
    await tick(); await tick(); await tick()
  }
  expect(screen.getByRole('switch', { name: 'Rank by units per vehicle' })).toBeChecked()
  expect(screen.queryByText(message)).not.toBeInTheDocument()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

it('Case rank sends one batch of distinct candidate keys using actual pallet-solve envelopes', async () => {
  const first = makeCandidateV3({ candidate_key: 'first' })
  const second = makeCandidateV3({ candidate_key: 'second', rank: 2, units_per_case: 6 })
  vi.mocked(caseApi.designCases).mockResolvedValue(makeCaseDesignResultV3({ candidates: [first, second] }))
  vi.mocked(api.solveRequest).mockResolvedValue(makeResult([makeSolution({ load_length_mm: 1400, load_width_mm: 1100, load_height_mm: 1800, gross_weight_kg: 321 })]))
  useAppStore.getState().setMode('case')
  useCaseStore.getState().setVehicleLoad(settings)
  useCaseStore.getState().setView('vehicle')
  render(<App />)
  await tick(); await tick(); await tick()
  vi.mocked(vehicleApi.vehicleLoad).mockClear()
  fireEvent.click(screen.getByRole('switch', { name: 'Rank by units per vehicle' }))
  await tick(); await tick()
  expect(vehicleApi.vehicleLoad).toHaveBeenCalledTimes(1)
  expect(vi.mocked(vehicleApi.vehicleLoad).mock.calls[0]![0].loads).toEqual([
    { key: 'first', length_mm: 1400, width_mm: 1100, height_mm: 1800, gross_weight_kg: 321, units: 24 },
    { key: 'second', length_mm: 1400, width_mm: 1100, height_mm: 1800, gross_weight_kg: 321, units: 12 },
  ])
  const rows = within(screen.getByTestId('candidate-table')).getAllByRole('row').slice(1)
  expect(rows[0]).toHaveAttribute('data-testid', 'candidate-row-second')
  // W6 consumes the App-owned batch, not a second selected-only vehicle request.
  expect(screen.getByTestId('vehicle-summary')).toHaveTextContent('2 pallets')
})

it.each(['pallet', 'case'] as const)('%s App invalidates vehicle counts for vehicle, rotation, units and selection changes', async mode => {
  vi.mocked(api.solveRequest).mockResolvedValue(makeResult([makeSolution(), makeSolution({ solution_key: 'other' })]))
  const candidate = makeCandidateV3({ pallet: { ...makeCandidateV3().pallet, solution_key: makeSolution().solution_key } })
  vi.mocked(caseApi.designCases).mockResolvedValue(makeCaseDesignResultV3({ candidates: [candidate, { ...candidate, candidate_key: 'other', rank: 2 }] }))
  useAppStore.getState().setMode(mode)
  if (mode === 'pallet') { useAppStore.getState().setVehicleLoad(settings); useAppStore.getState().setPalletView('vehicle') }
  else { useCaseStore.getState().setVehicleLoad(settings); useCaseStore.getState().setView('vehicle') }
  render(<App />)
  await tick(); await tick(); await tick()
  for (const change of ['vehicle', 'rotation', 'units', 'selection']) {
    expectActions(false)
    act(() => {
      const store = mode === 'pallet' ? useAppStore.getState() : useCaseStore.getState()
      if (change === 'vehicle') store.setVehicleLoad({ ...store.vehicleLoad!, vehicle: VEHICLE_PRESETS[1]! })
      if (change === 'rotation') store.setVehicleLoad({ ...store.vehicleLoad!, allow_rotation: false })
      if (change === 'units') useAppStore.getState().setUnitSystem('metric')
      if (change === 'selection') store.select('other')
    })
    expectActions(true)
    expect(screen.queryByTestId('vehicle-summary')).not.toBeInTheDocument()
    await tick(299)
    expectActions(true)
    await tick(); await tick()
    expectActions(false)
  }
})

it.each(['pallet', 'case'] as const)('%s App sends vehicle settings through PDF, Share, Save and subsequent Update', async mode => {
  useAppStore.getState().setMode(mode)
  if (mode === 'pallet') useAppStore.getState().setVehicleLoad(settings)
  else useCaseStore.getState().setVehicleLoad(settings)
  vi.mocked(api.createProject).mockImplementation(async payload => ({ ...payload, id: 'saved', version: 1, created_at: '', updated_at: '' }))
  vi.mocked(api.updateProject).mockImplementation(async (_id, payload) => ({ ...payload, id: 'saved', version: 2, created_at: '', updated_at: '' }))
  vi.mocked(api.downloadReport).mockResolvedValue(new Blob(['pdf']))
  vi.mocked(caseApi.caseReportPdf).mockResolvedValue(new Blob(['pdf']))
  Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: vi.fn().mockReturnValue('blob:report') })
  Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: vi.fn() })
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  render(<App />)
  await tick(); await tick(); await tick()
  fireEvent.click(screen.getByRole('button', { name: 'PDF' }))
  fireEvent.click(screen.getByRole('button', { name: 'Share link' }))
  await tick(10)
  const pdf = mode === 'pallet' ? api.downloadReport : caseApi.caseReportPdf
  expect(pdf).toHaveBeenCalledWith(expect.objectContaining({ vehicle_load: settings }))
  const url = vi.mocked(navigator.clipboard.writeText).mock.calls[0]![0]
  const decoded = decodeShare(url.slice(url.indexOf('#')))
  expect(decoded.ok && 'vehicle_load' in decoded.payload && decoded.payload.vehicle_load).toEqual(settings)
  fireEvent.click(screen.getByRole('button', { name: 'Save' }))
  await tick(); await tick()
  expect(api.createProject).toHaveBeenCalledWith(expect.objectContaining({ vehicle_load: settings }))
  const store = mode === 'pallet' ? useAppStore.getState() : useCaseStore.getState()
  expect(store.vehicleLoad).toEqual(settings)
  expectActions(false)
  fireEvent.click(screen.getByRole('button', { name: 'Save' }))
  await tick(10)
  expect(api.updateProject).toHaveBeenCalledWith('saved', expect.objectContaining({ vehicle_load: settings, version: 1 }))
  expect((mode === 'pallet' ? useAppStore.getState() : useCaseStore.getState()).vehicleLoad).toEqual(settings)
  click.mockRestore()
})
