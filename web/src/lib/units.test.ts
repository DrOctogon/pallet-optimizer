import { describe, expect, it } from 'vitest'
import {
  canonicalKg,
  canonicalMm,
  formatFtIn,
  formatInputLength,
  formatInputWeight,
  formatLength,
  formatPercent,
  formatWeight,
  gsmToLbPerMsf,
  gToOz,
  inToMm,
  lbPerMsfToGsm,
  m2ToFt2,
  mmToIn3dp,
  mmToPt,
  parseFtIn,
  parseLength,
  parseOptionalLength,
  parseWeight,
  ptToMm,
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

describe('mmToIn3dp / inToMm (caliper)', () => {
  it('converts 4.0 mm to 0.157 in (3 dp)', () => {
    expect(mmToIn3dp(4.0)).toBe(0.157)
  })

  it('converts 0.157 in back to mm', () => {
    expect(inToMm(0.157)).toBeCloseTo(3.9878, 4)
  })
})

describe('gsmToLbPerMsf / lbPerMsfToGsm (basis weight)', () => {
  it('converts 481.6 gsm to 98.6 lb/MSF (1 dp display)', () => {
    expect(Number(gsmToLbPerMsf(481.6).toFixed(1))).toBe(98.6)
  })

  it('converts 98.6 lb/MSF back to approximately 481.6 gsm', () => {
    expect(lbPerMsfToGsm(98.6)).toBeCloseTo(481.4074, 3)
  })
})

describe('m2ToFt2', () => {
  it('converts 0.408605 m² to 4.398 ft²', () => {
    expect(Number(m2ToFt2(0.408605).toFixed(3))).toBe(4.398)
  })
})

describe('gToOz', () => {
  it('converts 196.784 g to 6.94 oz', () => {
    expect(Number(gToOz(196.784).toFixed(2))).toBe(6.94)
  })
})

describe('caliper and basis weight survive 10 unit toggles (Review Focus 4)', () => {
  it('a toggle that only re-displays (no edit) never rewrites the stored caliper mm', () => {
    const storedMm = 4.0
    // Toggling units without editing must redisplay the *same* stored value every time.
    for (let i = 0; i < 10; i++) {
      expect(mmToIn3dp(storedMm)).toBe(0.157)
    }
  })

  it('round-tripping caliper mm through display rounding stabilizes within one toggle, not drifting further', () => {
    let mm = 4.0
    const afterFirstToggle = inToMm(mmToIn3dp(mm))
    mm = afterFirstToggle
    for (let i = 0; i < 9; i++) {
      const next = inToMm(mmToIn3dp(mm))
      expect(next).toBe(afterFirstToggle)
      mm = next
    }
    // Drift from the true value is bounded by display rounding (half of 0.001 in).
    expect(Math.abs(afterFirstToggle - 4.0)).toBeLessThan(0.0005 * 25.4)
  })

  it('round-tripping basis weight through display rounding stabilizes within one toggle', () => {
    let gsm = 481.6
    const afterFirstToggle = lbPerMsfToGsm(Number(gsmToLbPerMsf(gsm).toFixed(1)))
    gsm = afterFirstToggle
    for (let i = 0; i < 9; i++) {
      const next = lbPerMsfToGsm(Number(gsmToLbPerMsf(gsm).toFixed(1)))
      expect(next).toBeCloseTo(afterFirstToggle, 6)
      gsm = next
    }
  })
})

describe('ptToMm / mmToPt (§4.2 caliper; 1 pt = 0.0254 mm)', () => {
  it('ptToMm(18) is the pure conversion 0.4572 mm', () => {
    expect(ptToMm(18)).toBe(0.4572)
  })

  it('mmToPt inverts ptToMm', () => {
    expect(mmToPt(ptToMm(18))).toBeCloseTo(18, 10)
  })
})

describe('caliper pt survives 10 unit toggles (W1 brief, Review Focus 4 for pt)', () => {
  it('the stored sbs-18 catalog caliper (0.457 mm, µm-quantized) displays as 18 pt every toggle', () => {
    const storedMm = 0.457 // PAPERBOARDS 'sbs-18' caliper_mm; ptToMm(18) === 0.4572, catalog rounds to whole µm
    for (let i = 0; i < 10; i++) {
      const ptDisplay = Number(mmToPt(storedMm).toFixed(1)) // display pt to 1 dp
      expect(ptDisplay === 18 ? '18' : String(ptDisplay)).toBe('18') // trailing .0 strips to "18"
    }
  })
})

describe('formatFtIn / parseFtIn (§9 Units; vehicle inside/door dims)', () => {
  it('formats 16002 mm as 52\' 6" (rounded to the nearest whole inch)', () => {
    expect(formatFtIn(16002)).toBe('52\' 6"')
  })

  it('parses "52\' 6\\"" back to 16002 mm', () => {
    expect(parseFtIn('52\' 6"')).toBe(16002)
  })

  it('parses "52\'6" (no space, no inch mark)', () => {
    expect(parseFtIn("52'6")).toBe(16002)
  })

  it('parses \'630"\' (inches only, with inch mark)', () => {
    expect(parseFtIn('630"')).toBe(16002)
  })

  it('parses "630 in" (inches with unit word)', () => {
    expect(parseFtIn('630 in')).toBe(16002)
  })

  it('rejects empty and non-numeric input', () => {
    expect(parseFtIn('')).toBeNull()
    expect(parseFtIn('abc')).toBeNull()
  })

  it('round-trips formatFtIn through parseFtIn', () => {
    expect(parseFtIn(formatFtIn(16002))).toBe(16002)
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
