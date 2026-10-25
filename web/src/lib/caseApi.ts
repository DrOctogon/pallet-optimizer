import { z } from 'zod'
import type { VehicleSettings } from './vehicleSchema.ts'
import { boardSchema, casePresetSchema } from './caseSchema.ts'
import type { Board, CaseDesignInputs, CasePreset } from './caseSchema.ts'
import { caseDesignResultV3Schema } from './caseSchemaV3.ts'
import type { CaseDesignInputsV3, CaseDesignResultV3 } from './caseSchemaV3.ts'
import type { UnitSystem } from './schema.ts'
import { ApiError } from './api.ts'

const API_BASE = '/api'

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

export type CaseReportRequest = {
  // The server accepts v2 or v3 inputs for the report (spec §7); the client always builds
  // this from `caseStore.inputs`, which is v3 from now on, but v2 stays legal here too.
  inputs: CaseDesignInputs | CaseDesignInputsV3
  candidate_key: string
  pallet_solution_key?: string
  unit_system: UnitSystem
  vehicle_load?: VehicleSettings | null
}

// NOTE: case CRUD (listCases, createCase, updateCase, deleteCase) lives in casesApi.ts, owned by
// W3 (global-constraints.md Wave B ruling); this file is limited to design/catalog/report calls.

/** POST /api/case-design with a v3 request; the server still accepts v2 separately (spec §7),
 * but the client only ever sends v3 from now on (brief: "the v2 client path is removed"). */
export async function designCases(inputs: CaseDesignInputsV3, signal?: AbortSignal): Promise<CaseDesignResultV3> {
  const json = await request('/case-design', jsonInit('POST', inputs, signal))
  return caseDesignResultV3Schema.parse(json)
}

export async function getBoards(): Promise<Board[]> {
  const json = await request('/boards')
  return z.array(boardSchema).parse(json)
}

export async function getCasePresets(): Promise<CasePreset[]> {
  const json = await request('/case-presets')
  return z.array(casePresetSchema).parse(json)
}

export async function caseReportPdf(req: CaseReportRequest): Promise<Blob> {
  const res = await fetch(`${API_BASE}/case-design/report.pdf`, jsonInit('POST', req))
  await throwIfNotOk(res)
  return await res.blob()
}
