import { afterEach, describe, expect, it, vi } from 'vitest'
import { caseReportPdf, designCases, getBoards, getCasePresets } from './caseApi.ts'
import { ApiError } from './api.ts'
import { newCaseDesignInputs, BOARDS, CASE_PRESETS } from './caseDefaults.ts'
import { makeCaseDesignResult } from '../test/factories.ts'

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

describe('designCases', () => {
  it('POSTs to /api/case-design and parses a valid CaseDesignResult', async () => {
    const inputs = newCaseDesignInputs('imperial')
    const result = makeCaseDesignResult()
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: result }))
    vi.stubGlobal('fetch', fetchMock)

    const got = await designCases(inputs)

    expect(got).toEqual(result)
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/case-design')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual(inputs)
  })

  it('throws ApiError(422) with the parsed, prefix-stripped detail message', async () => {
    const body = {
      detail: [{ loc: ['body', 'case'], msg: 'Value error, case is too small for this pallet', type: 'value_error' }],
    }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 422, body })))
    const inputs = newCaseDesignInputs('imperial')
    await expect(designCases(inputs)).rejects.toBeInstanceOf(ApiError)
    await expect(designCases(inputs)).rejects.toMatchObject({ status: 422, message: 'case is too small for this pallet' })
  })
})

describe('getBoards', () => {
  it('parses the board table', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: BOARDS })))
    expect(await getBoards()).toEqual(BOARDS)
  })
})

describe('getCasePresets', () => {
  it('parses the case preset catalog', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: CASE_PRESETS })))
    expect(await getCasePresets()).toEqual(CASE_PRESETS)
  })
})

describe('caseReportPdf', () => {
  it('POSTs JSON and resolves with the response blob', async () => {
    const blob = new Blob(['%PDF-'], { type: 'application/pdf' })
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: null, blob }))
    vi.stubGlobal('fetch', fetchMock)

    const inputs = newCaseDesignInputs('imperial')
    const got = await caseReportPdf({ inputs, candidate_key: 'rsc|c|x', unit_system: 'imperial' })

    expect(got).toBe(blob)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/case-design/report.pdf')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({ inputs, candidate_key: 'rsc|c|x', unit_system: 'imperial' })
  })

  it('throws ApiError on a non-2xx response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 404, body: { error: 'not_found' } })))
    const inputs = newCaseDesignInputs('imperial')
    await expect(caseReportPdf({ inputs, candidate_key: 'missing', unit_system: 'imperial' })).rejects.toBeInstanceOf(
      ApiError,
    )
  })
})
