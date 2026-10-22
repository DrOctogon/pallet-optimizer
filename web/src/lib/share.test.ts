import { describe, expect, it } from 'vitest'
import { decodeShare, encodeShare, shareTooLong } from './share.ts'
import type { SharePayload, SharePayloadV1, SharePayloadV2 } from './share.ts'
import { FALLBACK_PALLETS, starterInputs } from './defaults.ts'
import { newCaseDesignInputs } from './caseDefaults.ts'

const inputs = starterInputs('imperial', FALLBACK_PALLETS[0]!)

function makePayload(overrides?: Partial<SharePayloadV1>): SharePayloadV1 {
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
    const bad = { ...makePayload(), schema_version: 99 } as unknown as SharePayload
    expect(decodeShare(encodeShare(bad))).toEqual({ ok: false, error: 'malformed' })
  })

  it("returns { ok: false, error: 'malformed' } when inputs fail validation", () => {
    const bad = { ...makePayload(), inputs: { ...inputs, case: null } } as unknown as SharePayload
    expect(decodeShare(encodeShare(bad))).toEqual({ ok: false, error: 'malformed' })
  })
})

// --- v2 (case design) share payloads ---------------------------------------

function makeV2Payload(overrides?: Partial<SharePayloadV2>): SharePayloadV2 {
  return {
    schema_version: 2,
    unit_system: 'imperial',
    inputs: newCaseDesignInputs('imperial'),
    candidate_key: 'rsc|c|4000|2,2,4|0|408000x158000x216000|12|H',
    view: 'case',
    pallet_solution_key: null,
    ...overrides,
  }
}

describe('decodeShare (v2)', () => {
  it('round-trips a v2 (case design) payload', () => {
    const payload = makeV2Payload()
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded).toEqual({ ok: true, payload })
  })

  it('round-trips a v2 payload with nulls and view "pallet"', () => {
    const payload = makeV2Payload({ candidate_key: null, pallet_solution_key: null, view: 'pallet' })
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded).toEqual({ ok: true, payload })
  })

  it("returns { ok: false, error: 'malformed' } for a v2 payload missing a required field", () => {
    const bad = { ...makeV2Payload(), inputs: undefined } as unknown as SharePayload
    expect(decodeShare(encodeShare(bad))).toEqual({ ok: false, error: 'malformed' })
  })

  it("returns { ok: false, error: 'malformed' } for a v2 payload with an unsupported view value", () => {
    const bad = { ...makeV2Payload(), view: 'bogus' } as unknown as SharePayload
    expect(decodeShare(encodeShare(bad))).toEqual({ ok: false, error: 'malformed' })
  })
})

describe('shareTooLong', () => {
  it('is false at exactly 8000 characters', () => {
    expect(shareTooLong('a'.repeat(8000))).toBe(false)
  })

  it('is true at 8001 characters', () => {
    expect(shareTooLong('a'.repeat(8001))).toBe(true)
  })
})
