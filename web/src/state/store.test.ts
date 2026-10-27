import { beforeEach, describe, expect, it } from 'vitest'
import { useAppStore } from './store.ts'
import { FALLBACK_PALLETS } from '../lib/defaults.ts'
import { VEHICLE_PRESETS } from '../lib/vehicleDefaults.ts'
import type { SharePayload } from '../lib/share.ts'
import type { Project } from '../lib/api.ts'
import type { VehicleSettings } from '../lib/vehicleSchema.ts'

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
})

const vehicleSettings: VehicleSettings = {
  vehicle: VEHICLE_PRESETS[0]!,
  gap_mm: 25,
  allow_rotation: true,
  rank_by_vehicle: false,
}

describe('initial state', () => {
  it('is a new imperial project on the GMA pallet, named "Untitled project"', () => {
    const s = useAppStore.getState()
    expect(s.unitSystem).toBe('imperial')
    expect(s.projectName).toBe('Untitled project')
    expect(s.project).toBeNull()
    expect(s.selectedKey).toBeNull()
    expect(s.compareKeys).toEqual([])
    expect(s.readOnly).toBe(false)
    expect(s.shared).toBeNull()
    expect(s.inputs.pallet.name).toBe(FALLBACK_PALLETS[0]!.name)
    expect(s.vehicleLoad).toBeNull()
    expect(s.palletView).toBe('pallet')
  })
})

describe('setInputs', () => {
  it('applies the updater function to the current inputs', () => {
    useAppStore.getState().setInputs((i) => ({ ...i, case: { ...i.case, weight_kg: 12.5 } }))
    expect(useAppStore.getState().inputs.case.weight_kg).toBe(12.5)
  })
})

describe('setUnitSystem', () => {
  it('updates unitSystem without touching inputs', () => {
    const before = useAppStore.getState().inputs
    useAppStore.getState().setUnitSystem('metric')
    const s = useAppStore.getState()
    expect(s.unitSystem).toBe('metric')
    expect(s.inputs).toBe(before)
  })
})

describe('setFieldError', () => {
  it('sets and clears a field error', () => {
    useAppStore.getState().setFieldError('case.length_mm', 'required')
    expect(useAppStore.getState().fieldErrors).toEqual({ 'case.length_mm': 'required' })
    useAppStore.getState().setFieldError('case.length_mm', null)
    expect(useAppStore.getState().fieldErrors).toEqual({})
  })
})

describe('select', () => {
  it('sets the selected solution key', () => {
    useAppStore.getState().select('H|column|column')
    expect(useAppStore.getState().selectedKey).toBe('H|column|column')
    useAppStore.getState().select(null)
    expect(useAppStore.getState().selectedKey).toBeNull()
  })
})

describe('toggleCompare', () => {
  it('adds keys up to a maximum of 3, ignoring the 4th', () => {
    const { toggleCompare } = useAppStore.getState()
    toggleCompare('a')
    toggleCompare('b')
    toggleCompare('c')
    toggleCompare('d')
    expect(useAppStore.getState().compareKeys).toEqual(['a', 'b', 'c'])
  })

  it('removes a key that is already selected', () => {
    const { toggleCompare } = useAppStore.getState()
    toggleCompare('a')
    toggleCompare('b')
    toggleCompare('a')
    expect(useAppStore.getState().compareKeys).toEqual(['b'])
  })
})

describe('setFamilyFilter', () => {
  it('replaces the family filter', () => {
    useAppStore.getState().setFamilyFilter(['column', 'two_block'])
    expect(useAppStore.getState().familyFilter).toEqual(['column', 'two_block'])
  })
})

describe('setProjectName', () => {
  it('updates projectName', () => {
    useAppStore.getState().setProjectName('My project')
    expect(useAppStore.getState().projectName).toBe('My project')
  })
})

describe('setVehicleLoad / setPalletView', () => {
  it('setVehicleLoad sets and clears vehicleLoad', () => {
    useAppStore.getState().setVehicleLoad(vehicleSettings)
    expect(useAppStore.getState().vehicleLoad).toEqual(vehicleSettings)
    useAppStore.getState().setVehicleLoad(null)
    expect(useAppStore.getState().vehicleLoad).toBeNull()
  })

  it('setPalletView switches between pallet and vehicle', () => {
    useAppStore.getState().setPalletView('vehicle')
    expect(useAppStore.getState().palletView).toBe('vehicle')
    useAppStore.getState().setPalletView('pallet')
    expect(useAppStore.getState().palletView).toBe('pallet')
  })
})

