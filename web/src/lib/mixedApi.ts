import { mixedPalletResultSchema } from './mixedSchema.ts'
import type { MixedPalletInputs, MixedPalletResult } from './mixedSchema.ts'
import type { UnitSystem } from './schema.ts'
import { ApiError } from './api.ts'

const API_BASE = '/api'

// throwIfNotOk/firstDetailMessage/jsonInit are duplicated from api.ts (same precedent as
// caseApi.ts; seams §3.4 notes this duplication already exists and isn't tripled here).

/** FastAPI's pydantic validation-error shape: `{detail: [{loc, msg, type}, ...]}` (mirrors api.ts). */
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

/** POST /api/mixed-pallet (§6): re-solves the whole order server-side, through the shared pool. */
export async function postMixedPallet(inputs: MixedPalletInputs, signal?: AbortSignal): Promise<MixedPalletResult> {
  const json = await request('/mixed-pallet', jsonInit('POST', inputs, signal))
  return mixedPalletResultSchema.parse(json)
}

/** POST /api/mixed-pallet/report.pdf (§6): `build_ids: null` means "every build", else only those. */
export async function postMixedReport(
  inputs: MixedPalletInputs,
  unitSystem: UnitSystem,
  buildIds: string[] | null,
): Promise<Blob> {
  const res = await fetch(`${API_BASE}/mixed-pallet/report.pdf`, jsonInit('POST', { inputs, unit_system: unitSystem, build_ids: buildIds }))
  await throwIfNotOk(res)
  return await res.blob()
}
