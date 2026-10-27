import { describe, expect, it } from 'vitest'
import { parseMaxLoadOnTop } from './maxOnTop.ts'

// R14: "Max weight on top" has its own parser — unlike parseWeight, a valid 0 is a
// meaningful, distinct value (0 = nothing may be stacked on this SKU) and must never be
// rejected or silently turned into null (no limit).
describe('parseMaxLoadOnTop (R14)', () => {
  it('returns null for blank input (no limit)', () => {
    expect(parseMaxLoadOnTop('', 'metric')).toBeNull()
    expect(parseMaxLoadOnTop('   ', 'metric')).toBeNull()
  })

  it('accepts 0 and returns 0, not null, in metric', () => {
    expect(parseMaxLoadOnTop('0', 'metric')).toBe(0)
  })

  it('accepts 0 and returns 0, not null, in imperial', () => {
    expect(parseMaxLoadOnTop('0', 'imperial')).toBe(0)
  })

  it('accepts a positive metric value as kg', () => {
    expect(parseMaxLoadOnTop('12.5', 'metric')).toBe(12.5)
  })

  it('accepts a positive imperial value and converts lb to kg', () => {
    const result = parseMaxLoadOnTop('10', 'imperial')
    expect(result).toBeCloseTo(4.5359237, 6)
  })

  it('rejects a negative number', () => {
    expect(parseMaxLoadOnTop('-1', 'metric')).toBe('invalid')
  })

  it('rejects non-numeric input', () => {
    expect(parseMaxLoadOnTop('abc', 'metric')).toBe('invalid')
  })
})
