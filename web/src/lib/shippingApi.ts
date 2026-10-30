import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  estimateResultSchema,
  carrierStatusSchema,
  carrierTestResultSchema,
  quoteParcelResultSchema,
  quoteFreightResultSchema,
  savedLaneSchema,
  historyPageSchema,
  historyEntrySchema,
} from './shippingSchema.ts'
import type {
  EstimateRequest,
  EstimateResult,
  CarrierStatus,
  CarrierPut,
  CarrierTestResult,
  QuoteParcelRequest,
  QuoteParcelResult,
  QuoteFreightRequest,
  QuoteFreightResult,
  SavedLane,
  SavedLaneIn,
  HistoryPage,
  HistoryEntry,
} from './shippingSchema.ts'
import { ApiError } from './api.ts'
import { stableKey } from './stableKey.ts'
import { z } from 'zod'

const API_BASE = '/api'

// NOTE: this duplicates api.ts's/vehicleApi.ts's small error-handling helpers
// (`firstDetailMessage`, `throwIfNotOk`, `request`, `jsonInit`) rather than importing them —
// mirrors the existing pattern between api.ts, caseApi.ts and vehicleApi.ts (none of them
// export their copies either). `throwIfNotOk` is also where the API's `{error, ...}` bodies
// (429 `quotes_busy`, 403 `forbidden_origin`, …) are surfaced as `ApiError.message`.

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

// --- plain API functions (spec §2.5, §3.3, §4.3, §6) -------------------------------------

/** POST /api/shipping/estimate — needs no credentials (spec §2.5). */
export async function estimate(req: EstimateRequest, signal?: AbortSignal): Promise<EstimateResult> {
  const json = await request('/shipping/estimate', jsonInit('POST', req, signal))
  return estimateResultSchema.parse(json)
}

/** GET /api/carriers (spec §3.3). */
export async function listCarriers(signal?: AbortSignal): Promise<CarrierStatus[]> {
  const json = await request('/carriers', { signal })
  return z.array(carrierStatusSchema).parse(json)
}

/** PUT /api/carriers/{provider} — an omitted `fields` key keeps the stored value (spec §3.3). */
export async function putCarrier(provider: string, body: CarrierPut): Promise<CarrierStatus> {
  const json = await request(`/carriers/${provider}`, jsonInit('PUT', body))
  return carrierStatusSchema.parse(json)
}

/** DELETE /api/carriers/{provider} (spec §3.3). */
export async function deleteCarrier(provider: string): Promise<void> {
  await request(`/carriers/${provider}`, { method: 'DELETE' })
}

/** POST /api/carriers/{provider}/test — the cheapest authenticated call for that provider. */
export async function testCarrier(provider: string): Promise<CarrierTestResult> {
  const json = await request(`/carriers/${provider}/test`, jsonInit('POST', {}))
  return carrierTestResultSchema.parse(json)
}

/** POST /api/quotes/parcel (spec §4.3). Never called automatically — only from a mutation. */
export async function quoteParcel(req: QuoteParcelRequest, signal?: AbortSignal): Promise<QuoteParcelResult> {
  const json = await request('/quotes/parcel', jsonInit('POST', req, signal))
  return quoteParcelResultSchema.parse(json)
}

/** POST /api/quotes/freight (spec §4.3). Never called automatically — only from a mutation. */
export async function quoteFreight(req: QuoteFreightRequest, signal?: AbortSignal): Promise<QuoteFreightResult> {
  const json = await request('/quotes/freight', jsonInit('POST', req, signal))
  return quoteFreightResultSchema.parse(json)
}

/** GET /api/lanes (spec §6). */
export async function listLanes(signal?: AbortSignal): Promise<SavedLane[]> {
  const json = await request('/lanes', { signal })
  return z.array(savedLaneSchema).parse(json)
}

/** POST /api/lanes (spec §6). */
export async function saveLane(lane: SavedLaneIn): Promise<SavedLane> {
  const json = await request('/lanes', jsonInit('POST', lane))
  return savedLaneSchema.parse(json)
}

