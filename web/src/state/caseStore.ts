import { create } from 'zustand'
import { newCaseDesignInputs } from '../lib/caseDefaults.ts'
import type { CaseDesignInputs } from '../lib/caseSchema.ts'
import { upgradeV2Inputs } from '../lib/caseSchemaV3.ts'
import type { CaseDesignInputsV3, InnerSpec } from '../lib/caseSchemaV3.ts'
import type { UnitSystem } from '../lib/schema.ts'
import type { SharePayloadV2, SharePayloadV3 } from '../lib/share.ts'
import type { VehicleSettings } from '../lib/vehicleSchema.ts'

export type CaseView = 'case' | 'pallet' | 'vehicle'

type CaseProjectRef = { id: string; name: string; version: number }

/** The fields a v2 (`case_design`) or v3 `api.Project` carries, narrowed for `loadProject`
 * (task W7, §7; v3 added task W2): kept structural (not imported from `lib/api.ts`) so this
 * store never depends on the API client module. `inputs` may be v2 (an old project) or v3; a
 * v2 project is upgraded via `upgradeV2Inputs` the same way a v2 share payload is. */
export type CaseProjectLike = {
  id: string
  name: string
  version: number
  inputs: CaseDesignInputs | CaseDesignInputsV3
  selected_solution_key: string | null
}

function isV3Inputs(inputs: CaseDesignInputs | CaseDesignInputsV3): inputs is CaseDesignInputsV3 {
  return inputs.schema_version === 3
}

/** Upgrades `inputs` to v3 if it's still v2; a v3 input is returned unchanged. */
function toV3(inputs: CaseDesignInputs | CaseDesignInputsV3): CaseDesignInputsV3 {
  return isV3Inputs(inputs) ? inputs : upgradeV2Inputs(inputs)
}

type CaseDesignState = {
  inputs: CaseDesignInputsV3
  selectedKey: string | null
  view: CaseView
  palletSolutionKey: string | null
  compareKeys: string[]
  // Scoped copy of `useAppStore`'s `fieldErrors` bookkeeping (concerns follow-up, task
  // W4): Case Designer's `useNumberField` fields store their local syntax/cross-field
  // errors here instead, so a Case-mode field error can never flip off slice 1's
  // `useSolve` `enabled` gate (which only reads `useAppStore.fieldErrors`), and a stray
  // slice-1 field error likewise can never block Case Designer behaviour. Also carries
  // the 422-on-`["inner","sizing"]` message under key `"inner.sizing"` (task W2, §9.1).
  fieldErrors: Record<string, string>
  // Project identity for Save/Open (task W7, §7, mirrors `store.ts`'s `ProjectRef`).
  project: CaseProjectRef | null
  projectName: string
  // Lifted out of `CaseInputPanel`'s local component state (task W7, controller addition):
  // `CaseNotices`'s "Open Limits" button needs to expand the real Limits disclosure, which
  // only `caseStore` can reach from outside `CaseInputPanel.tsx`.
  limitsOpen: boolean
  // On-vehicle settings for this project (task W2, §9/§6): `null` until a vehicle is picked.
  vehicleLoad: VehicleSettings | null
}

type CaseDesignActions = {
  setInputs: (inputs: CaseDesignInputsV3) => void
  patchInputs: (patch: Partial<CaseDesignInputsV3>) => void
  select: (key: string | null) => void
  setView: (view: CaseView) => void
  setPalletSolutionKey: (key: string | null) => void
  toggleCompare: (key: string) => void
  /** Sets `inputs.inner`, invalidating the current selection and compare set the same way
   * any other case-affecting input change does (task W2). */
  setInner: (inner: InnerSpec | null) => void
  /** Sets the on-vehicle settings; does not touch the case selection (changing the vehicle,
   * gap or rotation never changes which case candidates exist, task W2). */
  setVehicleLoad: (v: VehicleSettings | null) => void
  loadFromShare: (p: SharePayloadV2 | SharePayloadV3) => void
  reset: (unit: UnitSystem) => void
  setFieldError: (path: string, msg: string | null) => void
  setProjectName: (name: string) => void
  /** `vehicleLoad` is the project's `vehicle_load` once A3 adds it to project responses; a
   * loader that doesn't have it yet omits the argument, which clears to `null` the same way
   * `store.ts`'s `loadProject` and this store's own `reset`/`loadFromShare` already do, so a
   * vehicle's settings never leak into a different project (task W2 fix round 1). */
  loadProject: (p: CaseProjectLike, vehicleLoad?: VehicleSettings | null) => void
  setLimitsOpen: (open: boolean) => void
}

