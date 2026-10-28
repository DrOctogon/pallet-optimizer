import { describe, expect, it } from 'vitest'
import { decodeShare, encodeShare, shareTooLong } from './share.ts'
import type { SharePayload, SharePayloadV1, SharePayloadV2, SharePayloadV3, SharePayloadV4 } from './share.ts'
import { FALLBACK_PALLETS, starterInputs } from './defaults.ts'
import { newCaseDesignInputs } from './caseDefaults.ts'
import { upgradeV2Inputs } from './caseSchemaV3.ts'
import { newInnerSpec } from './paperboardDefaults.ts'
import { VEHICLE_PRESETS } from './vehicleDefaults.ts'
import type { VehicleSettings } from './vehicleSchema.ts'
import { newMixedPalletInputs } from './mixedDefaults.ts'
import type { MixedSku } from './mixedSchema.ts'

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

const vehicleSettings: VehicleSettings = {
  vehicle: VEHICLE_PRESETS[0]!,
  gap_mm: 25,
  allow_rotation: true,
  rank_by_vehicle: false,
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

// --- v1 gains optional vehicle_load / view (Wire Formats "v1 (pallet tool)") ------------

describe('decodeShare (v1 with vehicle_load and view)', () => {
  it('round-trips a v1 payload carrying vehicle_load and view "vehicle"', () => {
    const payload = makePayload({ vehicle_load: vehicleSettings, view: 'vehicle' })
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded).toEqual({ ok: true, payload })
  })

  it('round-trips a v1 payload with vehicle_load: null and view "pallet"', () => {
    const payload = makePayload({ vehicle_load: null, view: 'pallet' })
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded).toEqual({ ok: true, payload })
  })

  it('still decodes an old v1 payload lacking both vehicle_load and view', () => {
    const payload = makePayload()
    expect('vehicle_load' in payload).toBe(false)
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded).toEqual({ ok: true, payload })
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

  it('decoding a v2 payload returns it unchanged (schema_version stays 2)', () => {
    const payload = makeV2Payload()
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded.ok).toBe(true)
    if (decoded.ok) expect(decoded.payload.schema_version).toBe(2)
  })
})

// --- v3 (Case Designer, always written from now on) -----------------------

function makeV3Payload(overrides?: Partial<SharePayloadV3>): SharePayloadV3 {
  return {
    schema_version: 3,
    unit_system: 'imperial',
    inputs: upgradeV2Inputs(newCaseDesignInputs('imperial')),
    candidate_key: 'rsc|c|4000|2,2,4|0|408000x158000x216000|12|H',
    view: 'case',
    pallet_solution_key: null,
    vehicle_load: null,
    ...overrides,
  }
}

