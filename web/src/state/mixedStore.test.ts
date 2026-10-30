import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useMixedStore } from './mixedStore.ts'
import { mixedPalletInputsSchema } from '../lib/mixedSchema.ts'

beforeEach(() => {
  useMixedStore.setState(useMixedStore.getInitialState(), true)
})

describe('initial state', () => {
  it('is the three criterion 11 rows (X, Y, T) on the imperial GMA pallet with the starter constraints', () => {
    const s = useMixedStore.getState()
    expect(s.rows).toHaveLength(3)
    expect(s.rows.map((r) => r.sku_id)).toEqual(['X', 'Y', 'T'])
    expect(s.rows[0]).toMatchObject({
      sku_id: 'X',
      name: '',
      length: { value: 400 },
      width: { value: 300 },
      height: { value: 250 },
      weight: { value: 10 },
      qty: { value: 4 },
      top_only: false,
    })
    expect(s.rows[2]).toMatchObject({ sku_id: 'T', top_only: true, qty: { value: 2 } })
    expect(s.pallet.name).toBe('GMA 48×40 in')
    expect(s.constraints).toEqual({ max_load_height_mm: 1524, max_gross_weight_kg: 1500, min_support_frac: 0.75, max_cog_offset_mm: null })
    expect(s.selectedBuildId).toBeNull()
    expect(s.visibleLayers).toBe(1)
    expect(s.fieldErrors).toEqual({})
  })

  it('every row has a unique id', () => {
    const ids = useMixedStore.getState().rows.map((r) => r.id)
    expect(new Set(ids).size).toBe(ids.length)
  })
})

describe('setRows', () => {
  it('replaces the row list wholesale', () => {
    useMixedStore.getState().setRows([])
    expect(useMixedStore.getState().rows).toEqual([])
  })
})

describe('addRow', () => {
  it('appends a blank row (empty sku_id, no parsed values, upright H, not top-only)', () => {
    const before = useMixedStore.getState().rows.length
    useMixedStore.getState().addRow()
    const rows = useMixedStore.getState().rows
    expect(rows).toHaveLength(before + 1)
    const added = rows[rows.length - 1]!
    expect(added).toMatchObject({
      sku_id: '',
      name: '',
      length: { raw: '', value: null },
      allowed_upright: ['H'],
      top_only: false,
    })
  })

  it('does not add past the 150-row cap', () => {
    useMixedStore.getState().setRows(Array.from({ length: 150 }, () => useMixedStore.getState().rows[0]!))
    useMixedStore.getState().addRow()
    expect(useMixedStore.getState().rows).toHaveLength(150)
  })
})

describe('removeRow', () => {
  it('removes the row with the given id', () => {
    const [first, second] = useMixedStore.getState().rows
    useMixedStore.getState().removeRow(first!.id)
    const rows = useMixedStore.getState().rows
    expect(rows.map((r) => r.id)).not.toContain(first!.id)
    expect(rows.map((r) => r.id)).toContain(second!.id)
  })
})

describe('duplicateRow', () => {
  it('inserts a clone with a new id right after the original, same field values', () => {
    const original = useMixedStore.getState().rows[0]!
    useMixedStore.getState().duplicateRow(original.id)
    const rows = useMixedStore.getState().rows
    expect(rows).toHaveLength(4)
    const clone = rows[1]!
    expect(clone.id).not.toBe(original.id)
    expect(clone.sku_id).toBe(original.sku_id)
    expect(clone.length).toEqual(original.length)
  })

  it('does not duplicate past the 150-row cap', () => {
    const original = useMixedStore.getState().rows[0]!
    useMixedStore.getState().setRows(Array.from({ length: 150 }, () => original))
    useMixedStore.getState().duplicateRow(original.id)
    expect(useMixedStore.getState().rows).toHaveLength(150)
  })
})