/** DELETE /api/lanes/{id} (spec §6). */
export async function deleteLane(id: string): Promise<void> {
  await request(`/lanes/${id}`, { method: 'DELETE' })
}

/** GET /api/quotes/history?limit=&offset= (spec §6). */
export async function listHistory(limit: number, offset: number, signal?: AbortSignal): Promise<HistoryPage> {
  const json = await request(`/quotes/history?limit=${limit}&offset=${offset}`, { signal })
  return historyPageSchema.parse(json)
}

/** GET /api/quotes/history/{id} (spec §6). */
export async function getHistory(id: string, signal?: AbortSignal): Promise<HistoryEntry> {
  const json = await request(`/quotes/history/${id}`, { signal })
  return historyEntrySchema.parse(json)
}

/** DELETE /api/quotes/history (spec §6). */
export async function clearHistory(): Promise<void> {
  await request('/quotes/history', { method: 'DELETE' })
}

/** The CSV export link for `GET /api/quotes/history.csv` (spec §6): a plain path, not a fetch
 * call, so the browser can navigate/download it directly (an `<a href>`). */
export function historyCsvUrl(): string {
  return `${API_BASE}/quotes/history.csv`
}

// --- TanStack Query hooks ------------------------------------------------------------------
//
// Quote calls (`useParcelQuote`, `useFreightQuote`) are `useMutation`, never `useQuery`: quotes
// cost real carrier API calls and must only run on a button press (spec C4, §4.3), never via
// TanStack Query's automatic refetch-on-mount/refocus/reconnect behaviour that `useQuery` has.
// `useEstimate` is the one query here, because estimates need no account and are cheap (C3).

const CARRIERS_KEY = ['carriers'] as const
const LANES_KEY = ['lanes'] as const
const HISTORY_KEY = ['quote-history'] as const

export type UseEstimateResult = {
  data?: EstimateResult
  isLoading: boolean
  error: ApiError | null
  fingerprint: string | null
}

/** A query keyed by a stable fingerprint of `request`, so two calls with identical (but
 * differently-ordered-key or re-created) inputs hit the same cache entry and never refetch —
 * and so a later, different `request` can never be served stale data for an earlier one
 * (mirrors `useSolve`'s `stableKey` debounce key, minus the debounce: estimates are cheap, C3).
 * Disabled (never fetches) when `request` is `null`. */
export function useEstimate(request: EstimateRequest | null): UseEstimateResult {
  const fingerprint = request === null ? null : stableKey(request)
  const query = useQuery({
    queryKey: ['shipping-estimate', fingerprint],
    queryFn: ({ signal }) => estimate(request as EstimateRequest, signal),
    enabled: request !== null,
  })
  return {
    data: query.data,
    isLoading: query.isLoading,
    error: (query.error as ApiError | null) ?? null,
    fingerprint,
  }
}

/** A quote for one case/package, fired only by calling `mutate`/`mutateAsync` — never on
 * mount or automatically (C4: "Quotes run only when the user asks"). */
export function useParcelQuote() {
  return useMutation({ mutationFn: (req: QuoteParcelRequest) => quoteParcel(req) })
}

/** A freight (LTL/FTL/parcel-mode) quote, fired only by calling `mutate`/`mutateAsync`. */
export function useFreightQuote() {
  return useMutation({ mutationFn: (req: QuoteFreightRequest) => quoteFreight(req) })
}

export type UseCarriersResult = {
  data?: CarrierStatus[]
  isLoading: boolean
  error: ApiError | null
  put: (provider: string, body: CarrierPut) => Promise<CarrierStatus>
  remove: (provider: string) => Promise<void>
  test: (provider: string) => Promise<CarrierTestResult>
  isPutPending: boolean
  isRemovePending: boolean
  isTestPending: boolean
}

/** The Carriers dialog's list, via TanStack Query, with put/delete/test mutations that each
 * invalidate the list afterwards (mirrors `useVehicles`'s create/delete pattern). No mutation
 * ever stores a response field in this hook's own state — callers read the invalidated list. */
