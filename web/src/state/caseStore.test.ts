import { beforeEach, describe, expect, it } from 'vitest'
import { useCaseStore } from './caseStore.ts'
import { newCaseDesignInputs } from '../lib/caseDefaults.ts'
import { upgradeV2Inputs } from '../lib/caseSchemaV3.ts'
import { newInnerSpec } from '../lib/paperboardDefaults.ts'
import { VEHICLE_PRESETS } from '../lib/vehicleDefaults.ts'
import type { SharePayloadV2, SharePayloadV3 } from '../lib/share.ts'
import type { VehicleSettings } from '../lib/vehicleSchema.ts'

beforeEach(() => {
  useCaseStore.setState(useCaseStore.getInitialState(), true)
})

const vehicleSettings: VehicleSettings = {
  vehicle: VEHICLE_PRESETS[0]!,
  gap_mm: 25,
  allow_rotation: true,
  rank_by_vehicle: false,
}

describe('initial state', () => {
  it('is a fresh case-design project in view "case" with no selection, on v3 inputs with inner: null', () => {
    const s = useCaseStore.getState()
    expect(s.view).toBe('case')
    expect(s.selectedKey).toBeNull()
    expect(s.palletSolutionKey).toBeNull()
    expect(s.compareKeys).toEqual([])
    expect(s.inputs.schema_version).toBe(3)
    expect(s.inputs.inner).toBeNull()
    expect(s.vehicleLoad).toBeNull()
  })
})

describe('setInputs', () => {
  it('replaces inputs and clears selection and compare', () => {
    useCaseStore.getState().select('a')
    useCaseStore.getState().toggleCompare('b')
    const next = upgradeV2Inputs(newCaseDesignInputs('metric'))
    useCaseStore.getState().setInputs(next)
    const s = useCaseStore.getState()
    expect(s.inputs).toBe(next)
    expect(s.selectedKey).toBeNull()
    expect(s.compareKeys).toEqual([])
  })
})

describe('patchInputs', () => {
  it('shallow-merges a patch onto inputs and clears the selection', () => {
    useCaseStore.getState().select('rsc|c|some-key')
    const before = useCaseStore.getState().inputs
    useCaseStore.getState().patchInputs({ pallet: { ...before.pallet, name: 'Changed' } })
    const s = useCaseStore.getState()
    expect(s.inputs.pallet.name).toBe('Changed')
    expect(s.inputs.product).toBe(before.product)
    expect(s.selectedKey).toBeNull()
  })

  it('clears compare keys too', () => {
    useCaseStore.getState().toggleCompare('a')
    const before = useCaseStore.getState().inputs
    useCaseStore.getState().patchInputs({ pallet: { ...before.pallet, name: 'Changed again' } })
    expect(useCaseStore.getState().compareKeys).toEqual([])
  })
})

describe('select', () => {
  it('sets and clears the selected candidate key', () => {
    useCaseStore.getState().select('k1')
    expect(useCaseStore.getState().selectedKey).toBe('k1')
    useCaseStore.getState().select(null)
    expect(useCaseStore.getState().selectedKey).toBeNull()
  })
})

describe('setView', () => {
  it('switches between case, pallet and vehicle view', () => {
    useCaseStore.getState().setView('pallet')
    expect(useCaseStore.getState().view).toBe('pallet')
    useCaseStore.getState().setView('vehicle')
    expect(useCaseStore.getState().view).toBe('vehicle')
  })
})

describe('toggleCompare', () => {
  it('adds keys up to a maximum of 3, ignoring the 4th', () => {
    const { toggleCompare } = useCaseStore.getState()
    toggleCompare('a')
    toggleCompare('b')
    toggleCompare('c')
    toggleCompare('d')
    expect(useCaseStore.getState().compareKeys).toEqual(['a', 'b', 'c'])
  })

  it('removes a key that is already selected', () => {
    const { toggleCompare } = useCaseStore.getState()
    toggleCompare('a')
    toggleCompare('b')
    toggleCompare('a')
    expect(useCaseStore.getState().compareKeys).toEqual(['b'])
  })
})

describe('setInner', () => {
  it('sets inputs.inner and clears selection and compare', () => {
    useCaseStore.getState().select('a')
    useCaseStore.getState().toggleCompare('b')
    const inner = newInnerSpec()
    useCaseStore.getState().setInner(inner)
    const s = useCaseStore.getState()
    expect(s.inputs.inner).toBe(inner)
    expect(s.selectedKey).toBeNull()
    expect(s.compareKeys).toEqual([])
  })

  it('clears inputs.inner back to null', () => {
    useCaseStore.getState().setInner(newInnerSpec())
    useCaseStore.getState().setInner(null)
    expect(useCaseStore.getState().inputs.inner).toBeNull()
  })
})

describe('setVehicleLoad', () => {
  it('sets vehicleLoad without touching selection', () => {
    useCaseStore.getState().select('cand-1')
    useCaseStore.getState().setVehicleLoad(vehicleSettings)
    const s = useCaseStore.getState()
    expect(s.vehicleLoad).toEqual(vehicleSettings)
    expect(s.selectedKey).toBe('cand-1')
  })

  it('clears vehicleLoad back to null', () => {
    useCaseStore.getState().setVehicleLoad(vehicleSettings)
    useCaseStore.getState().setVehicleLoad(null)
    expect(useCaseStore.getState().vehicleLoad).toBeNull()
  })
})

