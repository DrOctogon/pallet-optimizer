import { beforeEach, describe, expect, it } from 'vitest'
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
    expect(s.constraints).toEqual({ max_load_height_mm: 1524, max_gross_weight_kg: 1500, min_support_frac: 0.75 })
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

    const constraints = { max_load_height_mm: 1800, max_gross_weight_kg: 900, min_support_frac: 0.6 }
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