describe('updateRow', () => {
  it('shallow-merges a patch into the matching row only', () => {
    const [first, second] = useMixedStore.getState().rows
    useMixedStore.getState().updateRow(first!.id, { sku_id: 'X2' })
    const s = useMixedStore.getState()
    expect(s.rows.find((r) => r.id === first!.id)?.sku_id).toBe('X2')
    expect(s.rows.find((r) => r.id === second!.id)?.sku_id).toBe(second!.sku_id)
  })
})

describe('setPallet / setConstraints / setSelectedBuildId / setVisibleLayers', () => {
  it('each sets its own field', () => {
    const pallet = { name: 'Custom', length_mm: 1200, width_mm: 800, height_mm: 140, weight_kg: 20 }
    useMixedStore.getState().setPallet(pallet)
    expect(useMixedStore.getState().pallet).toEqual(pallet)

    const constraints = { max_load_height_mm: 1800, max_gross_weight_kg: 900, min_support_frac: 0.6, max_cog_offset_mm: 50 }
    useMixedStore.getState().setConstraints(constraints)
    expect(useMixedStore.getState().constraints).toEqual(constraints)

    useMixedStore.getState().setSelectedBuildId('B2')
    expect(useMixedStore.getState().selectedBuildId).toBe('B2')
    useMixedStore.getState().setSelectedBuildId(null)
    expect(useMixedStore.getState().selectedBuildId).toBeNull()

    useMixedStore.getState().setVisibleLayers(3)
    expect(useMixedStore.getState().visibleLayers).toBe(3)
  })
})

describe('setFieldError', () => {
  it('sets and clears a field error by path', () => {
    useMixedStore.getState().setFieldError('rows.0.length', 'too small')
    expect(useMixedStore.getState().fieldErrors['rows.0.length']).toBe('too small')
    useMixedStore.getState().setFieldError('rows.0.length', null)
    expect(useMixedStore.getState().fieldErrors['rows.0.length']).toBeUndefined()
  })
})

describe('toInputs', () => {
  it('returns a MixedPalletInputs that validates against mixedPalletInputsSchema for the fresh starter rows', () => {
    const result = useMixedStore.getState().toInputs()
    expect('errors' in result).toBe(false)
    expect(mixedPalletInputsSchema.safeParse(result).success).toBe(true)
    if (!('errors' in result)) {
      expect(result.skus.map((s) => s.sku_id)).toEqual(['X', 'Y', 'T'])
      expect(result.skus[2]!.top_only).toBe(true)
      expect(result.skus[2]!.max_load_on_top_kg).toBeNull()
    }
  })

  it('returns {errors} naming the row when a required numeric cell is missing', () => {
    const [first] = useMixedStore.getState().rows
    useMixedStore.getState().updateRow(first!.id, { weight: { raw: '', value: null } })
    const result = useMixedStore.getState().toInputs()
    expect('errors' in result).toBe(true)
    if ('errors' in result) expect(result.errors.some((e) => e.includes('weight'))).toBe(true)
  })

  it('returns {errors} naming a missing sku_id by row number', () => {
    const [first] = useMixedStore.getState().rows
    useMixedStore.getState().updateRow(first!.id, { sku_id: '' })
    const result = useMixedStore.getState().toInputs()
    expect('errors' in result).toBe(true)
    if ('errors' in result) expect(result.errors.some((e) => e.includes('Row 1'))).toBe(true)
  })

  it('surfaces the schema cross-field error for a duplicate sku_id across rows', () => {
    const [first, second] = useMixedStore.getState().rows
    useMixedStore.getState().updateRow(second!.id, { sku_id: first!.sku_id })
    const result = useMixedStore.getState().toInputs()
    expect('errors' in result).toBe(true)
    if ('errors' in result) expect(result.errors.some((e) => e.includes('duplicate'))).toBe(true)
  })
})

