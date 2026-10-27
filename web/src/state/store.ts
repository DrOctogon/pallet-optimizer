import { create } from 'zustand'
import { FALLBACK_PALLETS, starterInputs } from '../lib/defaults.ts'
import type { PalletLike } from '../lib/defaults.ts'
import type { Family, Inputs, UnitSystem } from '../lib/schema.ts'
import type { Project } from '../lib/api.ts'
import type { SharePayload } from '../lib/share.ts'
import type { VehicleSettings } from '../lib/vehicleSchema.ts'

type SharedInfo = { solverVersion: string; requestedSel: string | null }

type ProjectRef = { id: string; name: string; version: number }

export type PalletToolView = 'pallet' | 'vehicle'

type ProjectState = {
  unitSystem: UnitSystem
  inputs: Inputs
  project: ProjectRef | null
  projectName: string
  selectedKey: string | null
  compareKeys: string[]
  familyFilter: Family[]
  readOnly: boolean
  shared: SharedInfo | null
  fieldErrors: Record<string, string>
  mode: 'pallet' | 'case' | 'mixed'
  // On-vehicle settings for the pallet tool (task W2, §9/§6): `null` until a vehicle is picked.
  vehicleLoad: VehicleSettings | null
  // The pallet tool's second 3D-view toggle ("On pallet"/pallet solution view is `palletView`
  // unrelated: this is the new §9 "On vehicle" toggle next to it).
  palletView: PalletToolView
}

type AppActions = {
  setInputs: (fn: (i: Inputs) => Inputs) => void
  setUnitSystem: (u: UnitSystem) => void
  setFieldError: (path: string, msg: string | null) => void
  select: (key: string | null) => void
  toggleCompare: (key: string) => void
  setFamilyFilter: (f: Family[]) => void
  loadProject: (p: Project) => void
  newProject: (u: UnitSystem, pallet: PalletLike) => void
  enterShared: (payload: SharePayload) => void
  exitShared: () => void
  setProjectName: (name: string) => void
  setMode: (mode: 'pallet' | 'case' | 'mixed') => void
  setVehicleLoad: (v: VehicleSettings | null) => void
  setPalletView: (view: PalletToolView) => void
}

export type AppState = ProjectState & AppActions

const MAX_COMPARE = 3

/** Fresh-project state (§4.5): a new, editable, unselected project named "Untitled project". */
function freshProjectState(u: UnitSystem, pallet: PalletLike): ProjectState {
  return {
    unitSystem: u,
    inputs: starterInputs(u, pallet),
    project: null,
    projectName: 'Untitled project',
    selectedKey: null,
    compareKeys: [],
    familyFilter: [],
    readOnly: false,
    shared: null,
    fieldErrors: {},
    mode: 'pallet',
    vehicleLoad: null,
    palletView: 'pallet',
  }
}

export const useAppStore = create<AppState>()((set, get) => ({
  ...freshProjectState('imperial', FALLBACK_PALLETS[0]!),

  setInputs: (fn) => set({ inputs: fn(get().inputs) }),

  setUnitSystem: (u) => set({ unitSystem: u }),

  setFieldError: (path, msg) => {
    const next = { ...get().fieldErrors }
    if (msg === null) delete next[path]
    else next[path] = msg
    set({ fieldErrors: next })
  },

  select: (key) => set({ selectedKey: key }),

  toggleCompare: (key) => {
    const current = get().compareKeys
    if (current.includes(key)) {
      set({ compareKeys: current.filter((k) => k !== key) })
      return
    }
    if (current.length >= MAX_COMPARE) return
    set({ compareKeys: [...current, key] })
  },

  setFamilyFilter: (f) => set({ familyFilter: f }),

  // `Project.inputs` is `Inputs | CaseDesignInputs` (api.ts, §7 union); a v2 (case-design)
  // project is routed to `useCaseStore` instead (see `lib/projectDispatch.ts`), so this is a
  // defensive no-op for that shape rather than a reachable path — same pattern as `enterShared`.
  loadProject: (p) => {
    if (p.inputs.mode !== 'single_sku_case') return
    set({
      unitSystem: p.unit_system,
      inputs: p.inputs,
      project: { id: p.id, name: p.name, version: p.version },
      projectName: p.name,
      selectedKey: p.selected_solution_key,
      compareKeys: [],
      familyFilter: [],
      readOnly: false,
      shared: null,
      vehicleLoad: p.vehicle_load ?? null,
      palletView: 'pallet',
    })
  },

  newProject: (u, pallet) => set(freshProjectState(u, pallet)),

  // Pallet mode only handles v1 share payloads; a v2/v3 (case design) payload is loaded into
  // caseStore instead, so this is a defensive no-op rather than a reachable path. A v1 payload
  // may carry `vehicle_load`/`view` (Wire Formats "v1 (pallet tool)"); old links lacking both
  // restore `vehicleLoad: null` and `palletView: 'pallet'`.
  enterShared: (payload) => {
    if (payload.schema_version !== 1) return
    set({
      unitSystem: payload.unit_system,
      inputs: payload.inputs,
      project: null,
      projectName: 'Shared view',
      selectedKey: payload.sel,
      compareKeys: [],
      familyFilter: [],
      readOnly: true,
      shared: { solverVersion: payload.solver_version, requestedSel: payload.sel },
      fieldErrors: {},
      vehicleLoad: payload.vehicle_load ?? null,
      palletView: payload.view ?? 'pallet',
    })
  },

  exitShared: () => set({ shared: null, readOnly: false }),

  setProjectName: (name) => set({ projectName: name }),

  setMode: (mode) => set({ mode }),

  setVehicleLoad: (v) => set({ vehicleLoad: v }),

  setPalletView: (view) => set({ palletView: view }),
}))