export type CaseStoreState = CaseDesignState & CaseDesignActions

const MAX_COMPARE = 3

/** Fresh case-design state: a new, unselected v3 case design (`inner: null`), view "case"
 * (mirrors store.ts). */
function freshCaseState(unit: UnitSystem): CaseDesignState {
  return {
    inputs: upgradeV2Inputs(newCaseDesignInputs(unit)),
    selectedKey: null,
    view: 'case',
    palletSolutionKey: null,
    compareKeys: [],
    fieldErrors: {},
    project: null,
    projectName: 'Untitled project',
    limitsOpen: false,
    vehicleLoad: null,
  }
}

export const useCaseStore = create<CaseStoreState>()((set, get) => ({
  ...freshCaseState('imperial'),

  // Selection and compare are derived from a candidate set that's invalidated whenever the
  // inputs that produced it change, so both are cleared here (same rule as store.ts's newProject).
  setInputs: (inputs) => set({ inputs, selectedKey: null, compareKeys: [] }),

  patchInputs: (patch) => set((s) => ({ inputs: { ...s.inputs, ...patch }, selectedKey: null, compareKeys: [] })),

  select: (key) => set({ selectedKey: key }),

  setView: (view) => set({ view }),

  setPalletSolutionKey: (key) => set({ palletSolutionKey: key }),

  toggleCompare: (key) => {
    const current = get().compareKeys
    if (current.includes(key)) {
      set({ compareKeys: current.filter((k) => k !== key) })
      return
    }
    if (current.length >= MAX_COMPARE) return
    set({ compareKeys: [...current, key] })
  },

  setInner: (inner) => set((s) => ({ inputs: { ...s.inputs, inner }, selectedKey: null, compareKeys: [] })),

  setVehicleLoad: (v) => set({ vehicleLoad: v }),

  // A v2 payload is upgraded to v3 (`inner: null`) here; the v2 `candidate_key` still
  // resolves unchanged (Wire Formats: a Phase 2 key is a v3 key with no inner). v2 payloads
  // never carry `vehicle_load`, so it's cleared; a v3 payload's is taken as-is.
  loadFromShare: (p) =>
    set({
      inputs: p.schema_version === 3 ? p.inputs : upgradeV2Inputs(p.inputs),
      selectedKey: p.candidate_key,
      view: p.view,
      palletSolutionKey: p.pallet_solution_key,
      compareKeys: [],
      fieldErrors: {},
      vehicleLoad: p.schema_version === 3 ? p.vehicle_load : null,
    }),

  reset: (unit) => set(freshCaseState(unit)),

  setFieldError: (path, msg) => {
    const next = { ...get().fieldErrors }
    if (msg === null) delete next[path]
    else next[path] = msg
    set({ fieldErrors: next })
  },

  setProjectName: (name) => set({ projectName: name }),

  loadProject: (p, vehicleLoad) =>
    set({
      inputs: toV3(p.inputs),
      project: { id: p.id, name: p.name, version: p.version },
      projectName: p.name,
      selectedKey: p.selected_solution_key,
      compareKeys: [],
      view: 'case',
      palletSolutionKey: null,
      limitsOpen: false,
      vehicleLoad: vehicleLoad ?? null,
    }),

  setLimitsOpen: (open) => set({ limitsOpen: open }),
}))