describe('reset', () => {
  it('returns to the fresh starter state for the given unit', () => {
    useMixedStore.getState().setSelectedBuildId('B9')
    useMixedStore.getState().setVisibleLayers(5)
    useMixedStore.getState().setFieldError('x', 'y')
    useMixedStore.getState().reset('metric')
    const s = useMixedStore.getState()
    expect(s.selectedBuildId).toBeNull()
    expect(s.visibleLayers).toBe(1)
    expect(s.fieldErrors).toEqual({})
    expect(s.pallet.name).toBe('EUR 1 (EPAL) 1200×800')
    expect(s.rows).toHaveLength(3)
  })
})

// Appended by task W5 (results panel, spec §8 "Build list"): the build-list layer line's click
// action, plus the fresh-state default and `reset`'s restoration of it.
describe('topView / setTopView / selectLayerTopView (W5 append)', () => {
  it('defaults to false on the fresh starter state', () => {
    expect(useMixedStore.getState().topView).toBe(false)
  })

  it('setTopView sets the flag directly', () => {
    useMixedStore.getState().setTopView(true)
    expect(useMixedStore.getState().topView).toBe(true)
    useMixedStore.getState().setTopView(false)
    expect(useMixedStore.getState().topView).toBe(false)
  })

  it('selectLayerTopView sets visibleLayers to layerIndex + 1 and topView to true', () => {
    useMixedStore.getState().selectLayerTopView(5)
    const s = useMixedStore.getState()
    expect(s.visibleLayers).toBe(6)
    expect(s.topView).toBe(true)
  })

  it('selectLayerTopView on layer 0 shows exactly one layer', () => {
    useMixedStore.getState().selectLayerTopView(0)
    expect(useMixedStore.getState().visibleLayers).toBe(1)
  })

  it('reset clears topView back to false', () => {
    useMixedStore.getState().selectLayerTopView(3)
    useMixedStore.getState().reset('metric')
    expect(useMixedStore.getState().topView).toBe(false)
  })
})

