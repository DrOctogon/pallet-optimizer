import { z } from 'zod'
import { vehicleSchema, vehicleLoadInputsSchema, vehicleLoadResultSchema } from './vehicleSchema.ts'
import type { Vehicle, VehicleLoadInputs, VehicleLoadResult } from './vehicleSchema.ts'
import { ApiError } from './api.ts'

const API_BASE = '/api'

// NOTE: this duplicates api.ts's/caseApi.ts's small error-handling helpers (`firstDetailMessage`,
// `throwIfNotOk`, `request`, `jsonInit`) rather than importing them — mirrors the existing
// pattern between those two files (neither exports its copies either).

/** FastAPI's pydantic validation-error shape: `{detail: [{loc, msg, type}, ...]}`. */
function firstDetailMessage(body: unknown): string | null {
  if (body === null || typeof body !== 'object' || !('detail' in body)) return null
  const detail = (body as Record<string, unknown>).detail
  if (!Array.isArray(detail) || detail.length === 0) return null
  const first = detail[0]
  if (first === null || typeof first !== 'object' || typeof (first as Record<string, unknown>).msg !== 'string') return null
  const msg = (first as Record<string, unknown>).msg as string
  return msg.replace(/^Value error,\s*/, '')
}

async function throwIfNotOk(res: Response): Promise<void> {
  if (res.ok) return
  let body: unknown = null
  try {
    body = await res.json()
  } catch {
    body = null
  }
  let message = res.statusText
  if (body !== null && typeof body === 'object' && 'error' in body && typeof (body as Record<string, unknown>).error === 'string') {
    message = (body as Record<string, unknown>).error as string
  } else {
    const detailMessage = firstDetailMessage(body)
    if (detailMessage !== null) message = detailMessage
  }
  throw new ApiError(res.status, body, message)
}

async function request(path: string, init?: RequestInit): Promise<unknown> {
  const res = await fetch(`${API_BASE}${path}`, init)
  await throwIfNotOk(res)
  if (res.status === 204) return undefined
  return res.json()
}

function jsonInit(method: string, body: unknown, signal?: AbortSignal): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal }
}

/** A saved custom vehicle: the full `Vehicle` shape (Wire Formats: `source` is `""` for
 * custom vehicles, `key` still always present) plus the server-assigned `id`. */
export const customVehicleSchema = vehicleSchema.safeExtend({ id: z.string() })
export type CustomVehicle = z.infer<typeof customVehicleSchema>

const listVehiclesResponseSchema = z
  .object({
    presets: z.array(vehicleSchema),
    custom: z.array(customVehicleSchema),
  })
  .strict()

/** POST /api/vehicle-load (spec §6, §7). */
export async function vehicleLoad(inputs: VehicleLoadInputs, signal?: AbortSignal): Promise<VehicleLoadResult> {
  const json = await request('/vehicle-load', jsonInit('POST', inputs, signal))
  return vehicleLoadResultSchema.parse(json)
}

/** GET /api/vehicles — presets + custom vehicles (mirrors `getPallets`, spec §7). */
export async function listVehicles(): Promise<{ presets: Vehicle[]; custom: CustomVehicle[] }> {
  const json = await request('/vehicles')
  return listVehiclesResponseSchema.parse(json)
}

/** POST /api/vehicles — saves `v` as a custom vehicle (mirrors `createPallet`, spec §7). */
export async function createVehicle(v: Vehicle): Promise<CustomVehicle> {
  const json = await request('/vehicles', jsonInit('POST', v))
  return customVehicleSchema.parse(json)
}

/** DELETE /api/vehicles/{id} (mirrors `deletePallet`, spec §7). */
export async function deleteVehicle(id: string): Promise<void> {
  await request(`/vehicles/${id}`, { method: 'DELETE' })
}

// Re-exported so callers that only import from vehicleApi.ts can still validate a raw request
// shape before sending it (mirrors caseApi.ts not needing this, since it has no such caller yet).
export { vehicleLoadInputsSchema }
