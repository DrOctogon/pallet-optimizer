import { compressToEncodedURIComponent, decompressFromEncodedURIComponent } from 'lz-string'
import { z } from 'zod'
import { inputsSchema } from './schema.ts'
import type { Inputs, UnitSystem } from './schema.ts'
import { caseDesignInputsSchema } from './caseSchema.ts'
import type { CaseDesignInputs } from './caseSchema.ts'

export type SharePayloadV1 = {
  schema_version: 1
  solver_version: string
  unit_system: UnitSystem
  inputs: Inputs
  sel: string | null
}

export type SharePayloadV2 = {
  schema_version: 2
  unit_system: UnitSystem
  inputs: CaseDesignInputs
  candidate_key: string | null
  view: 'case' | 'pallet'
  pallet_solution_key: string | null
}

/** Either a v1 (pallet) or v2 (case design) share payload (spec §8 Wire Format v2). */
export type SharePayload = SharePayloadV1 | SharePayloadV2

const sharePayloadV1Schema = z
  .object({
    schema_version: z.literal(1),
    solver_version: z.string(),
    unit_system: z.enum(['imperial', 'metric']),
    inputs: inputsSchema,
    sel: z.string().nullable(),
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

const sharePayloadSchema = z.discriminatedUnion('schema_version', [sharePayloadV1Schema, sharePayloadV2Schema])

export type DecodeShareResult = { ok: true; payload: SharePayload } | { ok: false; error: 'missing' | 'malformed' }

/** Encodes a share payload as a `#s=<lz-string encodedURIComponent of JSON>` hash fragment (spec §8). */
export function encodeShare(p: SharePayload): string {
  return `#s=${compressToEncodedURIComponent(JSON.stringify(p))}`
}

/** Decodes and zod-validates a share hash (v1 or v2); any failure (incl. exceptions) maps to 'malformed'. */
export function decodeShare(hash: string): DecodeShareResult {
  const match = hash.match(/^#s=(.*)$/)
  if (!match || match[1] === '') return { ok: false, error: 'missing' }
  try {
    const decompressed = decompressFromEncodedURIComponent(match[1]!)
    if (decompressed === null || decompressed === '') return { ok: false, error: 'malformed' }
    const parsed = JSON.parse(decompressed)
    const result = sharePayloadSchema.safeParse(parsed)
    if (!result.success) return { ok: false, error: 'malformed' }
    return { ok: true, payload: result.data }
  } catch {
    return { ok: false, error: 'malformed' }
  }
}

/** True once the encoded hash fragment exceeds the share-link length budget (spec §8). */
export function shareTooLong(hash: string): boolean {
  return hash.length > 8000
}
