import { afterEach, describe, expect, it, vi } from 'vitest'
import { postMixedPallet, postMixedReport } from './mixedApi.ts'
import { ApiError } from './api.ts'
import { MIXED_FIXTURE_REQUEST, MIXED_FIXTURE_RESULT } from '../test/mixedFixtures.ts'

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

describe('postMixedPallet', () => {
  it('POSTs the request to /api/mixed-pallet and parses a valid MixedPalletResult', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: MIXED_FIXTURE_RESULT }))
    vi.stubGlobal('fetch', fetchMock)

    const got = await postMixedPallet(MIXED_FIXTURE_REQUEST)

    expect(got).toEqual(MIXED_FIXTURE_RESULT)
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/mixed-pallet')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual(MIXED_FIXTURE_REQUEST)
  })

  it('threads the abort signal through to fetch', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: MIXED_FIXTURE_RESULT }))
    vi.stubGlobal('fetch', fetchMock)
    const controller = new AbortController()

    await postMixedPallet(MIXED_FIXTURE_REQUEST, controller.signal)

    const [, init] = fetchMock.mock.calls[0]
    expect(init.signal).toBe(controller.signal)
  })

  it('throws ApiError(422) with the parsed, prefix-stripped detail message', async () => {
    const body = {
      detail: [{ loc: ['body', 'skus'], msg: 'Value error, This order has 25,000 cases (limit 20,000).', type: 'value_error' }],
    }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 422, body })))
    await expect(postMixedPallet(MIXED_FIXTURE_REQUEST)).rejects.toBeInstanceOf(ApiError)
    await expect(postMixedPallet(MIXED_FIXTURE_REQUEST)).rejects.toMatchObject({
      status: 422,
      message: 'This order has 25,000 cases (limit 20,000).',
    })
  })

  it('throws ApiError on a non-2xx, non-422 response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 500, body: null })))
    await expect(postMixedPallet(MIXED_FIXTURE_REQUEST)).rejects.toBeInstanceOf(ApiError)
  })
})

describe('postMixedReport', () => {
  it('POSTs inputs, unit_system and build_ids to /api/mixed-pallet/report.pdf and resolves with a blob', async () => {
    const blob = new Blob(['%PDF-'], { type: 'application/pdf' })
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: null, blob }))
    vi.stubGlobal('fetch', fetchMock)

    const got = await postMixedReport(MIXED_FIXTURE_REQUEST, 'metric', ['B1'])

    expect(got).toBe(blob)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/mixed-pallet/report.pdf')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({ inputs: MIXED_FIXTURE_REQUEST, unit_system: 'metric', build_ids: ['B1'] })
  })

  it('sends build_ids: null for the whole-order report', async () => {
    const blob = new Blob(['%PDF-'], { type: 'application/pdf' })
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: null, blob }))
    vi.stubGlobal('fetch', fetchMock)

    await postMixedReport(MIXED_FIXTURE_REQUEST, 'imperial', null)

    const [, init] = fetchMock.mock.calls[0]
    expect(JSON.parse(init.body).build_ids).toBeNull()
  })

  it('throws ApiError on a non-2xx response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 422, body: { error: 'unknown build_id' } })))
    await expect(postMixedReport(MIXED_FIXTURE_REQUEST, 'metric', ['nope'])).rejects.toBeInstanceOf(ApiError)
  })
})