describe('decodeShare (v3)', () => {
  it('round-trips a v3 payload with inner: null', () => {
    const payload = makeV3Payload()
    expect(payload.inputs.inner).toBeNull()
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded).toEqual({ ok: true, payload })
  })

  it('round-trips a v3 payload with an inner carton and vehicle_load', () => {
    const inner = newInnerSpec()
    const payload = makeV3Payload({
      inputs: { ...upgradeV2Inputs(newCaseDesignInputs('imperial')), inner },
      vehicle_load: vehicleSettings,
      view: 'vehicle',
    })
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded).toEqual({ ok: true, payload })
  })

  it("returns { ok: false, error: 'malformed' } for a v3 payload missing vehicle_load", () => {
    const bad = { ...makeV3Payload() } as Record<string, unknown>
    delete bad.vehicle_load
    expect(decodeShare(encodeShare(bad as unknown as SharePayload))).toEqual({ ok: false, error: 'malformed' })
  })

  it("returns { ok: false, error: 'malformed' } for a v3 payload with an unsupported view value", () => {
    const bad = { ...makeV3Payload(), view: 'bogus' } as unknown as SharePayload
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

// --- Committed fixture hashes (generated by the pre-change encoder against the exact
// payloads below; implementer-contract.md's "Committed fixture hashes" rule) -----------

describe('committed fixture hashes decode unchanged after the v3 change', () => {
  it('decodes a v1 hash encoded by the pre-change encoder', () => {
    const v1Hash =
      '#s=N4IgzgxgFgpgtgQwPoDcYCcwEsD2A7EALgEYAacHAGzXVQ23yJAAYA6Y15kcgVzywAuSMAE8wA+EyxwADhiwJK3EFjwyeAsEVCRYiOplwES5ODgAmMJtjwBzSjGEBrHkggIwV8u8-aV5ojweSkpyBzsBKCQ4OCIAFmYANlY48gB3LHNI6NjCAGZmONYADnJYLFsoIRiiACYAVlSQNJgKqqQnWyIATlZugHZu5jza4ibFShwW8yQeGXQ2gSIAbRAACRAAXQBfchkJmCXCUDwEOCtCEABxAFkAQQACOOKAdYSH1WVw22yaklHerV0plfrliMxiIkyq1KtUwfVail0jD2p06hxirsQBB8OJ0AhVJo-IgAB5ISYIGblWE5IjEBFNUlIWzoHBgMBIFqLDpdQjdAZ9YZAkBMnA0KAIOy044gb6RIjMYFZKAKrFMviWdASqV-UBylWEIIhJXyw3BShqhBkygIET0QLm7ZYzxKS5rAA+OMoPDgeE9VB9BG2QA'
    const decoded = decodeShare(v1Hash)
    expect(decoded).toEqual({
      ok: true,
      payload: {
        schema_version: 1,
        solver_version: '0.1.0',
        unit_system: 'imperial',
        inputs: {
          schema_version: 1,
          mode: 'single_sku_case',
          case: { id: null, length_mm: 406.4, width_mm: 304.8, height_mm: 254, weight_kg: 9.97903214, allowed_upright: ['H'] },
          pallet: { name: 'GMA 48×40 in', length_mm: 1219.2, width_mm: 1016, height_mm: 152.4, weight_kg: 21.8 },
          constraints: {
            max_load_height_mm: 1524,
            max_gross_weight_kg: 997.9032,
            max_overhang_mm: { length: 0, width: 0 },
            max_underhang_mm: { length: null, width: null },
            max_layers: null,
          },
        },
        sel: 'H|column|column',
      },
    })
  })

  it('decodes a v2 hash encoded by the pre-change encoder, unchanged (not upgraded)', () => {
    const v2Hash =
      '#s=N4IgzgxgFgpgtgQwPoDcYCcwEsD2A7EALgCYAaEAVzywBckwBPMG+IkLOABwywQBsQ5LHk4UaYIqEixEqDNnxEyIODgAmMNhARgYSDdgDmBcp3TqKEGpJB4EcTYRCCQfGHkM0oSOHCIBGAAZA8gB3LDUvHz9CAFYQkFgsQyg6XyVgsJhk1KQAa0MiQIA6WPJ+PhxQmDUkCjMc60IAbRAACRAAXQBfcgg3BHQEPAhHUDcPKPTCBPDI72mEpJS0mMDekG1dG2YGNzZMCBcAIxxBtRs8mAYtFzsHNgBhAAIAMz4xGGfsDzdn0IqLm0fCw3HQ0SIABZyIYhr4EIY9IYwDFIQAOfzFABsGwqVWGowkhDwFD4fHIxz4wzyNgAVjhhKsiABmMogd4IThIQyciGEZkbNRYFAReQ2dwISk1Iivfi6cheLAQPJ4GBgMB85Sw+yIRHclFQ4IbcxUIUePmY2JogDsbLx1Vq9XQjSIrQ6PXI2AAXsJCoRQHlhBcnLpBtAgTgqOJXf5iB7XBxaETQIgAB5IYTYDR88buTxQIgkslhCJeQuk8mJbIrctkjZppBbJHmdX5P1FysA9B4Rs6Zs4VsFJTM8gNnTcKxIIY0XC1vgbEHHIboBi93RE5qdUwVGBNUD3RwgADiAFkAILPdEAdchgWewhcE3zFuI-gAnMVlHMpjEgv4seQyy5NM-ixMQxTQiA1SNG2SiYmiGwQPgzBDIyyYqAg6aVAgtRAUyhCgcQkENrCA4atBKywYQb5vtaxRvoEzLKA2OBoOgUDDIYOauHmZYzCW8xFPWmF1HgGjsZx3FPnxHYCTJFbCVhCAMGKxIKYhwxCmoCAsPk1wHJAAA+ECGbewSGWQZCQoZgSmYEaLBIEqagQ5wSpq+WKOYZsaGR05AijAoRaH2LicDudBgDgHwzvgek3GpdZAA'
    const decoded = decodeShare(v2Hash)
    expect(decoded.ok).toBe(true)
    if (!decoded.ok) return
    expect(decoded.payload).toEqual({
      schema_version: 2,
      unit_system: 'imperial',
      inputs: newCaseDesignInputs('imperial'),
      candidate_key: 'rsc|c|4000|2,2,4|0|408000x158000x216000|12|H',
      view: 'case',
      pallet_solution_key: null,
    })
  })
})

// --- v4 (Mixed pallet, task W6, spec §7) -----------------------------------

function makeV4Payload(overrides?: Partial<SharePayloadV4>): SharePayloadV4 {
  return {
    schema_version: 4,
    unit_system: 'imperial',
    inputs: newMixedPalletInputs('imperial'),
    view: { selected_build: null, visible_layers: 1 },
    ...overrides,
  }
}

describe('decodeShare (v4)', () => {
  it('round-trips a v4 (mixed pallet) payload', () => {
    const payload = makeV4Payload()
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded).toEqual({ ok: true, payload })
  })

  it('round-trips a v4 payload with a selected build and multiple visible layers', () => {
    const payload = makeV4Payload({ view: { selected_build: 'B1', visible_layers: 3 } })
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded).toEqual({ ok: true, payload })
  })

  it("returns { ok: false, error: 'malformed' } for a v4 payload missing view", () => {
    const bad = { ...makeV4Payload() } as Record<string, unknown>
    delete bad.view
    expect(decodeShare(encodeShare(bad as unknown as SharePayload))).toEqual({ ok: false, error: 'malformed' })
  })

  it("returns { ok: false, error: 'malformed' } for a v4 payload with invalid inputs (duplicate sku_id)", () => {
    const base = newMixedPalletInputs('imperial')
    const bad = makeV4Payload({ inputs: { ...base, skus: [base.skus[0]!, base.skus[0]!] } })
    expect(decodeShare(encodeShare(bad))).toEqual({ ok: false, error: 'malformed' })
  })

  it('decoding a v4 payload returns it unchanged (schema_version stays 4)', () => {
    const payload = makeV4Payload()
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded.ok).toBe(true)
    if (decoded.ok) expect(decoded.payload.schema_version).toBe(4)
  })

  // --- B8/criterion 6 (task W13): max_cog_offset_mm round-trips through a v4 share link ------
  it('round-trips a v4 payload with a max_cog_offset_mm limit set', () => {
    const base = newMixedPalletInputs('imperial')
    const payload = makeV4Payload({ inputs: { ...base, constraints: { ...base.constraints, max_cog_offset_mm: 50 } } })
    const decoded = decodeShare(encodeShare(payload))
    expect(decoded).toEqual({ ok: true, payload })
  })

  it('decodes an old v4 link whose constraints lack max_cog_offset_mm entirely as no limit (null)', () => {
    const base = newMixedPalletInputs('imperial')
    const { max_cog_offset_mm: _omit, ...oldConstraints } = base.constraints
    const oldPayload = { ...makeV4Payload(), inputs: { ...base, constraints: oldConstraints } } as unknown as SharePayloadV4
    const decoded = decodeShare(encodeShare(oldPayload))
    expect(decoded.ok).toBe(true)
    if (decoded.ok && decoded.payload.schema_version === 4) {
      expect(decoded.payload.inputs.constraints.max_cog_offset_mm).toBeNull()
    }
  })
})

