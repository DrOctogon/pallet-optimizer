import { describe, expect, it } from 'vitest'
import {
  canonicalKg,
  canonicalMm,
  formatInputLength,
  formatInputWeight,
  formatLength,
  formatPercent,
  formatWeight,
  parseLength,
  parseOptionalLength,
  parseWeight,
} from './units.ts'
import { stableKey } from './stableKey.ts'

describe('canonicalMm / canonicalKg', () => {
  it('rounds mm to 3 dp', () => {
    expect(canonicalMm(412.75001)).toBe(412.75)
    expect(canonicalMm(1.23456)).toBe(1.235)
  })

  it('rounds kg to 8 dp', () => {
    expect(canonicalKg(9.979032139999)).toBe(9.97903214)
  })
})

describe('parseLength', () => {
  it('parses plain decimal imperial', () => {
    expect(parseLength('17.25', 'imperial')).toBe(438.15)
  })

  it('parses mixed fraction with space', () => {
    expect(parseLength('16 1/4', 'imperial')).toBe(412.75)
  })

  it('parses mixed fraction with hyphen', () => {
    expect(parseLength('17-1/4', 'imperial')).toBe(438.15)
  })

  it('parses bare fraction', () => {
    expect(parseLength('1/2', 'imperial')).toBe(12.7)
  })

  it('rejects zero denominator', () => {
    expect(parseLength('1/0', 'imperial')).toBeNull()
  })

  it('rejects non-positive metric values', () => {
    expect(parseLength('-3', 'metric')).toBeNull()
  })

  it('rejects non-numeric text', () => {
    expect(parseLength('abc', 'metric')).toBeNull()
  })

  it('rejects empty string', () => {
    expect(parseLength('', 'metric')).toBeNull()
    expect(parseLength('   ', 'metric')).toBeNull()
  })

  it('rejects zero', () => {
    expect(parseLength('0', 'metric')).toBeNull()
  })

  it('parses plain decimal metric as-is (already mm)', () => {
    expect(parseLength('1422.4', 'metric')).toBe(1422.4)
  })

  it('trims surrounding whitespace', () => {
    expect(parseLength('  17.25  ', 'imperial')).toBe(438.15)
  })
})

describe('parseWeight', () => {
  it('converts imperial lb to canonical kg', () => {
    expect(parseWeight('22', 'imperial')).toBe(9.97903214)
  })

  it('passes through metric kg', () => {
    expect(parseWeight('25', 'metric')).toBe(25)
  })

  it('rejects non-positive and non-numeric', () => {
    expect(parseWeight('-1', 'metric')).toBeNull()
    expect(parseWeight('abc', 'imperial')).toBeNull()
    expect(parseWeight('', 'metric')).toBeNull()
  })
})

describe('parseOptionalLength', () => {
  it('returns null for blank input', () => {
    expect(parseOptionalLength('', 'metric')).toBeNull()
    expect(parseOptionalLength('   ', 'imperial')).toBeNull()
  })

  it("returns 'invalid' for non-numeric input", () => {
    expect(parseOptionalLength('x', 'metric')).toBe('invalid')
  })

  it('returns a canonical mm value for valid input', () => {
    expect(parseOptionalLength('1/2', 'imperial')).toBe(12.7)
  })
})

describe('formatInputLength', () => {
  it('formats imperial to at most 2 dp, trimmed', () => {
    expect(formatInputLength(412.75, 'imperial')).toBe('16.25')
    expect(formatInputLength(438.15, 'imperial')).toBe('17.25')
  })

  it('trims trailing zeros for imperial', () => {
    expect(formatInputLength(25.4, 'imperial')).toBe('1')
  })

  it('formats metric to at most 1 dp, trimmed', () => {
    expect(formatInputLength(1422.4, 'metric')).toBe('1422.4')
    expect(formatInputLength(1500, 'metric')).toBe('1500')
  })
})

describe('formatInputWeight', () => {
  it('round-trips parseWeight for imperial', () => {
    expect(formatInputWeight(parseWeight('22', 'imperial')!, 'imperial')).toBe('22')
  })

  it('formats metric to at most 3 dp, trimmed', () => {
    expect(formatInputWeight(25, 'metric')).toBe('25')
    expect(formatInputWeight(21.8, 'metric')).toBe('21.8')
  })
})

describe('formatLength (display, fixed dp + unit suffix)', () => {
  it('imperial: 2 dp with " in" suffix', () => {
    expect(formatLength(1422.4, 'imperial')).toBe('56.00 in')
  })

  it('metric: 1 dp with " mm" suffix', () => {
    expect(formatLength(1422.4, 'metric')).toBe('1422.4 mm')
  })
})

describe('formatWeight (display, fixed dp + unit suffix)', () => {
  it('imperial: 1 dp with " lb" suffix', () => {
    expect(formatWeight(520.7516, 'imperial')).toBe('1148.1 lb')
  })

  it('metric: 1 dp with " kg" suffix', () => {
    expect(formatWeight(520.7516, 'metric')).toBe('520.8 kg')
  })
})

describe('formatPercent', () => {
  it('formats a ratio as a 1 dp percent string', () => {
    expect(formatPercent(0.926)).toBe('92.6%')
    expect(formatPercent(1)).toBe('100.0%')
  })
})

describe('stableKey', () => {
  it('sorts object keys recursively', () => {
    expect(stableKey({ b: 1, a: { d: 1, c: 2 } })).toBe('{"a":{"c":2,"d":1},"b":1}')
  })

  it('preserves array element order', () => {
    expect(stableKey({ b: [{ z: 1, y: 2 }, 3] })).toBe('{"b":[{"y":2,"z":1},3]}')
  })
})
