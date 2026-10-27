import { useAppStore } from '../state/store.ts'
import { useCaseStore } from '../state/caseStore.ts'
import { useMixedStore } from '../state/mixedStore.ts'
import type { Project } from './api.ts'

/**
 * Routes an opened project to the matching mode/store by its wire `mode` discriminator
 * (spec §7): a v2 (`case_design`) project switches to Case mode and loads `useCaseStore`; a
 * v4 (`mixed_pallet`) project switches to Mixed mode and loads `useMixedStore` (task W6); a
 * v1 (`single_sku_case`) project switches to Pallet mode and loads `useAppStore`. Shared by
 * `TopBar`'s (pallet), `CaseActions`' (case) and `MixedActions`' (mixed) Open flows, so
 * opening any kind of project from any mode always lands in the right place (task W7/W6).
 */
export function dispatchProjectLoad(p: Project): void {
  if (p.inputs.mode === 'case_design') {
    useAppStore.getState().setMode('case')
    useCaseStore.getState().loadProject({
      id: p.id,
      name: p.name,
      version: p.version,
      inputs: p.inputs,
      selected_solution_key: p.selected_solution_key,
    }, p.vehicle_load)
    useAppStore.getState().setUnitSystem(p.unit_system)
    return
  }
  if (p.inputs.mode === 'mixed_pallet') {
    useAppStore.getState().setMode('mixed')
    useMixedStore.getState().loadProject(
      { id: p.id, name: p.name, version: p.version, inputs: p.inputs, selected_solution_key: p.selected_solution_key },
      p.unit_system,
    )
    useAppStore.getState().setUnitSystem(p.unit_system)
    return
  }
  useAppStore.getState().setMode('pallet')
  useAppStore.getState().loadProject(p)
}
