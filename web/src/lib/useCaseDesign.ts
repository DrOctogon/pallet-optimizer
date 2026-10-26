import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useCaseStore } from '../state/caseStore.ts'
import { caseDesignInputsV3Schema } from './caseSchemaV3.ts'
import type { CaseDesignInputsV3, CaseDesignResultV3 } from './caseSchemaV3.ts'
import { designCases } from './caseApi.ts'
import { ApiError } from './api.ts'
import { stableKey } from './stableKey.ts'
import { useLongRunning } from './useLongRunning.ts'

const DEBOUNCE_MS = 300
const INNER_SIZING_FIELD = 'inner.sizing'

export type UseCaseDesignResult = {
  data?: CaseDesignResultV3
  error: ApiError | null
  isFetching: boolean
  /** True only when `data` is a real response for the current, settled inputs — never
   * for a stale `keepPreviousData` placeholder shown while a newer design is in flight. */
  isCurrent: boolean
  /** True once the current request (keyed by the settled, debounced inputs) has been in
   * flight for more than 3s (task W8, controller ruling R11) — the pallet search can
   * legitimately take ~11s to ~135s for very small products. Drives the non-blocking
   * `LongSearchNotice`; see `useLongRunning` for why it's keyed on `debouncedInputs`
   * rather than just `isFetching`. */
  isLongRunning: boolean
}

/** A 422 detail whose `loc` ends in `["inner", "sizing"]` (the Designed-inner cap, §9.1),
 * with the pydantic "Value error, " prefix stripped — `null` when `error` doesn't have one. */
function innerSizingDetailMessage(error: ApiError | null): string | null {
  if (error === null || error.status !== 422) return null
  const body = error.body as { detail?: Array<{ loc?: unknown[]; msg?: string }> } | null
  const match = body?.detail?.find((d) => {
    const loc = d.loc
    return Array.isArray(loc) && loc.length >= 2 && loc[loc.length - 1] === 'sizing' && loc[loc.length - 2] === 'inner'
  })
  if (!match || typeof match.msg !== 'string') return null
  return match.msg.replace(/^Value error,\s*/, '')
}

/**
 * Debounces the case store's `inputs` by 300ms, then auto-designs via TanStack Query. Mirrors
 * slice 1's `useSolve` exactly (same debounce, same `isCurrent` definition) so a stale (slow)
 * response for an earlier set of inputs can never overwrite the result for newer inputs.
 *
 * A 422 whose detail `loc` ends in `["inner", "sizing"]` (§9.1's Designed-inner-over-the-cap
 * message) is also written to `caseStore.fieldErrors["inner.sizing"]`, cleared as soon as the
 * raw (pre-debounce) inputs change again — W5 renders it inline under the units-per-inner and
 * inners-per-case fields.
 */
export function useCaseDesign(): UseCaseDesignResult {
  const inputs = useCaseStore((s) => s.inputs)
  const [debouncedInputs, setDebouncedInputs] = useState<CaseDesignInputsV3>(inputs)
  const [settled, setSettled] = useState(false)

  useEffect(() => {
    // Clear any previous "inner.sizing" field error the moment inputs change, so a stale
    // message can never survive past the request that would supersede it.
    useCaseStore.getState().setFieldError(INNER_SIZING_FIELD, null)
    setSettled(false)
    const id = setTimeout(() => {
      setDebouncedInputs(inputs)
      setSettled(true)
    }, DEBOUNCE_MS)
    return () => clearTimeout(id)
  }, [inputs])

  const enabled = caseDesignInputsV3Schema.safeParse(inputs).success

  const query = useQuery({
    queryKey: ['case-design', stableKey(debouncedInputs)],
    queryFn: ({ signal }) => designCases(debouncedInputs, signal),
    enabled: enabled && settled,
    placeholderData: keepPreviousData,
    staleTime: Infinity,
  })

  const queryError = (query.error as ApiError | null) ?? null

  // Keyed on the settled, debounced inputs (not the raw, pre-debounce ones) so the 3s timer
  // restarts for each *request*, not for every keystroke — and restarts again if the debounce
  // settles on new inputs while the previous request is still pending (mid-flight change).
  const isLongRunning = useLongRunning(query.isFetching, stableKey(debouncedInputs))

  useEffect(() => {
    const message = innerSizingDetailMessage(queryError)
    if (message !== null) useCaseStore.getState().setFieldError(INNER_SIZING_FIELD, message)
  }, [queryError])

  // See useSolve.ts for why `settled` and the `stableKey` equality check are both required, not
  // just `data !== undefined && !isPlaceholderData`.
  const isCurrent =
    settled &&
    query.data !== undefined &&
    !query.isPlaceholderData &&
    stableKey(debouncedInputs) === stableKey(inputs)

  return {
    data: query.data,
    isFetching: query.isFetching,
    error: queryError,
    isCurrent,
    isLongRunning,
  }
}