export function useCarriers(): UseCarriersResult {
  const queryClient = useQueryClient()
  const query = useQuery({ queryKey: CARRIERS_KEY, queryFn: () => listCarriers() })

  const putMutation = useMutation({
    mutationFn: ({ provider, body }: { provider: string; body: CarrierPut }) => putCarrier(provider, body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: CARRIERS_KEY }),
    // R23 (W-C1, spec §7 "Never" let a credential value enter web state): `body.fields`
    // carries the raw secret the user just typed. TanStack keeps a finished mutation's
    // `state.variables` in the mutation cache until `gcTime` elapses — default 5 minutes,
    // reachable by anything holding the QueryClient (devtools, a crash reporter, a future
    // debug panel). `gcTime: 0` evicts it as soon as the mutation has no observer, instead of
    // lingering. (No mutationKey/meta is set here either, so no secret can leak through those.)
    gcTime: 0,
  })
  const deleteMutation = useMutation({
    mutationFn: (provider: string) => deleteCarrier(provider),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: CARRIERS_KEY }),
  })
  const testMutation = useMutation({
    mutationFn: (provider: string) => testCarrier(provider),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: CARRIERS_KEY }),
  })

  return {
    data: query.data,
    isLoading: query.isLoading,
    error: (query.error as ApiError | null) ?? null,
    put: (provider, body) =>
      putMutation.mutateAsync({ provider, body }).then((result) => {
        // R27 (W2-C1): evict this finished mutation's secret-carrying `variables` from the
        // cache the instant it succeeds, even while the Carriers dialog stays open (the
        // dialog's own unmount-on-close, fixed in CarriersDialog.tsx, is the *other* half
        // of this: it covers the case where the dialog closes without saving again first).
        // `reset()` detaches this hook's own observer from the mutation
        // (`MutationObserver.reset()` -> `Mutation.removeObserver`); since this hook is the
        // mutation's only observer, that's exactly the trigger `gcTime: 0` above waits for,
        // scheduling immediate removal instead of leaving it to sit until the hook unmounts.
        putMutation.reset()
        return result
      }),
    remove: (provider) => deleteMutation.mutateAsync(provider),
    test: (provider) => testMutation.mutateAsync(provider),
    isPutPending: putMutation.isPending,
    isRemovePending: deleteMutation.isPending,
    isTestPending: testMutation.isPending,
  }
}

export type UseLanesResult = {
  data?: SavedLane[]
  isLoading: boolean
  error: ApiError | null
  save: (lane: SavedLaneIn) => Promise<SavedLane>
  remove: (id: string) => Promise<void>
}

/** The saved-lane picker's list, with save/delete mutations that invalidate it. */
export function useLanes(): UseLanesResult {
  const queryClient = useQueryClient()
  const query = useQuery({ queryKey: LANES_KEY, queryFn: () => listLanes() })

  const saveMutation = useMutation({
    mutationFn: (lane: SavedLaneIn) => saveLane(lane),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: LANES_KEY }),
  })
  const deleteMutation = useMutation({
    mutationFn: (id: string) => deleteLane(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: LANES_KEY }),
  })

  return {
    data: query.data,
    isLoading: query.isLoading,
    error: (query.error as ApiError | null) ?? null,
    save: (lane) => saveMutation.mutateAsync(lane),
    remove: (id) => deleteMutation.mutateAsync(id),
  }
}

export type UseHistoryResult = {
  data?: HistoryPage
  isLoading: boolean
  error: ApiError | null
  clear: () => Promise<void>
}

/** The quote-history tab's page for `limit`/`offset`, with a clear mutation that invalidates
 * every history page (the query key prefix `["quote-history"]`, not just this one page). */
export function useHistory(limit: number, offset: number): UseHistoryResult {
  const queryClient = useQueryClient()
  const query = useQuery({ queryKey: [...HISTORY_KEY, limit, offset], queryFn: () => listHistory(limit, offset) })

  const clearMutation = useMutation({
    mutationFn: () => clearHistory(),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: HISTORY_KEY }),
  })

  return {
    data: query.data,
    isLoading: query.isLoading,
    error: (query.error as ApiError | null) ?? null,
    clear: () => clearMutation.mutateAsync(),
  }
}