// Appended by task W6 (integration, controller ruling R2: "mixedStore project/share actions
// ... belong to W6"): loading inputs back from a v4 share payload or project, plus the
// project/readOnly/shared bookkeeping `TopBar`'s mixed-mode actions (`MixedActions`) need —
// mirrors `store.ts`/`caseStore.ts`'s own `loadProject`/`enterShared`/`exitShared` shape.
describe('project/share state and actions (W6 append)', () => {
  it('starts with no project, "Untitled project", not read-only, not shared', () => {
    const s = useMixedStore.getState()
    expect(s.project).toBeNull()
    expect(s.projectName).toBe('Untitled project')
    expect(s.readOnly).toBe(false)
    expect(s.shared).toBeNull()
  })

  describe('setProjectName', () => {
    it('updates projectName', () => {
      useMixedStore.getState().setProjectName('My mixed order')
      expect(useMixedStore.getState().projectName).toBe('My mixed order')
    })
  })

  describe('loadInputs', () => {
    it('replaces rows/pallet/constraints from a MixedPalletInputs, formatted for the given unit', () => {
      const candidate = useMixedStore.getState().toInputs()
      if ('errors' in candidate) throw new Error('expected valid starter inputs')
      const inputs = { ...candidate, skus: [{ ...candidate.skus[0]!, sku_id: 'LOADED', qty: 7 }] }

      useMixedStore.getState().loadInputs(inputs, 'metric')

      const s = useMixedStore.getState()
      expect(s.rows).toHaveLength(1)
      expect(s.rows[0]!.sku_id).toBe('LOADED')
      expect(s.rows[0]!.qty).toEqual({ raw: '7', value: 7 })
      expect(s.pallet).toEqual(inputs.pallet)
      expect(s.constraints).toEqual(inputs.constraints)
    })
  })

  describe('loadProject', () => {
    it('loads project identity, inputs, selectedBuildId and exits shared/read-only mode', () => {
      const candidate = useMixedStore.getState().toInputs()
      if ('errors' in candidate) throw new Error('expected valid starter inputs')
      useMixedStore.getState().selectLayerTopView(2) // dirty some view state to prove it resets

      useMixedStore.getState().loadProject(
        { id: 'p1', name: 'Loaded mixed project', version: 3, inputs: candidate, selected_solution_key: 'B2' },
        'imperial',
      )

      const s = useMixedStore.getState()
      expect(s.project).toEqual({ id: 'p1', name: 'Loaded mixed project', version: 3 })
      expect(s.projectName).toBe('Loaded mixed project')
      expect(s.selectedBuildId).toBe('B2')
      expect(s.readOnly).toBe(false)
      expect(s.shared).toBeNull()
      expect(s.visibleLayers).toBe(1)
      expect(s.topView).toBe(false)
      expect(s.rows.map((r) => r.sku_id)).toEqual(candidate.skus.map((sk) => sk.sku_id))
    })

    // B8/criterion 6 (task W13): a saved max_cog_offset_mm limit round-trips through a loaded project.
    it('round-trips a saved max_cog_offset_mm limit', () => {
      const candidate = useMixedStore.getState().toInputs()
      if ('errors' in candidate) throw new Error('expected valid starter inputs')
      const inputs = { ...candidate, constraints: { ...candidate.constraints, max_cog_offset_mm: 50 } }

      useMixedStore.getState().loadProject({ id: 'p2', name: 'Limited project', version: 1, inputs, selected_solution_key: null }, 'metric')

      expect(useMixedStore.getState().constraints.max_cog_offset_mm).toBe(50)
    })
  })

  describe('loadFromShare', () => {
    it('loads inputs, view (selected_build/visible_layers) and marks the session shared/read-only', () => {
      const candidate = useMixedStore.getState().toInputs()
      if ('errors' in candidate) throw new Error('expected valid starter inputs')
      const payload = {
        schema_version: 4 as const,
        unit_system: 'metric' as const,
        inputs: candidate,
        view: { selected_build: 'B3', visible_layers: 2 },
      }

      useMixedStore.getState().loadFromShare(payload)

      const s = useMixedStore.getState()
      expect(s.selectedBuildId).toBe('B3')
      expect(s.visibleLayers).toBe(2)
      expect(s.topView).toBe(false)
      expect(s.readOnly).toBe(true)
      expect(s.shared).toEqual({ requestedBuildId: 'B3' })
      expect(s.project).toBeNull()
      expect(s.projectName).toBe('Shared view')
      expect(s.rows.map((r) => r.sku_id)).toEqual(candidate.skus.map((sk) => sk.sku_id))
    })

    it('loads a shared view with no build selected yet (selected_build: null)', () => {
      const candidate = useMixedStore.getState().toInputs()
      if ('errors' in candidate) throw new Error('expected valid starter inputs')
      useMixedStore.getState().loadFromShare({
        schema_version: 4,
        unit_system: 'imperial',
        inputs: candidate,
        view: { selected_build: null, visible_layers: 1 },
      })
      const s = useMixedStore.getState()
      expect(s.selectedBuildId).toBeNull()
      expect(s.shared).toEqual({ requestedBuildId: null })
    })
  })

  describe('exitShared', () => {
    it('clears shared state and read-only mode, leaving inputs/view untouched', () => {
      const candidate = useMixedStore.getState().toInputs()
      if ('errors' in candidate) throw new Error('expected valid starter inputs')
      useMixedStore.getState().loadFromShare({
        schema_version: 4,
        unit_system: 'imperial',
        inputs: candidate,
        view: { selected_build: 'B1', visible_layers: 1 },
      })
      useMixedStore.getState().exitShared()
      const s = useMixedStore.getState()
      expect(s.readOnly).toBe(false)
      expect(s.shared).toBeNull()
      expect(s.selectedBuildId).toBe('B1')
    })
  })

  describe('reset (W6: also clears project/share bookkeeping)', () => {
    it('clears project, restores "Untitled project", clears readOnly/shared', () => {
      const candidate = useMixedStore.getState().toInputs()
      if ('errors' in candidate) throw new Error('expected valid starter inputs')
      useMixedStore.getState().loadProject(
        { id: 'p9', name: 'Stale project', version: 1, inputs: candidate, selected_solution_key: null },
        'imperial',
      )
      useMixedStore.getState().reset('metric')
      const s = useMixedStore.getState()
      expect(s.project).toBeNull()
      expect(s.projectName).toBe('Untitled project')
      expect(s.readOnly).toBe(false)
      expect(s.shared).toBeNull()
    })
  })
})

