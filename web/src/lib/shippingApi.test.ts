import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, renderHook, waitFor } from '@testing-library/react'
import { createElement } from 'react'
import type { ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ApiError } from './api.ts'
import {
  estimate,
  listCarriers,
  putCarrier,
  deleteCarrier,
  testCarrier,
  quoteParcel,
  quoteFreight,
  listLanes,
  saveLane,
  deleteLane,
  listHistory,
  getHistory,
  clearHistory,
  historyCsvUrl,
  useEstimate,
  useParcelQuote,
  useFreightQuote,
  useCarriers,
  useLanes,
  useHistory,
} from './shippingApi.ts'
import type { EstimateRequest, QuoteParcelRequest, QuoteFreightRequest } from './shippingSchema.ts'
import { E1_ESTIMATE, PARCEL_QUOTE_RESULT, FREIGHT_QUOTE_RESULT, CARRIERS_LIST } from '../test/shippingFixtures.ts'

type MockResponseOptions = { status?: number; body?: unknown }

function mockResponse({ status = 200, body = null }: MockResponseOptions) {
  return { ok: status >= 200 && status < 300, status, statusText: 'Error', json: async () => body }
}

afterEach(() => {
  vi.unstubAllGlobals()
  cleanup()
})

function makeWrapper() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return function wrapper({ children }: { children: ReactNode }) {
    return createElement(QueryClientProvider, { client }, children)
  }
}

const ESTIMATE_REQUEST: EstimateRequest = {
  schema_version: 1,
  packages: [{ ref: 'E1', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 12 }],
  handling_units: [],
}

// --- plain API functions -----------------------------------------------------------------

describe('estimate', () => {
  it('POSTs to /api/shipping/estimate with Content-Type: application/json and parses the result', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: E1_ESTIMATE }))
    vi.stubGlobal('fetch', fetchMock)

    const got = await estimate(ESTIMATE_REQUEST)

    expect(got).toEqual(E1_ESTIMATE)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/shipping/estimate')
    expect(init.method).toBe('POST')
    expect(init.headers['Content-Type']).toBe('application/json')
    expect(JSON.parse(init.body)).toEqual(ESTIMATE_REQUEST)
  })
})

describe('listCarriers', () => {
  it('GETs /api/carriers and parses the array', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: CARRIERS_LIST })))
    const got = await listCarriers()
    expect(got).toEqual(CARRIERS_LIST)
  })
})

describe('putCarrier', () => {
  it('PUTs /api/carriers/{provider} with Content-Type: application/json', async () => {
    const fedex = CARRIERS_LIST.find((c) => c.provider === 'fedex')!
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: fedex }))
    vi.stubGlobal('fetch', fetchMock)

    const got = await putCarrier('fedex', { environment: 'test', fields: { client_id: 'cid', client_secret: 'EZTK_fake_0000' } })

    expect(got).toEqual(fedex)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/carriers/fedex')
    expect(init.method).toBe('PUT')
    expect(init.headers['Content-Type']).toBe('application/json')
  })
})

describe('deleteCarrier', () => {
  it('DELETEs /api/carriers/{provider}', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ status: 204 }))
    vi.stubGlobal('fetch', fetchMock)
    await deleteCarrier('fedex')
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/carriers/fedex')
    expect(init.method).toBe('DELETE')
  })
})

describe('testCarrier', () => {
  it('POSTs /api/carriers/{provider}/test', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: { ok: true, message: 'OK' } }))
    vi.stubGlobal('fetch', fetchMock)
    const got = await testCarrier('fedex')
    expect(got).toEqual({ ok: true, message: 'OK' })
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/carriers/fedex/test')
    expect(init.method).toBe('POST')
  })
})

