import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { SolutionTable } from '../SolutionTable.tsx'
import { CandidateTable } from '../case/CandidateTable.tsx'
import { RankByVehicleSwitch } from './RankByVehicleSwitch.tsx'
import { useAppStore } from '../../state/store.ts'
import { useCaseStore } from '../../state/caseStore.ts'
import { makeResult, makeSolution, makeCaseDesignResultV3 } from '../../test/factories.ts'
import { makeCandidateV3 } from '../../test/caseFactories.ts'
import { VEHICLE_PRESETS } from '../../lib/vehicleDefaults.ts'
import type { VehicleLoadResult, VehicleSettings } from '../../lib/vehicleSchema.ts'

// Phase 6: CandidateTable fetches parcel estimates via `useEstimate` (a TanStack query).
// Vehicle ranking doesn't involve shipping, so stub it to "no estimate yet", the same
// way CandidateTable.test.tsx does, instead of mounting a QueryClientProvider.
vi.mock('../../lib/shippingApi.ts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/shippingApi.ts')>()
  return { ...actual, useEstimate: () => ({ data: undefined, isLoading: false, error: null, fingerprint: null }) }
})

const settings: VehicleSettings = { vehicle: VEHICLE_PRESETS[0]!, gap_mm: 0, allow_rotation: true, rank_by_vehicle: true }
const keys = ['zero', 'first', 'tie', 'low']
const ranking: VehicleLoadResult = {
  schema_version: 1, solver_version: '0.1.0', layouts: {}, meta: { distinct_footprints: 4, pool_degraded: false, timings_ms: {} },
  loads: keys.map(key => ({ key, count: key === 'zero' ? 0 : 2, floor_count: 2, payload_count: 10, units_per_vehicle: key === 'zero' ? 0 : key === 'low' ? 10 : 20, limiting: key === 'zero' ? 'height' : 'floor', reason: key === 'zero' ? 'TOO_TALL' : null, turned_count: 0, orientations: 'both', payload_used_kg: 100, payload_used_frac: 0.1, floor_used_frac: 0.1, cube_used_frac: 0.1, layout_key: null })),
}
const loads = keys.map(key => ({ key, length_mm: 1200, width_mm: 1000, height_mm: 2800, gross_weight_kg: 100, units: 10 }))
beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  useAppStore.getState().setUnitSystem('metric')
})
afterEach(cleanup)

it.each(['pallet', 'case'] as const)('%s ranks descending, preserves existing ties and puts count-zero last with an accessible reason', mode => {
  const props = { vehicleRanking: ranking, vehicleLoads: loads, vehicleSettings: settings }
  if (mode === 'pallet') {
    render(<SolutionTable result={makeResult(keys.map((key, index) => makeSolution({ solution_key: key, cases_per_pallet: index + 2 })))} {...props} />)
  } else {
    render(<CandidateTable result={makeCaseDesignResultV3({ candidates: keys.map((key, index) => makeCandidateV3({ candidate_key: key, rank: index + 1 })) })} {...props} />)
  }
  const table = screen.getByTestId(mode === 'pallet' ? 'solution-table' : 'candidate-table')
  const rowKeys = () => within(table).getAllByRole('row').slice(1).map(row => row.getAttribute('data-testid'))
  const prefix = mode === 'pallet' ? 'solution-row-' : 'candidate-row-'
  expect(rowKeys()).toEqual(['first', 'tie', 'low', 'zero'].map(key => prefix + key))
  const zeroCell = within(screen.getByTestId(prefix + 'zero')).getByTestId('cell-pallets_per_vehicle')
  expect(zeroCell).toHaveTextContent('—')
  const reason = 'This load is 2,800 mm tall; the vehicle is 2,393 mm inside.'
  expect(zeroCell).toHaveAttribute('title', reason)
  expect(zeroCell).toHaveAttribute('aria-description', reason)
  expect(within(table).getByRole('columnheader', { name: 'Units/vehicle' })).toHaveAttribute('aria-sort', 'descending')
  // Change the secondary sort; vehicle totals stay primary, including the zero group.
  fireEvent.click(within(table).getByRole('button', { name: mode === 'pallet' ? 'Cases/pallet' : 'Rank' }))
  if (mode === 'case') fireEvent.click(within(table).getByRole('button', { name: 'Rank' }))
  expect(rowKeys()).toEqual(['tie', 'first', 'low', 'zero'].map(key => prefix + key))
})

it('the rank switch is absent until a vehicle is selected', () => {
  render(<RankByVehicleSwitch settings={null} onChange={() => { throw new Error('not reachable') }} error={null} />)
  expect(screen.queryByRole('switch')).not.toBeInTheDocument()
})