// --- Appended by task W8 (controller ruling R23: Build-pallets button + stale state) ---------

describe('buildArmed / armBuild / disarmBuild (R23)', () => {
  it('starts false (fresh state)', () => {
    expect(useMixedStore.getState().buildArmed).toBe(false)
  })

  it('armBuild sets buildArmed to true', () => {
    useMixedStore.getState().armBuild()
    expect(useMixedStore.getState().buildArmed).toBe(true)
  })

  it('disarmBuild sets buildArmed back to false', () => {
    useMixedStore.getState().armBuild()
    useMixedStore.getState().disarmBuild()
    expect(useMixedStore.getState().buildArmed).toBe(false)
  })

  it('reset clears buildArmed', () => {
    useMixedStore.getState().armBuild()
    useMixedStore.getState().reset('metric')
    expect(useMixedStore.getState().buildArmed).toBe(false)
  })
})

// --- Appended by task W9 (controller ruling R27.1: order-grid units bug) --------------------
//
// `mixedStore` tracks which unit system its rows' `raw` display strings were last formatted
// for (`displayUnit`), independent of the app's live `unitSystem` (`useAppStore`). The grid
// itself (`OrderGrid.tsx`) is what reconciles the two on mount/toggle (component test file);
// these tests cover only the store-level bookkeeping this task owns: `displayUnit` defaults/
// propagates correctly through every state-replacing action, and `reformatForUnit` itself
// reformats valid cells' raw strings from their canonical mm/kg values without ever touching
// an invalid/unparsed cell's raw text or any canonical value.
describe('displayUnit / reformatForUnit (R27.1)', () => {
  it('fresh state sets displayUnit to the unit it was created for', () => {
    expect(useMixedStore.getState().displayUnit).toBe('imperial') // this suite's beforeEach uses the default initial state
    useMixedStore.getState().reset('metric')
    expect(useMixedStore.getState().displayUnit).toBe('metric')
    useMixedStore.getState().reset('imperial')
    expect(useMixedStore.getState().displayUnit).toBe('imperial')
  })

  it('loadInputs/loadProject/loadFromShare set displayUnit to the unit they format rows for', () => {
    const candidate = useMixedStore.getState().toInputs()
    if ('errors' in candidate) throw new Error('expected valid starter inputs')

    useMixedStore.getState().loadInputs(candidate, 'metric')
    expect(useMixedStore.getState().displayUnit).toBe('metric')

    useMixedStore.getState().loadProject({ id: 'p1', name: 'P', version: 1, inputs: candidate, selected_solution_key: null }, 'imperial')
    expect(useMixedStore.getState().displayUnit).toBe('imperial')

    useMixedStore.getState().loadFromShare({ schema_version: 4, unit_system: 'metric', inputs: candidate, view: { selected_build: null, visible_layers: 1 } })
    expect(useMixedStore.getState().displayUnit).toBe('metric')
  })

  it("reformatForUnit reformats every valid numeric cell's raw text from its canonical value, and updates displayUnit", () => {
    const [first] = useMixedStore.getState().rows
    expect(first!.length).toEqual({ raw: '15.75', value: 400 }) // starter X, imperial: 400mm -> 15.75in

    useMixedStore.getState().reformatForUnit('metric')

    const s = useMixedStore.getState()
    expect(s.displayUnit).toBe('metric')
    expect(s.rows[0]!.length).toEqual({ raw: '400', value: 400 })
    expect(s.rows[0]!.width).toEqual({ raw: '300', value: 300 })
    expect(s.rows[0]!.weight).toEqual({ raw: '10', value: 10 })
  })

  it('round-trips back to the original raw text (imperial -> metric -> imperial)', () => {
    const before = useMixedStore.getState().rows[0]!.length.raw
    useMixedStore.getState().reformatForUnit('metric')
    useMixedStore.getState().reformatForUnit('imperial')
    expect(useMixedStore.getState().rows[0]!.length.raw).toBe(before)
  })

  it('never changes a canonical value, only the raw display text', () => {
    const before = useMixedStore.getState().rows.map((r) => ({ length: r.length.value, width: r.width.value, weight: r.weight.value }))
    useMixedStore.getState().reformatForUnit('metric')
    const after = useMixedStore.getState().rows.map((r) => ({ length: r.length.value, width: r.width.value, weight: r.weight.value }))
    expect(after).toEqual(before)
  })

  it('leaves an invalid/unparsed raw cell untouched (value: null keeps its raw text)', () => {
    const [first] = useMixedStore.getState().rows
    useMixedStore.getState().updateRow(first!.id, { length: { raw: 'abc', value: null } })

    useMixedStore.getState().reformatForUnit('metric')

    expect(useMixedStore.getState().rows[0]!.length).toEqual({ raw: 'abc', value: null })
  })

  it('leaves a blank optional cell (max_load_on_top, no limit) untouched', () => {
    const [first] = useMixedStore.getState().rows
    expect(first!.max_load_on_top).toEqual({ raw: '', value: null })
    useMixedStore.getState().reformatForUnit('metric')
    expect(useMixedStore.getState().rows[0]!.max_load_on_top).toEqual({ raw: '', value: null })
  })

  it('reformats a set max_load_on_top value like any other weight cell', () => {
    const [first] = useMixedStore.getState().rows
    useMixedStore.getState().updateRow(first!.id, { max_load_on_top: { raw: '5', value: 5 } })
    useMixedStore.getState().reformatForUnit('metric')
    expect(useMixedStore.getState().rows[0]!.max_load_on_top).toEqual({ raw: '5', value: 5 })
  })
})

