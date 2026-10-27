import { beforeEach, describe, expect, it } from 'vitest'
import { dispatchProjectLoad } from './projectDispatch.ts'
import { useAppStore } from '../state/store.ts'
import { useCaseStore } from '../state/caseStore.ts'
import { useMixedStore } from '../state/mixedStore.ts'
import { newCaseDesignInputs } from './caseDefaults.ts'
import { newMixedPalletInputs } from './mixedDefaults.ts'
import type { Project } from './api.ts'

beforeEach(() => {
  useAppStore.setState(useAppStore.getInitialState(), true)
  useCaseStore.setState(useCaseStore.getInitialState(), true)
  useMixedStore.setState(useMixedStore.getInitialState(), true)
})

function v1Project(overrides?: Partial<Project>): Project {
  return {
    id: 'p1',
    name: 'Pallet project',
    unit_system: 'imperial',
    inputs: useAppStore.getState().inputs,
    selected_solution_key: 'H|column|column',
    version: 2,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

function v2Project(overrides?: Partial<Project>): Project {
  return {
    id: 'p2',
    name: 'Case project',
    unit_system: 'imperial',
    inputs: newCaseDesignInputs('imperial'),
    selected_solution_key: 'rsc|c|x',
    version: 3,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

function v4Project(overrides?: Partial<Project>): Project {
  return {
    id: 'p4',
    name: 'Mixed project',
    unit_system: 'metric',
    inputs: newMixedPalletInputs('metric'),
    selected_solution_key: 'B2',
    version: 1,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

describe('dispatchProjectLoad', () => {
  it('a v1 project switches to pallet mode and loads useAppStore', () => {
    useAppStore.getState().setMode('case')
    const p = v1Project()
    dispatchProjectLoad(p)

    expect(useAppStore.getState().mode).toBe('pallet')
    expect(useAppStore.getState().project).toEqual({ id: 'p1', name: 'Pallet project', version: 2 })
    expect(useAppStore.getState().selectedKey).toBe('H|column|column')
  })

  it('a v2 project switches to case mode and loads useCaseStore', () => {
    const p = v2Project()
    dispatchProjectLoad(p)

    expect(useAppStore.getState().mode).toBe('case')
    expect(useCaseStore.getState().project).toEqual({ id: 'p2', name: 'Case project', version: 3 })
    expect(useCaseStore.getState().projectName).toBe('Case project')
    expect(useCaseStore.getState().selectedKey).toBe('rsc|c|x')
    // W2: `loadProject` now upgrades a v2 project's inputs to v3 (`inner: null`) instead of
    // storing the v2 inputs verbatim — the Case Designer only ever holds v3 inputs.
    expect(useCaseStore.getState().inputs).toEqual({ ...p.inputs, schema_version: 3, inner: null })
  })

  it('opening a v1 project while in case mode switches back to pallet mode', () => {
    useAppStore.getState().setMode('case')
    useCaseStore.getState().select('stale-candidate')
    dispatchProjectLoad(v1Project())

    expect(useAppStore.getState().mode).toBe('pallet')
  })

  it('opening a v2 project while in pallet mode switches to case mode', () => {
    expect(useAppStore.getState().mode).toBe('pallet')
    dispatchProjectLoad(v2Project())

    expect(useAppStore.getState().mode).toBe('case')
  })
})

describe('dispatchProjectLoad (v4, task W6)', () => {
  it('a v4 project switches to mixed mode and loads useMixedStore', () => {
    const p = v4Project()
    dispatchProjectLoad(p)

    expect(useAppStore.getState().mode).toBe('mixed')
    expect(useAppStore.getState().unitSystem).toBe('metric')
    expect(useMixedStore.getState().project).toEqual({ id: 'p4', name: 'Mixed project', version: 1 })
    expect(useMixedStore.getState().projectName).toBe('Mixed project')
    expect(useMixedStore.getState().selectedBuildId).toBe('B2')
    expect(useMixedStore.getState().rows.map((r) => r.sku_id)).toEqual(p.inputs.mode === 'mixed_pallet' ? p.inputs.skus.map((s) => s.sku_id) : [])
  })

  it('opening a v4 project while in case mode switches to mixed mode', () => {
    useAppStore.getState().setMode('case')
    dispatchProjectLoad(v4Project())

    expect(useAppStore.getState().mode).toBe('mixed')
  })

  it('opening a v1 project while in mixed mode switches back to pallet mode', () => {
    dispatchProjectLoad(v4Project())
    expect(useAppStore.getState().mode).toBe('mixed')

    dispatchProjectLoad(v1Project())
    expect(useAppStore.getState().mode).toBe('pallet')
  })
})
