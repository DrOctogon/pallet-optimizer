import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useMixedStore } from '../state/mixedStore.ts'
import type { MixedPalletInputs, MixedPalletResult } from './mixedSchema.ts'
import { postMixedPallet } from './mixedApi.ts'
import { ApiError } from './api.ts'
import { stableKey } from './stableKey.ts'
import { useLongRunning } from './useLongRunning.ts'
import { MIXED_AUTORUN_MAX_CASES } from './mixedDefaults.ts'

const DEBOUNCE_MS = 300

export type UseMixedPalletResult = {
  data?: MixedPalletResult
  error: ApiError | null
  isFetching: boolean
  /** True only when `data` is a real response for the current, settled, *valid* inputs — never
   * for a stale `keepPreviousData` placeholder shown while a newer solve is in flight, and never
   * while the store's rows don't currently assemble into a valid `MixedPalletInputs`. */
  isCurrent: boolean
  /** Mirrors `useCaseDesign`'s `isLongRunning` (task W8, controller ruling R11): true once the
   * current request has been in flight for more than 3s. */
  isLongRunning: boolean
  /** Sum of every row's qty, live from the store (not the last *built* result's `summary.cases`
   * — this tracks edits even before any build exists). Task W8, controller ruling R23. */
  totalCases: number
  /** `totalCases > MIXED_AUTORUN_MAX_CASES` (R23): true once auto-run is suppressed and the
   * caller must show the "Build pallets" button / large-order sentence. */
  isLargeOrder: boolean
}

/**
 * Debounces `mixedStore`'s rows/pallet/constraints by 300ms, then auto-solves via TanStack
 * Query — same debounce/`isCurrent`/abort/placeholder shape as `useSolve`/`useCaseDesign`.
 *
 * `enabled` gates the query on top of the store's own validity (criterion 8, spec §8): when the
 * caller's "Build pallets" explicit-button fallback is active for a large order, it passes
 * `enabled: false` until the button is clicked, suppressing every debounced auto-run in between.
 *
 * Task W8, controller ruling R23: above `MIXED_AUTORUN_MAX_CASES` total cases, auto-run is
 * suppressed internally (regardless of what the caller passes for `enabled`) unless
 * `mixedStore.buildArmed` is true — set by an explicit "Build pallets" press or a shared/
 * loaded-project open above the threshold ("build once on open"). This is centralized here
 * rather than left to each caller to compute identically, because `App.tsx`'s `MixedAppBody`
 * and `MixedTool` both call this hook with the same debounced inputs/queryKey — if only one of
 * them gated correctly, the other's `enabled: true` observer would still trigger the fetch
 * (TanStack Query fetches once per unique queryKey while *any* mounted observer enables it).
 * Once the one armed fetch starts, `disarmBuild()` fires so the next edit needs another press.
 */
export function useMixedPallet(enabled: boolean): UseMixedPalletResult {
  const rows = useMixedStore((s) => s.rows)
  const pallet = useMixedStore((s) => s.pallet)
  const constraints = useMixedStore((s) => s.constraints)
  const buildArmed = useMixedStore((s) => s.buildArmed)
  const disarmBuild = useMixedStore((s) => s.disarmBuild)

  const toInputs = useMixedStore((s) => s.toInputs)

  const totalCases = rows.reduce((sum, row) => sum + (row.qty.value ?? 0), 0)
  const isLargeOrder = totalCases > MIXED_AUTORUN_MAX_CASES

  // `toInputs()` reads live store state; re-run on every render triggered by a rows/pallet/
  // constraints change (the selectors above), which is the only thing that can move it.
  const candidate = toInputs()
  const validInputs = 'errors' in candidate ? undefined : candidate

  const [debouncedInputs, setDebouncedInputs] = useState<MixedPalletInputs | undefined>(validInputs)
  const [settled, setSettled] = useState(false)

  useEffect(() => {
    setSettled(false)
    const id = setTimeout(() => {
      setDebouncedInputs(validInputs)
      setSettled(true)
    }, DEBOUNCE_MS)
    return () => clearTimeout(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- debounce keys off the derived candidate, not validInputs' identity alone
  }, [rows, pallet, constraints])

  const queryEnabled = enabled && (!isLargeOrder || buildArmed) && settled && debouncedInputs !== undefined

  const query = useQuery({
    queryKey: ['mixed-pallet', stableKey(debouncedInputs)],
    queryFn: ({ signal }) => postMixedPallet(debouncedInputs!, signal),
    enabled: queryEnabled,
    placeholderData: keepPreviousData,
    staleTime: Infinity,
  })

  // R23: the armed fetch has started (query.isFetching under queryEnabled) — disarm so the
  // next edit requires another explicit press/open, keeping this a single press-triggered
  // build rather than a standing auto-run for the rest of the session.
  useEffect(() => {
    if (isLargeOrder && buildArmed && query.isFetching) disarmBuild()
  }, [isLargeOrder, buildArmed, query.isFetching, disarmBuild])

  const queryError = (query.error as ApiError | null) ?? null

  // Keyed on the settled, debounced inputs (not the raw, pre-debounce ones), same reasoning as
  // useCaseDesign.ts: the 3s timer restarts per *request*, and again if the debounce settles on
  // new inputs while the previous request is still pending.
  const isLongRunning = useLongRunning(query.isFetching, stableKey(debouncedInputs))

  // See useSolve.ts for why `settled` and the `stableKey` equality check are both required, and
  // why `validInputs` must additionally be defined: an invalid in-progress edit must never read
  // as "current" just because the debounce hasn't caught up yet.
  const isCurrent =
    settled &&
    query.data !== undefined &&
    !query.isPlaceholderData &&
    validInputs !== undefined &&
    debouncedInputs !== undefined &&
    stableKey(debouncedInputs) === stableKey(validInputs)

  return {
    data: query.data,
    isFetching: query.isFetching,
    error: queryError,
    isCurrent,
    isLongRunning,
    totalCases,
    isLargeOrder,
  }
}