// --- Appended by task W10 (controller ruling R32, W9-I1) -----------------------------------
//
// W9 review (W9-I1, informational): the store's module-level `freshMixedState('imperial')`
// seed is a hardcoded literal, independent of `useAppStore`'s live `unitSystem` at the moment
// Mixed mode is first opened. Not a bug today (R27.1's `OrderGrid` reconciliation already
// resyncs before paint), but worth fixing since the two modules have no import cycle: neither
// `store.ts` nor anything it imports (`lib/defaults.ts`, `lib/api.ts`, `lib/share.ts`,
// `lib/schema.ts`, `lib/vehicleSchema.ts`) imports `mixedStore.ts` or `useMixedPallet.ts`
// (the only two files that import `mixedStore.ts`), so `mixedStore.ts` importing `useAppStore`
// is safe. `vi.resetModules()` + dynamic `import()` re-runs both modules' top-level `create()`
// calls fresh, isolated from this file's own static `useMixedStore` import (an ES module's
// already-bound live bindings are fixed at link time, before any test body runs, so this
// doesn't disturb any other test in this file).
describe('module initialisation seeds from the app\'s live unit system (W9-I1)', () => {
  it('a mixedStore created while useAppStore.unitSystem is metric starts displayUnit metric, not the imperial literal', async () => {
    vi.resetModules()
    const { useAppStore: freshAppStore } = await import('./store.ts')
    freshAppStore.setState({ unitSystem: 'metric' })
    const { useMixedStore: freshMixedStore } = await import('./mixedStore.ts')
    expect(freshMixedStore.getState().displayUnit).toBe('metric')
  })

  it('a mixedStore created while useAppStore.unitSystem is imperial starts displayUnit imperial', async () => {
    vi.resetModules()
    const { useAppStore: freshAppStore } = await import('./store.ts')
    freshAppStore.setState({ unitSystem: 'imperial' })
    const { useMixedStore: freshMixedStore } = await import('./mixedStore.ts')
    expect(freshMixedStore.getState().displayUnit).toBe('imperial')
  })
})
