import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { VehicleViewer3D } from './VehicleViewer3D.tsx'
import { Viewer3D } from '../Viewer3D.tsx'
import { CaseViewer3D } from '../case/CaseViewer3D.tsx'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { useVehicleLoad } from '../../lib/useVehicleLoad.ts'
import { useSolve } from '../../lib/useSolve.ts'
import { VEHICLE_PRESETS } from '../../lib/vehicleDefaults.ts'
import { starterInputs, FALLBACK_PALLETS } from '../../lib/defaults.ts'
import { makeSolution, makeResult } from '../../test/factories.ts'
import { solveRequest } from '../../lib/api.ts'

vi.mock('../../lib/useSolve.ts', () => ({ useSolve: vi.fn(() => ({ isCurrent: true })) }))
vi.mock('../../lib/useVehicleLoad.ts', () => ({ useVehicleLoad: vi.fn(() => ({ isCurrent: false, error: null, isFetching: false })) }))
vi.mock('./VehiclePicker.tsx', () => ({ VehiclePicker: () => <div>Vehicle picker</div> }))
vi.mock('../../lib/api.ts', async importOriginal => ({ ...await importOriginal<typeof import('../../lib/api.ts')>(), solveRequest: vi.fn() }))
const inputs = starterInputs('metric', FALLBACK_PALLETS[0]!)
const settings = { vehicle: VEHICLE_PRESETS[4]!, gap_mm: 0, allow_rotation: true, rank_by_vehicle: false }
function wrapper({ children }: { children: React.ReactNode }) { return <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{children}</QueryClientProvider> }
beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  vi.mocked(solveRequest).mockResolvedValue(makeResult())
  vi.mocked(useVehicleLoad).mockClear().mockReturnValue({ isCurrent: false, error: null, isFetching: false })
  vi.mocked(useSolve).mockReturnValue({ isCurrent: true, enabled: true, isFetching: false, error: null })
})
afterEach(cleanup)

describe('VehicleViewer3D', () => {
  it('shows a dashed empty floor with no summary or active request when no vehicle is picked', () => {
    render(<VehicleViewer3D solution={makeSolution()} inputs={inputs} settings={null} onSettingsChange={() => {}} unitSystem="metric" />, { wrapper })
    expect(screen.getByText('Pick a vehicle to see how many pallets fit')).toBeInTheDocument()
    expect(screen.getByTestId('vehicle-empty')).toHaveStyle({ borderStyle: 'dashed' })
    expect(screen.queryByTestId('vehicle-summary')).not.toBeInTheDocument()
    expect(useVehicleLoad).toHaveBeenLastCalledWith(null)
  })
  it('requests exactly the selected load and updates its key, units and dimensions', () => {
    const props = { inputs, settings, onSettingsChange: () => {}, unitSystem: 'metric' as const }
    const { rerender } = render(<VehicleViewer3D {...props} solution={makeSolution()} />, { wrapper })
    expect(vi.mocked(useVehicleLoad).mock.lastCall![0]!.loads).toEqual([{ key: 'H|column|column', length_mm: inputs.pallet.length_mm, width_mm: inputs.pallet.width_mm, height_mm: 406.4, gross_weight_kg: 41.75806428, units: 2 }])
    rerender(<VehicleViewer3D {...props} solution={makeSolution({ solution_key: 'new', load_length_mm: 1500 })} loadKey="candidate-new" units={48} />)
    expect(vi.mocked(useVehicleLoad).mock.lastCall![0]!.loads[0]).toMatchObject({ key: 'candidate-new', length_mm: 1500, units: 48 })
    expect(screen.getByRole('status')).toHaveTextContent('Updating…')
    rerender(<VehicleViewer3D {...props} solution={makeSolution()} isCurrent={false} />)
    expect(useVehicleLoad).toHaveBeenLastCalledWith(null)
  })
  it('masks stale vehicle results and sends no load for a stale source pallet solve', () => {
    const data = { schema_version: 1 as const, solver_version: '0.1.0', loads: [{ key: 'H|column|column', count: 30, floor_count: 30, payload_count: 34, units_per_vehicle: 60, limiting: 'floor' as const, reason: null, turned_count: 30, orientations: 'both' as const, payload_used_kg: 15621.6, payload_used_frac: 0.86, floor_used_frac: 0.9, cube_used_frac: 0.5, layout_key: null }], layouts: {}, meta: { distinct_footprints: 1, pool_degraded: false, timings_ms: {} } }
    vi.mocked(useVehicleLoad).mockReturnValue({ data, isCurrent: false, error: null, isFetching: true })
    useAppStore.setState({ palletView: 'vehicle', vehicleLoad: settings })
    const { rerender } = render(<Viewer3D solution={makeSolution()} inputs={inputs} />, { wrapper })
    expect(screen.getByRole('status')).toHaveTextContent('Updating…')
    expect(screen.queryByText(/30 pallets/)).not.toBeInTheDocument()
    vi.mocked(useSolve).mockReturnValue({ isCurrent: false, enabled: true, error: null, isFetching: true })
    rerender(<Viewer3D solution={makeSolution()} inputs={{ ...inputs }} />)
    expect(useVehicleLoad).toHaveBeenLastCalledWith(null)
  })
  it('updates the canonical request immediately for gap, vehicle and rotation edits', () => {
    const props = { inputs, solution: makeSolution(), onSettingsChange: () => {}, unitSystem: 'metric' as const }
    const { rerender } = render(<VehicleViewer3D {...props} settings={settings} />, { wrapper })
    const edited = { ...settings, vehicle: VEHICLE_PRESETS[0]!, gap_mm: 25, allow_rotation: false }
    rerender(<VehicleViewer3D {...props} settings={edited} />)
    expect(vi.mocked(useVehicleLoad).mock.lastCall![0]).toMatchObject({ vehicle: edited.vehicle, gap_mm: 25, allow_rotation: false })
  })
  it('pallet tool toggles its own persisted view before the WebGL fallback', async () => {
    render(<Viewer3D solution={makeSolution()} inputs={inputs} />, { wrapper })
    await userEvent.click(screen.getByRole('button', { name: 'On vehicle' }))
    expect(useAppStore.getState().palletView).toBe('vehicle')
    expect(screen.getByText('Pick a vehicle to see how many pallets fit')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'On pallet' }))
    expect(useAppStore.getState().palletView).toBe('pallet')
  })
  it('case designer offers On vehicle and solves the selected candidate pallet without a nested pallet toggle', async () => {
    const caseInputs = useCaseStore.getState().inputs
    const candidate = { candidate_key: 'candidate', pallet_case: inputs.case, pallet: { solution_key: 'H|column|column' }, arrangement: { nx: 1, ny: 1, nz: 1, product_axes: ['L', 'W', 'H'] as ['L', 'W', 'H'] }, inside_mm: { length: 400, width: 300, height: 250 }, outside_mm: { length: 408, width: 308, height: 266 }, units_per_case: 12 }
    render(<CaseViewer3D candidate={candidate} product={caseInputs.product} caseSpec={caseInputs.case} />, { wrapper })
    await userEvent.click(screen.getByRole('button', { name: 'On vehicle' }))
    expect(useCaseStore.getState().view).toBe('vehicle')
    await vi.waitFor(() => expect(solveRequest).toHaveBeenCalled())
    expect(screen.getByText('Pick a vehicle to see how many pallets fit')).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: 'On pallet' })).toHaveLength(1)
  })
})
