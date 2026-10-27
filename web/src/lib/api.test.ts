import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  createPallet,
  createProject,
  deletePallet,
  deleteProject,
  downloadReport,
  getPallets,
  getProject,
  listProjects,
  solveRequest,
  updateProject,
} from './api.ts'
import { FALLBACK_PALLETS, starterInputs } from './defaults.ts'
import { makeResult } from '../test/factories.ts'
import { newMixedPalletInputs } from './mixedDefaults.ts'

type MockResponseOptions = { status?: number; body?: unknown; blob?: Blob }

function mockResponse({ status = 200, body = null, blob }: MockResponseOptions) {
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: 'Error',
    json: async () => body,
    blob: async () => blob ?? new Blob(),
  }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('solveRequest', () => {
  it('POSTs to /api/solve and parses a valid SolveResult', async () => {
    const result = makeResult()
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: result }))
    vi.stubGlobal('fetch', fetchMock)

    const inputs = starterInputs('imperial', FALLBACK_PALLETS[0]!)
    const got = await solveRequest(inputs)

    expect(got).toEqual(result)
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/solve')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual(inputs)
  })

  it('throws ApiError(422) on a validation error response', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ status: 422, body: { error: 'validation_error' } }))
    vi.stubGlobal('fetch', fetchMock)

    const inputs = starterInputs('imperial', FALLBACK_PALLETS[0]!)
    await expect(solveRequest(inputs)).rejects.toBeInstanceOf(ApiError)
    await expect(solveRequest(inputs)).rejects.toMatchObject({ status: 422, body: { error: 'validation_error' } })
  })

  it('uses the first FastAPI detail message (stripped of the pydantic prefix) for a 422 body', async () => {
    const body = {
      detail: [
        {
          loc: ['body', 'case'],
          msg: 'Value error, Case is too small for this pallet: about 4,128 cases per layer upright — the limit is 2,500. Use larger case dimensions or a smaller pallet.',
          type: 'value_error',
        },
      ],
    }
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ status: 422, body }))
    vi.stubGlobal('fetch', fetchMock)

    const inputs = starterInputs('imperial', FALLBACK_PALLETS[0]!)
    await expect(solveRequest(inputs)).rejects.toMatchObject({
      status: 422,
      message: 'Case is too small for this pallet: about 4,128 cases per layer upright — the limit is 2,500. Use larger case dimensions or a smaller pallet.',
    })
  })

  it('falls back to statusText when a FastAPI detail array has no usable msg', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ status: 422, body: { detail: [] } }))
    vi.stubGlobal('fetch', fetchMock)

    const inputs = starterInputs('imperial', FALLBACK_PALLETS[0]!)
    await expect(solveRequest(inputs)).rejects.toMatchObject({ status: 422, message: 'Error' })
  })
})

describe('getPallets / createPallet / deletePallet', () => {
  it('parses presets and custom pallets', async () => {
    const body = {
      presets: [{ key: 'gma-48x40', name: 'GMA 48×40 in', length_mm: 1219.2, width_mm: 1016, height_mm: 152.4, weight_kg: 21.8 }],
      custom: [{ id: 'c1', name: 'Custom', length_mm: 1000, width_mm: 800, height_mm: 150, weight_kg: 20, created_at: '2026-01-01T00:00:00Z' }],
    }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body })))
    expect(await getPallets()).toEqual(body)
  })

  it('createPallet POSTs and returns the created pallet (201)', async () => {
    const created = { id: 'c2', name: 'New', length_mm: 1100, width_mm: 900, height_mm: 160, weight_kg: 22, created_at: '2026-01-02T00:00:00Z' }
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ status: 201, body: created }))
    vi.stubGlobal('fetch', fetchMock)
    expect(await createPallet({ name: 'New', length_mm: 1100, width_mm: 900, height_mm: 160, weight_kg: 22 })).toEqual(created)
  })

  it('deletePallet resolves on 204 with no body', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 204 })))
    await expect(deletePallet('c1')).resolves.toBeUndefined()
  })
})

describe('projects', () => {
  const project = {
    id: 'p1',
    name: 'Test project',
    unit_system: 'metric' as const,
    inputs: starterInputs('metric', FALLBACK_PALLETS[1]!),
    selected_solution_key: null,
    version: 1,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  }

  it('listProjects returns summaries', async () => {
    const summaries = [{ id: 'p1', name: 'Test project', updated_at: '2026-01-01T00:00:00Z' }]
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: summaries })))
    expect(await listProjects()).toEqual(summaries)
  })

  it('getProject / createProject parse a full Project', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: project })))
    expect(await getProject('p1')).toEqual(project)
    expect(
      await createProject({
        name: project.name,
        unit_system: project.unit_system,
        inputs: project.inputs,
        selected_solution_key: project.selected_solution_key,
      }),
    ).toEqual(project)
  })

  it('updateProject throws ApiError(409) with current_version on a version conflict', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(mockResponse({ status: 409, body: { error: 'version_conflict', current_version: 5 } })),
    )
    await expect(
      updateProject('p1', {
        name: project.name,
        unit_system: project.unit_system,
        inputs: project.inputs,
        selected_solution_key: project.selected_solution_key,
        version: 1,
      }),
    ).rejects.toMatchObject({ status: 409, body: { error: 'version_conflict', current_version: 5 } })
  })

  it('deleteProject resolves on 204', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 204 })))
    await expect(deleteProject('p1')).resolves.toBeUndefined()
  })

  // Task W6 (ProjectInputs union widened for the mixed-pallet tool, seams §2.2/§3.4): a v4
  // (mixed_pallet) project must parse through the same generic `projectSchema`/`ProjectIn`
  // as v1/v2/v3, with no mixed-pallet-specific branch in the API client.
  it('getProject / createProject parse a v4 (mixed_pallet) Project', async () => {
    const mixedProject = { ...project, inputs: newMixedPalletInputs('metric') }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: mixedProject })))
    expect(await getProject('p1')).toEqual(mixedProject)
    expect(
      await createProject({
        name: mixedProject.name,
        unit_system: mixedProject.unit_system,
        inputs: mixedProject.inputs,
        selected_solution_key: mixedProject.selected_solution_key,
      }),
    ).toEqual(mixedProject)
  })
})

describe('downloadReport', () => {
  it('POSTs JSON and resolves with the response blob', async () => {
    const blob = new Blob(['%PDF-'], { type: 'application/pdf' })
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: null, blob }))
    vi.stubGlobal('fetch', fetchMock)

    const inputs = starterInputs('imperial', FALLBACK_PALLETS[0]!)
    const got = await downloadReport({ unit_system: 'imperial', inputs, solution_key: 'H|column|column' })

    expect(got).toBe(blob)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/report.pdf')
    expect(init.method).toBe('POST')
  })

  it('throws ApiError on a non-2xx response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 404, body: { error: 'not_found' } })))
    const inputs = starterInputs('imperial', FALLBACK_PALLETS[0]!)
    await expect(downloadReport({ unit_system: 'imperial', inputs, solution_key: 'missing' })).rejects.toBeInstanceOf(
      ApiError,
    )
  })
})
