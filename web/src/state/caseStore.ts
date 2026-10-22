import { create } from 'zustand'
import { newCaseDesignInputs } from '../lib/caseDefaults.ts'
import type { CaseDesignInputs } from '../lib/caseSchema.ts'
import type { UnitSystem } from '../lib/schema.ts'
import type { SharePayloadV2 } from '../lib/share.ts'

export type CaseView = 'case' | 'pallet'

type CaseProjectRef = { id: string; name: string; version: number }

/** The fields a v2 (`case_design`) `api.Project` carries, narrowed for `loadProject` (task
 * W7, §7); kept structural (not imported from `lib/api.ts`) so this store never depends on
 * the API client module. */
export type CaseProjectLike = {
  id: string
  name: string
  version: number
  inputs: CaseDesignInputs
  selected_solution_key: string | null
}

type CaseDesignState = {
  inputs: CaseDesignInputs
  selectedKey: string | null
  view: CaseView
  palletSolutionKey: string | null
  compareKeys: string[]
  // Scoped copy of `useAppStore`'s `fieldErrors` bookkeeping (concerns follow-up, task
  // W4): Case Designer's `useNumberField` fields store their local syntax/cross-field
  // errors here instead, so a Case-mode field error can never flip off slice 1's
  // `useSolve` `enabled` gate (which only reads `useAppStore.fieldErrors`), and a stray
  // slice-1 field error likewise can never block Case Designer behaviour.
  fieldErrors: Record<string, string>
  // Project identity for Save/Open (task W7, §7, mirrors `store.ts`'s `ProjectRef`).
  project: CaseProjectRef | null
  projectName: string
  // Lifted out of `CaseInputPanel`'s local component state (task W7, controller addition):
  // `CaseNotices`'s "Open Limits" button needs to expand the real Limits disclosure, which
  // only `caseStore` can reach from outside `CaseInputPanel.tsx`.
  limitsOpen: boolean
}

type CaseDesignActions = {
  setInputs: (inputs: CaseDesignInputs) => void
  patchInputs: (patch: Partial<CaseDesignInputs>) => void
  select: (key: string | null) => void
  setView: (view: CaseView) => void
  setPalletSolutionKey: (key: string | null) => void
  toggleCompare: (key: string) => void
  loadFromShare: (p: SharePayloadV2) => void
  reset: (unit: UnitSystem) => void
  setFieldError: (path: string, msg: string | null) => void
  setProjectName: (name: string) => void
  loadProject: (p: CaseProjectLike) => void
  setLimitsOpen: (open: boolean) => void
}

export type CaseStoreState = CaseDesignState & CaseDesignActions

const MAX_COMPARE = 3

/** Fresh case-design state: a new, unselected case design, view "case" (mirrors store.ts). */
function freshCaseState(unit: UnitSystem): CaseDesignState {
  return {
    inputs: newCaseDesignInputs(unit),
    selectedKey: null,
    view: 'case',
    palletSolutionKey: null,
    compareKeys: [],
    fieldErrors: {},
    project: null,
    projectName: 'Untitled project',
    limitsOpen: false,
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

  loadFromShare: (p) =>
    set({
      inputs: p.inputs,
      selectedKey: p.candidate_key,
      view: p.view,
      palletSolutionKey: p.pallet_solution_key,
      compareKeys: [],
      fieldErrors: {},
    }),

  reset: (unit) => set(freshCaseState(unit)),

  setFieldError: (path, msg) => {
    const next = { ...get().fieldErrors }
    if (msg === null) delete next[path]
    else next[path] = msg
    set({ fieldErrors: next })
  },

  setProjectName: (name) => set({ projectName: name }),

  loadProject: (p) =>
    set({
      inputs: p.inputs,
      project: { id: p.id, name: p.name, version: p.version },
      projectName: p.name,
      selectedKey: p.selected_solution_key,
      compareKeys: [],
      view: 'case',
      palletSolutionKey: null,
      limitsOpen: false,
    }),

  setLimitsOpen: (open) => set({ limitsOpen: open }),
}))
