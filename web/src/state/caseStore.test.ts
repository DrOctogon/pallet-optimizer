import { beforeEach, describe, expect, it } from 'vitest'
import { useCaseStore } from './caseStore.ts'
import { newCaseDesignInputs } from '../lib/caseDefaults.ts'
import type { SharePayloadV2 } from '../lib/share.ts'

beforeEach(() => {
  useCaseStore.setState(useCaseStore.getInitialState(), true)
})

describe('initial state', () => {
  it('is a fresh case-design project in view "case" with no selection', () => {
    const s = useCaseStore.getState()
    expect(s.view).toBe('case')
    expect(s.selectedKey).toBeNull()
    expect(s.palletSolutionKey).toBeNull()
    expect(s.compareKeys).toEqual([])
    expect(s.inputs.schema_version).toBe(2)
  })
})

describe('setInputs', () => {
  it('replaces inputs and clears selection and compare', () => {
    useCaseStore.getState().select('a')
    useCaseStore.getState().toggleCompare('b')
    const next = newCaseDesignInputs('metric')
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
  it('switches between case and pallet view', () => {
    useCaseStore.getState().setView('pallet')
    expect(useCaseStore.getState().view).toBe('pallet')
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

describe('loadFromShare', () => {
  it('loads inputs, selection, view and pallet solution key from a v2 share payload', () => {
    const payload: SharePayloadV2 = {
      schema_version: 2,
      unit_system: 'metric',
      inputs: newCaseDesignInputs('metric'),
      candidate_key: 'rsc|c|x',
      view: 'pallet',
      pallet_solution_key: 'H|column|column',
    }
    useCaseStore.getState().toggleCompare('stale')
    useCaseStore.getState().loadFromShare(payload)
    const s = useCaseStore.getState()
    expect(s.inputs).toBe(payload.inputs)
    expect(s.selectedKey).toBe('rsc|c|x')
    expect(s.view).toBe('pallet')
    expect(s.palletSolutionKey).toBe('H|column|column')
    expect(s.compareKeys).toEqual([])
  })
})

describe('reset', () => {
  it('returns to a fresh case-design state for the given unit', () => {
    useCaseStore.getState().select('a')
    useCaseStore.getState().setView('pallet')
    useCaseStore.getState().toggleCompare('a')
    useCaseStore.getState().reset('metric')
    const s = useCaseStore.getState()
    expect(s.selectedKey).toBeNull()
    expect(s.view).toBe('case')
    expect(s.palletSolutionKey).toBeNull()
    expect(s.compareKeys).toEqual([])
    expect(s.inputs.pallet.weight_kg).toBe(25)
  })
})
