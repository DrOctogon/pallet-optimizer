import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, createCase, deleteCase, listCases, updateCase } from './casesApi.ts'
import type { CustomCase } from './caseSchema.ts'

type MockResponseOptions = { status?: number; body?: unknown }

function mockResponse({ status = 200, body = null }: MockResponseOptions) {
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: 'Error',
    json: async () => body,
  }
}

const sampleCase: CustomCase = {
  id: 'case-1',
  name: 'My case',
  basis: 'inside',
  dims_mm: { length: 400, width: 150, height: 200 },
  style: 'rsc',
  board: { key: 'c', name: 'C flute single wall', caliper_mm: 4.0, grammage_gsm: 481.6 },
  allowances: null,
  blank: { joint_mm: 35, flap_gap_mm: 3 },
  dividers: { enabled: false, thickness_mm: 2, grammage_gsm: 400 },
  rounding_mm: 1,
  version: 1,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('listCases', () => {
  it('GETs /api/cases and parses an array of CustomCase', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: [sampleCase] }))
    vi.stubGlobal('fetch', fetchMock)

    expect(await listCases()).toEqual([sampleCase])
    expect(fetchMock).toHaveBeenCalledWith('/api/cases')
  })

  it('throws ApiError on a non-2xx response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 500, body: { error: 'server_error' } })))
    await expect(listCases()).rejects.toBeInstanceOf(ApiError)
  })
})

describe('createCase', () => {
  it('POSTs the new-case fields (no id/version/timestamps) and parses the created CustomCase', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ status: 201, body: sampleCase }))
    vi.stubGlobal('fetch', fetchMock)

    const { id: _id, version: _version, created_at: _created_at, updated_at: _updated_at, ...newCase } = sampleCase
    const got = await createCase(newCase)

    expect(got).toEqual(sampleCase)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/cases')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual(newCase)
  })
})

describe('updateCase', () => {
  it('PUTs the fields plus version and parses the updated CustomCase', async () => {
    const updated = { ...sampleCase, version: 2 }
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: updated }))
    vi.stubGlobal('fetch', fetchMock)

    const { id: _id, created_at: _created_at, updated_at: _updated_at, ...rest } = sampleCase
    const got = await updateCase('case-1', rest)

    expect(got).toEqual(updated)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/cases/case-1')
    expect(init.method).toBe('PUT')
    expect(JSON.parse(init.body)).toEqual(rest)
  })

  it('throws ApiError(409) on a version conflict', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 409, body: { error: 'version_conflict', current_version: 3 } })))
    const { id: _id, created_at: _created_at, updated_at: _updated_at, ...rest } = sampleCase
    await expect(updateCase('case-1', rest)).rejects.toMatchObject({ status: 409, body: { error: 'version_conflict', current_version: 3 } })
  })
})

describe('deleteCase', () => {
  it('DELETEs /api/cases/:id and resolves on 204 with no body', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ status: 204 }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(deleteCase('case-1')).resolves.toBeUndefined()
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/cases/case-1')
    expect(init.method).toBe('DELETE')
  })
})
