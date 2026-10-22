import { describe, expect, it } from 'vitest'
import { caseDesignInputsSchema, caseDesignResultSchema } from './caseSchema.ts'
import { BOARDS, CASE_PRESETS } from './caseDefaults.ts'
import { request, result, catalog } from '../test/caseContract.ts'

describe('v2 case-design contract', () => {
  it('parses the committed contract request as valid CaseDesignInputs', () => {
    expect(() => caseDesignInputsSchema.parse(request)).not.toThrow()
  })

  it('parses the committed contract result as a valid CaseDesignResult', () => {
    const parsed = caseDesignResultSchema.parse(result)
    expect(parsed.schema_version).toBe(2)
    expect(parsed.candidates.length).toBeGreaterThan(0)
    // Rank 1 is the best-ranked candidate (metrics.sort_key order; spec §1 criteria 1/2's
    // worked example on this request). Checks the invariant, not a specific candidate_key,
    // because the key's format is `arrange.py`'s concern, not this contract's.
    expect(parsed.candidates[0]?.rank).toBe(1)
  })
})

describe('catalog.v2.json', () => {
  it('equals caseDefaults.ts BOARDS and CASE_PRESETS deep-equal', () => {
    expect(catalog.boards).toEqual(BOARDS)
    expect(catalog.presets).toEqual(CASE_PRESETS)
  })
})
