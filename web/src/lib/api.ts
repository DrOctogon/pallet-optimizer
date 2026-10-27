import { z } from 'zod'
import { vehicleSettingsSchema } from './vehicleSchema.ts'
import type { VehicleSettings } from './vehicleSchema.ts'
import { inputsSchema, solveResultSchema } from './schema.ts'
import type { Inputs, SolveResult, UnitSystem } from './schema.ts'
import { caseDesignInputsSchema } from './caseSchema.ts'
import type { CaseDesignInputs } from './caseSchema.ts'
import { caseDesignInputsV3Schema } from './caseSchemaV3.ts'
import type { CaseDesignInputsV3 } from './caseSchemaV3.ts'
import { mixedPalletInputsSchema } from './mixedSchema.ts'
import type { MixedPalletInputs } from './mixedSchema.ts'

const API_BASE = '/api'

/** Thrown for any non-2xx response. `body` is the parsed JSON body, or null if it wasn't JSON. */
export class ApiError extends Error {
  status: number
  body: unknown

  constructor(status: number, body: unknown, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.body = body
  }
}

/** FastAPI's pydantic validation-error shape: `{detail: [{loc, msg, type}, ...]}`. */
function firstDetailMessage(body: unknown): string | null {
  if (body === null || typeof body !== 'object' || !('detail' in body)) return null
  const detail = (body as Record<string, unknown>).detail
  if (!Array.isArray(detail) || detail.length === 0) return null
  const first = detail[0]
  if (first === null || typeof first !== 'object' || typeof (first as Record<string, unknown>).msg !== 'string') return null
  const msg = (first as Record<string, unknown>).msg as string
  // pydantic prefixes custom validator messages with "Value error, "; strip it so the
  // notice reads as plain prose (Notices renders `Couldn't calculate: {message}`).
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

// --- Pallets (§6, §4.4) ----------------------------------------------------

const palletFields = {
  name: z.string(),
  length_mm: z.number(),
  width_mm: z.number(),
  height_mm: z.number(),
  weight_kg: z.number(),
}

export const presetPalletSchema = z.object({ key: z.string(), ...palletFields }).strict()
export type PresetPallet = z.infer<typeof presetPalletSchema>

export const customPalletSchema = z.object({ id: z.string(), ...palletFields, created_at: z.string() }).strict()
export type CustomPallet = z.infer<typeof customPalletSchema>

const getPalletsResponseSchema = z.object({ presets: z.array(presetPalletSchema), custom: z.array(customPalletSchema) }).strict()

export type NewPallet = {
  name: string
  length_mm: number
  width_mm: number
  height_mm: number
  weight_kg: number
}

// --- Projects (§6, §7) ------------------------------------------------------

// A project's `inputs` is either a v1 `Inputs` (slice 1), a v2 `CaseDesignInputs`, a v3
// `CaseDesignInputsV3` (Case Designer; task W2 — the Case Designer only ever sends v3 from
// now on, but an old v2 project still round-trips) or a v4 `MixedPalletInputs` (Mixed pallet;
// task W6, R2), discriminated on the shared `mode` field (design spec §7/§9, mirrors the
// API's `ProjectInputs` in `models.py`). Plain `z.union`, not `z.discriminatedUnion`, because
// the member schemas are wrapped in `.superRefine` (`ZodEffects`, not bare `ZodObject`), which
// `discriminatedUnion` doesn't accept.
const projectInputsSchema = z.union([inputsSchema, caseDesignInputsSchema, caseDesignInputsV3Schema, mixedPalletInputsSchema])

export const projectSchema = z
  .object({
    id: z.string(),
    name: z.string(),
    unit_system: z.enum(['imperial', 'metric']),
    inputs: projectInputsSchema,
    selected_solution_key: z.string().nullable(),
    vehicle_load: vehicleSettingsSchema.nullable().optional(),
    version: z.number().int(),
    created_at: z.string(),
    updated_at: z.string(),
  })
  .strict()
export type Project = z.infer<typeof projectSchema>

export const projectSummarySchema = z.object({ id: z.string(), name: z.string(), updated_at: z.string() }).strict()
export type ProjectSummary = z.infer<typeof projectSummarySchema>

export type ProjectIn = {
  name: string
  unit_system: UnitSystem
  inputs: Inputs | CaseDesignInputs | CaseDesignInputsV3 | MixedPalletInputs
  selected_solution_key: string | null
  vehicle_load?: VehicleSettings | null
}

export type ReportRequest = {
  project_name?: string
  unit_system: UnitSystem
  inputs: Inputs
  solution_key: string
  vehicle_load?: VehicleSettings | null
  snapshot_png_base64?: string
}

// --- Endpoints ---------------------------------------------------------------

export async function solveRequest(inputs: Inputs, signal?: AbortSignal): Promise<SolveResult> {
  const json = await request('/solve', jsonInit('POST', inputs, signal))
  return solveResultSchema.parse(json)
}

export async function getPallets(): Promise<{ presets: PresetPallet[]; custom: CustomPallet[] }> {
  const json = await request('/pallets')
  return getPalletsResponseSchema.parse(json)
}

export async function createPallet(p: NewPallet): Promise<CustomPallet> {
  const json = await request('/pallets', jsonInit('POST', p))
  return customPalletSchema.parse(json)
}

export async function deletePallet(id: string): Promise<void> {
  await request(`/pallets/${id}`, { method: 'DELETE' })
}

export async function listProjects(): Promise<ProjectSummary[]> {
  const json = await request('/projects')
  return z.array(projectSummarySchema).parse(json)
}

export async function getProject(id: string): Promise<Project> {
  const json = await request(`/projects/${id}`)
  return projectSchema.parse(json)
}

export async function createProject(p: ProjectIn): Promise<Project> {
  const json = await request('/projects', jsonInit('POST', p))
  return projectSchema.parse(json)
}

export async function updateProject(id: string, p: ProjectIn & { version: number }): Promise<Project> {
  const json = await request(`/projects/${id}`, jsonInit('PUT', p))
  return projectSchema.parse(json)
}

export async function deleteProject(id: string): Promise<void> {
  await request(`/projects/${id}`, { method: 'DELETE' })
}

export async function downloadReport(req: ReportRequest): Promise<Blob> {
  const res = await fetch(`${API_BASE}/report.pdf`, jsonInit('POST', req))
  await throwIfNotOk(res)
  return await res.blob()
}
