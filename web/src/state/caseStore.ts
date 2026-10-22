import { create } from 'zustand'
import { newCaseDesignInputs } from '../lib/caseDefaults.ts'
import type { CaseDesignInputs } from '../lib/caseSchema.ts'
import type { UnitSystem } from '../lib/schema.ts'
import type { SharePayloadV2 } from '../lib/share.ts'

export type CaseView = 'case' | 'pallet'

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
}))