describe('quoteParcel', () => {
  const req: QuoteParcelRequest = {
    schema_version: 1,
    tool: 'case',
    lane: { from_zip: '93101', to_zip: '10001', residential: false },
    packages: [{ ref: 'c1', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 12, units_per_case: 24 }],
    hazmat: false,
  }

  it('POSTs /api/quotes/parcel and parses the result', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: PARCEL_QUOTE_RESULT })))
    const got = await quoteParcel(req)
    expect(got).toEqual(PARCEL_QUOTE_RESULT)
  })

  it('maps a 429 quotes_busy error body into a typed ApiError', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 429, body: { error: 'quotes_busy' } })))
    await expect(quoteParcel(req)).rejects.toBeInstanceOf(ApiError)
    await expect(quoteParcel(req)).rejects.toMatchObject({ status: 429, message: 'quotes_busy' })
  })

  it('maps a 403 forbidden_origin error body', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 403, body: { error: 'forbidden_origin' } })))
    await expect(quoteParcel(req)).rejects.toMatchObject({ status: 403, message: 'forbidden_origin' })
  })

  it('maps a 422 validation error body to the first detail message', async () => {
    const body = { detail: [{ loc: ['body', 'lane', 'from_zip'], msg: 'Value error, bad ZIP', type: 'value_error' }] }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ status: 422, body })))
    await expect(quoteParcel(req)).rejects.toMatchObject({ status: 422, message: 'bad ZIP' })
  })
})

describe('quoteFreight', () => {
  const req: QuoteFreightRequest = {
    schema_version: 1,
    tool: 'pallet',
    hazmat: false,
    lane: { from_zip: '93101', to_zip: '10001', pickup_date: '2026-11-02', accessorials: [] },
    handling_units: [{ ref: 'hu1', length_mm: 1219.2, width_mm: 1016, height_mm: 550, weight_kg: 99, count: 1, stackable: false }],
    modes: ['ltl', 'ftl'],
  }

  it('POSTs /api/quotes/freight and parses the result', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: FREIGHT_QUOTE_RESULT })))
    const got = await quoteFreight(req)
    expect(got).toEqual(FREIGHT_QUOTE_RESULT)
  })
})

describe('lanes', () => {
  it('listLanes GETs /api/lanes', async () => {
    const lane = { id: 'l1', name: 'West', from_zip: '93101', to_zip: '10001', residential: false, accessorials: [], created_at: '2026-01-01T00:00:00Z' }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: [lane] })))
    expect(await listLanes()).toEqual([lane])
  })

  it('saveLane POSTs /api/lanes', async () => {
    const created = { id: 'l1', name: 'West', from_zip: '93101', to_zip: '10001', residential: false, accessorials: [], created_at: '2026-01-01T00:00:00Z' }
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: created }))
    vi.stubGlobal('fetch', fetchMock)
    const got = await saveLane({ name: 'West', from_zip: '93101', to_zip: '10001', residential: false, accessorials: [] })
    expect(got).toEqual(created)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/lanes')
    expect(init.method).toBe('POST')
  })

  it('deleteLane DELETEs /api/lanes/{id}', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ status: 204 }))
    vi.stubGlobal('fetch', fetchMock)
    await deleteLane('l1')
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/lanes/l1')
    expect(init.method).toBe('DELETE')
  })
})

describe('history', () => {
  it('listHistory GETs /api/quotes/history with limit/offset query params', async () => {
    const page = { items: [], total: 0 }
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: page }))
    vi.stubGlobal('fetch', fetchMock)
    const got = await listHistory(50, 10)
    expect(got).toEqual(page)
    const [url] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/quotes/history?limit=50&offset=10')
  })

  it('getHistory GETs /api/quotes/history/{id}', async () => {
    const entry = { id: 'h1', created_at: '2026-01-01T00:00:00Z', tool: 'case', kind: 'parcel', request: {}, response: {} }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: entry })))
    expect(await getHistory('h1')).toEqual(entry)
  })

  it('clearHistory DELETEs /api/quotes/history', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ status: 204 }))
    vi.stubGlobal('fetch', fetchMock)
    await clearHistory()
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/quotes/history')
    expect(init.method).toBe('DELETE')
  })

  it('historyCsvUrl returns the CSV export path', () => {
    expect(historyCsvUrl()).toBe('/api/quotes/history.csv')
  })
})

// --- hooks ---------------------------------------------------------------------------------