describe('newProject', () => {
  it("gives 1500 mm / 1000 kg limits and name 'Untitled project' for metric/eur", () => {
    useAppStore.getState().newProject('metric', FALLBACK_PALLETS[1]!)
    const s = useAppStore.getState()
    expect(s.unitSystem).toBe('metric')
    expect(s.projectName).toBe('Untitled project')
    expect(s.inputs.constraints.max_load_height_mm).toBe(1500)
    expect(s.inputs.constraints.max_gross_weight_kg).toBe(1000)
    expect(s.project).toBeNull()
    expect(s.readOnly).toBe(false)
    expect(s.shared).toBeNull()
    expect(s.vehicleLoad).toBeNull()
    expect(s.palletView).toBe('pallet')
  })

  it('resets selection, compare keys and field errors', () => {
    const { toggleCompare, select, setFieldError, newProject } = useAppStore.getState()
    toggleCompare('a')
    select('a')
    setFieldError('x', 'bad')
    newProject('imperial', FALLBACK_PALLETS[0]!)
    const s = useAppStore.getState()
    expect(s.compareKeys).toEqual([])
    expect(s.selectedKey).toBeNull()
    expect(s.fieldErrors).toEqual({})
  })

  it('resets vehicleLoad and palletView left over from a previous share/project', () => {
    useAppStore.getState().setVehicleLoad(vehicleSettings)
    useAppStore.getState().setPalletView('vehicle')
    useAppStore.getState().newProject('imperial', FALLBACK_PALLETS[0]!)
    const s = useAppStore.getState()
    expect(s.vehicleLoad).toBeNull()
    expect(s.palletView).toBe('pallet')
  })
})

describe('loadProject', () => {
  it('loads project fields and exits shared/read-only mode', () => {
    const project: Project = {
      id: 'p1',
      name: 'Loaded project',
      unit_system: 'metric',
      inputs: useAppStore.getState().inputs,
      selected_solution_key: 'H|column|column',
      version: 3,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-02T00:00:00Z',
    }
    useAppStore.getState().loadProject(project)
    const s = useAppStore.getState()
    expect(s.unitSystem).toBe('metric')
    expect(s.inputs).toBe(project.inputs)
    expect(s.project).toEqual({ id: 'p1', name: 'Loaded project', version: 3 })
    expect(s.projectName).toBe('Loaded project')
    expect(s.selectedKey).toBe('H|column|column')
    expect(s.readOnly).toBe(false)
    expect(s.shared).toBeNull()
  })

  it('resets familyFilter and compareKeys (view-only state that must not survive a project switch)', () => {
    const { toggleCompare, setFamilyFilter } = useAppStore.getState()
    toggleCompare('stale-a')
    setFamilyFilter(['pinwheel'])
    const project: Project = {
      id: 'p2',
      name: 'Another project',
      unit_system: 'imperial',
      inputs: useAppStore.getState().inputs,
      selected_solution_key: null,
      version: 1,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    }
    useAppStore.getState().loadProject(project)
    const s = useAppStore.getState()
    expect(s.familyFilter).toEqual([])
    expect(s.compareKeys).toEqual([])
  })
})

describe('mode / setMode', () => {
  it('defaults to pallet', () => {
    expect(useAppStore.getState().mode).toBe('pallet')
  })

  it('setMode updates the mode', () => {
    useAppStore.getState().setMode('case')
    expect(useAppStore.getState().mode).toBe('case')
  })

  it('setMode accepts "mixed" (task W6, third tool)', () => {
    useAppStore.getState().setMode('mixed')
    expect(useAppStore.getState().mode).toBe('mixed')
  })
})

describe('enterShared / exitShared', () => {
  it('enterShared sets readOnly true and inputs from the payload', () => {
    const payload: SharePayload = {
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'metric',
      inputs: useAppStore.getState().inputs,
      sel: 'H|column|column',
    }
    useAppStore.getState().enterShared(payload)
    const s = useAppStore.getState()
    expect(s.readOnly).toBe(true)
    expect(s.inputs).toBe(payload.inputs)
    expect(s.unitSystem).toBe('metric')
    expect(s.selectedKey).toBe('H|column|column')
    expect(s.shared).toEqual({ solverVersion: '0.1.0', requestedSel: 'H|column|column' })
  })

  it('resets familyFilter (view-only state that must not survive a shared-link switch)', () => {
    useAppStore.getState().setFamilyFilter(['guillotine'])
    const payload: SharePayload = {
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs: useAppStore.getState().inputs,
      sel: null,
    }
    useAppStore.getState().enterShared(payload)
    expect(useAppStore.getState().familyFilter).toEqual([])
  })

  it('exitShared clears shared state and read-only mode', () => {
    const payload: SharePayload = {
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs: useAppStore.getState().inputs,
      sel: null,
    }
    useAppStore.getState().enterShared(payload)
    useAppStore.getState().exitShared()
    const s = useAppStore.getState()
    expect(s.readOnly).toBe(false)
    expect(s.shared).toBeNull()
  })

  it('restores vehicle_load and view "vehicle" from a v1 payload that carries them', () => {
    const payload: SharePayload = {
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs: useAppStore.getState().inputs,
      sel: null,
      vehicle_load: vehicleSettings,
      view: 'vehicle',
    }
    useAppStore.getState().enterShared(payload)
    const s = useAppStore.getState()
    expect(s.vehicleLoad).toEqual(vehicleSettings)
    expect(s.palletView).toBe('vehicle')
  })

  it('defaults vehicleLoad to null and palletView to "pallet" for an old v1 payload lacking both', () => {
    const payload: SharePayload = {
      schema_version: 1,
      solver_version: '0.1.0',
      unit_system: 'imperial',
      inputs: useAppStore.getState().inputs,
      sel: null,
    }
    useAppStore.getState().setVehicleLoad(vehicleSettings)
    useAppStore.getState().setPalletView('vehicle')
    useAppStore.getState().enterShared(payload)
    const s = useAppStore.getState()
    expect(s.vehicleLoad).toBeNull()
    expect(s.palletView).toBe('pallet')
  })
})
