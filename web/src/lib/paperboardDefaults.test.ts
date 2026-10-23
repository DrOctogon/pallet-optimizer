import { describe, expect, it } from 'vitest'
import { INNER_STYLES, newInnerSpec, PAPERBOARDS } from './paperboardDefaults.ts'
import { innerSpecSchema, paperboardSchema } from './caseSchemaV3.ts'

describe('PAPERBOARDS', () => {
  it('matches the §4.2 paperboard table exactly, in table order', () => {
    expect(PAPERBOARDS).toEqual([
      { key: 'sbs-16', name: 'SBS 16 pt', caliper_mm: 0.406, grammage_gsm: 352, derived: false },
      { key: 'sbs-18', name: 'SBS 18 pt', caliper_mm: 0.457, grammage_gsm: 396, derived: false },
      { key: 'sbs-24', name: 'SBS 24 pt', caliper_mm: 0.61, grammage_gsm: 528, derived: false },
      { key: 'fbb-18', name: 'Folding boxboard 18 pt', caliper_mm: 0.457, grammage_gsm: 396, derived: true },
      { key: 'ccnb-20', name: 'Recycled CCNB 20 pt', caliper_mm: 0.508, grammage_gsm: 440, derived: true },
    ])
  })

  it('every row parses against paperboardSchema', () => {
    for (const board of PAPERBOARDS) {
      expect(paperboardSchema.safeParse(board).success).toBe(true)
    }
  })

  it('has exactly 5 boards with no duplicate keys', () => {
    expect(PAPERBOARDS).toHaveLength(5)
    expect(new Set(PAPERBOARDS.map((b) => b.key)).size).toBe(5)
  })
})

describe('INNER_STYLES', () => {
  it('has the 4 styles with key, label and a one-line description', () => {
    expect(INNER_STYLES.map((s) => s.key)).toEqual(['rte', 'ste', 'seal_end', 'auto_bottom'])
    expect(INNER_STYLES.find((s) => s.key === 'rte')?.label).toBe('Reverse tuck end')
    expect(INNER_STYLES.find((s) => s.key === 'ste')?.label).toBe('Straight tuck end')
    expect(INNER_STYLES.find((s) => s.key === 'seal_end')?.label).toBe('Seal end')
    expect(INNER_STYLES.find((s) => s.key === 'auto_bottom')?.label).toBe('Auto-bottom (crash lock)')
    for (const style of INNER_STYLES) {
      expect(style.description.length).toBeGreaterThan(0)
      expect(style.description).not.toContain('\n')
    }
  })
})

describe('newInnerSpec', () => {
  it('returns the Wire Formats default with Designed [6], parsing against innerSpecSchema', () => {
    const spec = newInnerSpec()
    expect(spec.style).toBe('rte')
    expect(spec.board.key).toBe('sbs-18')
    expect(spec.sizing).toEqual({ kind: 'designed', units_per_inner: [6] })
    expect(innerSpecSchema.safeParse(spec).success).toBe(true)
  })
})
