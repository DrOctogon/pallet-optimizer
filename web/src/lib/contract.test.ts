import { describe, expect, it } from 'vitest'
import { inputsSchema, solveResultSchema } from './schema.ts'
import { request, result } from '../test/contract.ts'

describe('v1 solve contract', () => {
  it('parses the committed contract request as valid Inputs', () => {
    expect(() => inputsSchema.parse(request)).not.toThrow()
  })

  it('parses the committed contract result as a valid SolveResult', () => {
    const parsed = solveResultSchema.parse(result)
    expect(parsed.solutions[0]?.solution_key).toBe('H|two_block|column')
    expect(parsed.solutions[0]?.cases_per_pallet).toBe(50)
  })
})
