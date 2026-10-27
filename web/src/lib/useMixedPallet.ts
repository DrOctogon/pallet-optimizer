import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useMixedStore } from '../state/mixedStore.ts'
import type { MixedPalletInputs, MixedPalletResult } from './mixedSchema.ts'
import { postMixedPallet } from './mixedApi.ts'
import { ApiError } from './api.ts'
import { stableKey } from './stableKey.ts'
import { useLongRunning } from './useLongRunning.ts'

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
}

/**
 * Debounces `mixedStore`'s rows/pallet/constraints by 300ms, then auto-solves via TanStack
 * Query — same debounce/`isCurrent`/abort/placeholder shape as `useSolve`/`useCaseDesign`.
 *
 * `enabled` gates the query on top of the store's own validity (criterion 8, spec §8): when the
 * caller's "Build pallets" explicit-button fallback is active for a large order, it passes
 * `enabled: false` until the button is clicked, suppressing every debounced auto-run in between.
 */
export function useMixedPallet(enabled: boolean): UseMixedPalletResult {
  const rows = useMixedStore((s) => s.rows)
  const pallet = useMixedStore((s) => s.pallet)
  const constraints = useMixedStore((s) => s.constraints)

  const toInputs = useMixedStore((s) => s.toInputs)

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

  const queryEnabled = enabled && settled && debouncedInputs !== undefined

  const query = useQuery({
    queryKey: ['mixed-pallet', stableKey(debouncedInputs)],
    queryFn: ({ signal }) => postMixedPallet(debouncedInputs!, signal),
    enabled: queryEnabled,
    placeholderData: keepPreviousData,
    staleTime: Infinity,
  })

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
  }
}