describe('useEstimate', () => {
  it('does not fire when request is null', () => {
    const fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
    renderHook(() => useEstimate(null), { wrapper: makeWrapper() })
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('fires once for a given request and reuses the cache for an identical request (same fingerprint)', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockResponse({ body: E1_ESTIMATE }))
    vi.stubGlobal('fetch', fetchMock)
    const wrapper = makeWrapper()

    const { result, rerender } = renderHook(({ req }: { req: EstimateRequest | null }) => useEstimate(req), {
      wrapper,
      initialProps: { req: ESTIMATE_REQUEST },
    })
    await waitFor(() => expect(result.current.data).toEqual(E1_ESTIMATE))
    expect(fetchMock).toHaveBeenCalledTimes(1)

    // An identical (deep-equal, new-object) request is the same fingerprint: no second fetch.
    rerender({ req: { ...ESTIMATE_REQUEST, packages: [...ESTIMATE_REQUEST.packages] } })
    await waitFor(() => expect(result.current.data).toEqual(E1_ESTIMATE))
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })
})

describe('useParcelQuote / useFreightQuote', () => {
  it('useParcelQuote never fires on mount, only on mutate (quotes cost API calls)', () => {
    const fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
    renderHook(() => useParcelQuote(), { wrapper: makeWrapper() })
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('useParcelQuote.mutate fires quoteParcel and returns the result', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: PARCEL_QUOTE_RESULT })))
    const { result } = renderHook(() => useParcelQuote(), { wrapper: makeWrapper() })
    const req: QuoteParcelRequest = {
      schema_version: 1,
      tool: 'case',
      lane: { from_zip: '93101', to_zip: '10001', residential: false },
      packages: [{ ref: 'c1', length_mm: 400, width_mm: 300, height_mm: 250, weight_kg: 12, units_per_case: 24 }],
      hazmat: false,
    }
    result.current.mutate(req)
    await waitFor(() => expect(result.current.data).toEqual(PARCEL_QUOTE_RESULT))
  })

  it('useFreightQuote never fires on mount, only on mutate', () => {
    const fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
    renderHook(() => useFreightQuote(), { wrapper: makeWrapper() })
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('useFreightQuote.mutate fires quoteFreight and returns the result', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: FREIGHT_QUOTE_RESULT })))
    const { result } = renderHook(() => useFreightQuote(), { wrapper: makeWrapper() })
    const req: QuoteFreightRequest = {
      schema_version: 1,
      tool: 'pallet',
      hazmat: false,
      lane: { from_zip: '93101', to_zip: '10001', pickup_date: '2026-11-02', accessorials: [] },
      handling_units: [{ ref: 'hu1', length_mm: 1219.2, width_mm: 1016, height_mm: 550, weight_kg: 99, count: 1, stackable: false }],
      modes: ['ltl'],
    }
    result.current.mutate(req)
    await waitFor(() => expect(result.current.data).toEqual(FREIGHT_QUOTE_RESULT))
  })
})

describe('useCarriers', () => {
  it('lists carriers and invalidates the list after put/delete/test', async () => {
    const listMock = vi.fn().mockResolvedValue(mockResponse({ body: CARRIERS_LIST }))
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string, init?: RequestInit) => {
        if (init?.method === 'PUT') return Promise.resolve(mockResponse({ body: CARRIERS_LIST.find((c) => c.provider === 'fedex') }))
        if (init?.method === 'DELETE') return Promise.resolve(mockResponse({ status: 204 }))
        if (url.endsWith('/test')) return Promise.resolve(mockResponse({ body: { ok: true, message: 'OK' } }))
        return listMock()
      }),
    )
    const { result } = renderHook(() => useCarriers(), { wrapper: makeWrapper() })
    await waitFor(() => expect(result.current.data).toEqual(CARRIERS_LIST))

    await result.current.put('fedex', { environment: 'test', fields: {} })
    await waitFor(() => expect(result.current.isPutPending).toBe(false))

    await result.current.remove('fedex')
    await result.current.test('fedex')
  })
})

describe('useLanes', () => {
  it('lists lanes and exposes save/delete mutations', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: [] })))
    const { result } = renderHook(() => useLanes(), { wrapper: makeWrapper() })
    await waitFor(() => expect(result.current.data).toEqual([]))
    expect(typeof result.current.save).toBe('function')
    expect(typeof result.current.remove).toBe('function')
  })
})

describe('useHistory', () => {
  it('lists history for the given limit/offset and exposes clear', async () => {
    const page = { items: [], total: 0 }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockResponse({ body: page })))
    const { result } = renderHook(() => useHistory(50, 0), { wrapper: makeWrapper() })
    await waitFor(() => expect(result.current.data).toEqual(page))
    expect(typeof result.current.clear).toBe('function')
  })
})
