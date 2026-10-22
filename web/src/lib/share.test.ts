import { describe, expect, it } from 'vitest'
import { decodeShare, encodeShare } from './share.ts'
import type { SharePayload } from './share.ts'
import { FALLBACK_PALLETS, starterInputs } from './defaults.ts'

const inputs = starterInputs('imperial', FALLBACK_PALLETS[0]!)

function makePayload(overrides?: Partial<SharePayload>): SharePayload {
  return {
    schema_version: 1,
    solver_version: '0.1.0',
    unit_system: 'imperial',
    inputs,
    sel: 'H|column|column',
    ...overrides,
  }
}

describe('encodeShare', () => {
  it('returns a #s= prefixed hash', () => {
    const hash = encodeShare(makePayload())
    expect(hash.startsWith('#s=')).toBe(true)
  })
})

describe('decodeShare', () => {
  it('round-trips a payload with a selected solution key', () => {
    const payload = makePayload()
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded).toEqual({ ok: true, payload })
  })

  it('round-trips a payload with sel: null', () => {
    const payload = makePayload({ sel: null })
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded).toEqual({ ok: true, payload })
  })

  it("returns { ok: false, error: 'malformed' } for garbage after #s=", () => {
    expect(decodeShare('#s=garbage')).toEqual({ ok: false, error: 'malformed' })
  })

  it("returns { ok: false, error: 'missing' } for an empty hash", () => {
    expect(decodeShare('')).toEqual({ ok: false, error: 'missing' })
  })

  it("returns { ok: false, error: 'missing' } when the hash has no s= payload", () => {
    expect(decodeShare('#other=1')).toEqual({ ok: false, error: 'missing' })
  })

  it("returns { ok: false, error: 'malformed' } for an unsupported schema_version", () => {
    const bad = { ...makePayload(), schema_version: 2 } as unknown as SharePayload
    expect(decodeShare(encodeShare(bad))).toEqual({ ok: false, error: 'malformed' })
  })

  it("returns { ok: false, error: 'malformed' } when inputs fail validation", () => {
    const bad = { ...makePayload(), inputs: { ...inputs, case: null } } as unknown as SharePayload
    expect(decodeShare(encodeShare(bad))).toEqual({ ok: false, error: 'malformed' })
  })
})