describe('encodeShare (v4, 150-row share length, spec §7/risk 8)', () => {
  it('stays under the 8,000-char guard for 150 rows with no free-text SKU names', () => {
    const base = newMixedPalletInputs('metric')
    const sku = base.skus[0]!
    const skus: MixedSku[] = Array.from({ length: 150 }, (_, i) => ({
      ...sku,
      sku_id: `S${i}`,
      name: null,
      length_mm: 300 + (i % 50),
      width_mm: 200 + (i % 30),
      height_mm: 150 + (i % 20),
      weight_kg: 5 + (i % 10) * 0.37,
      qty: 10 + (i % 25),
      max_load_on_top_kg: i % 3 === 0 ? null : 50 + i,
    }))
    const payload = makeV4Payload({ unit_system: 'metric', inputs: { ...base, skus }, view: { selected_build: 'B12', visible_layers: 4 } })
    const hash = encodeShare(payload)

    expect(shareTooLong(hash)).toBe(false)
    expect(hash.length).toBeLessThan(8000)
    expect(decodeShare(hash)).toEqual({ ok: true, payload })
  })

  it('exceeds the 8,000-char guard for 150 rows with realistic free-text SKU names (risk 8: confirmed, not just a theoretical margin — the UI falls back to "save the project instead")', () => {
    const base = newMixedPalletInputs('metric')
    const sku = base.skus[0]!
    const skus: MixedSku[] = Array.from({ length: 150 }, (_, i) => ({
      ...sku,
      sku_id: `SKU-${String(i).padStart(4, '0')}`,
      name: `Widget assembly part number ${i} — blue variant`,
      length_mm: 300 + (i % 50),
      width_mm: 200 + (i % 30),
      height_mm: 150 + (i % 20),
      weight_kg: 5 + (i % 10) * 0.37,
      qty: 10 + (i % 25),
      max_load_on_top_kg: i % 3 === 0 ? null : 50 + i,
    }))
    const payload = makeV4Payload({ unit_system: 'metric', inputs: { ...base, skus }, view: { selected_build: 'B12', visible_layers: 4 } })
    const hash = encodeShare(payload)

    // Measured (task-W6-report.md): 8,751 chars — over the 8,000 guard. The crossover with this
    // name shape is ~130-135 rows; names add real weight that the W1 seams measurement (short
    // placeholder names) did not capture.
    expect(shareTooLong(hash)).toBe(true)
    expect(decodeShare(hash)).toEqual({ ok: true, payload }) // still a valid, decodable payload — just over budget
  })
})
