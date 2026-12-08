import { create } from 'zustand'
import type { Accessorial, QuoteFreightResult, QuoteParcelResult, Tool } from '../lib/shippingSchema.ts'

/** A lane draft the LaneForm can read/write for either kind of lane this phase has: the case
 * designer's parcel `Lane` (`ship_date`/`residential`) or the pallet/mixed tools' `FreightLane`
 * (`pickup_date`/`accessorials`). One merged shape (rather than a tagged union) keeps
 * `lanes: Record<Tool, LaneDraft | null>` uniform — the tool key already tells a caller which
 * optional fields it cares about, exactly as it tells it whether to call `useParcelQuote` or
 * `useFreightQuote` (spec §7). `from_zip`/`to_zip` are required since every lane needs them;
 * everything else stays optional. No credential field ever belongs here (spec §7 "Never").
 */
export type LaneDraft = {
  from_zip: string
  to_zip: string
  residential?: boolean
  ship_date?: string | null
  from_city?: string | null
  from_state?: string | null
  to_city?: string | null
  to_state?: string | null
  pickup_date?: string
  accessorials?: Accessorial[]
}

/** The last quote result shown for one tool, plus the fingerprint of the inputs that produced
 * it (spec §7). `isStale` compares this fingerprint against the tool's *current* inputs. */
export type ShippingResultEntry = {
  result: QuoteParcelResult | QuoteFreightResult
  fingerprint: string
}

type ShippingState = {
  lanes: Record<Tool, LaneDraft | null>
  results: Record<Tool, ShippingResultEntry | null>
  carriersOpen: boolean
}

type ShippingActions = {
  setLane: (tool: Tool, lane: LaneDraft) => void
  setResult: (tool: Tool, result: QuoteParcelResult | QuoteFreightResult, fingerprint: string) => void
  clearResult: (tool: Tool) => void
  setCarriersOpen: (open: boolean) => void
}

export type ShippingStoreState = ShippingState & ShippingActions

/** Fresh shipping state: no lane, no result and a closed Carriers dialog for every tool.
 * Kept in-memory only (no `persist` middleware) — no existing store in this app persists to
 * `localStorage` (store.ts, caseStore.ts, mixedStore.ts are all plain in-memory `create()`s),
 * so a last-used lane or quote result doesn't survive a reload, same as everything else here. */
function freshShippingState(): ShippingState {
  return {
    lanes: { case: null, pallet: null, mixed: null },
    results: { case: null, pallet: null, mixed: null },
    carriersOpen: false,
  }
}

export const useShippingStore = create<ShippingStoreState>()((set) => ({
  ...freshShippingState(),

  setLane: (tool, lane) => set((s) => ({ lanes: { ...s.lanes, [tool]: lane } })),

  setResult: (tool, result, fingerprint) => set((s) => ({ results: { ...s.results, [tool]: { result, fingerprint } } })),

  clearResult: (tool) => set((s) => ({ results: { ...s.results, [tool]: null } })),

  setCarriersOpen: (open) => set({ carriersOpen: open }),
}))

/** True once the inputs that fed `tool`'s quote have changed since it ran (spec §1.4
 * "Stale"): there's a stored result for `tool` and its fingerprint no longer matches
 * `currentFingerprint`. False when there's no result yet — nothing is stale with nothing
 * to be stale against. A plain selector (not a store method) so a caller can use it with
 * `useShippingStore(s => isStale(s, tool, fp))` the way any other derived selector works. */
export function isStale(state: ShippingStoreState, tool: Tool, currentFingerprint: string): boolean {
  const entry = state.results[tool]
  return entry !== null && entry.fingerprint !== currentFingerprint
}