describe('loadFromShare', () => {
  it('upgrades a v2 share payload to v3 (inner: null) and keeps the v2 candidate_key', () => {
    const v2Inputs = newCaseDesignInputs('metric')
    const payload: SharePayloadV2 = {
      schema_version: 2,
      unit_system: 'metric',
      inputs: v2Inputs,
      candidate_key: 'rsc|c|x',
      view: 'pallet',
      pallet_solution_key: 'H|column|column',
    }
    useCaseStore.getState().toggleCompare('stale')
    useCaseStore.getState().setVehicleLoad(vehicleSettings)
    useCaseStore.getState().loadFromShare(payload)
    const s = useCaseStore.getState()
    expect(s.inputs).toEqual({ ...v2Inputs, schema_version: 3, inner: null })
    expect(s.selectedKey).toBe('rsc|c|x')
    expect(s.view).toBe('pallet')
    expect(s.palletSolutionKey).toBe('H|column|column')
    expect(s.compareKeys).toEqual([])
    expect(s.vehicleLoad).toBeNull()
  })

  it('loads a v3 share payload with inputs, selection, view "vehicle" and vehicle_load as-is', () => {
    const v3Inputs = { ...upgradeV2Inputs(newCaseDesignInputs('metric')), inner: newInnerSpec() }
    const payload: SharePayloadV3 = {
      schema_version: 3,
      unit_system: 'metric',
      inputs: v3Inputs,
      candidate_key: 'inner-key#case-key',
      view: 'vehicle',
      pallet_solution_key: 'H|column|column',
      vehicle_load: vehicleSettings,
    }
    useCaseStore.getState().loadFromShare(payload)
    const s = useCaseStore.getState()
    expect(s.inputs).toBe(v3Inputs)
    expect(s.selectedKey).toBe('inner-key#case-key')
    expect(s.view).toBe('vehicle')
    expect(s.palletSolutionKey).toBe('H|column|column')
    expect(s.vehicleLoad).toEqual(vehicleSettings)
  })

  it('the view "vehicle" survives loadFromShare for a v3 payload', () => {
    const payload: SharePayloadV3 = {
      schema_version: 3,
      unit_system: 'imperial',
      inputs: upgradeV2Inputs(newCaseDesignInputs('imperial')),
      candidate_key: null,
      view: 'vehicle',
      pallet_solution_key: null,
      vehicle_load: null,
    }
    useCaseStore.getState().loadFromShare(payload)
    expect(useCaseStore.getState().view).toBe('vehicle')
  })
})

describe('loadProject', () => {
  it('upgrades a v2 project inputs to v3', () => {
    const v2Inputs = newCaseDesignInputs('metric')
    useCaseStore.getState().loadProject({
      id: 'p1',
      name: 'V2 project',
      version: 2,
      inputs: v2Inputs,
      selected_solution_key: 'rsc|c|x',
    })
    const s = useCaseStore.getState()
    expect(s.inputs).toEqual({ ...v2Inputs, schema_version: 3, inner: null })
    expect(s.project).toEqual({ id: 'p1', name: 'V2 project', version: 2 })
    expect(s.selectedKey).toBe('rsc|c|x')
  })

  it('keeps v3 project inputs as-is', () => {
    const v3Inputs = { ...upgradeV2Inputs(newCaseDesignInputs('metric')), inner: newInnerSpec() }
    useCaseStore.getState().loadProject({
      id: 'p2',
      name: 'V3 project',
      version: 1,
      inputs: v3Inputs,
      selected_solution_key: null,
    })
    expect(useCaseStore.getState().inputs).toBe(v3Inputs)
  })

  it('resets vehicleLoad left over from a previous project/share when the loader has none (task W2 fix round 1)', () => {
    useCaseStore.getState().setVehicleLoad(vehicleSettings)
    useCaseStore.getState().loadProject({
      id: 'p3',
      name: 'Other project',
      version: 1,
      inputs: newCaseDesignInputs('metric'),
      selected_solution_key: null,
    })
    expect(useCaseStore.getState().vehicleLoad).toBeNull()
  })

  it('restores vehicleLoad when the loader passes the project\'s vehicle_load (task W2 fix round 1)', () => {
    useCaseStore.getState().loadProject(
      {
        id: 'p4',
        name: 'Vehicle project',
        version: 1,
        inputs: newCaseDesignInputs('metric'),
        selected_solution_key: null,
      },
      vehicleSettings,
    )
    expect(useCaseStore.getState().vehicleLoad).toEqual(vehicleSettings)
  })
})

describe('reset', () => {
  it('returns to a fresh case-design state for the given unit', () => {
    useCaseStore.getState().select('a')
    useCaseStore.getState().setView('pallet')
    useCaseStore.getState().toggleCompare('a')
    useCaseStore.getState().setVehicleLoad(vehicleSettings)
    useCaseStore.getState().reset('metric')
    const s = useCaseStore.getState()
    expect(s.selectedKey).toBeNull()
    expect(s.view).toBe('case')
    expect(s.palletSolutionKey).toBeNull()
    expect(s.compareKeys).toEqual([])
    expect(s.inputs.pallet.weight_kg).toBe(25)
    expect(s.inputs.inner).toBeNull()
    expect(s.vehicleLoad).toBeNull()
  })
})
