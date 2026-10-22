import { describe, expect, it } from 'vitest'
import { FALLBACK_PALLETS, starterInputs } from './defaults.ts'
import { inputsSchema, solveResultSchema } from './schema.ts'
import { makeResult, makeSolution } from '../test/factories.ts'

const gma = FALLBACK_PALLETS[0]!

describe('inputsSchema', () => {
  it('accepts starter inputs in both unit systems', () => {
    expect(inputsSchema.safeParse(starterInputs('imperial', gma)).success).toBe(true)
    expect(inputsSchema.safeParse(starterInputs('metric', FALLBACK_PALLETS[1]!)).success).toBe(true)
  })

  it('rejects unknown (extra) fields — strict mirrors extra=forbid', () => {
    const inputs = starterInputs('imperial', gma) as unknown as Record<string, unknown>
    const result = inputsSchema.safeParse({ ...inputs, extra_field: true })
    expect(result.success).toBe(false)
  })

  it('flags max_load_height_mm <= pallet.height_mm with the constraints path', () => {
    const inputs = starterInputs('imperial', gma)
    inputs.constraints.max_load_height_mm = inputs.pallet.height_mm
    const result = inputsSchema.safeParse(inputs)
    expect(result.success).toBe(false)
    if (!result.success) {
      const paths = result.error.issues.map((issue) => issue.path.join('.'))
      expect(paths).toContain('constraints.max_load_height_mm')
    }
  })

  it('flags max_gross_weight_kg <= pallet.weight_kg with the constraints path', () => {
    const inputs = starterInputs('imperial', gma)
    inputs.constraints.max_gross_weight_kg = inputs.pallet.weight_kg
    const result = inputsSchema.safeParse(inputs)
    expect(result.success).toBe(false)
    if (!result.success) {
      const paths = result.error.issues.map((issue) => issue.path.join('.'))
      expect(paths).toContain('constraints.max_gross_weight_kg')
    }
  })

  it('rejects duplicate allowed_upright entries', () => {
    const inputs = starterInputs('imperial', gma)
    inputs.case.allowed_upright = ['H', 'H']
    expect(inputsSchema.safeParse(inputs).success).toBe(false)
  })

  it('rejects non-positive lengths and out-of-range values', () => {
    const inputs = starterInputs('imperial', gma)
    inputs.case.length_mm = 0
    expect(inputsSchema.safeParse(inputs).success).toBe(false)

    const tooLong = starterInputs('imperial', gma)
    tooLong.case.length_mm = 20001
    expect(inputsSchema.safeParse(tooLong).success).toBe(false)
  })

  it('rejects case/pallet dimensions below the 1mm minimum (problem-size limits amendment, §4.3)', () => {
    const tooSmallCase = starterInputs('imperial', gma)
    tooSmallCase.case.length_mm = 0.5
    expect(inputsSchema.safeParse(tooSmallCase).success).toBe(false)

    const tooSmallPallet = starterInputs('imperial', gma)
    tooSmallPallet.pallet.width_mm = 0.9
    expect(inputsSchema.safeParse(tooSmallPallet).success).toBe(false)
  })

  it('accepts case/pallet dimensions exactly at the 1mm minimum', () => {
    const atMin = starterInputs('imperial', gma)
    atMin.case.length_mm = 1
    atMin.case.width_mm = 1
    atMin.case.height_mm = 1
    expect(inputsSchema.safeParse(atMin).success).toBe(true)
  })
})

describe('solveResultSchema', () => {
  it('accepts a result built from the test factories', () => {
    expect(solveResultSchema.safeParse(makeResult([makeSolution()])).success).toBe(true)
  })

  it('accepts an empty solutions list (zero solutions is a valid 200 response)', () => {
    expect(solveResultSchema.safeParse(makeResult([])).success).toBe(true)
  })

  it('rejects a column-stack solution carrying a non-null layer_b', () => {
    const bad = makeSolution({ layer_b: [{ x_mm: 0, y_mm: 0, dx_mm: 1, dy_mm: 1 }] })
    expect(solveResultSchema.safeParse(makeResult([bad])).success).toBe(false)
  })

  it('rejects a layer_sequence whose length does not match layers', () => {
    const bad = makeSolution({ layers: 2, layer_sequence: ['A'] })
    expect(solveResultSchema.safeParse(makeResult([bad])).success).toBe(false)
  })

  it('rejects unknown fields on the envelope', () => {
    const result = makeResult([makeSolution()]) as unknown as Record<string, unknown>
    expect(solveResultSchema.safeParse({ ...result, extra_field: 1 }).success).toBe(false)
  })

  it('rejects an invalid enum value', () => {
    const bad = makeSolution({ upright: 'X' as unknown as 'H' })
    expect(solveResultSchema.safeParse(makeResult([bad])).success).toBe(false)
  })
})
