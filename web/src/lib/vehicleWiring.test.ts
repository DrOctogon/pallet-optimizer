import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createProject, downloadReport, getProject, updateProject } from './api.ts'
import { caseReportPdf } from './caseApi.ts'
import { dispatchProjectLoad } from './projectDispatch.ts'
import { useAppStore } from '../state/store.ts'
import { useCaseStore } from '../state/caseStore.ts'
import { VEHICLE_PRESETS } from './vehicleDefaults.ts'
import type { VehicleSettings } from './vehicleSchema.ts'

const settings: VehicleSettings = { vehicle: VEHICLE_PRESETS[0]!, gap_mm: 12, allow_rotation: false, rank_by_vehicle: true }
beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
})
afterEach(() => vi.unstubAllGlobals())

it.each(['pallet', 'case'] as const)('%s real project/PDF clients carry vehicle_load on the wire and dispatch restores it', async mode => {
  const inputs = mode === 'pallet' ? useAppStore.getState().inputs : useCaseStore.getState().inputs
  const payload = { name: 'Vehicle project', unit_system: 'metric' as const, inputs, selected_solution_key: 'selection', vehicle_load: settings }
  const project = { ...payload, id: 'project', version: 1, created_at: '', updated_at: '' }
  const fetchMock = vi.fn().mockImplementation(async (url: string) => url.endsWith('.pdf') ? new Response('pdf') : new Response(JSON.stringify(project)))
  vi.stubGlobal('fetch', fetchMock)
  const created = await createProject(payload)
  expect(created.vehicle_load).toEqual(settings)
  expect(JSON.parse(fetchMock.mock.calls[0]![1].body)).toEqual(payload)
  await updateProject('project', { ...payload, version: 1 })
  expect(JSON.parse(fetchMock.mock.calls[1]![1].body).vehicle_load).toEqual(settings)
  const opened = await getProject('project')
  dispatchProjectLoad(opened)
  expect(useAppStore.getState().mode).toBe(mode)
  expect(useAppStore.getState().unitSystem).toBe('metric')
  expect((mode === 'pallet' ? useAppStore.getState() : useCaseStore.getState()).vehicleLoad).toEqual(settings)
  if (inputs.mode === 'single_sku_case') await downloadReport({ inputs, solution_key: 'selection', unit_system: 'metric', vehicle_load: settings })
  else await caseReportPdf({ inputs, candidate_key: 'selection', unit_system: 'metric', vehicle_load: settings })
  expect(JSON.parse(fetchMock.mock.calls[3]![1].body).vehicle_load).toEqual(settings)
})

it.each(['pallet', 'case'] as const)('%s old project without vehicle_load clears previous vehicle settings', async mode => {
  useAppStore.getState().setVehicleLoad(settings)
  useCaseStore.getState().setVehicleLoad(settings)
  const inputs = mode === 'pallet' ? useAppStore.getState().inputs : useCaseStore.getState().inputs
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: 'old', name: 'Old project', unit_system: 'imperial', inputs, selected_solution_key: null, version: 1, created_at: '', updated_at: '' }))))
  dispatchProjectLoad(await getProject('old'))
  expect((mode === 'pallet' ? useAppStore.getState() : useCaseStore.getState()).vehicleLoad).toBeNull()
})
