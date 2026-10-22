import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useAppStore } from '../state/store.ts'
import { inputsSchema } from './schema.ts'
import type { Inputs, SolveResult } from './schema.ts'
import { solveRequest } from './api.ts'
import type { ApiError } from './api.ts'
import { stableKey } from './stableKey.ts'

const DEBOUNCE_MS = 300

export type UseSolveResult = {
  data?: SolveResult
  isFetching: boolean
  error: ApiError | null
  enabled: boolean
  /** True only when `data` is a real response for the current, settled inputs — never
   * for a stale `keepPreviousData` placeholder shown while a newer solve is in flight. */
  isCurrent: boolean
}

/**
 * Debounces the store's `inputs` by 300ms, then auto-solves via TanStack Query (§8).
 * The query key is a stable hash of the debounced inputs, so a stale (slow) response
 * for an earlier set of inputs can never overwrite the result for newer inputs: the
 * active query key always matches the latest settled inputs.
 */
export function useSolve(): UseSolveResult {
  const inputs = useAppStore((s) => s.inputs)
  const fieldErrors = useAppStore((s) => s.fieldErrors)
  const [debouncedInputs, setDebouncedInputs] = useState<Inputs>(inputs)
  const [settled, setSettled] = useState(false)

  useEffect(() => {
    setSettled(false)
    const id = setTimeout(() => {
      setDebouncedInputs(inputs)
      setSettled(true)
    }, DEBOUNCE_MS)
    return () => clearTimeout(id)
  }, [inputs])

  const enabled = inputsSchema.safeParse(inputs).success && Object.keys(fieldErrors).length === 0

  const query = useQuery({
    queryKey: ['solve', stableKey(debouncedInputs)],
    queryFn: ({ signal }) => solveRequest(debouncedInputs, signal),
    enabled: enabled && settled,
    placeholderData: keepPreviousData,
    staleTime: Infinity,
  })

  // isCurrent must also require the debounce to have settled to *these* raw inputs
  // (review Critical #1 round 2): `isPlaceholderData` only flips once the query *key*
  // itself changes 300ms later, so `data !== undefined && !isPlaceholderData` alone
  // stays true for the entire debounce window after `inputs` changes — the old,
  // pre-change data is genuinely "current" for the still-active old key, which is not
  // what callers mean by "current". `settled` closes most of that window, but the
  // `[inputs]` effect that resets it to `false` runs *after* the render in which
  // `inputs` changed, so there's one intervening render where `settled` is still
  // (stale) `true` with the new `inputs` — the `stableKey` equality guards exactly
  // that render, since `debouncedInputs` hasn't moved yet either.
  const isCurrent =
    settled &&
    query.data !== undefined &&
    !query.isPlaceholderData &&
    stableKey(debouncedInputs) === stableKey(inputs)

  return {
    data: query.data,
    isFetching: query.isFetching,
    error: (query.error as ApiError | null) ?? null,
    enabled,
    isCurrent,
  }
}
