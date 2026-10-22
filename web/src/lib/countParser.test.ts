import { describe, expect, it } from 'vitest'
import { parseCounts } from './countParser.ts'

describe('parseCounts', () => {
  it('parses a single count', () => {
    expect(parseCounts('12')).toEqual({ ok: true, counts: [12] })
  })

  it('expands a range into every integer, low to high inclusive', () => {
    const result = parseCounts('6-24')
    expect(result.ok).toBe(true)
    if (result.ok) {
      expect(result.counts).toHaveLength(19)
      expect(result.counts[0]).toBe(6)
      expect(result.counts[result.counts.length - 1]).toBe(24)
      expect(result.counts).toEqual(Array.from({ length: 19 }, (_, i) => i + 6))
    }
  })

  it('parses a comma-separated list', () => {
    expect(parseCounts('6, 12, 24')).toEqual({ ok: true, counts: [6, 12, 24] })
  })

  it('dedupes repeated values', () => {
    expect(parseCounts('12, 12')).toEqual({ ok: true, counts: [12] })
  })

  it('mixes a range and a plain value, sorted and deduped', () => {
    expect(parseCounts('6-8, 12')).toEqual({ ok: true, counts: [6, 7, 8, 12] })
  })

  it('rejects a descending range', () => {
    const result = parseCounts('24-6')
    expect(result).toEqual({ ok: false, message: 'Range must go low to high' })
  })

  it('rejects a count of zero (below the 1..500 bound)', () => {
    const result = parseCounts('0')
    expect(result.ok).toBe(false)
  })

  it('rejects a count above 500', () => {
    const result = parseCounts('501')
    expect(result.ok).toBe(false)
  })

  it('rejects non-numeric text', () => {
    const result = parseCounts('abc')
    expect(result.ok).toBe(false)
  })

  it('rejects more than 60 distinct counts', () => {
    const text = Array.from({ length: 61 }, (_, i) => i + 1).join(',')
    const result = parseCounts(text)
    expect(result).toEqual({ ok: false, message: 'At most 60 counts' })
  })

  it('accepts exactly 60 distinct counts', () => {
    const text = Array.from({ length: 60 }, (_, i) => i + 1).join(',')
    const result = parseCounts(text)
    expect(result.ok).toBe(true)
    if (result.ok) expect(result.counts).toHaveLength(60)
  })
})
