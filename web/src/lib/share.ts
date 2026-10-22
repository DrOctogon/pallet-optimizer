import { compressToEncodedURIComponent, decompressFromEncodedURIComponent } from 'lz-string'
import { z } from 'zod'
import { inputsSchema } from './schema.ts'
import type { Inputs, UnitSystem } from './schema.ts'

export type SharePayload = {
  schema_version: 1
  solver_version: string
  unit_system: UnitSystem
  inputs: Inputs
  sel: string | null
}

const sharePayloadSchema = z
  .object({
    schema_version: z.literal(1),
    solver_version: z.string(),
    unit_system: z.enum(['imperial', 'metric']),
    inputs: inputsSchema,
    sel: z.string().nullable(),
  })
  .strict()

export type DecodeShareResult = { ok: true; payload: SharePayload } | { ok: false; error: 'missing' | 'malformed' }

/** Encodes a share payload as a `#s=<lz-string encodedURIComponent of JSON>` hash fragment (spec §8). */
export function encodeShare(p: SharePayload): string {
  return `#s=${compressToEncodedURIComponent(JSON.stringify(p))}`
}

/** Decodes and zod-validates a share hash; any failure (incl. exceptions) maps to 'malformed'. */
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
