import { compressToEncodedURIComponent, decompressFromEncodedURIComponent } from 'lz-string'
import { z } from 'zod'
import { inputsSchema } from './schema.ts'
import type { Inputs, UnitSystem } from './schema.ts'
import { caseDesignInputsSchema } from './caseSchema.ts'
import type { CaseDesignInputs } from './caseSchema.ts'
import { caseDesignInputsV3Schema } from './caseSchemaV3.ts'
import type { CaseDesignInputsV3 } from './caseSchemaV3.ts'
import { vehicleSettingsSchema } from './vehicleSchema.ts'
import type { VehicleSettings } from './vehicleSchema.ts'
import { mixedPalletInputsSchema } from './mixedSchema.ts'
import type { MixedPalletInputs } from './mixedSchema.ts'

export type SharePayloadV1 = {
  schema_version: 1
  solver_version: string
  unit_system: UnitSystem
  inputs: Inputs
  sel: string | null
  /** Optional (Wire Formats "v1 (pallet tool)"): old v1 links lack both this and `view` and
   * still decode (`vehicle_load` unset, `view` defaulting to "pallet" at the store layer). */
  vehicle_load?: VehicleSettings | null
  view?: 'pallet' | 'vehicle'
}

export type SharePayloadV2 = {
  schema_version: 2
  unit_system: UnitSystem
  inputs: CaseDesignInputs
  candidate_key: string | null
  view: 'case' | 'pallet'
  pallet_solution_key: string | null
}

/**
 * v3 (Case Designer, always written from now on): the v2 payload with `schema_version: 3`,
 * `inputs` upgraded to the v3 request shape, `view` gaining `"vehicle"`, and `vehicle_load`
 * (Wire Formats "Share payloads").
 */
export type SharePayloadV3 = {
  schema_version: 3
  unit_system: UnitSystem
  inputs: CaseDesignInputsV3
  candidate_key: string | null
  view: 'case' | 'pallet' | 'vehicle'
  pallet_solution_key: string | null
  vehicle_load: VehicleSettings | null
}

/** A v1 (pallet), v2 or v3 (case design) share payload (spec §8/§9 Wire Formats). */
export type SharePayload = SharePayloadV1 | SharePayloadV2 | SharePayloadV3 | SharePayloadV4

/**
 * v4 (Mixed pallet, task W6, spec §7): `{schema_version: 4, inputs, unit_system, view:
 * {selected_build, visible_layers}}` — the view carries only the two fields the spec names;
 * `topView` (mixedStore's own camera flag, W5) always restores to `false` on open, same as a
 * fresh build selection.
 */
export type SharePayloadV4 = {
  schema_version: 4
  unit_system: UnitSystem
  inputs: MixedPalletInputs
  view: { selected_build: string | null; visible_layers: number }
}

const sharePayloadV1Schema = z
  .object({
    schema_version: z.literal(1),
    solver_version: z.string(),
    unit_system: z.enum(['imperial', 'metric']),
    inputs: inputsSchema,
    sel: z.string().nullable(),
    vehicle_load: vehicleSettingsSchema.nullable().optional(),
    view: z.enum(['pallet', 'vehicle']).optional(),
  })
  .strict()

const sharePayloadV2Schema = z
  .object({
    schema_version: z.literal(2),
    unit_system: z.enum(['imperial', 'metric']),
    inputs: caseDesignInputsSchema,
    candidate_key: z.string().nullable(),
    view: z.enum(['case', 'pallet']),
    pallet_solution_key: z.string().nullable(),
  })
  .strict()

const sharePayloadV3Schema = z
  .object({
    schema_version: z.literal(3),
    unit_system: z.enum(['imperial', 'metric']),
    inputs: caseDesignInputsV3Schema,
    candidate_key: z.string().nullable(),
    view: z.enum(['case', 'pallet', 'vehicle']),
    pallet_solution_key: z.string().nullable(),
    vehicle_load: vehicleSettingsSchema.nullable(),
  })
  .strict()

const sharePayloadV4Schema = z
  .object({
    schema_version: z.literal(4),
    unit_system: z.enum(['imperial', 'metric']),
    inputs: mixedPalletInputsSchema,
    view: z.object({ selected_build: z.string().nullable(), visible_layers: z.number().int().gte(1) }).strict(),
  })
  .strict()

const sharePayloadSchema = z.discriminatedUnion('schema_version', [sharePayloadV1Schema, sharePayloadV2Schema, sharePayloadV3Schema, sharePayloadV4Schema])

export type DecodeShareResult = { ok: true; payload: SharePayload } | { ok: false; error: 'missing' | 'malformed' }

/** Encodes a share payload as a `#s=<lz-string encodedURIComponent of JSON>` hash fragment (spec §8/§9). */
export function encodeShare(p: SharePayload): string {
  return `#s=${compressToEncodedURIComponent(JSON.stringify(p))}`
}

/**
 * Decodes and zod-validates a share hash (v1, v2 or v3); any failure (incl. exceptions) maps
 * to 'malformed'. A v2 payload is returned unchanged here — the caller (`caseStore.loadFromShare`)
 * is responsible for upgrading it to v3.
 */
export function decodeShare(hash: string): DecodeShareResult {
  const match = hash.match(/^#s=(.*)$/)
  if (!match || match[1] === '') return { ok: false, error: 'missing' }
  try {
    const decompressed = decompressFromEncodedURIComponent(match[1]!)
    if (decompressed === null || decompressed === '') return { ok: false, error: 'malformed' }
    const parsed = JSON.parse(decompressed)
    const result = sharePayloadSchema.safeParse(parsed)
    if (!result.success) return { ok: false, error: 'malformed' }
    return { ok: true, payload: result.data as SharePayload }
  } catch {
    return { ok: false, error: 'malformed' }
  }
}

/** True once the encoded hash fragment exceeds the share-link length budget (spec §8). */
export function shareTooLong(hash: string): boolean {
  return hash.length > 8000
}
