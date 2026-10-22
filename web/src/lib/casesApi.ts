import { z } from 'zod'
import { customCaseSchema } from './caseSchema.ts'
import type { CustomCase } from './caseSchema.ts'
import { ApiError } from './api.ts'

const API_BASE = '/api'

/** Cases API (Wave B ruling: W3 owns `/api/cases` CRUD; §4.3a, §7). */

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
  }
  throw new ApiError(res.status, body, message)
}

function jsonInit(method: string, body: unknown): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
}

/** The fields a client sends: a `CustomCase` minus server-assigned id/version/timestamps. */
export type NewCustomCase = Omit<CustomCase, 'id' | 'version' | 'created_at' | 'updated_at'>

export async function listCases(): Promise<CustomCase[]> {
  const res = await fetch(`${API_BASE}/cases`)
  await throwIfNotOk(res)
  return z.array(customCaseSchema).parse(await res.json())
}

export async function createCase(c: NewCustomCase): Promise<CustomCase> {
  const res = await fetch(`${API_BASE}/cases`, jsonInit('POST', c))
  await throwIfNotOk(res)
  return customCaseSchema.parse(await res.json())
}

export async function updateCase(id: string, c: NewCustomCase & { version: number }): Promise<CustomCase> {
  const res = await fetch(`${API_BASE}/cases/${id}`, jsonInit('PUT', c))
  await throwIfNotOk(res)
  return customCaseSchema.parse(await res.json())
}

export async function deleteCase(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/cases/${id}`, { method: 'DELETE' })
  await throwIfNotOk(res)
}

export { ApiError }
